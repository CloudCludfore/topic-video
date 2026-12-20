"""Dựng video bằng FFmpeg: ảnh (hiệu ứng Ken Burns) + giọng đọc + phụ đề ASS."""

import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import imageio_ffmpeg

from .config import BUNDLED_FONTS_DIR, FONT_CANDIDATES, FPS, KARAOKE_FONT, VIDEO_H, VIDEO_W
from .tts import Cue, Word

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list[str], cwd: Path) -> None:
    proc = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args],
                          cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg lỗi: {proc.stderr.strip()[-1500:]}")


def audio_duration(path: Path) -> float:
    """Đọc độ dài audio từ output của ffmpeg (không cần ffprobe)."""
    proc = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path), "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    last = None
    for line in proc.stderr.splitlines():
        if "time=" in line:
            last = line.split("time=")[1].split()[0]
    if not last:
        raise RuntimeError(f"Không đọc được độ dài audio: {path.name}")
    h, m, s = last.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def render_scene(image: Path, audio: Path, duration: float, out: Path, index: int) -> None:
    frames = max(1, round(duration * FPS))
    # Cảnh chẵn zoom vào, cảnh lẻ zoom ra để đỡ đơn điệu
    zoom = "min(1+0.12*on/{f},1.12)" if index % 2 == 0 else "max(1.12-0.12*on/{f},1)"
    vf = (f"scale={VIDEO_W * 2}:{VIDEO_H * 2}:force_original_aspect_ratio=increase,"
          f"crop={VIDEO_W * 2}:{VIDEO_H * 2},"
          f"zoompan=z='{zoom.format(f=frames)}':d={frames}:"
          f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={VIDEO_W}x{VIDEO_H}:fps={FPS},"
          f"format=yuv420p")
    run_ffmpeg([
        "-loop", "1", "-i", image.name, "-i", audio.name,
        "-vf", vf, "-af", "apad", "-t", f"{duration:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
        out.name,
    ], cwd=out.parent)


def _ass_time(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def cue_words(cue: Cue) -> list[Word]:
    """Từng chữ của dòng phụ đề kèm mốc. Dòng không có mốc từng chữ (SRT, hoặc chữ đã sửa khác số chữ)
    thì chia đều thời gian của dòng cho các chữ."""
    if cue.words and " ".join(w.text for w in cue.words) == cue.text:
        return cue.words
    texts = cue.text.split()
    if not texts:
        return []
    step = (cue.end - cue.start) / len(texts)
    return [Word(t, cue.start + i * step, cue.start + (i + 1) * step) for i, t in enumerate(texts)]


def split_karaoke(words: list[Word], max_words: int) -> list[list[Word]]:
    """Dòng dài chia thành đoạn ≤ max_words chữ để không quá 2 dòng trên màn hình.
    Ưu tiên cắt sau dấu phẩy gần giữa nhất (mỗi bên ít nhất 2 chữ), rồi chia tiếp từng nửa nếu còn dài."""
    if len(words) <= max_words:
        return [words]
    cut = math.ceil(len(words) / math.ceil(len(words) / max_words))
    commas = [k + 1 for k, w in enumerate(words[:-1])
              if w.text.endswith((",", ";", ".", "!", "?")) and 2 <= k + 1 <= len(words) - 2]
    if commas:
        cut = min(commas, key=lambda c: abs(c - len(words) / 2))
    return split_karaoke(words[:cut], max_words) + split_karaoke(words[cut:], max_words)


def _karaoke_events(cues: list[Cue], max_words: int) -> list[str]:
    """Mỗi đoạn chữ là một dòng ASS; thẻ \\k làm chữ đổi màu đúng lúc được đọc.
    Đoạn được giữ trên màn hình tới khi đoạn sau hiện nếu khoảng nghỉ dưới 0,6 giây (đỡ nháy)."""
    chunks = [ch for c in cues for ch in split_karaoke(cue_words(c), max_words) if ch]
    rows = []
    for i, ch in enumerate(chunks):
        a, b = ch[0].start, ch[-1].end
        nxt = chunks[i + 1][0].start if i + 1 < len(chunks) else None
        b = nxt if nxt is not None and 0 <= nxt - b < 0.6 else b + 0.4
        parts = []
        for k, w in enumerate(ch):
            until = ch[k + 1].start if k + 1 < len(ch) else w.end
            parts.append(f"{{\\k{max(int(round((until - w.start) * 100)), 1)}}}{_ass_escape(w.text)}")
        rows.append(f"Dialogue: 0,{_ass_time(a)},{_ass_time(max(b, a + 0.1))},Default,,0,0,0,,{' '.join(parts)}")
    return rows


def write_ass(cues: list[Cue], path: Path, font_name: str = "Arial",
              size: tuple[int, int] = (VIDEO_W, VIDEO_H), margin_v: int | None = None,
              margin_lr: int | None = None, karaoke: bool = False, karaoke_max_words: int = 8) -> None:
    """margin_v: khoảng cách từ đáy khung tới dòng phụ đề dưới cùng (px); margin_lr: lề trái và phải.
    karaoke=True: chữ to đậm (font đi kèm repo), viền đen dày, chữ chưa đọc màu trắng, chữ đang và đã đọc
    tô vàng theo mốc từng chữ."""
    w, h = size
    if karaoke:
        margin_v = 440 if margin_v is None else margin_v
        margin_lr = 90 if margin_lr is None else margin_lr
        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{KARAOKE_FONT},76,&H0000D4FF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,7,4,2,{margin_lr},{margin_lr},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        path.write_text(header + "\n".join(_karaoke_events(cues, karaoke_max_words)) + "\n", encoding="utf-8")
        return
    # Khung dọc: chữ to hơn và đặt cao hơn mép dưới để nút của YouTube Shorts không che
    font_size, outline, d_lr, d_v = (64, 4, 90, 420) if h > w else (40, 3, 80, 50)
    margin_v = d_v if margin_v is None else margin_v
    margin_lr = d_lr if margin_lr is None else margin_lr
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,{outline},1,2,{margin_lr},{margin_lr},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [f"Dialogue: 0,{_ass_time(c.start)},{_ass_time(c.end)},Default,,0,0,0,,{_ass_escape(c.text)}"
             for c in cues]
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


def write_srt(cues: list[Cue], path: Path) -> None:
    def ts(t: float) -> str:
        ms = int(round(t * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    blocks = [f"{i}\n{ts(c.start)} --> {ts(c.end)}\n{c.text}\n" for i, c in enumerate(cues, 1)]
    path.write_text("\n".join(blocks), encoding="utf-8")


def normalize_loudness(video: Path, target_lufs: float = -14.0) -> None:
    """Chuẩn hóa âm lượng về mức Shorts/Reels (-14 LUFS), giữ nguyên hình (copy stream video)."""
    tmp = video.with_name(video.stem + "_norm.mp4")
    run_ffmpeg([
        "-i", video.name, "-c:v", "copy",
        "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
        tmp.name,
    ], cwd=video.parent)
    tmp.replace(video)


def measure_loudness(audio: Path, target_lufs: float = -14.0) -> dict[str, float] | None:
    """Lượt 1 của loudnorm: đo độ to thật của audio. Trả về None nếu không đo được (vd audio im lặng)."""
    proc = subprocess.run([FFMPEG, "-hide_banner", "-nostdin", "-i", str(audio),
                           "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11:print_format=json",
                           "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', proc.stderr)
    if proc.returncode != 0 or not m:
        return None
    try:
        data = json.loads(m.group(0))
        vals = {k: float(data[k]) for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}
    except (ValueError, KeyError):
        return None
    if not all(math.isfinite(v) for v in vals.values()):
        return None
    return vals


def loudnorm_filter(audio: Path, target_lufs: float = -14.0) -> str:
    """Bộ lọc chuẩn hoá âm lượng 2 lượt (đúng mức hơn 1 lượt); không đo được thì dùng 1 lượt."""
    base = f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11"
    m = measure_loudness(audio, target_lufs)
    if m is None:
        return base
    return (f"{base}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")


def concat_and_burn(scene_clips: list[Path], ass_file: Path, out: Path) -> None:
    work = out.parent
    (work / "concat.txt").write_text(
        "".join(f"file '{c.name}'\n" for c in scene_clips), encoding="utf-8")

    _stage_fonts(work)
    run_ffmpeg([
        "-f", "concat", "-safe", "0", "-i", "concat.txt",
        "-vf", f"subtitles={ass_file.name}:fontsdir=fonts",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart",
        out.name,
    ], cwd=work)


def _stage_fonts(work: Path) -> None:
    """Copy font vào thư mục job; dùng đường dẫn tương đối để tránh lỗi escape "C:" trong filter."""
    fonts_dir = work / "fonts"
    fonts_dir.mkdir(exist_ok=True)
    font = next((p for p in FONT_CANDIDATES if p.exists()), None)
    if font:
        shutil.copy(font, fonts_dir / font.name)
    for f in BUNDLED_FONTS_DIR.glob("*.[ot]tf"):  # font đi kèm repo (phụ đề karaoke)
        shutil.copy(f, fonts_dir / f.name)


def render_slideshow(stills: list[Path], durations: list[float], audio: Path, ass_file: Path | None,
                     out: Path, size: tuple[int, int], fps: int, zoom: float = 0.06,
                     audio_filter: str | None = None) -> None:
    """Một lượt ffmpeg: các ảnh đã dựng sẵn đúng khung (mỗi ảnh hiện durations[i] giây, zoom chậm),
    audio gốc (qua audio_filter nếu có, vd loudnorm), đốt phụ đề ASS. Video dài đúng bằng tổng durations."""
    if len(stills) != len(durations) or not stills:
        raise ValueError("Số ảnh và số thời lượng không khớp")
    w, h = size
    work = out.parent
    total = sum(durations)
    args: list[str] = []
    for still, d in zip(stills, durations):
        args += ["-loop", "1", "-framerate", str(fps), "-t", f"{d:.3f}", "-i", still.name]
    args += ["-i", audio.name]

    chains = []
    for i, d in enumerate(durations):
        frames = max(1, round(d * fps))
        chain = f"[{i}:v]"
        if zoom > 0:
            # Phóng ảnh lên 2 lần trước zoompan để chuyển động mượt (zoompan làm tròn toạ độ theo pixel)
            chain += (f"scale={w * 2}:{h * 2},"
                      f"zoompan=z='1+{zoom}*on/{frames}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                      f":s={w}x{h}:fps={fps},")
        else:
            chain += f"scale={w}:{h},fps={fps},"
        chain += f"setsar=1,trim=duration={d:.3f},setpts=PTS-STARTPTS[v{i}]"
        chains.append(chain)
    joined = "".join(f"[v{i}]" for i in range(len(durations)))
    # tpad giữ khung cuối nếu làm tròn frame làm hình ngắn hơn audio; -t cắt đúng độ dài
    tail = f"{joined}concat=n={len(durations)}:v=1:a=0,tpad=stop_mode=clone:stop_duration=2"
    if ass_file is not None:
        _stage_fonts(work)
        tail += f",subtitles={ass_file.name}:fontsdir=fonts"
    tail += ",format=yuv420p[v]"
    run_ffmpeg([
        *args,
        "-filter_complex", ";".join([*chains, tail]),
        "-map", "[v]", "-map", f"{len(stills)}:a:0", *(["-af", audio_filter] if audio_filter else []),
        "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
        out.name,
    ], cwd=work)


def media_info(path: Path) -> dict:
    """Đọc nhanh phần đầu file (không giải mã cả file): độ dài, có hình không, có tiếng không, cỡ khung."""
    proc = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    err = proc.stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    size = re.search(r"Stream #[^\n]*Video:[^\n]*?\b(\d{2,5})x(\d{2,5})\b", err)
    return {
        "duration": int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None,
        "has_video": bool(re.search(r"Stream #[^\n]*Video:", err)),
        "has_audio": bool(re.search(r"Stream #[^\n]*Audio:", err)),
        "width": int(size[1]) if size else None,
        "height": int(size[2]) if size else None,
    }


def extract_audio(video: Path, start: float, duration: float, out: Path) -> None:
    """Cắt riêng tiếng của một đoạn (AAC) để nghe lại khi sửa phụ đề và đo âm lượng trước khi dựng."""
    run_ffmpeg(["-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(video), "-vn", "-map", "0:a:0",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out.name], cwd=out.parent)


def render_clip(video: Path, start: float, duration: float, ass_file: Path | None, out: Path,
                size: tuple[int, int], fps: int, audio_filter: str | None = None,
                fade_in: float = 0.3, fade_out: float = 0.8) -> None:
    """Một đoạn của video dài thành video dọc: hình gốc giữ nguyên tỉ lệ ở giữa khung, phần trống là bản mờ,
    tối của chính hình đó (không cắt mất chữ hay người ở hai bên).
    Âm thanh nhỏ dần ở đầu và cuối để chỗ cắt không bị giật, rồi qua audio_filter (vd loudnorm)."""
    w, h = size
    work = out.parent
    # Làm mờ trên bản nhỏ (1/4) rồi phóng lên: nhanh hơn nhiều so với làm mờ ở 1080x1920
    vf = (f"[0:v]split[a][b];[a]scale={w // 4}:{h // 4}:force_original_aspect_ratio=increase,"
          f"crop={w // 4}:{h // 4},boxblur=8:2,scale={w}:{h},eq=brightness=-0.15[bg];"
          f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={fps}")
    if ass_file is not None:
        _stage_fonts(work)
        vf += f",subtitles={ass_file.name}:fontsdir=fonts"
    vf += ",format=yuv420p[v]"
    af = [f"afade=t=in:d={fade_in:g}"] if fade_in > 0 else []
    if fade_out > 0 and duration > fade_out + fade_in:
        af.append(f"afade=t=out:st={duration - fade_out:.3f}:d={fade_out:g}")
    if audio_filter:
        af.append(audio_filter)
    run_ffmpeg([
        "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(video),
        "-filter_complex", vf, "-map", "[v]", "-map", "0:a:0", *(["-af", ",".join(af)] if af else []),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
        out.name,
    ], cwd=work)
