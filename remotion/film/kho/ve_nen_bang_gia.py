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
