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


def giay_khen(loc, nam='NĂM HỌC 2025 – 2026'):
    """Giấy khen học sinh giỏi lồng khung kính đen mỏng (món tự dựng)."""
    with khoi('giấy khen', loc, 0, treo=True, chan=False):
        w, h = (0.42, 0.3)
        for a, b in (((-w / 2 - 0.02, -h / 2 - 0.02), (w / 2 + 0.02, -h / 2)), ((-w / 2 - 0.02, h / 2), (w / 2 + 0.02, h / 2 + 0.02)), ((-w / 2 - 0.02, -h / 2), (-w / 2, h / 2)), ((w / 2, -h / 2), (w / 2 + 0.02, h / 2))):
            box('Khung', (a[0], -0.018, a[1]), (b[0], 0, b[1]), 'nhua_den', 0.003)
        tam('Giay', w, h, 'giay_khen', (0, -0.008, 0))
        text('Tieu_de', 'GIẤY KHEN', 0.045, 'giay_do', (0, -0.0095, 0.02), (HP, 0, 0))
        text('Dong1', 'HỌC SINH GIỎI', 0.02, 'nhua_den', (0, -0.0095, -0.035), (HP, 0, 0))
        text('Dong2', nam, 0.014, 'nhua_den', (0, -0.0095, -0.075), (HP, 0, 0))
        for i in range(3):
            box('Ke', (-0.13 + 0.02 * i, -0.009, -0.11), (0.13 - 0.02 * i, -0.0088, -0.108), 'nhua_den', 0)


VAT_LIEU_RIENG = {'giay_khen': lambda: anh_ve('giay_khen', ve_giay_khen())}
