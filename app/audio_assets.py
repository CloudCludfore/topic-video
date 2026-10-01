"""Nhạc nền và SFX cho bản Remotion: chọn nhạc từ MUSIC_DIR, tự sinh SFX bằng ffmpeg nếu chưa có."""

import random
import shutil
from pathlib import Path

from .config import MUSIC_DIR, SFX_DIR
from .render import run_ffmpeg

MUSIC_EXTS = {".mp3", ".m4a", ".wav", ".ogg", ".aac"}

# Âm thanh tổng hợp bằng filter của ffmpeg, không cần tải file ngoài
SFX_RECIPES = {
    # Tiếng gió lướt: pink noise lọc thông thấp, to dần rồi nhỏ dần
    "whoosh.wav": ["-f", "lavfi", "-i", "anoisesrc=d=0.6:c=pink:a=0.5",
                   "-af", "highpass=f=300,lowpass=f=3500,afade=t=in:d=0.35,afade=t=out:st=0.35:d=0.25"],
    # Tiếng "pop": sóng sin tụt tần số nhanh, tắt dần theo hàm mũ
    "pop.wav": ["-f", "lavfi", "-i", "aevalsrc='0.8*sin(2*PI*(900-2500*t)*t)*exp(-28*t)':d=0.16:s=44100"],
    # Tiếng "tick" khi con số đang đếm: xung sin cao, tắt rất nhanh
    "tick.wav": ["-f", "lavfi", "-i", "aevalsrc='0.6*sin(2*PI*2200*t)*exp(-140*t)':d=0.05:s=44100"],
    # Tiếng "bùm" trầm khi rung camera: sin tần số thấp tụt dần + chút noise cho có lực
    "impact.wav": ["-f", "lavfi", "-i",
                   "aevalsrc='0.9*sin(2*PI*(110-70*t)*t)*exp(-6*t)+0.15*(random(0)-0.5)*exp(-25*t)':d=0.7:s=44100"],
}


def ensure_sfx() -> dict[str, Path]:
    """Trả về {"whoosh": path, "pop": path}; file nào sinh lỗi thì bỏ qua (video vẫn render được)."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    result: dict[str, Path] = {}
    for name, args in SFX_RECIPES.items():
        path = SFX_DIR / name
        if not path.exists():
            try:
                run_ffmpeg([*args, "-ac", "2", "-ar", "44100", name], cwd=SFX_DIR)
            except RuntimeError:
                continue
        result[path.stem] = path
    return result


def _tracks(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in MUSIC_EXTS)


def pick_music(seed: str | None = None, mood: str | None = None) -> Path | None:
    """Ưu tiên assets/music/<mood>/, rồi tới nhạc để thẳng trong assets/music/, cuối cùng là mood bất kỳ."""
    candidates = (_tracks(MUSIC_DIR / mood) if mood else []) or _tracks(MUSIC_DIR)
    if not candidates and MUSIC_DIR.is_dir():
        # Bỏ qua _generated: nhạc AI tạo cho video khác có thể không hợp chủ đề này
        candidates = [t for d in sorted(MUSIC_DIR.iterdir()) if d.is_dir() and d.name != "_generated"
                      for t in _tracks(d)]
    return random.Random(seed).choice(candidates) if candidates else None


def stage_into(work_dir: Path, src: Path, name: str) -> str:
    """Copy file vào thư mục job (public dir của Remotion), trả về tên file để truyền qua props."""
    dest = work_dir / f"{name}{src.suffix.lower()}"
    shutil.copy(src, dest)
    return dest.name
