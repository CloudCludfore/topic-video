from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def thung_nuoc(loc, yaw=0):
    """Thùng 24 chai nước bọc màng co, có chai đã rút ra."""
    with khoi('thùng nước', loc, yaw):
        box('Thung', (-0.2, -0.13, 0), (0.2, 0.13, 0.22), 'nhua_trang', 0.01)
        for i in range(6):
            for j in range(4):
                if (i, j) in ((5, 0), (4, 0)):
                    continue
                lathe('Nap', [(0, 0), (0.014, 0), (0.014, 0.012), (0, 0.012)], 'nhua_xanh', (-0.165 + 0.066 * i, -0.1 + 0.066 * j, 0.22), seg=12)
