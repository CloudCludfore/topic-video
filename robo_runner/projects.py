"""Đọc thông tin project trong robo-videos (chỉ đọc, chạy trên Windows host)."""

import json
import os
import re
from pathlib import Path

ROBO_ROOT = Path(os.getenv("ROBO_ROOT", r"E:\Projects\robo-videos")).resolve()
# Trạng thái + output của studio, không ghi vào robo-videos (topic-video/output/robo)
STATE_ROOT = Path(os.getenv("ROBO_STATE_DIR", Path(__file__).resolve().parent.parent / "output" / "robo")).resolve()
FPS = 30

PROJECT_RE = re.compile(r"[a-z0-9_]{1,64}", re.ASCII)
SHOT_RE = re.compile(r"s\d{2}", re.ASCII)
FRAME_RE = re.compile(r"\d{4}\.png")
DUR_RE = re.compile(r"^DUR\s*=\s*([\d.]+)", re.M)


class ProjectError(ValueError):
    pass


def project_dir(name: str) -> Path:
    if not PROJECT_RE.fullmatch(name):
        raise ProjectError("Tên project không hợp lệ")
    d = (ROBO_ROOT / name).resolve()
    if d.parent != ROBO_ROOT or not (d / "build2.py").is_file():
        raise ProjectError("Không tìm thấy project")
    return d


def state_dir(name: str) -> Path:
    d = STATE_ROOT / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def duration(d: Path) -> float | None:
    m = DUR_RE.search((d / "build2.py").read_text(encoding="utf-8", errors="replace"))
    return float(m.group(1)) if m else None


def total_frames(d: Path) -> int | None:
    dur = duration(d)
    return int(round(dur * FPS)) + 1 if dur else None  # = T(DUR) trong lib.py


ENGINES = ("blender", "three")


def engine(d: Path) -> str:
    """Engine dựng hình của project (story.json "engine"): "blender" (mặc định) hoặc "three" (three.js/Remotion)."""
    try:
        x = json.loads((d / "story.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "blender"
    return "three" if isinstance(x, dict) and x.get("engine") == "three" else "blender"


def renderer(d: Path) -> str:
    """Renderer của project three.js (story.json "renderer"): "webgpu" (project mới, EngineGPU), "cine" (WebGPU +
    hậu kỳ điện ảnh, chế độ "three.js Điện ảnh"), "film" (chế độ "three.js Phim") hoặc "webgl" (mặc định,
    các project làm trước khi có WebGPU)."""
    try:
        x = json.loads((d / "story.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "webgl"
    r = x.get("renderer") if isinstance(x, dict) else None
    return r if r in RENDERERS else "webgl"


# cine = WebGPU + hậu kỳ điện ảnh + thư viện lib/cine ("three.js Điện ảnh"); film = bối cảnh nướng sẵn ánh sáng bằng
# Blender + cộng dồn nhiều lượt vẽ mỗi khung trên WebGL ("three.js Phim", remotion/film + film_sets.py)
RENDERERS = ("webgpu", "webgl", "cine", "film")


def is_gpu(rend: str) -> bool:
    """Renderer chạy WebGPU (khối gpu.tsx dùng được): webgpu và cine."""
    return rend in ("webgpu", "cine")


def shot_file(d: Path, shot: str, eng: str | None = None) -> Path:
    """File của một shot: shots/sNN.py (Blender) hoặc three/sNN.tsx (three.js)."""
    return d / "three" / f"{shot}.tsx" if (eng or engine(d)) == "three" else d / "shots" / f"{shot}.py"


def shots(d: Path) -> list[str]:
    if engine(d) == "three":
        return sorted(p.stem for p in (d / "three").glob("s[0-9][0-9].tsx"))
    return sorted(p.stem for p in (d / "shots").glob("s[0-9][0-9].py"))


def count_frames(frames: Path) -> int:
    if not frames.is_dir():
        return 0
    with os.scandir(frames) as it:
        return sum(1 for e in it if FRAME_RE.fullmatch(e.name))


def _count(folder: Path, ext: str) -> int:
    if not folder.is_dir():
        return 0
    with os.scandir(folder) as it:
        return sum(1 for e in it if len(e.name) == 8 and e.name[:4].isdigit() and e.name.endswith(ext))


def frames_dir(name: str, source: str) -> Path:
    if source == "frames":
        return project_dir(name) / "frames"
    if source == "preview":
        return state_dir(name) / "frames_preview"
    raise ProjectError("source phải là frames hoặc preview")


def _latest_frame(frames: Path) -> str | None:
    if not frames.is_dir():
        return None
    names = [e.name for e in os.scandir(frames) if FRAME_RE.fullmatch(e.name)]
    return max(names) if names else None


def _shot_image(name: str, d: Path, shot: str) -> dict | None:
    """Ảnh test mới nhất của một shot: test của studio, review/ hoặc agents/out_*/."""
    cands = [("state", state_dir(name) / "test" / f"test_{shot}.png"),
             ("robo", d / "review" / f"test_{shot}.png")]
    cands += [("robo", p) for p in (d / "agents").glob(f"out_*/test_{shot}.png")]
    best = None
    for root, p in cands:
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        if not best or mt > best[2]:
            best = (root, p, mt)
    if not best:
        return None
    base = STATE_ROOT / name if best[0] == "state" else d
    return {"root": best[0], "path": best[1].relative_to(base).as_posix(), "mtime": best[2]}


def load_test_status(name: str) -> dict:
    try:
        return json.loads((state_dir(name) / "test_status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_test_status(name: str, status: dict) -> None:
    (state_dir(name) / "test_status.json").write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")


def _project_thumb(d: Path) -> dict | None:
    """Ảnh đại diện nhẹ cho danh sách project: ưu tiên thumbnail -> ref_1 -> test_s01 -> sheet."""
    st = state_dir(d.name)
    for root, p in (
        ("robo", d / "thumb" / "thumbnail.png"),
        ("robo", d / "thumb" / "ref_1.jpg"),
        ("state", st / "test" / "test_s01.png"),
        ("robo", d / "review" / "test_s01.png"),
        ("state", st / "sheet.jpg"),
    ):
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        base = st if root == "state" else d
        return {"root": root, "path": p.relative_to(base).as_posix(), "mtime": mt}
    return None


def summary(d: Path) -> dict:
    mp4 = d / f"{d.name}.mp4"
    return {
        "name": d.name,
        "shots": len(shots(d)),
        "duration": duration(d),
        "total_frames": total_frames(d),
        "frames": count_frames(d / "frames"),
        "frames_small": _count(d / "frames_small", ".jpg"),
        "has_mp4": mp4.exists(),
        "mtime": max((p.stat().st_mtime for p in (d / "shots").glob("s*.py")), default=d.stat().st_mtime),
        "title": _meta_title(d.name),
        "thumb": _project_thumb(d),
    }


def _meta_title(name: str) -> str:
    """Tiêu đề hiển thị (meta.json trong state dir); trống nếu chưa có."""
    try:
        t = json.loads((STATE_ROOT / name / "meta.json").read_text(encoding="utf-8")).get("title")
        return t.strip() if isinstance(t, str) else ""
    except (OSError, ValueError, AttributeError):
        return ""


def list_projects() -> list[dict]:
    out = []
    for d in sorted(ROBO_ROOT.iterdir()):
        if d.is_dir() and PROJECT_RE.fullmatch(d.name) and (d / "build2.py").is_file():
            out.append(summary(d))
    out.sort(key=lambda x: -x["mtime"])
    return out


def detail(name: str) -> dict:
    d = project_dir(name)
    st = state_dir(name)
    status = load_test_status(name)
    info = summary(d)
    info["shot_list"] = [{"shot": s, "image": _shot_image(name, d, s), **status.get(s, {})} for s in shots(d)]
    info["preview_frames"] = count_frames(st / "frames_preview")
    info["latest_frame"] = _latest_frame(d / "frames")
    info["latest_preview_frame"] = _latest_frame(st / "frames_preview")
    info["sheet"] = (st / "sheet.jpg").stat().st_mtime if (st / "sheet.jpg").exists() else None
    info["preview_mp4"] = (st / "preview.mp4").stat().st_mtime if (st / "preview.mp4").exists() else None
    mp4 = d / f"{name}.mp4"
    info["mp4"] = mp4.stat().st_mtime if mp4.exists() else None
    info["audio"] = ("audio/mix.m4a" if (d / "audio" / "mix.m4a").exists()
                     else "voice.m4a" if (d / "voice.m4a").exists() else None)
    info["captions"] = (d / "captions.ass").exists()
    return info
