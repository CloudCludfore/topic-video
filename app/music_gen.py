"""Nhạc nền theo chủ đề: tạo nhạc mới bằng Stable Audio Open (GPU), lỗi thì lấy nhạc có sẵn theo mood.

Model chạy trong container riêng (music_engine/, service "music"), app gọi qua HTTP.
Nhạc đã tạo được cache theo prompt trong assets/music/_generated để video cùng phong cách
không phải tạo lại.
"""

import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import MUSIC_DIR, MUSIC_GEN_ENABLED, MUSIC_GEN_SECONDS, MUSIC_URL
from .render import run_ffmpeg

CACHE_DIR = MUSIC_DIR / "_generated"
_health: tuple[float, bool] = (0.0, False)


def music_gen_available(ttl: float = 60.0) -> bool:
    """Bật trong config và container music đang chạy (kết quả /health giữ ttl giây)."""
    global _health
    if not MUSIC_GEN_ENABLED:
        return False
    if time.time() - _health[0] < ttl:
        return _health[1]
    try:
        with urllib.request.urlopen(f"{MUSIC_URL}/health", timeout=5) as r:
            ok = bool(json.load(r).get("ok"))
    except (OSError, ValueError):
        ok = False
    _health = (time.time(), ok)
    return ok


def _request(prompt: str, seed: int) -> bytes:
    body = json.dumps({"prompt": prompt, "seconds": MUSIC_GEN_SECONDS, "seed": seed},
                      ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(f"{MUSIC_URL}/music", data=body,
                                 headers={"Content-Type": "application/json"})
    # Lần đầu phải nạp model lên GPU, nên để thời gian chờ dài
    with urllib.request.urlopen(req, timeout=900) as r:
        return r.read()


def generate_music(prompt: str, work_dir: Path) -> tuple[Path | None, str | None]:
    """Trả về (file nhạc, lỗi). Nhạc đã có fade đầu/cuối để lặp lại trong Remotion đỡ bị giật."""
    prompt = prompt.strip()
    key = hashlib.sha1(f"{prompt}|{MUSIC_GEN_SECONDS}".encode("utf-8")).hexdigest()[:12]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    final = CACHE_DIR / f"{key}.wav"
    if final.exists():
        return final, None
    if not music_gen_available():
        return None, "dịch vụ tạo nhạc không chạy"

    raw = work_dir / "music_raw.wav"
    try:
        data = _request(prompt, int(key[:8], 16) % 2**31)
    except urllib.error.HTTPError as e:
        return None, f"tạo nhạc lỗi {e.code}: {e.read()[:300].decode('utf-8', 'replace')}"
    except OSError as e:
        return None, f"tạo nhạc lỗi: {e!r}"[:400]
    if len(data) < 1000:
        return None, "dịch vụ tạo nhạc trả về dữ liệu quá ngắn"
    raw.write_bytes(data)

    fade_out = max(1.0, MUSIC_GEN_SECONDS - 2.5)
    try:
        run_ffmpeg(["-i", raw.name, "-af", f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:d=0.8,afade=t=out:st={fade_out:.2f}:d=2.5",
                    "-ar", "44100", "-ac", "2", str(final.resolve())], cwd=work_dir)
    except RuntimeError as e:
        return None, str(e)
    return final, None
