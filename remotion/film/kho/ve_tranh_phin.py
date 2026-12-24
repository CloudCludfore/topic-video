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


def ve_tranh_phin(w=340, h=420):
    """Bức tranh vẽ tay mộc mạc kiểu cổ điển: phin cà phê nhỏ giọt trên nền giấy kraft."""
    x, y = _grid(w, h)
    im = np.ones((h, w, 3)) * np.array([0.64, 0.54, 0.36])
    vien = ((np.abs(x - 0.08) < 0.009) | (np.abs(x - 0.92) < 0.009) | (np.abs(y - 0.07) < 0.008) | (np.abs(y - 0.93) < 0.008)) & (x > 0.07) & (x < 0.93) & (y > 0.06) & (y < 0.94)
    im = np.where(vien[..., None], np.array([0.18, 0.08, 0.04]), im)
    ly = (np.abs(x - 0.5) < 0.14 + (y - 0.2) * 0.12) & (y > 0.2) & (y < 0.44)
    im = np.where(ly[..., None], np.array([0.42, 0.22, 0.08]), im)
    bot = (np.abs(x - 0.5) < 0.155) & (y > 0.38) & (y < 0.44)
    im = np.where(bot[..., None], np.array([0.8, 0.62, 0.24]), im)
    dia = (np.abs(x - 0.5) < 0.23) & (y > 0.45) & (y < 0.48)
    phin = (np.abs(x - 0.5) < 0.13) & (y > 0.48) & (y < 0.66)
    nap = (np.abs(x - 0.5) < 0.15) & (y > 0.66) & (y < 0.695)
    num = np.hypot(x - 0.5, y - 0.715) < 0.024
    im = np.where((dia | phin | nap | num)[..., None], np.array([0.12, 0.18, 0.15]), im)
    for sx in (0.42, 0.5, 0.58):
        khoi_ = (np.abs(x - (sx + 0.022 * np.sin(y * 38))) < 0.009) & (y > 0.75) & (y < 0.87)
        im = np.where(khoi_[..., None], np.array([0.3, 0.18, 0.09]), im)
    r = np.random.default_rng(31)
    return np.clip(_box_blur(im, 1) * r.uniform(0.93, 1.05, (h, w, 1)), 0, 1)
