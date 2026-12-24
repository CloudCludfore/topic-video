"""Kho đồ dùng chung: món đồ các video trước đã dựng (remotion/film/kho/<tên>.py). Trong canh.py: `from kho_do import *` rồi gọi
như đồ của ha_noi: phich((x, y, z), yaw). Món trong kho KHÔNG BAO GIỜ bị sửa lại, nên phòng cũ nướng lại vẫn ra đúng hình cũ.
Vật liệu riêng của món (tranh, giấy in…) tự được tạo khi món được đặt lần đầu."""
import functools
import importlib.util
import sys
from pathlib import Path

_THU_MUC = Path(__file__).resolve().parent.parent / "kho"
__all__ = sorted(f.stem for f in _THU_MUC.glob("[a-z]*.py"))


def __getattr__(ten):
    if ten not in __all__:
        raise AttributeError(f"kho không có món {ten!r}; có: {', '.join(__all__)}")
    import bo_do
    sp = importlib.util.spec_from_file_location("kho_" + ten, _THU_MUC / f"{ten}.py")
    m = importlib.util.module_from_spec(sp)
    sys.modules[sp.name] = m
    sp.loader.exec_module(m)
    goc, rieng = getattr(m, ten), getattr(m, "VAT_LIEU_RIENG", {})

    @functools.wraps(goc)
    def dat(*a, **k):
        for n, tao in rieng.items():
            if n not in bo_do.MAT:
                tao()
        return goc(*a, **k)
    globals()[ten] = dat
    return dat
