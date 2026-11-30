"""Tạo project robo-videos mới từ project mẫu (mặc định khong_trong_luc): chỉ chép phần khung dùng chung.

Không bao giờ ghi đè thư mục đã có. Dựng trong thư mục tạm rồi đổi tên một lần.
"""

import json
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

import agents
from projects import PROJECT_RE, ROBO_ROOT, ProjectError, state_dir

TEMPLATE = os.getenv("ROBO_TEMPLATE", "khong_trong_luc")
# file/thư mục chép nguyên (đường dẫn tương đối trong project mẫu); glob được phép
COPY = ["lib.py", "build2.py", "make_captions.py", "shots/__init__.py", "shots/kit_*.py",
        "agents/run_agent.sh", "agents/API.md", "vieneu/fit.py", "fonts/*", "tex/*"]
DIRS = ["shots", "agents", "audio", "vieneu/trucly", "fonts", "tex"]
DUR_LINE_RE = re.compile(r"^DUR\s*=\s*[\d.]+.*$", re.M)
KEY_LINE_RE = re.compile(r"^KEY\s*=\s*\{.*\}\s*$", re.M)
MAX_TITLE = 200
# sương xa + DOF nhẹ (robo_runner/templates/depth.py), gắn vào build2.py của project mới
DEPTH_PY = Path(__file__).parent / "templates" / "depth.py"
# bộ máy quay điện ảnh (orbit, dolly zoom, slow-mo, đóng băng…), shot nào cần thì `import cam`
CAM_PY = Path(__file__).parent / "templates" / "cam.py"
RENDER_SETUP_RE = re.compile(r"^render_setup\(RES\)[ \t]*$", re.M)
SHOTS_SORT_RE = re.compile(r"^SHOTS\.sort\(.*\)[ \t]*$", re.M)


def _add_depth(text: str) -> str:
    if "depth.pre()" in text:
        return text
    text, a = RENDER_SETUP_RE.subn(lambda m: m.group(0) + "\nimport depth; depth.pre()", text, count=1)
    text, b = SHOTS_SORT_RE.subn(lambda m: m.group(0) + "\ndepth.post(SHOTS)", text, count=1)
    if a != 1 or b != 1:
        raise ProjectError("build2.py mẫu thiếu dòng render_setup(RES) hoặc SHOTS.sort(...)")
    return text


def _template_dir() -> Path:
    d = (ROBO_ROOT / TEMPLATE).resolve()
    if not (d / "build2.py").is_file() or not (d / "lib.py").is_file():
        raise ProjectError(f"Không thấy project mẫu {TEMPLATE}")
    return d


def create(name: str) -> dict:
    if not PROJECT_RE.fullmatch(name):
        raise ProjectError("Tên project chỉ gồm a-z, 0-9, _ (tối đa 64 ký tự)")
    dest = (ROBO_ROOT / name).resolve()
    if dest.parent != ROBO_ROOT:
        raise ProjectError("Tên project không hợp lệ")
    if dest.exists():
        raise ProjectError("Thư mục project đã tồn tại")
    src = _template_dir()
    tmp = ROBO_ROOT / f".{name}.scaffold.tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    try:
        for sub in DIRS:
            (tmp / sub).mkdir(parents=True, exist_ok=True)
        copied = []
        for pat in COPY:
            for f in sorted(src.glob(pat)):
                if f.is_file():
                    rel = f.relative_to(src)
                    (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, tmp / rel)
                    copied.append(rel.as_posix())
        for need in ("lib.py", "build2.py", "agents/run_agent.sh", "vieneu/fit.py", "make_captions.py"):
            if need not in copied:
                raise ProjectError(f"Project mẫu thiếu {need}")
        b = tmp / "build2.py"
        text, n = DUR_LINE_RE.subn("DUR = 60.0  # video length in seconds (tạm, bước giọng sẽ đặt lại)",
                                   b.read_text(encoding="utf-8"), count=1)
        if n != 1:
            raise ProjectError("build2.py mẫu không có dòng DUR = ...")
        b.write_text(_add_depth(text), encoding="utf-8", newline="")
        shutil.copy2(DEPTH_PY, tmp / "depth.py")
        shutil.copy2(CAM_PY, tmp / "cam.py")
        c = tmp / "make_captions.py"
        text = KEY_LINE_RE.sub("KEY = set()  # chữ tô đỏ trong phụ đề (điền sau khi có kịch bản)",
                               c.read_text(encoding="utf-8"), count=1)
        c.write_text(text, encoding="utf-8", newline="")
        # bản run_agent.sh của runner: effort theo loại agent + chuyển sang model dự phòng khi Kiro lỗi
        (tmp / "agents" / "run_agent.sh").write_text(agents.runner_script(), encoding="utf-8", newline="")
        (tmp / "idea.md").write_text("", encoding="utf-8")
        if dest.exists():  # kiểm lại ngay trước khi đổi tên
            raise ProjectError("Thư mục project đã tồn tại")
        os.rename(tmp, dest)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    return {"name": name, "template": TEMPLATE, "files": len(copied)}


def slug(title: str) -> str:
    """Tên hiển thị tuỳ ý -> tên thư mục an toàn: bỏ dấu tiếng Việt, ký tự khác a-z0-9 thành _, tối đa 60 ký tự."""
    s = unicodedata.normalize("NFKD", title.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]+", "_", s.encode("ascii", "ignore").decode()).strip("_")
    return s[:60].rstrip("_") or "video"


def create_titled(title: str) -> dict:
    """Tạo project từ tên tuỳ ý: tự đổi sang tên thư mục, trùng thì thêm _2, _3…
    Để trống thì đặt tên tạm video_YYYYMMDD_HHMM; tiêu đề thật lấy từ ý tưởng được chọn (pipeline.set_title)."""
    title = " ".join((title or "").split())
    if len(title) > MAX_TITLE:
        raise ProjectError(f"Tên dài quá {MAX_TITLE} ký tự")
    base = slug(title) if title else time.strftime("video_%Y%m%d_%H%M")
    for i in range(1, 100):
        name = base if i == 1 else f"{base}_{i}"
        if (ROBO_ROOT / name).exists() or (ROBO_ROOT / f".{name}.scaffold.tmp").exists():
            continue
        try:
            out = create(name)
        except ProjectError:
            if (ROBO_ROOT / name).exists():  # vừa bị tạo song song
                continue
            raise
        if title:
            f = state_dir(name) / "meta.json"
            f.write_text(json.dumps({"title": title}, ensure_ascii=False), encoding="utf-8")
        return out | {"title": title}
    raise ProjectError("Đã có quá nhiều project cùng tên")
