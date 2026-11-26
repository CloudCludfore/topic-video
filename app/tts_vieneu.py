"""Giọng đọc VieNeu (dùng chung container yt-translate-vieneu với yt-translate và robo-videos).

Mỗi câu gọi /tts một lần, cắt khoảng lặng đầu/cuối, ghép lại với khoảng nghỉ ngắn.
Mốc thời gian từng từ: đầu/cuối mỗi câu là chính xác (nhờ cắt lặng), trong câu chia theo
số từ và dấu câu (giống vieneu/fit.py của robo-videos), không cần GPU hay whisper.
"""

import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

from .config import VIENEU_URL
from .render import FFMPEG, audio_duration, run_ffmpeg
from .tts import Word

PREFIX = "vieneu:"
GAP = 0.28  # nghỉ giữa hai câu (giây)
SILENCE_DB, SILENCE_MIN = -45, 0.05
SENT_RE = re.compile(r"(?<=[.!?…])\s+")
_voices_cache: tuple[float, list[str]] = (0.0, [])


def is_vieneu(voice: str) -> bool:
    return voice.startswith(PREFIX)


def vieneu_voices(ttl: float = 60.0) -> list[str]:
    """Danh sách giọng từ /health; trả [] nếu container không chạy."""
    global _voices_cache
    if time.time() - _voices_cache[0] < ttl:
        return _voices_cache[1]
    try:
        with urllib.request.urlopen(f"{VIENEU_URL}/health", timeout=5) as r:
            voices = list(json.load(r).get("voices") or [])
    except (OSError, ValueError):
        voices = []
    _voices_cache = (time.time(), voices)
    return voices


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_RE.split(text.strip()) if s.strip()]


def _tts(sentence: str, voice: str, attempts: int = 3) -> bytes:
    body = json.dumps({"text": sentence, "voice": voice}, ensure_ascii=False).encode("utf-8")
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(f"{VIENEU_URL}/tts", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read()
            if len(data) >= 1000:
                return data
            last = RuntimeError("VieNeu trả về dữ liệu quá ngắn")
        except OSError as e:
            last = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"VieNeu lỗi sau {attempts} lần thử: {last!r}") from last


def _speech_span(path: Path) -> tuple[float, float]:
    """(đầu, cuối) phần có tiếng, bỏ khoảng lặng ở hai đầu."""
    total = audio_duration(path)
    proc = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path), "-af",
                           f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_MIN}", "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", proc.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", proc.stderr)]
    s, e = 0.0, total
    # Khoảng lặng chạm cuối file có thể không có silence_end (bản ffmpeg cũ) -> coi như hết file
    for a, b in zip(starts, ends + [total] * (len(starts) - len(ends))):
        if a <= 0.02:
            s = max(s, b)
        if b >= total - 0.02:
            e = min(e, a)
    if e - s < 0.1:
        s, e = 0.0, total
    return s, e


def _spread(tokens: list[str], start: float, end: float) -> list[Word]:
    weights = [1.0 + (0.6 if t[-1] in ",.;:!?…" else 0.0) for t in tokens]
    unit = (end - start) / sum(weights)
    out, t = [], start
    for tok, w in zip(tokens, weights):
        out.append(Word(tok, t, t + w * unit))
        t += w * unit
    return out


def synthesize_vieneu(text: str, voice: str, out_path: Path) -> list[Word]:
    """Đọc text bằng giọng VieNeu (voice có tiền tố 'vieneu:'), ghi out_path, trả về mốc từng từ."""
    name = voice[len(PREFIX):] if is_vieneu(voice) else voice
    sents = split_sentences(text)
    if not sents:
        raise RuntimeError("Lời thoại trống")
    work = out_path.parent
    stem = out_path.stem
    parts: list[tuple[Path, float, float]] = []
    for k, s in enumerate(sents):
        p = work / f"{stem}_s{k:02d}.mp3"
        p.write_bytes(_tts(s, name))
        parts.append((p, *_speech_span(p)))

    words: list[Word] = []
    filters, labels, t = [], [], 0.0
    for k, ((p, s, e), sent) in enumerate(zip(parts, sents)):
        last = k == len(parts) - 1
        words += _spread(sent.split(), t, t + (e - s))
        pad = "" if last else f",apad=pad_dur={GAP}"
        filters.append(f"[{k}:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
                       f"aresample=24000,aformat=channel_layouts=mono{pad}[a{k}]")
        labels.append(f"[a{k}]")
        t += (e - s) + (0 if last else GAP)
    graph = ";".join(filters) + f";{''.join(labels)}concat=n={len(parts)}:v=0:a=1[out]"
    args = [x for p, _, _ in parts for x in ("-i", p.name)]
    run_ffmpeg([*args, "-filter_complex", graph, "-map", "[out]", out_path.name], cwd=work)
    for p, _, _ in parts:
        p.unlink(missing_ok=True)
    return words
