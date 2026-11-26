"""Chấm độ khớp giữa clip (footage/b-roll) và câu thoại bằng Gemini vision qua CLIProxyAPI.

Lấy 2 khung hình của clip, hỏi model "khung này có minh họa đúng câu thoại không" và nhận điểm 0-10.
Lỗi mạng/proxy thì coi như đạt, để bước chấm điểm không bao giờ làm hỏng video.
"""

import base64
import json
import logging
import re
from pathlib import Path

import httpx

from .config import (
    GEMINI_IMAGE_API_KEY, GEMINI_IMAGE_BASE_URL, RELEVANCE_ENABLED, RELEVANCE_MIN_SCORE, RELEVANCE_MODEL,
)
from .render import run_ffmpeg

log = logging.getLogger(__name__)

PROMPT = """You check stock/gameplay footage for a short Vietnamese video.
Narration sentence (Vietnamese): "{text}"
Search query used: "{query}"
{subject_line}The attached images are frames from ONE candidate clip.
Score 0-10 how well this clip visually illustrates the narration:
10 = clearly shows exactly what is said; 6 = related and acceptable; 3 = generic or off-topic; 0 = wrong subject,
{subject_rule}a reaction/talking-head video, a menu/static logo screen, or unrelated content.
Reply with JSON only: {{"score": <number>, "reason": "<short reason>"}}"""


def relevance_available() -> bool:
    return RELEVANCE_ENABLED and bool(GEMINI_IMAGE_API_KEY)


def _frames(clip: Path, duration: float | None) -> list[Path]:
    """2 khung hình ở 30% và 70% clip; độ dài không rõ thì lấy ở giây 0.5 và 1.5."""
    times = [duration * 0.3, duration * 0.7] if duration and duration > 1 else [0.5, 1.5]
    out: list[Path] = []
    for k, t in enumerate(times):
        frame = clip.with_name(f"{clip.stem}_chk{k}.jpg")
        try:
            run_ffmpeg(["-ss", f"{t:.2f}", "-i", clip.name, "-frames:v", "1", "-vf", "scale=-2:512",
                        "-q:v", "4", frame.name], cwd=clip.parent)
        except RuntimeError:
            continue
        if frame.exists():
            out.append(frame)
    return out


def _parse_score(text: str) -> float | None:
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            return float(json.loads(m.group(0))["score"])
        except (ValueError, KeyError, TypeError):
            pass
    m = re.search(r'"?score"?\s*[:=]\s*(\d+(?:\.\d+)?)', text)
    return float(m.group(1)) if m else None


def score_clip(clip: Path, text: str, query: str, subject: str | None = None,
               duration: float | None = None) -> float | None:
    """Điểm 0-10, None nếu không chấm được (tắt tính năng, lỗi proxy, không cắt được khung hình)."""
    if not relevance_available() or not text.strip():
        return None
    frames = _frames(clip, duration)
    try:
        if not frames:
            return None
        parts: list[dict] = [{"inlineData": {"mimeType": "image/jpeg",
                                             "data": base64.b64encode(f.read_bytes()).decode()}} for f in frames]
    finally:
        for f in frames:
            f.unlink(missing_ok=True)
    prompt = PROMPT.format(
        text=text, query=query,
        subject_line=f'The clip must be from: "{subject}".\n' if subject else "",
        subject_rule=f"clearly not from {subject}, " if subject else "",
    )
    parts.append({"text": prompt})
    url = f"{GEMINI_IMAGE_BASE_URL.rstrip('/')}/v1beta/models/{RELEVANCE_MODEL}:generateContent"
    try:
        r = httpx.post(url, headers={"Authorization": f"Bearer {GEMINI_IMAGE_API_KEY}"}, timeout=60,
                       json={"contents": [{"role": "user", "parts": parts}],
                             "generationConfig": {"temperature": 0}})
        if r.status_code != 200:
            log.warning("Chấm độ khớp lỗi HTTP %s", r.status_code)
            return None
        body = r.json()
        texts = [p.get("text", "") for c in body.get("candidates", [])
                 for p in (c.get("content") or {}).get("parts", []) if not p.get("thought")]
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Chấm độ khớp lỗi: %s", e)
        return None
    return _parse_score("\n".join(texts))


def passes(score: float | None) -> bool:
    """Không chấm được thì cho qua, để lỗi proxy không làm mất hết clip."""
    return score is None or score >= RELEVANCE_MIN_SCORE
