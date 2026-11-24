"""Tạo project robo-videos mới từ project mẫu (mặc định khong_trong_luc): chỉ chép phần khung dùng chung.

Không bao giờ ghi đè thư mục đã có. Dựng trong thư mục tạm rồi đổi tên một lần.
"""

import os
import re
import shutil
from pathlib import Path

from projects import PROJECT_RE, ROBO_ROOT, ProjectError

TEMPLATE = os.getenv("ROBO_TEMPLATE", "khong_trong_luc")
# file/thư mục chép nguyên (đường dẫn tương đối trong project mẫu); glob được phép
COPY = ["lib.py", "build2.py", "make_captions.py", "shots/__init__.py", "shots/kit_*.py",
        "agents/run_agent.sh", "agents/API.md", "vieneu/fit.py", "fonts/*", "tex/*"]
DIRS = ["shots", "agents", "audio", "vieneu/trucly", "fonts", "tex"]
DUR_LINE_RE = re.compile(r"^DUR\s*=\s*[\d.]+.*$", re.M)
KEY_LINE_RE = re.compile(r"^KEY\s*=\s*\{.*\}\s*$", re.M)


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
        b.write_text(text, encoding="utf-8", newline="")
        c = tmp / "make_captions.py"
        text = KEY_LINE_RE.sub("KEY = set()  # chữ tô đỏ trong phụ đề (điền sau khi có kịch bản)",
                               c.read_text(encoding="utf-8"), count=1)
        c.write_text(text, encoding="utf-8", newline="")
        (tmp / "idea.md").write_text("", encoding="utf-8")
        if dest.exists():  # kiểm lại ngay trước khi đổi tên
            raise ProjectError("Thư mục project đã tồn tại")
        os.rename(tmp, dest)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    return {"name": name, "template": TEMPLATE, "files": len(copied)}
