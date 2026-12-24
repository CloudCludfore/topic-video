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


def ve_anh_pho_xua(w=520, h=360):
    """Ảnh cũ sepia: dãy mái ngói phố cổ & dây tàu điện Hà Nội xưa."""
    x, y = _grid(w, h)
    r = np.random.default_rng(14)
    im = np.ones((h, w, 3)) * np.array([0.64, 0.54, 0.37]) - 0.18 * y[..., None]
    for n, base, shade in ((6, 0.58, 0.34), (5, 0.44, 0.24)):
        for i in range(n):
            a, b = (i / n + r.uniform(-0.02, 0.02), (i + 1) / n + r.uniform(-0.02, 0.02))
            t = base + r.uniform(-0.04, 0.07)
            c = np.array([0.44, 0.34, 0.22]) * r.uniform(0.75, 1.05) * (shade / 0.28)
            im = np.where(((x > a) & (x < b) & (y < t))[..., None], c, im)
            mai = (x > a - 0.015) & (x < b + 0.015) & (y > t) & (y < t + 0.075 * (1 - np.abs((x - (a + b) / 2) / max(0.05, b - a))))
            im = np.where(mai[..., None], np.array([0.16, 0.11, 0.07]), im)
            for k in range(2):
                cx = a + (b - a) * (0.32 + 0.36 * k)
                im = np.where(((np.abs(x - cx) < 0.02) & (y > t - 0.13) & (y < t - 0.04))[..., None], np.array([0.07, 0.05, 0.03]), im)
    im = np.where((y < 0.2)[..., None], np.array([0.26, 0.2, 0.13]) + 0.05 * np.sin(y * 110)[..., None], im)
    cay = (x < 0.24) & (y > 0.22) & (np.hypot((x - 0.05) * 1.1, (y - 0.72) * 1.0) < 0.3)
    im = np.where(cay[..., None], np.array([0.11, 0.08, 0.05]), im)
    for dy in (0.78, 0.82):
        day = np.abs(y - (dy - 0.04 * (1 - (2 * x - 1) ** 2))) < 0.0035
        im = np.where(day[..., None], np.array([0.1, 0.08, 0.05]), im)
    return _sepia_finish(im, seed=14, border=14, mat_w=6)
