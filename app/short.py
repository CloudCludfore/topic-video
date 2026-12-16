"""Short dọc 9:16 từ audio và ảnh người dùng đưa vào (không TTS, không ảnh AI).

audio + ảnh (+ SRT) ─► phụ đề (SRT có sẵn hoặc Whisper) ─► ảnh dựng đúng khung (nền mờ) ─► ffmpeg một lượt
─► output/<job>/video.mp4, dài đúng bằng audio.
"""

import json
import logging
from pathlib import Path
from typing import Callable, Literal

from PIL import Image, ImageFilter, ImageOps

from .config import SHORT_FPS, SHORT_H, SHORT_W, SHORT_ZOOM
from .render import audio_duration, render_slideshow, run_ffmpeg, write_ass, write_srt
from .transcribe import SubtitleError, parse_srt, transcribe
from .tts import Cue

log = logging.getLogger(__name__)

SubtitleMode = Literal["auto", "srt", "whisper", "none"]
# File đánh dấu thư mục job là Short loại này (không có kịch bản, không sửa cảnh được)
SHORT_FILE = "short.json"
# Ảnh hiện ít nhất chừng này giây, ngắn hơn thì người xem không kịp nhìn
MIN_IMAGE_SEC = 0.5


class ShortError(ValueError):
    """Dữ liệu người dùng đưa vào không dùng được; báo nguyên văn lên UI."""


def parse_durations(text: str | None, count: int) -> list[float | None]:
    """'4, 6,,3' -> [4, 6, None, 3]. Ô trống = chia đều phần còn lại. Không được nhiều hơn số ảnh."""
    if not text or not text.strip():
        return [None] * count
    parts = [p.strip() for p in text.replace(";", ",").split(",")]
    if len(parts) > count:
        raise ShortError(f"Có {len(parts)} số giây nhưng chỉ có {count} ảnh")
    out: list[float | None] = []
    for i, p in enumerate(parts, 1):
        if not p:
            out.append(None)
            continue
        try:
            v = float(p.replace("s", ""))
        except ValueError:
            raise ShortError(f"Số giây của ảnh {i} không hợp lệ: {p!r}")
        if v < MIN_IMAGE_SEC:
            raise ShortError(f"Ảnh {i} phải hiện ít nhất {MIN_IMAGE_SEC:g} giây")
        out.append(v)
    return out + [None] * (count - len(out))


def plan_durations(given: list[float | None], total: float) -> list[float]:
    """Thời lượng từng ảnh sao cho tổng đúng bằng độ dài audio.
    Ảnh không ghi số giây chia đều phần còn lại; ghi đủ mà tổng ngắn hơn audio thì ảnh cuối kéo dài thêm."""
    if not given:
        raise ShortError("Cần ít nhất 1 ảnh")
    fixed = sum(d for d in given if d is not None)
    free = [i for i, d in enumerate(given) if d is None]
    if fixed > total + 1e-6:
        raise ShortError(f"Tổng số giây của ảnh ({fixed:g}s) dài hơn audio ({total:.2f}s)")
    out = [d or 0.0 for d in given]
    if free:
        each = (total - fixed) / len(free)
        if each < MIN_IMAGE_SEC:
            raise ShortError(f"Còn {total - fixed:.2f}s cho {len(free)} ảnh chưa ghi số giây, "
                             f"mỗi ảnh phải hiện ít nhất {MIN_IMAGE_SEC:g} giây")
        for i in free:
            out[i] = each
    else:
        out[-1] += total - fixed
    # Dồn sai số làm tròn vào ảnh cuối để tổng khớp tuyệt đối
    out[-1] += total - sum(out)
    return out


def compose_still(src: Path, dst: Path, size: tuple[int, int] = (SHORT_W, SHORT_H)) -> None:
    """Đặt nguyên ảnh vào giữa khung, phần trống là bản mờ của chính ảnh đó (ảnh không bị cắt).
    Xoay theo EXIF (ảnh chụp điện thoại) và bỏ kênh trong suốt."""
    w, h = size
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            flat = Image.new("RGB", im.size, (0, 0, 0))
            flat.paste(im, mask=im.getchannel("A"))
            im = flat
        else:
            im = im.convert("RGB")
        bg = ImageOps.fit(im, (w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
        bg = Image.eval(bg, lambda v: int(v * 0.7))  # tối nền để ảnh chính và phụ đề nổi lên
        fg = ImageOps.contain(im, (w, h), Image.LANCZOS)
        bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
        bg.save(dst, "JPEG", quality=92)


def load_cues(mode: SubtitleMode, audio: Path, srt: Path | None,
              report: Callable[[str], None]) -> list[Cue] | None:
    if mode == "none":
        return None
    if mode == "srt" or (mode == "auto" and srt is not None):
        if srt is None:
            raise ShortError("Chọn phụ đề từ SRT nhưng chưa đưa file .srt")
        return parse_srt(srt.read_text(encoding="utf-8-sig", errors="replace"))
    report("Đang nghe audio để làm phụ đề (Whisper)...")
    return transcribe(audio)


def run_short(work_dir: Path, audio: Path, images: list[Path], durations: list[float | None],
              srt: Path | None = None, mode: SubtitleMode = "auto", title: str = "",
              progress: Callable[[float, str], None] = lambda p, m: None) -> Path:
    """audio, images, srt đã nằm trong work_dir. Trả về đường dẫn video.mp4."""
    total = audio_duration(audio)
    plan = plan_durations(durations, total)

    progress(0.05, f"Dựng {len(images)} ảnh vào khung dọc {SHORT_W}x{SHORT_H}...")
    stills = []
    for i, img in enumerate(images):
        still = work_dir / f"still_{i:02d}.jpg"
        compose_still(img, still)
        stills.append(still)

    progress(0.15, "Chuẩn bị phụ đề...")
    try:
        cues = load_cues(mode, audio, srt, lambda m: progress(0.15, m))
    except SubtitleError as e:
        raise ShortError(str(e))
    ass = None
    if cues:
        # Phụ đề quá đuôi audio thì cắt bớt, khỏi hiện trên khung đã hết tiếng
        cues = [Cue(c.text, c.start, min(c.end, total), c.words) for c in cues if c.start < total]
        write_srt(cues, work_dir / "subtitles.srt")
        ass = work_dir / "subtitles.ass"
        write_ass(cues, ass, size=(SHORT_W, SHORT_H))

    progress(0.3, "Đang dựng video...")
    final = work_dir / "video.mp4"
    render_slideshow(stills, plan, audio, ass, final, (SHORT_W, SHORT_H), SHORT_FPS, SHORT_ZOOM)

    # Ảnh bìa cho danh sách video: khung hình ở giây thứ 0,5
    progress(0.95, "Tạo ảnh bìa...")
    try:
        run_ffmpeg(["-ss", f"{min(0.5, total / 2):.2f}", "-i", final.name, "-frames:v", "1",
                    "-q:v", "3", "thumbnail.jpg"], cwd=work_dir)
    except RuntimeError as e:
        log.warning("Không tạo được ảnh bìa: %s", e)

    (work_dir / "script.json").write_text(json.dumps({"title": title}, ensure_ascii=False), encoding="utf-8")
    (work_dir / SHORT_FILE).write_text(json.dumps({
        "title": title, "audio": audio.name, "audio_sec": total,
        "images": [p.name for p in images], "durations": plan,
        "subtitles": "none" if not cues else ("srt" if mode == "srt" or (mode == "auto" and srt) else "whisper"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    progress(1.0, "Hoàn tất")
    return final


def is_short(work_dir: Path) -> bool:
    return (work_dir / SHORT_FILE).exists()


def copy_upload(src, dst: Path, limit_bytes: int) -> int:
    """Chép file upload (đối tượng file) ra đĩa, dừng khi vượt giới hạn. Trả về số byte."""
    n = 0
    with open(dst, "wb") as f:
        while chunk := src.read(1 << 20):
            n += len(chunk)
            if n > limit_bytes:
                raise ShortError(f"File {dst.name} vượt quá {limit_bytes // (1 << 20)} MB")
            f.write(chunk)
    return n


