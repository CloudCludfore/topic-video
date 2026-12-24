from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def bep_am_nuoc(loc, yaw=0):
    """Bếp ga mini cũ + ấm nhôm đang đun nước sôi bốc hơi cho quán pha cà phê."""
    with khoi('bếp ấm nước', loc, yaw, chan=False):
        box('Than_bep', (-0.15, -0.12, 0.015), (0.15, 0.12, 0.072), 'bep_xanh', 0.008)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box('Chan_bep', (sx * 0.12 - 0.015, sy * 0.09 - 0.015, 0), (sx * 0.12 + 0.015, sy * 0.09 + 0.015, 0.018), 'nhua_den', 0.002)
        ring('Kieng', 0.072, 0.006, 'sat', (-0.03, 0, 0.082), seg=24)
        box('Num_ga', (0.08, -0.128, 0.028), (0.115, -0.116, 0.056), 'nhua_do', 0.004)
        ax, ay, az = (-0.03, 0, 0.084)
        lathe('Am_nhom', [(0, 0), (0.072, 0), (0.085, 0.024), (0.088, 0.085), (0.064, 0.125), (0.042, 0.135), (0, 0.135)], 'alu', (ax, ay, az), seg=32)
        lathe('Nap_am', [(0, 0.135), (0.043, 0.135), (0.035, 0.148), (0.012, 0.156), (0, 0.162)], 'black', (ax, ay, az), seg=24)
        tube('Voi_am', [(ax + 0.078, ay, az + 0.055), (ax + 0.115, ay, az + 0.095), (ax + 0.135, ay, az + 0.142)], [0.016, 0.012, 0.009], 'alu', seg=10)
        tube('Quai_am', [(ax - 0.065, ay, az + 0.11), (ax - 0.06, ay, az + 0.19), (ax, ay, az + 0.205), (ax + 0.06, ay, az + 0.19), (ax + 0.065, ay, az + 0.11)], 0.007, 'black', seg=8)
        hoi_nuoc((ax + 0.135, ay, az + 0.145), 0.08, 0.36)


VAT_LIEU_RIENG = {'bep_xanh': lambda: pbr('bep_xanh', (0.08, 0.22, 0.2), r=0.35, metal=0.35, var=0.14, scale=12)}
