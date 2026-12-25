from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def gia_kinh(loc, yaw=0):
    """Giá chữ A sắt hộp đặt sát tường cửa hàng kính, dựng nghiêng ba tấm kính lớn dán băng dính, góc bọc bìa."""
    if 'kinh_tam' not in MAT:
        pbr('kinh_tam', (0.09, 0.15, 0.15), r=0.05, metal=0.3, var=0.05, coat=0.6)
    with khoi('giá kính', loc, yaw):
        for x in (-0.62, 0.62):
            tube('Khung_A', [(x, -0.32, 0), (x, 0.1, 1.62), (x, 0.3, 0)], 0.016, 'sat', seg=6)
            tube('Giang_A', [(x, -0.2, 0.45), (x, 0.26, 0.45)], 0.012, 'sat', seg=6)
        tube('Thanh_de', [(-0.66, -0.3, 0.06), (0.66, -0.3, 0.06)], 0.02, 'sat', seg=6)
        tube('Thanh_dinh', [(-0.66, 0.1, 1.6), (0.66, 0.1, 1.6)], 0.016, 'sat', seg=6)
        box('Go_lot', (-0.62, -0.36, 0), (0.62, -0.24, 0.05), 'go_x', 0.004)
        for k in range(3):
            y = -0.27 + 0.035 * k
            box('Kinh', (-0.7 + 0.03 * k, y - 0.004, 0.04), (0.7 - 0.04 * k, y + 0.004, 1.8 - 0.05 * k), 'kinh_tam', 0.002, rot=(0, 0, 0))
        for s in (-1, 1):
            box('Bia_goc', (s * 0.7 - 0.08 * (s > 0) - 0.0, -0.29, 0.04), (s * 0.7 + 0.08 * (s < 0), -0.21, 0.14), 'giay', 0.003)
        box('Bang_dinh', (-0.705, -0.282, 0.9), (0.705, -0.27, 0.95), 'nhua_trang', 0)
        text('Chu_kinh', 'KÍNH 8 LY', 0.06, 'giay_do', (0, -0.284, 1.25), (math.pi / 2, 0, 0))
