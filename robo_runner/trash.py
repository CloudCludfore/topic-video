"""Xoá video khỏi danh sách: chuyển project sang thùng rác, không xoá hẳn.

- Thư mục project ROBO_ROOT/<p> -> ROBO_ROOT/.trash/<p>_<giờ>, trạng thái STATE_ROOT/<p> -> STATE_ROOT/.trash/<p>_<giờ>.
  Muốn lấy lại thì chuyển thư mục về chỗ cũ (bỏ đuôi giờ).
- Từ chối project mẫu / được bảo vệ, và project đang có job hoặc quy trình đang chạy.
"""

import shutil
import time

import jobs
import pipeline
from agents import PROTECTED
from projects import ROBO_ROOT, STATE_ROOT, ProjectError, project_dir

TRASH = ".trash"  # bắt đầu bằng dấu chấm nên không bao giờ thành tên project


def _busy(name: str) -> str | None:
    if any(j["status"] == "running" for j in jobs.list_jobs(name)):
        return "đang có job chạy"
    s = pipeline._load(name)
    if s and s.get("status") == "running":
        return f"quy trình đang chạy bước {s.get('step')}"
    return None


def trash(name: str) -> dict:
    d = project_dir(name)  # kiểm tên + tồn tại
    if name in PROTECTED:
        raise ProjectError(f"Project {name} được bảo vệ, không xoá được")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = ROBO_ROOT / TRASH / f"{name}_{stamp}"
    with pipeline._LOCK:  # không cho quy trình bắt đầu chen vào giữa lúc kiểm và lúc chuyển
        if why := _busy(name):
            raise ProjectError(f"Không xoá được {name}: {why}. Huỷ hoặc chờ xong rồi xoá.")
        dst.parent.mkdir(exist_ok=True)
        try:
            shutil.move(str(d), str(dst))
        except OSError as e:
            raise ProjectError(f"Không chuyển được {name} vào thùng rác (file đang mở?): {e}")
    out = {"name": name, "trash": str(dst)}
    st = STATE_ROOT / name
    if st.is_dir():
        sdst = STATE_ROOT / TRASH / f"{name}_{stamp}"
        sdst.parent.mkdir(exist_ok=True)
        try:
            shutil.move(str(st), str(sdst))
            out["state_trash"] = str(sdst)
        except OSError as e:  # project đã vào thùng rác; trạng thái còn lại không hiện trong danh sách
            out["warning"] = f"Chưa chuyển được thư mục trạng thái: {e}"
    return out

