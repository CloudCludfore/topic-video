"""Tạo giọng đọc bằng Edge TTS và lấy mốc thời gian từng từ để làm phụ đề."""

import asyncio
from dataclasses import dataclass, field
from pathlib import Path

import aiohttp
import edge_tts
import edge_tts.exceptions


@dataclass
class Word:
    text: str
    start: float  # giây
    end: float


@dataclass
class Cue:
    text: str
    start: float
    end: float
    # Từng từ (đã gắn dấu câu gốc) để làm phụ đề karaoke trong Remotion
    words: list[Word] = field(default_factory=list)


async def synthesize(text: str, voice: str, out_path: Path, attempts: int = 4) -> list[Word]:
    # Dịch vụ Edge TTS đôi khi trả NoAudioReceived hoặc rớt kết nối ngẫu nhiên, nên thử lại
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            return await _synthesize_once(text, voice, out_path)
        except (edge_tts.exceptions.EdgeTTSException, aiohttp.ClientError,
                asyncio.TimeoutError, RuntimeError) as e:
            last_error = e
            await asyncio.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Edge TTS lỗi sau {attempts} lần thử: {last_error!r}") from last_error


async def _synthesize_once(text: str, voice: str, out_path: Path) -> list[Word]:
    communicate = edge_tts.Communicate(text, voice, boundary="WordBoundary")
    words: list[Word] = []
    with open(out_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                # offset/duration tính theo đơn vị 100ns
                start = chunk["offset"] / 1e7
                words.append(Word(chunk["text"], start, start + chunk["duration"] / 1e7))
    if not words:
        raise RuntimeError("Edge TTS không trả về mốc thời gian cho lời thoại.")
    return words


def words_to_cues(words: list[Word], narration: str, max_words: int = 8,
                  max_gap: float = 0.5) -> list[Cue]:
    """Gom từ thành các dòng phụ đề ngắn.

    Edge TTS bỏ dấu câu khỏi WordBoundary, nên dùng lại token gốc trong narration
    để giữ dấu phẩy/chấm, đồng thời ngắt dòng tại dấu câu kết thúc.
    """
    tokens = narration.split()
    cues: list[Cue] = []
    current: list[tuple[str, Word]] = []
    ti = 0

    def flush():
        if current:
            cues.append(Cue(" ".join(t for t, _ in current), current[0][1].start, current[-1][1].end,
                            [Word(t, w.start, w.end) for t, w in current]))
            current.clear()

    for w in words:
        # Tìm token gốc tương ứng (so khớp sau khi bỏ dấu câu); nếu lệch thì dùng text của TTS
        display = w.text
        for j in range(ti, min(ti + 3, len(tokens))):
            if tokens[j].strip(".,;:!?\"'()…").lower() == w.text.strip(".,;:!?\"'()…").lower():
                display, ti = tokens[j], j + 1
                break

        if current and (len(current) >= max_words or w.start - current[-1][1].end > max_gap):
            flush()
        current.append((display, w))
        if display.endswith((".", "!", "?", "…", ";")) or (display.endswith(",") and len(current) >= 4):
            flush()
    flush()
    return cues
