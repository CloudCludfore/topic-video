from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def _nen(h, w, c0, c1):
    t = np.linspace(0, 1, h)[:, None, None]
    return np.broadcast_to(np.array(c0) * (1 - t) + np.array(c1) * t, (h, w, 3)).copy()


def _nguoi(a, cx, y0, s, ao, toc=(0.03, 0.02, 0.015), da=(0.55, 0.36, 0.2)):
    """Một người khối (vai, đầu, tóc) trong ảnh; cx, y0 tính theo pixel, s = cỡ."""
    h, w = a.shape[:2]
    r = lambda x0, x1, y_0, y_1, c: a.__setitem__((slice(max(0, int(y_0)), min(h, int(y_1))), slice(max(0, int(x0)), min(w, int(x1)))), c)
    r(cx - s * 0.55, cx + s * 0.55, y0, y0 + s * 0.9, ao)
    r(cx - s * 0.3, cx + s * 0.3, y0 + s * 0.9, y0 + s * 1.45, da)
    r(cx - s * 0.33, cx + s * 0.33, y0 + s * 1.38, y0 + s * 1.6, toc)
    for e in (-1, 1):
        r(cx + e * s * 0.12 - s * 0.04, cx + e * s * 0.12 + s * 0.04, y0 + s * 1.12, y0 + s * 1.24, (0.02, 0.02, 0.02))


def ve_anh_gia_dinh(w=480, h=340):
    """Ảnh cả nhà chụp ở hiệu ảnh: nền xanh xám, bố mẹ đứng, hai con đứng trước, viền trắng."""
    a = _nen(h, w, (0.1, 0.16, 0.22), (0.3, 0.38, 0.45))
    _nguoi(a, w * 0.33, h * 0.05, 120, (0.35, 0.07, 0.05))
    _nguoi(a, w * 0.66, h * 0.05, 128, (0.06, 0.09, 0.16))
    _nguoi(a, w * 0.25, -10, 80, (0.55, 0.55, 0.5))
    _nguoi(a, w * 0.52, -20, 66, (0.05, 0.25, 0.12), toc=(0.04, 0.03, 0.02))
    a[:14], a[-14:], a[:, :14], a[:, -14:] = (0.72, 0.72, 0.72, 0.72)
    a *= np.random.default_rng(3).uniform(0.96, 1.02, (h, w, 1))
    return a.clip(0, 1)
