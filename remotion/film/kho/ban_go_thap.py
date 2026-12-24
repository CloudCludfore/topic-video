from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def ban_go_thap(loc, yaw=0, dai=0.8, rong=0.56, cao=0.5, ten='bàn gỗ thấp'):
    """Bàn gỗ thấp quán cà phê Hà Nội: mặt ghép 4 ván, chân vuông bo cạnh, giằng chắc."""
    with khoi(ten, loc, yaw):
        w, d = (dai / 2, rong / 2)
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx, cy = (sx * (w - 0.055), sy * (d - 0.055))
                box('Chan', (cx - 0.022, cy - 0.022, 0), (cx + 0.022, cy + 0.022, cao - 0.026), 'go_z', 0.005)
        for sy in (-1, 1):
            cy = sy * (d - 0.055)
            box('Yem_x', (-w + 0.05, cy - 0.011, cao - 0.095), (w - 0.05, cy + 0.011, cao - 0.026), 'go_x', 0.003)
            box('Giang_x', (-w + 0.05, cy - 0.011, 0.11), (w - 0.05, cy + 0.011, 0.14), 'go_x', 0.003)
        for sx in (-1, 1):
            cx = sx * (w - 0.055)
            box('Yem_y', (cx - 0.011, -d + 0.05, cao - 0.095), (cx + 0.011, d - 0.05, cao - 0.026), 'go_y', 0.003)
            box('Giang_y', (cx - 0.011, -d + 0.05, 0.11), (cx + 0.011, d - 0.05, 0.14), 'go_y', 0.003)
        n = 4
        b = rong / n
        for i in range(n):
            y0, y1 = (-d + b * i + 0.0015, -d + b * (i + 1) - 0.0015)
            m = 'go_x' if i % 2 == 0 else 'go_cu_x'
            box('Van_mat', (-w, y0, cao - 0.026), (w, y1, cao), m, 0.004)


VAT_LIEU_RIENG = {'go_cu_x': lambda: go('go_cu_' + 'x', (0.25, 0.115, 0.046), 'x', 0.42, 0.62), 'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58), 'go_y': lambda: go('go_' + 'y', (0.16, 0.064, 0.023), 'y', 0.3, 0.58), 'go_z': lambda: go('go_' + 'z', (0.16, 0.064, 0.023), 'z', 0.3, 0.58)}
