from bo_do import *
from ha_noi import *
import math
import random
import numpy as np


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
    anh_ve('poster_toc', ve_poster_kieu_toc(), nham=0.55)


def ban_guong_cat_toc(loc, yaw=0, dai=1.8, ten='bàn gương cắt tóc'):
    """Bàn tủ gỗ dài sát tường có mặt đá, ngăn kéo, gương lớn khung gỗ phản chiếu thật và gờ kệ dưới gương (loc = giữa mép sau, chân tường)."""
    _vl()
    with khoi(ten, loc, yaw):
        w, d = (dai / 2, 0.44)
        box('Than', (-w, -d, 0.08), (w, 0, 0.78), 'go_sang_x', 0.006)
        box('Chan_de', (-w + 0.03, -d + 0.04, 0), (w - 0.03, -0.02, 0.08), 'nhua_den', 0.004)
        box('Mat', (-w - 0.02, -d - 0.03, 0.78), (w + 0.02, 0, 0.815), 'da', 0.006)
        n, bu = (3, (dai - 0.04) / 3)
        for i in range(n):
            x0 = -w + 0.02 + i * bu
            x1 = x0 + bu - 0.02
            xm = (x0 + x1) / 2
            box('Keo', (x0, -d - 0.012, 0.6), (x1, -d + 0.002, 0.75), 'go_sang_x', 0.008)
            box('Canh', (x0, -d - 0.012, 0.12), (x1, -d + 0.002, 0.57), 'go_sang_x', 0.008)
            box('Tay_keo', (xm - 0.06, -d - 0.03, 0.665), (xm + 0.06, -d - 0.012, 0.68), 'inox', 0.003)
            box('Tay_canh', (x1 - 0.05, -d - 0.03, 0.3), (x1 - 0.036, -d - 0.012, 0.42), 'inox', 0.003)
        gw, z0, z1, r = (dai - 0.2, 0.98, 1.92, 0.045)
        box('Lung_guong', (-gw / 2, -0.008, z0), (gw / 2, 0, z1), 'nhua_den', 0)
        tam_guong(gw, z1 - z0, (0, -0.016, (z0 + z1) / 2))
        for a, b in (((-gw / 2 - r, z0 - r), (gw / 2 + r, z0)), ((-gw / 2 - r, z1), (gw / 2 + r, z1 + r)), ((-gw / 2 - r, z0), (-gw / 2, z1)), ((gw / 2, z0), (gw / 2 + r, z1))):
            box('Khung_guong', (a[0], -0.03, a[1]), (b[0], 0, b[1]), 'go_x', 0.006)
        box('Go_ke', (-gw / 2, -0.14, z0 - r - 0.02), (gw / 2, 0, z0 - r), 'nhua_trang', 0.004)
        for s in (-1, 1):
            box('Do_ke', (s * gw * 0.4 - 0.012, -0.1, z0 - r - 0.1), (s * gw * 0.4 + 0.012, 0, z0 - r - 0.02), 'inox', 0.002)
