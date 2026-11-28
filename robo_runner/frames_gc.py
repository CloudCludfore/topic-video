"""Dọn frames/ sau khi đã ghép mp4: PNG render (~1,6 GB/video) -> ảnh nhỏ frames_small/NNNN.jpg (~50 MB).

Giữ ảnh nhỏ để tab Đăng vẫn chọn được 3 khung tham chiếu (ảnh sạch, không phụ đề). Muốn ghép lại mp4 thì
render full lại (mp4, .blend, shots, kịch bản, audio vẫn còn). Tắt bằng ROBO_KEEP_FRAMES=1.
"""

import os
import shutil
import threading
from pathlib import Path

from PIL import Image

import jobs
from projects import FRAME_RE, ProjectError, project_dir

SMALL_DIR = "frames_small"
SMALL_W = 540  # = publish.REF_W
LOCK = threading.Lock()


def enabled() -> bool:
    return os.getenv("ROBO_KEEP_FRAMES", "").strip().lower() not in ("1", "true", "yes")


def _pngs(frames: Path) -> list[os.DirEntry]:
    if not frames.is_dir():
        return []
    with os.scandir(frames) as it:
        return sorted((e for e in it if e.is_file() and FRAME_RE.fullmatch(e.name)), key=lambda e: e.name)


def shrink(project: str) -> dict:
    """Thu frames/*.png thành frames_small/*.jpg rồi xoá PNG. Chỉ chạy khi mp4 mới hơn mọi khung."""
    d = project_dir(project)
    frames, mp4 = d / "frames", d / f"{project}.mp4"
    with LOCK:
        if j := jobs._running(lambda j: j.project == project and j.kind in ("full", "compose")):
            return {"project": project, "skipped": f"đang chạy {j.kind}"}
        pngs = _pngs(frames)
        if not pngs:
            return {"project": project, "skipped": "không có PNG trong frames/"}
        if not mp4.is_file():
            return {"project": project, "skipped": "chưa có mp4"}
        if mp4.stat().st_mtime < max(e.stat().st_mtime for e in pngs):
            return {"project": project, "skipped": "mp4 cũ hơn khung hình (chưa ghép lại sau lần render cuối)"}
        out = d / SMALL_DIR
        tmp = d / (SMALL_DIR + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        freed = 0
        try:
            for e in pngs:
                with Image.open(e.path) as im:
                    im = im.convert("RGB")
                    h = round(im.height * SMALL_W / im.width)
                    im.resize((SMALL_W, h), Image.LANCZOS).save(tmp / (e.name[:4] + ".jpg"), "JPEG", quality=85)
        except (OSError, ValueError) as ex:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ProjectError(f"Không thu nhỏ được khung hình: {ex}") from ex
        shutil.rmtree(out, ignore_errors=True)
        tmp.rename(out)
        for e in pngs:
            freed += e.stat().st_size
            os.remove(e.path)
        try:
            frames.rmdir()
        except OSError:
            pass  # còn file khác trong frames/: để nguyên
        kept = sum(p.stat().st_size for p in out.iterdir())
        return {"project": project, "removed": len(pngs), "freed": freed, "kept": kept}


def shrink_async(project: str, on_done=None) -> threading.Thread:
    def run():
        try:
            r = shrink(project)
        except (OSError, ProjectError) as ex:
            r = {"project": project, "error": str(ex)}
        if on_done:
            on_done(r)
    t = threading.Thread(target=run, name=f"frames_gc_{project}", daemon=True)
    t.start()
    return t


def frame_file(d: Path, n: int) -> Path | None:
    """Khung số n: PNG gốc nếu còn, không thì ảnh nhỏ đã dọn."""
    for p in (d / "frames" / f"{n:04d}.png", d / SMALL_DIR / f"{n:04d}.jpg"):
        if p.is_file():
            return p
    return None


def max_frame(d: Path) -> tuple[int, str]:
    """(số khung lớn nhất, thư mục chứa nó: frames | frames_small)."""
    for sub, ext in (("frames", ".png"), (SMALL_DIR, ".jpg")):
        f = d / sub
        if f.is_dir():
            nums = [int(e.name[:4]) for e in os.scandir(f) if len(e.name) == 8 and e.name[:4].isdigit()
                    and e.name.endswith(ext)]
            if nums:
                return max(nums), sub
    return 0, "frames"
