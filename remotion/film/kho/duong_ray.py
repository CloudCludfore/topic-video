from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def duong_ray(loc, yaw=0, dai=30.0, qua=None):
    """Đường sắt khổ mét: nền đá dăm, tà vẹt bê tông, hai ray thép gỉ mặt sáng, đoạn đường ngang lát tấm bê tông (qua = (a, b) dọc ray)."""
    for n, a in (('da_dam', dict(c=(0.24, 0.23, 0.21), r=0.95, var=0.45, scale=70, bump=0.008, bscale=140)), ('ta_vet', dict(c=(0.4, 0.39, 0.36), r=0.9, var=0.2, scale=10, bump=0.002)), ('ray_gi', dict(c=(0.2, 0.09, 0.04), r=0.7, metal=0.5, var=0.4, scale=20)), ('ray_mat', dict(c=(0.62, 0.62, 0.63), r=0.22, metal=1, var=0.1)), ('be_tong_ngang', dict(c=(0.3, 0.29, 0.27), r=0.9, var=0.3, scale=6, bump=0.002, bscale=50))):
        if n not in MAT:
            pbr(n, **a)
    L = dai / 2
    with khoi('đường ray', loc, yaw, chan=False):
        vs = [(-L, -1.35, 0), (L, -1.35, 0), (L, 1.35, 0), (-L, 1.35, 0), (-L, -0.98, 0.075), (L, -0.98, 0.075), (L, 0.98, 0.075), (-L, 0.98, 0.075)]
        obj('Nen_da', vs, [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)], 'da_dam', smooth=False)
        x, xa, cc = (-L + 0.3, [], [])
        while x < L:
            if not qua or not qua[0] - 0.2 < x < qua[1] + 0.2:
                if abs(x) < 9:
                    box('Ta_vet', (x - 0.11, -1.0, 0.05), (x + 0.11, 1.0, 0.125), 'ta_vet', 0.01)
                    cc += [((x - 0.03, y + d - 0.02, 0.125), (x + 0.03, y + d + 0.02, 0.15)) for y in (-0.535, 0.535) for d in (-0.08, 0.08)]
                else:
                    xa.append(((x - 0.11, -1.0, 0.05), (x + 0.11, 1.0, 0.125)))
            x += 0.62
        if xa:
            _hop_gop('Ta_vet_xa', xa, 'ta_vet')
        if cc:
            _hop_gop('Coc', cc, 'sat')
        for y in (-0.535, 0.535):
            box('Ray_de', (-L, y - 0.06, 0.125), (L, y + 0.06, 0.14), 'ray_gi', 0)
            box('Ray_than', (-L, y - 0.009, 0.14), (L, y + 0.009, 0.24), 'ray_gi', 0)
            box('Ray_dau', (-L, y - 0.032, 0.24), (L, y + 0.032, 0.272), 'ray_mat', 0.003)
        if qua:
            a, b = qua
            for y0, y1 in ((-0.47, 0.47), (-1.25, -0.6), (0.6, 1.25)):
                box('Tam_ngang', (a, y0, 0.0), (b, y1, 0.262), 'be_tong_ngang', 0.006)
            for s in (-1, 1):
                y0, y1 = (s * 1.25, s * 2.1)
                vs = [(a, y0, 0.262), (b, y0, 0.262), (b, y1, 0), (a, y1, 0)]
                obj('Doc_ngang', vs if s > 0 else vs[::-1], [(0, 1, 2, 3)], 'be_tong_ngang', smooth=False)
                obj('Doc_ngang_mat', [(a, y0, 0), (a, y0, 0.262), (a, y1, 0)] if s > 0 else [(a, y1, 0), (a, y0, 0.262), (a, y0, 0)], [(0, 1, 2)], 'be_tong_ngang', smooth=False)
                obj('Doc_ngang_mat', [(b, y1, 0), (b, y0, 0.262), (b, y0, 0)] if s > 0 else [(b, y0, 0), (b, y0, 0.262), (b, y1, 0)], [(0, 1, 2)], 'be_tong_ngang', smooth=False)
