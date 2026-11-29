"""Xoá hẳn video khỏi danh sách: xoá thư mục project ROBO_ROOT/<p> và trạng thái STATE_ROOT/<p>. Không lấy lại được.

- Trước hết đổi tên thư mục sang ROBO_ROOT/.xoa_<p>_<giờ> (một bước, dưới khoá), rồi mới xoá: nếu xoá dở chừng vì file
  đang mở thì phần còn lại nằm ở thư mục có dấu chấm, không hiện trong danh sách và không làm hỏng project nào.
- Từ chối project mẫu / được bảo vệ, và project đang có job hoặc quy trình đang chạy.
"""

import os
import shutil
import stat
import time

import jobs
import pipeline
from agents import PROTECTED
from projects import ROBO_ROOT, STATE_ROOT, ProjectError, project_dir


def _busy(name: str) -> str | None:
    if any(j["status"] == "running" for j in jobs.list_jobs(name)):
        return "đang có job chạy"
    s = pipeline._load(name)
    if s and s.get("status") == "running":
        return f"quy trình đang chạy bước {s.get('step')}"
    return None


def _rmtree(path) -> str | None:
    """Xoá cây thư mục (gỡ cờ chỉ-đọc nếu cần). Trả lỗi nếu còn sót."""
    def onexc(fn, p, exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            fn(p)
        except OSError:
            pass
    shutil.rmtree(path, onexc=onexc)
    return f"còn sót {path} (file đang mở?), xoá tay sau" if os.path.exists(path) else None


def remove(name: str) -> dict:
    d = project_dir(name)  # kiểm tên + tồn tại
    if name in PROTECTED:
        raise ProjectError(f"Project {name} được bảo vệ, không xoá được")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    tmp = ROBO_ROOT / f".xoa_{name}_{stamp}"
    with pipeline._LOCK:  # không cho quy trình bắt đầu chen vào giữa lúc kiểm và lúc xoá
        if why := _busy(name):
            raise ProjectError(f"Không xoá được {name}: {why}. Huỷ hoặc chờ xong rồi xoá.")
        try:
            os.rename(d, tmp)
        except OSError as e:
            raise ProjectError(f"Không xoá được {name} (file đang mở?): {e}")
    out = {"name": name, "deleted": True}
    warn = [w for w in (_rmtree(tmp),) if w]
    st = STATE_ROOT / name
    if st.is_dir():
        stmp = STATE_ROOT / f".xoa_{name}_{stamp}"
        try:
            os.rename(st, stmp)
            if w := _rmtree(stmp):
                warn.append(w)
        except OSError as e:
            warn.append(f"chưa xoá được thư mục trạng thái: {e}")
    if warn:
        out["warning"] = "; ".join(warn)
    return out
