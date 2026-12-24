from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def phich(loc, yaw=0):
    """Phích nước nóng vỏ nhựa đỏ, nắp trắng (món tự dựng)."""
    with khoi('phích nước', loc, yaw):
        lathe('Than', [(0, 0), (0.058, 0), (0.062, 0.015), (0.062, 0.27), (0.05, 0.3), (0.034, 0.315), (0, 0.315)], 'nhua_do')
        lathe('Dai', [(0.064, 0.04), (0.066, 0.05), (0.066, 0.23), (0.064, 0.24)], 'nhua_trang', seg=40)
        lathe('Nap', [(0, 0.31), (0.036, 0.31), (0.04, 0.33), (0.036, 0.36), (0, 0.365)], 'nhua_trang', seg=32)
        tube('Quai', [(0.062, 0, 0.25), (0.1, 0, 0.23), (0.105, 0, 0.12), (0.062, 0, 0.09)], 0.009, 'nhua_trang', seg=8)
