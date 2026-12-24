from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def ke_treo_chau_cay(loc, yaw=0):
    """Giá gỗ góc treo chậu trầu bà rủ cạnh cửa sổ."""
    with khoi('kệ treo cây', loc, yaw, treo=True, chan=False):
        box('Van_g', (-0.14, -0.26, 0), (0.14, 0, 0.022), 'go_x', 0.004)
        for sx in (-0.1, 0.1):
            tube('Ke_g', [(sx, -0.01, -0.14), (sx, -0.01, 0), (sx, -0.22, 0), (sx, -0.01, -0.14)], 0.006, 'sat', seg=6)


VAT_LIEU_RIENG = {'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58)}
