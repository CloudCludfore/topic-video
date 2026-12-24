from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def chau_cay_cua_so(loc, seed=1, cao=0.32):
    """Chậu cây đất nung nhỏ đặt trên bậu/chuồng cọp cửa sổ."""
    r = random.Random(seed)
    with khoi('chậu cây cửa sổ', loc, r.uniform(0, 360), treo=True, chan=False):
        lathe('Chau_nho', [(0, 0), (0.058, 0), (0.078, 0.12), (0.082, 0.135), (0.072, 0.135), (0.068, 0.11), (0, 0.11)], 'dat_nung', seg=28)
        lathe('Dat_nho', [(0, 0.114), (0.068, 0.11)], 'than_cay', seg=16)
        vs, fs = ([], [])
        for i in range(14):
            ang = i * 2.399 + r.uniform(-0.2, 0.2)
            L = (cao - 0.1) * r.uniform(0.65, 1.15)
            d = V((math.cos(ang) * r.uniform(0.55, 1.0), math.sin(ang) * r.uniform(0.55, 1.0), r.uniform(0.55, 1.2))).normalized()
            p0 = V((math.cos(ang) * 0.025, math.sin(ang) * 0.025, 0.112))
            p1 = p0 + d * L * 0.55
            p2 = p0 + d * L + V((0, 0, -0.06 * L))
            tube('Cuong_l', [p0, p1, p2], 0.0025, 'la_dam', seg=5)
            a_, b_ = leafmesh(r.uniform(0.065, 0.105), r.uniform(0.024, 0.036), r.uniform(0.25, 0.65))
            R = Euler((r.uniform(-0.5, 0.5), r.uniform(-0.6, 0.2), ang)).to_matrix()
            o = len(vs)
            vs += [p2 + R @ V(v) for v in a_]
            fs += [tuple((q + o for q in f)) for f in b_]
        obj('La_cs', vs, fs, 'la' if seed % 2 else 'la_dam', sharp=3)
