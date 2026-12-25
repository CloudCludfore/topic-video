from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def _vet_loang(ten, x, z0, dai, rong, mat, seed, len_tren=False):
    """Vệt ố/loang trên mặt tường (toạ độ tường: mặt ở y = 0, nhìn từ -Y): chảy xuống từ (x, z0) dài `dai`, hoặc len_tren = mảng ẩm từ chân tường lên."""
    r = random.Random(seed)
    n = 9
    if len_tren:
        top = [(x - rong / 2 + rong * i / n, z0 + dai * r.uniform(0.45, 1)) for i in range(n + 1)]
        pts = [(x - rong / 2, z0), (x + rong / 2, z0)] + top[::-1]
    else:
        L = [(x - rong * (0.5 + 0.25 * i / n) + r.uniform(-0.03, 0.03), z0 - dai * i / n) for i in range(n + 1)]
        R = [(x + rong * (0.5 + 0.25 * i / n) + r.uniform(-0.03, 0.03), z0 - dai * i / n * r.uniform(0.6, 1)) for i in range(n + 1)]
        pts = L[::-1][:-1] + [L[-1]] + [(x + r.uniform(-0.1, 0.1), z0 - dai * 1.05)] + [R[-1]] + R[::-1][1:]
        pts = pts[::-1]
    dun(ten, pts, mat, 0.003, (0, -0.0225, 0), bevel=0)


def tuong_hoi(loc, yaw=0, w=3.2, tang=2, seed=1):
    """Ốp lên mặt tường hồi trơn nhìn ra đường tàu (mặt tường ở y = 0 nhìn về -Y, rộng w, tang tầng × 3,2 m): lớp vữa xám cũ,
    mỗi tầng một ô cửa sổ nhỏ có song sắt, vệt ố chảy dưới bậu, chân tường ẩm rêu, dây leo bò từ đất lên."""
    for n, a in (('voi_hoi', dict(c=(0.47, 0.46, 0.43), r=0.92, var=0.4, scale=2.5, bump=0.003, bscale=12, c2=(0.36, 0.35, 0.31))), ('vet_o', dict(c=(0.2, 0.19, 0.16), r=0.95, var=0.5, scale=3, bump=0.001)), ('am_reu', dict(c=(0.13, 0.15, 0.09), r=0.95, var=0.5, scale=4, bump=0.002, c2=(0.2, 0.19, 0.13)))):
        if n not in MAT:
            pbr(n, **a)
    r = random.Random(seed)
    h = 3.2 * tang
    with khoi('tường hồi', loc, yaw, chan=False, treo=True):
        box('Vua_hoi', (-w / 2, -0.02, 0), (w / 2, 0, h), 'voi_hoi', 0)
        _vet_loang('Am_chan', 0, 0, r.uniform(0.6, 0.9), w - 0.02, 'am_reu', seed, True)
        for f in range(tang):
            x = r.uniform(-0.25, 0.25) * (w - 1.4)
            z0, z1 = (3.2 * f + (1.55 if f == 0 else 1.0), 3.2 * f + 2.25)
            box('Lo_toi', (x - 0.34, -0.03, z0), (x + 0.34, -0.02, z1), 'toi', 0)
            for a, b in (((x - 0.4, -0.06, z0 - 0.02), (x - 0.34, -0.02, z1 + 0.06)), ((x + 0.34, -0.06, z0 - 0.02), (x + 0.4, -0.02, z1 + 0.06)), ((x - 0.4, -0.06, z1), (x + 0.4, -0.02, z1 + 0.06))):
                box('Khung_cs', a, b, 'voi_kem', 0.004)
            box('Bau_cs', (x - 0.44, -0.085, z0 - 0.07), (x + 0.44, -0.02, z0), 'voi_kem', 0.005)
            for i in range(5):
                xx = x - 0.27 + 0.135 * i
                tube('Song_cs', [(xx, -0.045, z0), (xx, -0.045, z1)], 0.007, 'sat', seg=5)
            tube('Song_ngang', [(x - 0.34, -0.045, (z0 + z1) / 2), (x + 0.34, -0.045, (z0 + z1) / 2)], 0.006, 'sat', seg=5)
            _vet_loang('Vet_o', x + r.uniform(-0.1, 0.1), z0 - 0.07, r.uniform(0.9, 1.6), 0.32, 'vet_o', seed * 7 + f)
        for k in range(2):
            _vet_loang('Vet_o', r.uniform(-w / 2 + 0.3, w / 2 - 0.3), h - 0.05, r.uniform(1.0, 2.2), r.uniform(0.25, 0.5), 'vet_o', seed * 11 + k)
        x0 = r.choice((-1, 1)) * (w / 2 - 0.35)
        pts, z = ([], 0.0)
        while z < h * 0.62:
            pts.append((x0 + 0.25 * math.sin(z * 1.7 + seed), -0.035, z))
            z += 0.45
        tube('Than_leo', pts, [0.022] + [0.012] * (len(pts) - 2) + [0.005], 'than_cay', seg=6)
        for i, p in enumerate(pts[1::2]):
            _dam_la('La_leo', ('la', 'la_dam')[i % 2], (p[0], -0.09, p[2]), (0.42, 0.06, 0.42), 55, (0.06, 0.11), seed * 13 + i, 0.7)
        tube('Nhanh_leo', [pts[len(pts) // 2], (pts[len(pts) // 2][0] - 0.7 * (1 if x0 > 0 else -1), -0.035, pts[len(pts) // 2][2] + 0.6)], 0.007, 'than_cay', seg=5)
