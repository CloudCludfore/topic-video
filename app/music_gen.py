"""Nhạc nền theo chủ đề: tạo nhạc mới bằng Stable Audio Open (GPU), lỗi thì lấy nhạc có sẵn theo mood.

Worker chạy trong venv riêng tts_engine/.venv giống F5-TTS. Nhạc đã tạo được cache theo prompt
trong assets/music/_generated để video cùng phong cách không phải tạo lại.
"""

import hashlib
import json
import os
import subprocess
from pathlib import Path

from .config import HF_TOKEN, MUSIC_DIR, MUSIC_HF_HOME, MUSIC_GEN_ENABLED, MUSIC_GEN_SECONDS, TTS_ENGINE_DIR
from .render import run_ffmpeg

ENGINE_PY = TTS_ENGINE_DIR / ".venv" / "Scripts" / "python.exe"
MUSIC_SCRIPT = TTS_ENGINE_DIR / "music.py"
CACHE_DIR = MUSIC_DIR / "_generated"


def music_gen_available() -> bool:
    return MUSIC_GEN_ENABLED and ENGINE_PY.exists() and MUSIC_SCRIPT.exists()


def generate_music(prompt: str, work_dir: Path) -> tuple[Path | None, str | None]:
    """Trả về (file nhạc, lỗi). Nhạc đã có fade đầu/cuối để lặp lại trong Remotion đỡ bị giật."""
    if not music_gen_available():
        return None, "chưa cài worker tạo nhạc"
    prompt = prompt.strip()
    key = hashlib.sha1(f"{prompt}|{MUSIC_GEN_SECONDS}".encode("utf-8")).hexdigest()[:12]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    final = CACHE_DIR / f"{key}.wav"
    if final.exists():
        return final, None

    raw = work_dir / "music_raw.wav"
    job = {"prompt": prompt, "out": str(raw.resolve()), "seconds": MUSIC_GEN_SECONDS,
           "seed": int(key[:8], 16) % 2**31}
    job_file = work_dir / "music_job.json"
    job_file.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")

    # Bộ tải Xet của huggingface_hub hay lỗi "Background writer channel closed" trên Windows
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "HF_HUB_DISABLE_XET": "1",
           "HF_HOME": str(MUSIC_HF_HOME)}
    if HF_TOKEN:
        env["HF_TOKEN"] = HF_TOKEN
    try:
        proc = subprocess.run(
            [str(ENGINE_PY), str(MUSIC_SCRIPT), str(job_file.resolve())],
            cwd=TTS_ENGINE_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=env, timeout=900,
        )
    except subprocess.TimeoutExpired:
        return None, "tạo nhạc quá thời gian"
    if proc.returncode != 0 or not raw.exists():
        return None, (proc.stderr or proc.stdout).strip()[-400:]

    fade_out = max(1.0, MUSIC_GEN_SECONDS - 2.5)
    try:
        run_ffmpeg(["-i", raw.name, "-af", f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:d=0.8,afade=t=out:st={fade_out:.2f}:d=2.5",
                    "-ar", "44100", "-ac", "2", str(final.resolve())], cwd=work_dir)
    except RuntimeError as e:
        return None, str(e)
    return final, None
