from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def dieu_khien(loc, yaw=0):
    """Điều khiển TV nằm trên bàn trà."""
    with khoi('điều khiển', loc, yaw, chan=False):
        box('Vo', (-0.022, -0.085, 0), (0.022, 0.085, 0.016), 'nhua_den', 0.006)
        for i in range(4):
            for j in range(3):
                box('Nut', (-0.016 + 0.012 * j, -0.05 + 0.022 * i, 0.016), (-0.008 + 0.012 * j, -0.04 + 0.022 * i, 0.019), 'nhua_xanh' if i == 3 else 'nhua_trang', 0.001)
