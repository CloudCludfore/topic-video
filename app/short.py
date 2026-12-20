"""Short dọc 9:16 từ audio và ảnh người dùng đưa vào (không TTS, không ảnh AI).

prepare_short: audio + ảnh (+ SRT) ─► ảnh dựng đúng khung (nền mờ) ─► phụ đề (SRT có sẵn hoặc Whisper, có từ khoá)
   (dừng ở đây nếu người dùng muốn xem và sửa phụ đề: job ở trạng thái "review", phụ đề nháp trong cues.json)
render_short: phụ đề đã duyệt ─► ffmpeg một lượt (âm lượng chuẩn -14 LUFS, phụ đề trong vùng an toàn của Shorts)
   ─► output/<job>/video.mp4 dài đúng bằng audio ─► Claude viết tiêu đề, mô tả, hashtag (hashtags.txt).
"""

import json
import logging
from pathlib import Path
from typing import Callable, Literal

from PIL import Image, ImageFilter, ImageOps

from .config import (SHORT_FPS, SHORT_H, SHORT_KARAOKE_MARGIN_V, SHORT_KARAOKE_MAX_WORDS, SHORT_LOUDNESS_LUFS,
                     SHORT_SUB_MARGIN_LR, SHORT_SUB_MARGIN_V, SHORT_SUB_STYLE, SHORT_W, SHORT_ZOOM)
from .render import (audio_duration, loudnorm_filter, render_clip, render_slideshow, run_ffmpeg, write_ass,
                     write_srt)
from .short_meta import MetaError, ShortMeta, generate_meta, write_meta
from .transcribe import SubtitleError, parse_srt, transcribe
from .tts import Cue, Word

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
              report: Callable[[str], None], keywords: list[str] | None = None) -> list[Cue] | None:
    if mode == "none":
        return None
    if mode == "srt" or (mode == "auto" and srt is not None):
        if srt is None:
            raise ShortError("Chọn phụ đề từ SRT nhưng chưa đưa file .srt")
        return parse_srt(srt.read_text(encoding="utf-8-sig", errors="replace"))
    report("Đang nghe audio để làm phụ đề (Whisper)...")
    return transcribe(audio, keywords)


# Phụ đề nháp chờ người dùng xem và sửa trước khi dựng
CUES_FILE = "cues.json"
MAX_CUES = 600
MAX_CUE_CHARS = 300


def short_info(work_dir: Path) -> dict:
    """Nội dung short.json của job (tên file audio/ảnh, thời lượng, từ khoá, bước hiện tại...)."""
    try:
        return json.loads((work_dir / SHORT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ShortError("Không tìm thấy thông tin Short trong thư mục job")


_info = short_info


def _save_info(work_dir: Path, info: dict) -> None:
    (work_dir / SHORT_FILE).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")


def short_stage(work_dir: Path) -> str | None:
    """'review' = đang chờ duyệt phụ đề, 'done' = đã dựng xong; None nếu không phải Short."""
    if not is_short(work_dir):
        return None
    try:
        return _info(work_dir).get("stage", "done")
    except ShortError:
        return None


def cues_to_json(cues: list[Cue]) -> list[dict]:
    """Mốc từng chữ (nếu có) được giữ lại để làm phụ đề karaoke sau khi duyệt."""
    out = []
    for c in cues:
        item = {"start": round(c.start, 3), "end": round(c.end, 3), "text": c.text}
        if c.words:
            item["words"] = [[w.text, round(w.start, 3), round(w.end, 3)] for w in c.words]
        out.append(item)
    return out


def restore_words(cues: list[Cue], draft: list[dict]) -> list[Cue]:
    """Gắn lại mốc từng chữ từ phụ đề nháp vào phụ đề người dùng đã sửa (UI chỉ gửi giờ và chữ).
    Dòng giữ nguyên giờ: chữ không đổi thì lấy nguyên mốc; đổi chữ mà số chữ bằng nhau thì giữ mốc, thay chữ;
    số chữ khác thì để trống (lúc dựng chia đều thời gian của dòng cho các chữ)."""
    by_time = {(round(float(d["start"]), 3), round(float(d["end"]), 3)): d for d in draft
               if isinstance(d, dict) and d.get("words") and "start" in d and "end" in d}
    for c in cues:
        d = by_time.get((round(c.start, 3), round(c.end, 3)))
        if c.words or not d:
            continue
        try:
            words = [Word(str(t), float(s), float(e)) for t, s, e in d["words"]]
        except (TypeError, ValueError):
            continue
        texts = c.text.split()
        if len(texts) == len(words):
            c.words = [Word(t, w.start, w.end) for t, w in zip(texts, words)]
    return cues


def cues_from_json(items: list[dict], total: float) -> list[Cue]:
    """Phụ đề người dùng gửi lên sau khi sửa. Dòng để trống là xoá dòng đó."""
    if not isinstance(items, list) or len(items) > MAX_CUES:
        raise ShortError(f"Danh sách phụ đề không hợp lệ (tối đa {MAX_CUES} dòng)")
    out: list[Cue] = []
    for i, it in enumerate(items, 1):
        try:
            start, end = float(it["start"]), float(it["end"])
            text = " ".join(str(it.get("text", "")).split())
        except (KeyError, TypeError, ValueError):
            raise ShortError(f"Dòng phụ đề {i} thiếu giờ bắt đầu/kết thúc")
        if not text:
            continue
        if len(text) > MAX_CUE_CHARS:
            raise ShortError(f"Dòng phụ đề {i} dài quá {MAX_CUE_CHARS} ký tự")
        if not (0 <= start < end) or start >= total:
            raise ShortError(f"Dòng phụ đề {i} có giờ không hợp lệ ({start:g}s → {end:g}s, audio dài {total:.2f}s)")
        out.append(Cue(text, start, min(end, total)))
    out.sort(key=lambda c: c.start)
    return out


def prepare_short(work_dir: Path, audio: Path, images: list[Path], durations: list[float | None],
                  srt: Path | None = None, mode: SubtitleMode = "auto", title: str = "",
                  keywords: list[str] | None = None, metadata: bool = False,
                  progress: Callable[[float, str], None] = lambda p, m: None) -> list[Cue] | None:
    """Bước 1: dựng ảnh vào khung, làm phụ đề (SRT hoặc Whisper). Lưu short.json + cues.json, chưa dựng video."""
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
        cues = load_cues(mode, audio, srt, lambda m: progress(0.15, m), keywords)
    except SubtitleError as e:
        raise ShortError(str(e))
    if cues:
        # Phụ đề quá đuôi audio thì cắt bớt, khỏi hiện trên khung đã hết tiếng
        cues = [Cue(c.text, c.start, min(c.end, total), c.words) for c in cues if c.start < total]
        (work_dir / CUES_FILE).write_text(json.dumps(cues_to_json(cues), ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    _save_info(work_dir, {
        "title": title, "audio": audio.name, "audio_sec": total,
        "images": [p.name for p in images], "stills": [p.name for p in stills], "durations": plan,
        "subtitles": "none" if not cues else ("srt" if mode == "srt" or (mode == "auto" and srt) else "whisper"),
        "keywords": keywords or [], "metadata": metadata, "stage": "review",
    })
    return cues


def draft_cues(work_dir: Path) -> list[dict]:
    try:
        return json.loads((work_dir / CUES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def render_short(work_dir: Path, cues: list[Cue] | None,
                 progress: Callable[[float, str], None] = lambda p, m: None) -> Path:
    """Bước 2: dựng video từ ảnh đã chuẩn bị + phụ đề (đã duyệt), chuẩn hoá âm lượng, viết tiêu đề/hashtag."""
    info = _info(work_dir)
    total = float(info["audio_sec"])
    audio = work_dir / info["audio"]
    from_video = info.get("source") == "video"  # Short cắt từ video dài (long_short.py)
    title = info.get("title", "")

    ass = None
    for f in ("subtitles.srt", "subtitles.ass"):
        (work_dir / f).unlink(missing_ok=True)
    if cues:
        write_srt(cues, work_dir / "subtitles.srt")
        ass = work_dir / "subtitles.ass"
        karaoke = info.get("sub_style", SHORT_SUB_STYLE) == "karaoke"
        # Hình từ video dài nằm giữa khung (16:9 chiếm y≈656–1264), nên phụ đề đặt ở phần mờ phía dưới
        margin_v = SHORT_KARAOKE_MARGIN_V if (karaoke or from_video) else SHORT_SUB_MARGIN_V
        write_ass(cues, ass, size=(SHORT_W, SHORT_H), margin_v=margin_v, margin_lr=SHORT_SUB_MARGIN_LR,
                  karaoke=karaoke, karaoke_max_words=SHORT_KARAOKE_MAX_WORDS)

    audio_filter = None
    if SHORT_LOUDNESS_LUFS is not None:
        progress(0.25, f"Đo âm lượng để chuẩn hoá về {SHORT_LOUDNESS_LUFS:g} LUFS...")
        audio_filter = loudnorm_filter(audio, SHORT_LOUDNESS_LUFS)

    progress(0.3, "Đang dựng video...")
    final = work_dir / "video.mp4"
    if from_video:
        video = Path(info["video"])
        if not video.exists():
            raise ShortError("Không còn thấy video gốc của Short này (thư mục video dài đã bị xoá?)")
        start = float(info["clip"][0])
        fade_in, fade_out = (info.get("fades") or [0.3, 0.8])[:2]
        render_clip(video, start, total, ass, final, (SHORT_W, SHORT_H), SHORT_FPS, audio_filter=audio_filter,
                    fade_in=float(fade_in), fade_out=float(fade_out))
    else:
        stills = [work_dir / n for n in info["stills"]]
        render_slideshow(stills, info["durations"], audio, ass, final, (SHORT_W, SHORT_H), SHORT_FPS, SHORT_ZOOM,
                         audio_filter=audio_filter)

    # Ảnh bìa cho danh sách video: khung hình ở giây thứ 0,5
    progress(0.9, "Tạo ảnh bìa...")
    try:
        run_ffmpeg(["-ss", f"{min(0.5, total / 2):.2f}", "-i", final.name, "-frames:v", "1",
                    "-q:v", "3", "thumbnail.jpg"], cwd=work_dir)
    except RuntimeError as e:
        log.warning("Không tạo được ảnh bìa: %s", e)

    info.pop("metadata_error", None)
    if info.get("metadata") and cues:
        progress(0.93, "Claude đang viết tiêu đề, mô tả, hashtag...")
        try:
            meta = write_short_meta(work_dir, cues, info)
            title = title or meta.title
        except MetaError as e:
            log.warning("Không viết được tiêu đề/hashtag: %s", e)
            info["metadata_error"] = str(e)

    (work_dir / "script.json").write_text(json.dumps({"title": title}, ensure_ascii=False), encoding="utf-8")
    info["stage"] = "done"
    _save_info(work_dir, info)
    progress(1.0, "Hoàn tất")
    return final


def write_short_meta(work_dir: Path, cues: list[Cue] | None = None, info: dict | None = None) -> ShortMeta:
    """Claude viết tiêu đề, mô tả, hashtag từ phụ đề của Short; ghi metadata.json + hashtags.txt."""
    info = info or _info(work_dir)
    if cues is None:
        srt = work_dir / "subtitles.srt"
        if not srt.exists():
            raise MetaError("Short này không có phụ đề nên không có lời thoại để viết tiêu đề, mô tả")
        cues = parse_srt(srt.read_text(encoding="utf-8"))
    meta = generate_meta(cues, info.get("keywords") or [], info.get("title", ""))
    write_meta(meta, work_dir)
    return meta


def run_short(work_dir: Path, audio: Path, images: list[Path], durations: list[float | None],
              srt: Path | None = None, mode: SubtitleMode = "auto", title: str = "",
              progress: Callable[[float, str], None] = lambda p, m: None,
              keywords: list[str] | None = None, metadata: bool = False) -> Path:
    """Chuẩn bị rồi dựng luôn, không dừng chờ sửa phụ đề. audio, images, srt đã nằm trong work_dir."""
    cues = prepare_short(work_dir, audio, images, durations, srt, mode, title, keywords, metadata, progress)
    return render_short(work_dir, cues, progress)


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


