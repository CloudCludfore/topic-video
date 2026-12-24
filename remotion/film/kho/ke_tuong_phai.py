from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def ke_tuong_phai(loc, yaw=-90):
    """Kệ gỗ nhỏ treo trên mảng tường phải (trước cửa sổ) đựng hộp trà, bình gốm nhỏ & ấm cũ."""
    with khoi('kệ tường phải', loc, yaw, treo=True, chan=False):
        box('Van_p', (-0.42, -0.19, 0), (0.42, 0, 0.024), 'go_x', 0.004)
        for sx in (-0.3, 0.3):
            tube('Gia_p', [(sx, -0.01, -0.13), (sx, -0.01, 0), (sx, -0.17, 0), (sx, -0.01, -0.13)], 0.006, 'sat', seg=6)
        z = 0.024
        box('Hop_tra_1', (-0.34, -0.15, z), (-0.22, -0.04, z + 0.14), 'khung', 0.006)
        box('Nap_t1', (-0.345, -0.155, z + 0.13), (-0.215, -0.035, z + 0.152), 'dong', 0.004)
        box('Hop_tra_2', (-0.18, -0.14, z), (-0.07, -0.04, z + 0.12), 'nhua_do', 0.006)
        box('Nap_t2', (-0.185, -0.145, z + 0.11), (-0.065, -0.035, z + 0.132), 'phan_vang', 0.004)
        lathe('Binh_dat', [(0, 0), (0.035, 0), (0.052, 0.06), (0.048, 0.12), (0.026, 0.16), (0.032, 0.18), (0, 0.18)], 'dat_nung', (0.06, -0.09, z), seg=24)
        lathe('Am_cu', [(0, 0), (0.042, 0), (0.062, 0.04), (0.06, 0.11), (0.032, 0.14), (0, 0.14)], 'su', (0.24, -0.09, z), seg=24)
        ring('Vien_am_c', 0.058, 0.002, 'men_xanh', (0.24, -0.09, z + 0.09), seg=24)
        tube('Quai_am_c', [(0.2, -0.09, z + 0.12), (0.24, -0.09, z + 0.19), (0.28, -0.09, z + 0.12)], 0.004, 'dong', seg=6)


VAT_LIEU_RIENG = {'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58), 'khung': lambda: pbr('khung', (0.035, 0.135, 0.105), r=0.48, var=0.26, scale=7, bump=0.0012, bscale=48), 'phan_vang': lambda: pbr('phan_vang', (0.86, 0.68, 0.24), r=0.82, var=0.06)}
