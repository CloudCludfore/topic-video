from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


HP = math.pi / 2


def _grid(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return ((x + 0.5) / w, (y + 0.5) / h)


def ve_nen_bang_gia(w=640, h=400):
    """Nền bảng thực đơn sơn xanh đen cũ, có viền kẻ vàng đất và dấu phấn lau nhẹ."""
    x, y = _grid(w, h)
    r = np.random.default_rng(42)
    im = np.ones((h, w, 3)) * np.array([0.024, 0.05, 0.038])
    smudge = np.exp(-((x - 0.5) ** 2 / 0.18 + (y - 0.5) ** 2 / 0.14)) * 0.016
    im = im + smudge[..., None] * np.array([0.7, 0.75, 0.65])
    k = (np.abs(x - 0.035) < 0.006) | (np.abs(x - 0.965) < 0.006) | (np.abs(y - 0.055) < 0.009) | (np.abs(y - 0.945) < 0.009)
    k &= (x > 0.03) & (x < 0.97) & (y > 0.05) & (y < 0.95)
    im = np.where(k[..., None], np.array([0.66, 0.5, 0.2]), im)
    line = (np.abs(y - 0.74) < 0.008) & (x > 0.09) & (x < 0.91)
    im = np.where(line[..., None], np.array([0.66, 0.5, 0.2]), im)
    return np.clip(im * r.uniform(0.92, 1.08, (h, w, 1)), 0, 1)


def bang_thuc_don(loc, yaw=0):
    """Bảng thực đơn gỗ sơn xanh đen treo sau quầy, chữ phấn vàng & kem sáng rõ đầy đủ dấu tiếng Việt."""
    with khoi('bảng thực đơn', loc, yaw, treo=True, chan=False):
        w, h = (1.06, 0.58)
        for a, b in (((-w / 2 - 0.03, -h / 2 - 0.03), (w / 2 + 0.03, -h / 2)), ((-w / 2 - 0.03, h / 2), (w / 2 + 0.03, h / 2 + 0.03)), ((-w / 2 - 0.03, -h / 2), (-w / 2, h / 2)), ((w / 2, -h / 2), (w / 2 + 0.03, h / 2))):
            box('Khung_td', (a[0], -0.026, a[1]), (b[0], 0, b[1]), 'go_x', 0.005)
        tam('Mat_td', w, h, 'nen_bang_gia', (0, -0.012, 0))
        text('Tieu_de', 'CÀ PHÊ TRỨNG', 0.072, 'phan_vang', (0, -0.016, 0.178), (HP, 0, 0), ext=0.0015)
        items = [('Cà phê trứng nóng', '25k'), ('Cà phê trứng đá', '25k'), ('Cà phê nâu / đen', '20k'), ('Bạc xỉu nóng / đá', '25k'), ('Trà đá / Hướng dương', '5k')]
        for i, (mon, gia) in enumerate(items):
            zz = 0.08 - 0.075 * i
            text(f'Mon_{i}', mon, 0.039, 'phan_trang', (-0.44, -0.016, zz), (HP, 0, 0), ext=0.001, align='LEFT')
            text(f'Gia_{i}', gia, 0.041, 'phan_vang', (0.44, -0.016, zz), (HP, 0, 0), ext=0.001, align='RIGHT')


VAT_LIEU_RIENG = {'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58), 'nen_bang_gia': lambda: anh_ve('nen_bang_gia', ve_nen_bang_gia(), nham=0.8), 'phan_trang': lambda: pbr('phan_trang', (0.82, 0.79, 0.7), r=0.86, var=0.06), 'phan_vang': lambda: pbr('phan_vang', (0.86, 0.68, 0.24), r=0.82, var=0.06)}
