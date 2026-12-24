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


def ghe_cat_toc(loc, yaw=0, ten='ghế cắt tóc'):
    """Ghế cắt tóc cũ: chân bơm thuỷ lực inox, đệm da đỏ, tựa đầu, bàn để chân, cần bơm (mặt ngồi cao .55)."""
    _vl()
    with khoi(ten, loc, yaw):
        lathe('De', [(0, 0), (0.27, 0), (0.28, 0.012), (0.26, 0.035), (0.07, 0.05), (0, 0.05)], 'inox', seg=40)
        lathe('Bom', [(0, 0.05), (0.075, 0.05), (0.078, 0.09), (0.07, 0.12), (0.076, 0.15), (0.068, 0.18), (0.074, 0.21), (0.06, 0.24), (0, 0.24)], 'cao_su', seg=24)
        lathe('Cot', [(0, 0.24), (0.045, 0.24), (0.045, 0.4), (0.12, 0.42), (0.12, 0.44), (0, 0.44)], 'inox', seg=28)
        box('Khung_dem', (-0.25, -0.24, 0.43), (0.25, 0.24, 0.46), 'inox', 0.01)
        goi('Dem', (0.54, 0.52, 0.11), 'da_do', (0, 0, 0.5), vuong=4)
        goi('Lung', (0.5, 0.11, 0.6), 'da_do', (0, 0.255, 0.86), (-0.12, 0, 0), vuong=4)
        goi('Vo_lung', (0.46, 0.05, 0.46), 'nhua_den', (0, 0.32, 0.86), (-0.12, 0, 0), vuong=4)
        tube('Can_dau', [(0, 0.33, 1.1), (0, 0.33, 1.24)], 0.012, 'inox', seg=8)
        goi('Tua_dau', (0.26, 0.09, 0.13), 'da_do', (0, 0.31, 1.29), vuong=3)
        for s in (-1, 1):
            tube('Khung_tay', [(s * 0.27, 0.2, 0.46), (s * 0.3, 0.17, 0.7), (s * 0.3, -0.16, 0.7), (s * 0.27, -0.22, 0.46)], 0.011, 'inox', seg=8)
            goi('Tay_vin', (0.08, 0.4, 0.05), 'da_do', (s * 0.3, 0, 0.725), vuong=4)
        tube('Gia_chan', [(-0.12, -0.2, 0.44), (-0.12, -0.36, 0.22), (0.12, -0.36, 0.22), (0.12, -0.2, 0.44)], 0.011, 'inox', seg=8)
        box('Ban_chan', (-0.18, -0.46, 0.19), (0.18, -0.3, 0.215), 'inox', 0.006)
        for i in range(5):
            box('Ranh', (-0.16, -0.445 + 0.03 * i, 0.215), (0.16, -0.43 + 0.03 * i, 0.221), 'cao_su', 0.001)
        tube('Can_bom', [(0.06, -0.04, 0.14), (0.2, -0.16, 0.1), (0.29, -0.21, 0.08)], 0.009, 'inox', seg=8)
        box('Dap_bom', (0.26, -0.26, 0.065), (0.35, -0.17, 0.085), 'cao_su', 0.004)
