from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def chau_quan_ao(loc, yaw=0):
    """Chậu nhựa đỏ đựng quần áo vừa rút vào chưa gấp (món tự dựng)."""
    with khoi('chậu quần áo', loc, yaw):
        lathe('Chau', [(0, 0), (0.17, 0), (0.2, 0.02), (0.25, 0.2), (0.26, 0.21), (0.245, 0.21), (0.19, 0.025), (0, 0.02)], 'nhua_do', seg=40)
        goi('Ao1', (0.34, 0.3, 0.14), 'vai_xanh', (0, 0, 0.19), (0, 0, 0.3), vuong=3)
        goi('Ao2', (0.26, 0.22, 0.1), 'vai_be', (0.05, -0.04, 0.25), (0.2, 0.1, -0.4), vuong=3)
        goi('Khan', (0.3, 0.08, 0.05), 'vai_do', (-0.12, 0.07, 0.26), (0, 0.5, 0.9), vuong=3)
