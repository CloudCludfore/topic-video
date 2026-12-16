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


def transcribe_words(audio: Path) -> list[Word]:
    """Nhận dạng giọng nói, trả về từng từ kèm mốc thời gian (giây)."""
    if not whisper_available():
        raise SubtitleError("Chưa cài faster-whisper: chạy `pip install faster-whisper` (hoặc build lại Docker), "
                            "hoặc đưa kèm file SRT")
    try:
        model = _model()
    except Exception as e:  # thường là không tải được model từ huggingface.co
        raise SubtitleError(f"Không nạp được model Whisper '{WHISPER_MODEL}' (lần đầu cần mạng tới huggingface.co), "
                            f"hãy đưa kèm file SRT hoặc thử lại. Chi tiết: {str(e)[-200:]}")
    segments, _info = model.transcribe(str(audio), language=WHISPER_LANGUAGE or None,
                                       word_timestamps=True, vad_filter=True)
    words = [Word(w.word.strip(), float(w.start), float(w.end))
             for seg in segments for w in (seg.words or []) if w.word.strip()]
    if not words:
        raise SubtitleError("Whisper không nghe ra lời nào trong audio")
    return words


def transcribe(audio: Path) -> list[Cue]:
    words = transcribe_words(audio)
    return words_to_cues(words, " ".join(w.text for w in words))
