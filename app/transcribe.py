"""Phụ đề cho audio người dùng đưa vào: đọc file SRT có sẵn, hoặc nhận dạng giọng nói bằng faster-whisper.

faster-whisper là gói tùy chọn: chưa cài thì vẫn dùng được với file SRT.
"""

import logging
import re
import threading
from pathlib import Path

from .config import WHISPER_COMPUTE_TYPE, WHISPER_DEVICE, WHISPER_LANGUAGE, WHISPER_MODEL
from .tts import Cue, Word, words_to_cues

log = logging.getLogger(__name__)


class SubtitleError(ValueError):
    """File SRT sai định dạng hoặc không nhận dạng được giọng nói."""


_TIME = r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
_ARROW = re.compile(rf"^\s*{_TIME}\s*-->\s*{_TIME}")


def _secs(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def parse_srt(text: str) -> list[Cue]:
    """Đọc nội dung SRT thành danh sách Cue (giây). Bỏ thẻ <i>, {\\an8}...; nhiều dòng gộp làm một."""
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        idx = next((i for i, ln in enumerate(lines) if _ARROW.match(ln)), None)
        if idx is None:
            continue
        g = _ARROW.match(lines[idx]).groups()
        start, end = _secs(*g[:4]), _secs(*g[4:])
        body = " ".join(lines[idx + 1:])
        body = re.sub(r"<[^>]+>|\{[^}]*\}", "", body).strip()
        if body and end > start:
            cues.append(Cue(body, start, end))
    if not cues:
        raise SubtitleError("File SRT không có dòng phụ đề nào hợp lệ")
    cues.sort(key=lambda c: c.start)
    return cues


def speech_regions(audio: Path) -> list[tuple[float, float]]:
    """Các khoảng có giọng nói (giây), theo bộ dò giọng Silero đi kèm faster-whisper (cùng bộ Whisper dùng khi
    vad_filter=True). Không có faster-whisper thì trả về danh sách rỗng."""
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps
    except ImportError:
        return []
    return [(t["start"] / 16000, t["end"] / 16000) for t in get_speech_timestamps(_decode_16k(audio), VadOptions())]


def whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


_MODEL = None
_MODEL_LOCK = threading.Lock()


def _model():
    global _MODEL
    with _MODEL_LOCK:
        if _MODEL is None:
            from faster_whisper import WhisperModel
            log.info("Nạp model Whisper %s (%s)", WHISPER_MODEL, WHISPER_DEVICE)
            _MODEL = WhisperModel(WHISPER_MODEL, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE_TYPE)
        return _MODEL


def _decode_16k(audio: Path):
    """Giải mã audio thành mảng float32 mono 16 kHz bằng ffmpeg của app.
    Không để faster-whisper tự giải mã qua PyAV: faster-whisper 1.2.1 gọi av.open(metadata_errors=...)
    mà PyAV bản mới (pip đang cài 19.x) đã bỏ tham số này nên lỗi TypeError."""
    import subprocess

    import numpy as np

    from .render import FFMPEG

    proc = subprocess.run([FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(audio),
                           "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True)
    if proc.returncode != 0 or not proc.stdout:
        raise SubtitleError(f"Không đọc được audio để nhận dạng: {proc.stderr.decode(errors='replace')[-300:]}")
    return np.frombuffer(proc.stdout, dtype=np.float32)


MAX_KEYWORDS = 30


def parse_keywords(text: str | None) -> list[str]:
    """'iPhone 17 Pro, Snapdragon;  Xiaomi' -> ['iPhone 17 Pro', 'Snapdragon', 'Xiaomi'] (bỏ trùng, giữ thứ tự)."""
    out: list[str] = []
    for part in re.split(r"[,;\n]", text or ""):
        kw = " ".join(part.split())
        if kw and kw.lower() not in (o.lower() for o in out):
            out.append(kw[:60])
    return out[:MAX_KEYWORDS]


def apply_keywords(text: str, keywords: list[str]) -> str:
    """Viết lại từ khoá đúng như người dùng gõ khi Whisper nghe đúng chữ nhưng sai hoa thường hoặc dấu cách:
    'iphone 17  pro' -> 'iPhone 17 Pro'. Chỉ thay cả cụm (không đụng vào giữa một từ khác)."""
    for kw in sorted(keywords, key=len, reverse=True):
        words = kw.split()
        pattern = r"(?<!\w)" + r"\s+".join(re.escape(w) for w in words) + r"(?!\w)"
        text = re.sub(pattern, lambda _m, kw=kw: kw, text, flags=re.IGNORECASE)
    return text


def transcribe_words(audio: Path, keywords: list[str] | None = None) -> list[Word]:
    """Nhận dạng giọng nói, trả về từng từ kèm mốc thời gian (giây).
    keywords: tên sản phẩm, tên hãng... gợi ý cho Whisper (hotwords) để nghe đúng hơn."""
    if not whisper_available():
        raise SubtitleError("Chưa cài faster-whisper: chạy `pip install faster-whisper` (hoặc build lại Docker), "
                            "hoặc đưa kèm file SRT")
    try:
        model = _model()
    except Exception as e:  # thường là không tải được model từ huggingface.co
        raise SubtitleError(f"Không nạp được model Whisper '{WHISPER_MODEL}' (lần đầu cần mạng tới huggingface.co), "
                            f"hãy đưa kèm file SRT hoặc thử lại. Chi tiết: {str(e)[-200:]}")
    segments, _info = model.transcribe(_decode_16k(audio), language=WHISPER_LANGUAGE or None,
                                       word_timestamps=True, vad_filter=True,
                                       hotwords=", ".join(keywords) if keywords else None)
    words: list[Word] = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if not text:
                continue
            # Whisper tách "50.000" thành " 50" + ".000": mảnh không có dấu cách đầu thì nối vào từ trước
            if words and not w.word[:1].isspace():
                prev = words[-1]
                words[-1] = Word(prev.text + text, prev.start, float(w.end))
            else:
                words.append(Word(text, float(w.start), float(w.end)))
    if not words:
        raise SubtitleError("Whisper không nghe ra lời nào trong audio")
    return words


def transcribe(audio: Path, keywords: list[str] | None = None) -> list[Cue]:
    words = transcribe_words(audio, keywords)
    cues = words_to_cues(words, " ".join(w.text for w in words))
    if keywords:
        cues = [Cue(apply_keywords(c.text, keywords), c.start, c.end, c.words) for c in cues]
    return cues
