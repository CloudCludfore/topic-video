from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def bien_bao_duong_tau(loc, yaw=0):
    """Cột biển báo giao nhau với đường sắt: cột sơn sọc đỏ trắng, biển tam giác hình đầu tàu, biển chéo, bảng chữ CHÚ Ý TÀU HOẢ."""
    for n, c in (('son_do', (0.55, 0.03, 0.025)), ('son_trang', (0.75, 0.74, 0.7)), ('son_den', (0.02, 0.02, 0.02))):
        if n not in MAT:
            pbr(n, c, r=0.45, var=0.12, scale=6)
    with khoi('biển báo đường tàu', loc, yaw):
        lathe('De_cot', [(0, 0), (0.16, 0), (0.16, 0.08), (0.05, 0.1), (0, 0.1)], 'ta_vet' if 'ta_vet' in MAT else 'da', seg=16)
        for k in range(9):
            tube('Cot', [(0, 0, 0.08 + 0.28 * k), (0, 0, 0.08 + 0.28 * (k + 1))], 0.038, 'son_do' if k % 2 else 'son_trang', seg=12)
        dun('Tam_giac', [(-0.4, 2.22), (0.4, 2.22), (0, 2.91)], 'son_do', 0.02, (0, -0.05, 0))
        dun('Tam_giac_trong', [(-0.31, 2.27), (0.31, 2.27), (0, 2.8)], 'son_trang', 0.006, (0, -0.062, 0))
        for a, b in (((-0.17, -0.068, 2.31), (0.1, -0.064, 2.4)), ((-0.15, -0.068, 2.4), (0.02, -0.064, 2.5)), ((0.04, -0.068, 2.4), (0.09, -0.064, 2.56)), ((-0.17, -0.068, 2.3), (0.17, -0.064, 2.32))):
            box('Dau_tau', a, b, 'son_den', 0)
        for x in (-0.12, -0.02, 0.07):
            lathe('Banh_tau', [(0, 0), (0.032, 0), (0.032, 0.004), (0, 0.004)], 'son_den', (x, -0.07, 2.31), (math.pi / 2, 0, 0), seg=12)
        for s in (-1, 1):
            box('Bien_cheo', (-0.55, -0.1, -0.06), (0.55, -0.08, 0.06), 'son_trang', 0.004, rot=(0, s * 0.62, 0))
        for o in [o for o in bo_do.COL.objects if o.name.startswith('Bien_cheo')][-2:]:
            o.location.z = 1.88
        for s in (-1, 1):
            for t in (-0.36, 0, 0.36):
                box('Soc_cheo', (t - 0.07, -0.104, -0.062), (t + 0.07, -0.098, 0.062), 'son_do', 0, rot=(0, s * 0.62, 0))
        for o in [o for o in bo_do.COL.objects if o.name.startswith('Soc_cheo')][-6:]:
            o.location.x = o.location.x * math.cos(0.62)
            o.location.z = 1.88 + (-1 if o.rotation_euler.y > 0 else 1) * 0
        box('Bang', (-0.34, -0.07, 1.28), (0.34, -0.04, 1.62), 'son_do', 0.006)
        box('Vien', (-0.31, -0.075, 1.31), (0.31, -0.071, 1.59), 'son_trang', 0)
        box('Nen_bang', (-0.29, -0.078, 1.33), (0.29, -0.075, 1.57), 'son_do', 0)
        text('Chu1', 'CHÚ Ý', 0.085, 'son_trang', (0, -0.08, 1.47), (math.pi / 2, 0, 0))
        text('Chu2', 'TÀU HOẢ', 0.075, 'son_trang', (0, -0.08, 1.36), (math.pi / 2, 0, 0))
        box('Dai_om', (-0.05, -0.045, 1.4), (0.05, 0.045, 1.44), 'sat', 0.002)
