from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def choi_hot_rac(loc, yaw=0):
    """Chổi chít cán tre dựng nghiêng vào tường + hót rác nhựa (món tự dựng)."""
    with khoi('chổi', loc, yaw, chan=False):
        a = math.radians(14)
        tube('Can', [(0, 0, 0.3), (0, math.sin(a) * 1.0, 0.3 + math.cos(a) * 1.0)], 0.012, 'bamboo', seg=8)
        lathe('Bui', [(0.012, 0.34), (0.05, 0.25), (0.09, 0.1), (0.1, 0), (0, 0)], 'bambood', (0, -0.03, 0), (0, 0, 0), sc=1, seg=16, wob=0.15)
        box('Hot', (0.14, -0.14, 0), (0.42, 0.1, 0.012), 'nhua_xanh', 0.004)
        box('Thanh_hot', (0.14, 0.1, 0), (0.42, 0.12, 0.1), 'nhua_xanh', 0.004)
        tube('Can_hot', [(0.28, 0.12, 0.1), (0.28, 0.18, 0.6)], 0.01, 'nhua_xanh', seg=8)
