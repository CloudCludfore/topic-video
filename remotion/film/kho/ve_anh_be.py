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


def ve_anh_be(w=260, h=340):
    """Ảnh thẻ to của đứa con đeo khăn quàng đỏ, nền vàng nhạt, đã ngả màu."""
    a = _nen(h, w, (0.45, 0.38, 0.2), (0.62, 0.55, 0.34))
    _nguoi(a, w * 0.5, -30, 170, (0.68, 0.68, 0.64))
    a[int(h * 0.12):int(h * 0.3), int(w * 0.38):int(w * 0.62)] = (0.5, 0.04, 0.03)
    a[:10], a[-10:], a[:, :10], a[:, -10:] = (0.7, 0.7, 0.7, 0.7)
    return (a * np.array((1.0, 0.95, 0.85))).clip(0, 1)
