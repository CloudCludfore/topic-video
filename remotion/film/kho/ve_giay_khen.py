from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


HP = math.pi / 2


def _nen(h, w, c0, c1):
    t = np.linspace(0, 1, h)[:, None, None]
    return np.broadcast_to(np.array(c0) * (1 - t) + np.array(c1) * t, (h, w, 3)).copy()


def ve_giay_khen(w=420, h=300):
    """Nền giấy khen: giấy kem, viền hoa văn đỏ, quốc huy được thay bằng ngôi sao vàng đơn giản."""
    a = _nen(h, w, (0.7, 0.6, 0.4), (0.76, 0.67, 0.46))
    for k, c in ((8, (0.45, 0.06, 0.04)), (18, (0.62, 0.44, 0.12)), (22, (0.45, 0.06, 0.04))):
        a[k:k + 4, k:w - k] = c
        a[h - k - 4:h - k, k:w - k] = c
        a[k:h - k, k:k + 4] = c
        a[k:h - k, w - k - 4:w - k] = c
    y, x = np.mgrid[0:h, 0:w]
    cx, cy = (w / 2, h * 0.78)
    ang = np.arctan2(y - cy, x - cx)
    rr = np.hypot(x - cx, y - cy)
    sao = rr < 20 * (0.55 + 0.45 * np.abs(np.cos(2.5 * ang + HP)))
    a[sao] = (0.75, 0.5, 0.08)
    return a
