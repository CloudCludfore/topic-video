from bo_do import *
from ha_noi import *
import math
import random
import numpy as np


def ve_guong(w=240, h=150):
    """Mặt gương cũ mờ (không phản chiếu): xám xanh, vệt sáng chéo, mép ố đen."""
    y, x = np.mgrid[0:h, 0:w]
    X, Y = ((x + 0.5) / w, (y + 0.5) / h)
    base = 0.11 + 0.07 * Y
    t = (X + Y * 0.55) % 1.0
    s = 0.035 * np.exp(-((t - 0.34) / 0.05) ** 2) + 0.02 * np.exp(-((t - 0.47) / 0.018) ** 2) + 0.01 * np.exp(-((t - 0.8) / 0.03) ** 2)
    im = np.stack([base * 0.9 + s, base * 1.0 + s, base * 1.05 + s], -1)
    e = np.minimum.reduce([X, 1 - X, Y, 1 - Y])
    im *= (1 - 0.45 * np.exp(-e / 0.025))[..., None]
    r = np.random.default_rng(4)
    for _ in range(14):
        cx, cy, rr = (r.uniform(0, 1), r.choice([r.uniform(0, 0.12), r.uniform(0.88, 1)]), r.uniform(0.01, 0.03))
        im *= (1 - 0.35 * np.exp(-((X - cx) ** 2 + ((Y - cy) * h / w) ** 2) / rr ** 2))[..., None]
    return np.clip(im, 0, 1)


def ve_poster_kieu_toc(w=360, h=480):
    """Áp phích in cũ 6 kiểu tóc nam (đầu vuông kiểu Roblox), dải đỏ trên cùng để chữ, giấy đã bạc màu."""
    y, x = np.mgrid[0:h, 0:w]
    im = np.ones((h, w, 3)) * np.array([0.64, 0.58, 0.44])
    im[y > h * 0.86] = [0.4, 0.035, 0.03]
    da, toc, ao = (np.array([0.58, 0.37, 0.19]), np.array([0.03, 0.025, 0.02]), np.array([0.07, 0.15, 0.28]))
    s = 34
    for i, k in enumerate(('dinh', 'moi', 'nhon', 'cua', 'bat', 'dua')):
        cx, cy = (w * (0.27 + 0.46 * (i % 2)), h * (0.7 - 0.27 * (i // 2)))
        dx, dy = (x - cx, y - cy)
        o = (np.abs(dx) < s * 2) & (dy > -s * 1.85) & (dy < s * 1.95)
        im[o] = im[o] * 0.5 + np.array([0.72, 0.68, 0.56]) * 0.5
        im[(np.abs(dx) < s * 1.6) & (dy > -s * 1.75) & (dy < -s)] = ao
        im[(np.abs(dx) < s) & (np.abs(dy) < s)] = da
        if k == 'dinh':
            m = (np.abs(dx) < s) & (dy > s * 0.6) & (dy < s * 1.5)
        elif k == 'moi':
            m = (np.abs(dx) < s * 1.05) & (dy > s * 0.5) & (dy < s * 1.2) | (dx < -s * 0.7) & (dx > -s * 1.05) & (dy > 0) & (dy < s)
        elif k == 'nhon':
            saw = 1 - np.abs(dx / (s / 2.5) % 2 - 1)
            m = (np.abs(dx) < s) & (dy > s * 0.6) & (dy < s * 0.6 + s * 1.2 * saw)
        elif k == 'cua':
            m = (np.abs(dx) < s) & (dy > s * 0.75) & (dy < s * 1.05)
        elif k == 'bat':
            m = (np.abs(dx) < s * 1.12) & (dy > s * 0.2) & (dy < s * 1.25)
        else:
            m = (np.abs(dx + s * 0.15) < s * 0.75) & (dy > s * 0.6) & (dy < s * 1.8) | (np.abs(dx) < s) & (dy > s * 0.6) & (dy < s * 0.8)
        im[m] = toc if k != 'cua' else toc * 3
        for ex in (-0.35, 0.35):
            im[(np.abs(dx - ex * s) < 4) & (np.abs(dy - s * 0.1) < 5)] = toc
        im[(np.abs(dx) < s * 0.3) & (np.abs(dy + s * 0.45) < 2)] = toc * 4
    r = np.random.default_rng(2)
    im = im * r.uniform(0.93, 1.05, (h, w, 1))
    X, Y = (x / w, y / h)
    im = im * 0.86 + np.array([0.07, 0.06, 0.03]) * (1 - 0.4 * Y[..., None])
    im *= (1 - 0.25 * np.exp(-((X - 0.85) ** 2 + (Y - 0.2) ** 2) / 0.03))[..., None]
    return np.clip(im, 0, 1)


def _vl():
    """Vật liệu riêng của hiệu (tạo một lần)."""
    if 'da_do' in MAT:
        return
    pbr('da_do', (0.3, 0.022, 0.018), 0.34, var=0.12, scale=6, coat=0.35, bump=0.0004, bscale=90)
    pbr('son_xanh', (0.03, 0.09, 0.2), 0.55, var=0.18, scale=5)
    pbr('chu_vang', (0.78, 0.58, 0.16), 0.5)
    pbr('keo', (0.5, 0.26, 0.04), 0.25, metal=0.7)
    pbr('toc', (0.07, 0.05, 0.035), 0.6, var=0.15)
    vai('khan_choang', (0.04, 0.1, 0.24))
    vai('khan_trang', (0.62, 0.62, 0.58))
    anh_ve('guong', ve_guong(), nham=0.5)
    anh_ve('poster_toc', ve_poster_kieu_toc(), nham=0.55)


def toc_roi(loc, n=160, R=0.75, seed=3):
    """Tóc cắt rơi vương trên sàn quanh ghế: sợi ngắn và vài nhúm tóc."""
    _vl()
    r = random.Random(seed)
    with khoi('tóc rơi', loc, chan=False):
        for i in range(n):
            d, a = (R * r.random() ** 1.6, r.uniform(0, 2 * math.pi))
            x, y = (d * math.cos(a), d * math.sin(a))
            b, L = (r.uniform(0, math.pi), r.uniform(0.015, 0.045))
            tube('Soi', [(x, y, 0.0015), (x + L * math.cos(b), y + L * math.sin(b), 0.0015)], 0.0011, 'toc', seg=4)
        for i in range(3):
            d, a = (R * 0.6 * r.random(), r.uniform(0, 2 * math.pi))
            goi('Nhum', (r.uniform(0.03, 0.05), r.uniform(0.02, 0.04), 0.005), 'toc', (d * math.cos(a), d * math.sin(a), 0.004), (0, 0, a), vuong=2)
