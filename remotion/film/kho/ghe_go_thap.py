from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def ghe_go_thap(loc, yaw=0, cao=0.34, ten='ghế gỗ thấp'):
    """Ghế đẩu gỗ thấp quán cà phê Hà Nội (mặt ngồi cao 0.34 m): chân choãi nhẹ, mặt ghép nan."""
    with khoi(ten, loc, yaw):
        a, b = (0.125, 0.148)
        for sx in (-1, 1):
            for sy in (-1, 1):
                tube('Chan', [(sx * a, sy * a, cao - 0.022), (sx * b, sy * b, 0.004)], [0.016, 0.014], 'go_z', seg=8)
                box('De_chan', (sx * b - 0.013, sy * b - 0.013, 0), (sx * b + 0.013, sy * b + 0.013, 0.012), 'go_z', 0.002)
        for z, k in ((0.1, 0.136), (cao - 0.055, 0.122)):
            for s in (-1, 1):
                box('Giang_x', (-k, s * k - 0.009, z - 0.012), (k, s * k + 0.009, z + 0.012), 'go_x', 0.002)
                box('Giang_y', (s * k - 0.009, -k, z - 0.012), (s * k + 0.009, k, z + 0.012), 'go_y', 0.002)
        for i in range(3):
            y0, y1 = (-0.148 + 0.099 * i + 0.0015, -0.148 + 0.099 * (i + 1) - 0.0015)
            box('Mat_ghe', (-0.155, y0, cao - 0.024), (0.155, y1, cao), 'go_cu_x' if i == 1 else 'go_x', 0.004)


VAT_LIEU_RIENG = {'go_cu_x': lambda: go('go_cu_' + 'x', (0.25, 0.115, 0.046), 'x', 0.42, 0.62), 'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58), 'go_y': lambda: go('go_' + 'y', (0.16, 0.064, 0.023), 'y', 0.3, 0.58), 'go_z': lambda: go('go_' + 'z', (0.16, 0.064, 0.023), 'z', 0.3, 0.58)}
