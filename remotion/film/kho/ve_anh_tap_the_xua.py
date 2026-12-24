from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def _grid(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return ((x + 0.5) / w, (y + 0.5) / h)


def _box_blur(im, k=1):
    """Làm mềm nhẹ mép pixel kiểu ảnh phim xưa bằng trung bình lân cận numpy thuần."""
    out = im.copy()
    for _ in range(k):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode='edge')
        out = (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:] + 2 * p[1:-1, :-2] + 4 * p[1:-1, 1:-1] + 2 * p[1:-1, 2:] + p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) / 16.0
    return out


def _sepia_finish(im, seed=7, border=18, mat_w=10):
    """Hoàn thiện kiểu ảnh phim đen trắng ngả nâu ấm (sepia) với bo giấy kem kép và hạt phim."""
    h, w = im.shape[:2]
    x, y = _grid(w, h)
    r = np.random.default_rng(seed)
    im = _box_blur(im, 2)
    vig = 1.0 - 0.42 * (((x - 0.5) * 1.48) ** 2 + ((y - 0.5) * 1.38) ** 2)
    im = im * np.clip(vig, 0.5, 1.0)[..., None]
    grain = r.uniform(0.91, 1.08, (h, w, 1))
    stain = 1.0 - 0.14 * np.exp(-((x - 0.82) ** 2 + (y - 0.15) ** 2) / 0.055) - 0.09 * np.exp(-((x - 0.18) ** 2 + (y - 0.84) ** 2) / 0.06)
    im = np.clip(im * grain * stain[..., None], 0, 1)
    b = border
    im[:b] = np.array([0.69, 0.62, 0.48])
    im[-b:] = np.array([0.69, 0.62, 0.48])
    im[:, :b] = np.array([0.69, 0.62, 0.48])
    im[:, -b:] = np.array([0.69, 0.62, 0.48])
    if mat_w > 0:
        b2 = b + mat_w
        mcol = np.array([0.58, 0.5, 0.37])
        im[b:b2, b:w - b] = mcol
        im[h - b2:h - b, b:w - b] = mcol
        im[b:h - b, b:b2] = mcol
        im[b:h - b, w - b2:w - b] = mcol
        b = b2
    im[b:b + 2, b:w - b] = 0.14
    im[h - b - 2:h - b, b:w - b] = 0.14
    im[b:h - b, b:b + 2] = 0.14
    im[b:h - b, w - b - 2:w - b] = 0.14
    return im


def ve_anh_tap_the_xua(w=360, h=460):
    """Ảnh đen trắng ngả màu: sân khu tập thể Hà Nội với ban công, cầu thang và hàng cây."""
    x, y = _grid(w, h)
    im = np.ones((h, w, 3)) * np.array([0.6, 0.52, 0.38]) - 0.14 * y[..., None]
    nha = (x > 0.22) & (y < 0.86) & (y > 0.16)
    im = np.where(nha[..., None], np.array([0.44, 0.36, 0.24]), im)
    for zf in (0.26, 0.48, 0.7):
        hl = (x > 0.22) & (y > zf) & (y < zf + 0.16)
        im = np.where(hl[..., None], np.array([0.14, 0.1, 0.07]), im)
        lan = (x > 0.22) & (y > zf) & (y < zf + 0.06)
        im = np.where(lan[..., None], np.array([0.54, 0.44, 0.3]), im)
        for k in range(6):
            cot = (np.abs(x - (0.28 + 0.12 * k)) < 0.014) & (y > zf) & (y < zf + 0.16)
            im = np.where(cot[..., None], np.array([0.48, 0.39, 0.26]), im)
    im = np.where((y < 0.16)[..., None], np.array([0.24, 0.19, 0.12]), im)
    than = (np.abs(x - 0.15) < 0.024) & (y > 0.14) & (y < 0.56)
    tan = np.hypot((x - 0.16) * 1.1, (y - 0.64) * 0.85) < 0.19
    im = np.where((than | tan)[..., None], np.array([0.1, 0.08, 0.05]), im)
    return _sepia_finish(im, seed=23, border=12, mat_w=6)
