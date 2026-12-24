from bo_do import *
from ha_noi import *
import math
import random
import numpy as np


def cot_den_cat_toc(loc, yaw=0):
    """Cột đèn xoay sọc đỏ xanh trắng của hiệu cắt tóc, gắn tường bằng hai tay đỡ (loc = điểm gắn tường)."""
    with khoi('cột sọc cắt tóc', loc, yaw, treo=True):
        y = -0.13
        lathe('Ong', [(0, -0.26), (0.055, -0.26), (0.055, 0.26), (0, 0.26)], 'nhua_trang', (0, y, 0), seg=28)
        for s in (-1, 1):
            lathe('Nap', [(0, 0), (0.068, 0), (0.066, 0.02), (0.04, 0.05), (0, 0.06)], 'inox', (0, y, s * 0.26), (0 if s > 0 else math.pi, 0, 0), seg=28)
            tube('Tay_do', [(0, 0, s * 0.24), (0, y + 0.05, s * 0.24)], 0.009, 'inox', seg=8)
            box('De_tuong', (-0.03, -0.012, s * 0.24 - 0.03), (0.03, 0, s * 0.24 + 0.03), 'inox', 0.003)
        for k, m in enumerate(('nhua_do', 'nhua_xanh')):
            pts = [(0.058 * math.cos(6 * math.pi * t + k * math.pi), y + 0.058 * math.sin(6 * math.pi * t + k * math.pi), -0.25 + 0.5 * t) for t in np.linspace(0, 1, 46)]
            tube('Soc', pts, 0.011, m, seg=6)
