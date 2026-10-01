"""Giọng đọc F5-TTS tiếng Việt (clone giọng từ file mẫu), chạy trong venv riêng tts_engine/.venv.

Worker nạp model một lần rồi đọc hết các cảnh, trả về mốc thời gian từng từ (căn bằng faster-whisper).
"""

import json
import os
import subprocess
from pathlib import Path

from .config import F5_REF_AUDIO, F5_REF_TEXT, F5_SPEED, TTS_ENGINE_DIR
from .render import run_ffmpeg
from .tts import Word

ENGINE_PY = TTS_ENGINE_DIR / ".venv" / "Scripts" / "python.exe"
ENGINE_SCRIPT = TTS_ENGINE_DIR / "engine.py"
REF_EXTS = (".wav", ".m4a", ".mp3", ".ogg", ".flac")


def f5_available() -> bool:
    return ENGINE_PY.exists() and (TTS_ENGINE_DIR / "models" / "vi" / "model_last.pt").exists()


def _reference_wav(work_dir: Path) -> Path:
    """Tìm file giọng mẫu (ref.wav/.m4a/...), chuyển sang wav mono 24kHz, cắt tối đa 12s."""
    src = next((F5_REF_AUDIO.with_suffix(e) for e in REF_EXTS if F5_REF_AUDIO.with_suffix(e).exists()), None)
    if src is None:
        raise RuntimeError(f"Chưa có giọng mẫu: đặt file ghi âm 5-10 giây vào {F5_REF_AUDIO}")
    out = work_dir / "voice_ref.wav"
    run_ffmpeg(["-i", str(src.resolve()), "-t", "12", "-ac", "1", "-ar", "24000", out.name], cwd=work_dir)
    return out


def _reference_text() -> str | None:
    ref_txt = F5_REF_AUDIO.with_suffix(".txt")
    if F5_REF_TEXT:
        return F5_REF_TEXT
    if ref_txt.exists():
        return ref_txt.read_text(encoding="utf-8").strip() or None
    return None  # worker tự nhận dạng bằng faster-whisper


def synthesize_all(texts: list[str], outs: list[Path], work_dir: Path) -> list[list[Word]]:
    if not f5_available():
        raise RuntimeError("Chưa cài F5-TTS: cần tts_engine/.venv và tts_engine/models/vi/model_last.pt")
    job = {
        "ref_audio": str(_reference_wav(work_dir).resolve()),
        "ref_text": _reference_text(),
        "speed": F5_SPEED,
        "items": [{"text": t, "out": str(o.resolve())} for t, o in zip(texts, outs)],
    }
    job_file, result_file = work_dir / "tts_job.json", work_dir / "tts_result.json"
    job_file.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")

    proc = subprocess.run(
        [str(ENGINE_PY), str(ENGINE_SCRIPT), str(job_file.resolve()), str(result_file.resolve())],
        cwd=TTS_ENGINE_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    if proc.returncode != 0 or not result_file.exists():
        raise RuntimeError(f"F5-TTS lỗi: {(proc.stderr or proc.stdout).strip()[-1500:]}")

    result = json.loads(result_file.read_text(encoding="utf-8"))
    return [[Word(w["text"], w["start"], w["end"]) for w in item["words"]] for item in result["items"]]
