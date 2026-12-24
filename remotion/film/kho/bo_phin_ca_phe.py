from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def bo_phin_ca_phe(loc, yaw=0):
    """Khay gỗ xếp các phin cà phê nhôm truyền thống Hà Nội."""
    with khoi('khay phin cà phê', loc, yaw, chan=False):
        box('Khay', (-0.16, -0.1, 0), (0.16, 0.1, 0.012), 'go_x', 0.003)
        for a, b in (((-0.16, -0.1), (0.16, -0.09)), ((-0.16, 0.09), (0.16, 0.1)), ((-0.16, -0.1), (-0.15, 0.1)), ((0.15, -0.1), (0.16, 0.1))):
            box('Vien_k', (a[0], a[1], 0.01), (b[0], b[1], 0.024), 'go_x', 0.002)
        z = 0.012

        def phin(px, py, pz, co_nap=True):
            lathe('De_phin', [(0, 0), (0.042, 0), (0.042, 0.004), (0, 0.004)], 'alu', (px, py, pz), seg=24)
            lathe('Than_phin', [(0, 0.004), (0.029, 0.004), (0.033, 0.056), (0.035, 0.059), (0.031, 0.059), (0.026, 0.008), (0, 0.008)], 'alu', (px, py, pz), seg=24)
            tube('Quai_phin', [(px + 0.031, py, pz + 0.046), (px + 0.046, py, pz + 0.042), (px + 0.046, py, pz + 0.02), (px + 0.029, py, pz + 0.018)], 0.0025, 'alu', seg=6)
            if co_nap:
                lathe('Nap_phin', [(0.036, 0), (0.036, 0.005), (0.022, 0.012), (0.007, 0.015), (0.009, 0.024), (0, 0.026)], 'alu', (px, py, pz + 0.058), seg=24)
        phin(-0.085, 0.015, z)
        phin(-0.085, 0.015, z + 0.078)
        phin(0.005, -0.02, z)
        lathe('Ly_phin', [(0, 0), (0.026, 0), (0.032, 0.085), (0.029, 0.085), (0.023, 0.008), (0, 0.008)], 'kinh_nau', (0.095, 0.01, z), seg=24)
        phin(0.095, 0.01, z + 0.085)


VAT_LIEU_RIENG = {'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58), 'kinh_nau': lambda: pbr('kinh_nau', (0.045, 0.016, 0.005), r=0.07, var=0.05, coat=0.85)}
