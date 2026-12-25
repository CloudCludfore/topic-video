from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def tam_kinh_khung_go(loc, yaw=0):
    """Tấm kính lớn 1,8 × 1,2 m lồng khung gỗ để hai người khiêng: kính sẫm dán băng dính chéo hai mặt, góc bọc bìa, hai con kê gỗ dưới chân. Gốc = giữa mép dưới."""
    if 'kinh_trong' not in MAT:
        pbr('kinh_trong', (0.09, 0.15, 0.15), r=0.05, metal=0.3, var=0.05, coat=0.6, trans=0.8)
    W, H, t, d = (1.8, 1.2, 0.06, 0.028)
    with khoi('tấm kính khung gỗ', loc, yaw):
        box('Khung_duoi', (-W / 2, -d, 0.04), (W / 2, d, 0.04 + t), 'go_x', 0.005)
        box('Khung_tren', (-W / 2, -d, H - t), (W / 2, d, H), 'go_x', 0.005)
        for s in (-1, 1):
            box('Khung_dung', (s * W / 2 - t * (s > 0), -d, 0.04), (s * W / 2 + t * (s < 0), d, H), 'go_z', 0.005)
            box('Ke_go', (s * 0.62 - 0.07, -0.09, 0), (s * 0.62 + 0.07, 0.09, 0.04), 'go_x', 0.004)
        box('Kinh', (-W / 2 + t, -0.005, 0.04 + t), (W / 2 - t, 0.005, H - t), 'kinh_trong', 0.001)
        L, a = (math.hypot(W - 2 * t, H - 0.04 - 2 * t) / 2 - 0.03, math.atan2(H - 0.04 - 2 * t, W - 2 * t))
        zc = (0.04 + H) / 2
        for y in (-0.0075, 0.0075):
            for s in (-1, 1):
                box('Bang_dinh', (-L, y - 0.0015, zc - 0.024), (L, y + 0.0015, zc + 0.024), 'nhua_trang', 0, rot=(0, s * a, 0))
        for x in (-W / 2, W / 2):
            for z in (0.04, H):
                box('Bia_goc', (x - 0.07, -d - 0.006, z - 0.07), (x + 0.07, d + 0.006, z + 0.07), 'giay', 0.003)
