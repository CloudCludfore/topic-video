from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def moc_treo_tui(loc, yaw=-90):
    """Thanh gỗ đóng móc sắt trên tường phải, treo một chiếc túi vải cói mộc của khách/chủ quán."""
    with khoi('móc treo túi', loc, yaw, treo=True, chan=False):
        box('Thanh_moc', (-0.24, -0.02, -0.032), (0.24, 0, 0.032), 'go_x', 0.004)
        for sx in (-0.16, 0, 0.16):
            tube('Moc_sat', [(sx, -0.02, 0), (sx, -0.058, -0.005), (sx, -0.066, 0.022)], 0.005, 'sat', seg=6)
        tube('Quai_tui', [(0, -0.06, 0.016), (-0.09, -0.055, -0.14), (0.09, -0.055, -0.14), (0, -0.06, 0.016)], 0.008, 'vai_be', seg=6)
        goi('Than_tui', (0.28, 0.055, 0.32), 'vai_be', (0, -0.052, -0.29), (0, 0.06, 0), vuong=4.5)
        box('Vien_tui', (-0.135, -0.08, -0.165), (0.135, -0.025, -0.135), 'vai_xanh', 0.004, (0, 0.06, 0))


VAT_LIEU_RIENG = {'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58)}
