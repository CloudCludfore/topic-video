from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def _cam_dong(x0, x1, y0, y1, z, lop=3, b=0.088, seed=1, ten='Cam'):
    """Đống cam xếp tầng trên mặt phẳng z (dùng trong các món đồ bán hoa quả)."""
    r = random.Random(seed)
    for k in range(lop):
        a0, a1, c0, c1 = (x0 + k * b * 0.5, x1 - k * b * 0.5, y0 + k * b * 0.5, y1 - k * b * 0.5)
        nx, ny = (max(1, int((a1 - a0) / b)), max(1, int((c1 - c0) / b)))
        for i in range(nx):
            for j in range(ny):
                p = (a0 + (i + 0.5) * (a1 - a0) / nx + r.uniform(-0.008, 0.008), c0 + (j + 0.5) * (c1 - c0) / ny + r.uniform(-0.008, 0.008), z + 0.04 + k * 0.068)
                s = r.uniform(0.92, 1.06)
                goi(ten, (0.084 * s, 0.084 * s, 0.078 * s), 'quyt' if r.random() < 0.22 else 'cam', p, (0, 0, r.uniform(0, 3)), vuong=2, n=3)


def xe_day_hoa_qua(loc, yaw=0, seed=1, bat=True):
    """Xe đẩy bán hoa quả: sàn ván gỗ có thành, hai bánh xe đạp, hai bánh xoay trước, tay đẩy, cần phanh đỏ, chất đầy cam; bat=True: tấm bạt xanh phủ nửa sau, bat=False: nửa sau là ổ khăn trống (bạt dựng riêng bằng bat_xe_day)."""
    if 'bat_xe' not in MAT:
        pbr('bat_xe', (0.03, 0.17, 0.36), r=0.7, var=0.25, scale=4, bump=0.002, bscale=30)
    with khoi('xe đẩy hoa quả', loc, yaw):
        Z = 0.58
        for x in (-0.42, 0.42):
            tube('Khung_doc', [(x, -0.78, Z - 0.03), (x, 0.78, Z - 0.03)], 0.016, 'sat', seg=8)
        for y in (-0.72, -0.05, 0.72):
            tube('Khung_ngang', [(-0.42, y, Z - 0.03), (0.42, y, Z - 0.03)], 0.014, 'sat', seg=8)
        for i in range(6):
            a = -0.444 + i * 0.148
            box('Van_san', (a + 0.004, -0.8, Z - 0.012), (a + 0.144, 0.8, Z + 0.012), 'go_y', 0.003)
        box('Thanh_trai', (-0.462, -0.8, Z + 0.012), (-0.438, 0.8, Z + 0.15), 'go_y', 0.004)
        box('Thanh_phai', (0.438, -0.8, Z + 0.012), (0.462, 0.8, Z + 0.15), 'go_y', 0.004)
        box('Thanh_dau', (-0.462, -0.824, Z + 0.012), (0.462, -0.8, Z + 0.15), 'go_x', 0.004)
        box('Thanh_cuoi', (-0.462, 0.8, Z + 0.012), (0.462, 0.824, Z + 0.12), 'go_x', 0.004)
        for x in (-0.47, 0.47):
            for y in (-0.81, 0.81):
                box('Nep_goc', (x - 0.018, y - 0.018, Z + 0.02), (x + 0.018, y + 0.018, Z + 0.14), 'sat', 0.002)
        yb = 0.3
        for s in (-1, 1):
            x = s * 0.52
            ring('Lop', 0.235, 0.025, 'cao_su', (x, yb, 0.26), (0, math.pi / 2, 0), 40)
            ring('Vanh', 0.203, 0.01, 'inox', (x, yb, 0.26), (0, math.pi / 2, 0), 36)
            for k in range(12):
                a = k * math.pi / 6
                tube('Nan_hoa', [(x, yb, 0.26), (x, yb + 0.198 * math.cos(a), 0.26 + 0.198 * math.sin(a))], 0.0025, 'inox', seg=4)
            lathe('Moay_o', [(0, -0.035), (0.024, -0.035), (0.024, 0.035), (0, 0.035)], 'inox', (x, yb, 0.26), (0, math.pi / 2, 0), seg=12)
            tube('Cang', [(s * 0.42, yb - 0.14, Z - 0.04), (s * 0.5, yb, 0.27), (s * 0.42, yb + 0.14, Z - 0.04)], 0.012, 'sat', seg=8)
        tube('Truc', [(-0.56, yb, 0.26), (0.56, yb, 0.26)], 0.009, 'sat', seg=8)
        box('Ma_phanh', (0.49, yb - 0.05, 0.5), (0.55, yb + 0.05, 0.53), 'cao_su', 0.004)
        for s in (-1, 1):
            x, y = (s * 0.3, -0.62)
            tube('Cot_banh', [(x, y, Z - 0.04), (x, y, 0.19)], 0.014, 'sat', seg=8)
            box('Chac_banh', (x - 0.03, y - 0.025, 0.17), (x + 0.03, y + 0.025, 0.195), 'sat', 0.002)
            for d in (-0.026, 0.026):
                box('Chac', (x + d - 0.004, y - 0.02, 0.08), (x + d + 0.004, y + 0.02, 0.18), 'sat', 0)
            lathe('Banh_xoay', [(0, -0.018), (0.075, -0.018), (0.085, 0), (0.075, 0.018), (0, 0.018)], 'cao_su', (x, y, 0.085), (0, math.pi / 2, 0), seg=20)
        tube('Tay_day', [(-0.4, 0.8, Z + 0.02), (-0.4, 1.0, Z + 0.34), (-0.4, 1.05, Z + 0.4), (0.4, 1.05, Z + 0.4), (0.4, 1.0, Z + 0.34), (0.4, 0.8, Z + 0.02)], 0.017, 'sat', seg=10)
        for s in (-1, 1):
            tube('Tay_cam', [(s * 0.16, 1.05, Z + 0.4), (s * 0.36, 1.05, Z + 0.4)], 0.023, 'cao_su', seg=10)
        tube('Can_phanh', [(0.4, 0.86, Z + 0.1), (0.47, 0.95, Z + 0.3)], 0.01, 'sat', seg=8)
        goi('Num_phanh', (0.04, 0.04, 0.09), 'nhua_do', (0.475, 0.955, Z + 0.34), vuong=3)
        tube('Day_phanh', [(0.42, 0.86, Z + 0.08), (0.5, 0.7, Z - 0.02), (0.52, 0.4, 0.52)], 0.004, 'nhua_den', seg=6)
        _cam_dong(-0.43, 0.43, -0.79, -0.05, Z + 0.012, 3, seed=seed)
        if bat:
            goi('Bat', (0.95, 0.84, 0.3), 'bat_xe', (0, 0.38, Z + 0.15), vuong=4)
            for y in (0.18, 0.58):
                tube('Day_bat', [(-0.48, y, Z + 0.1), (-0.3, y, Z + 0.29), (0.3, y, Z + 0.29), (0.48, y, Z + 0.1)], 0.006, 'vai_be', seg=6)
        else:
            lathe('Khan_lot', [(0, 0), (0.27, 0), (0.28, 0.012), (0, 0.016)], 'vai_xam', (0, 0.4, Z + 0.012), seg=24)
            ring('O_khan', 0.17, 0.048, 'vai_be', (0, 0.4, Z + 0.06), (0, 0, 0), 24)
            goi('Goi_o', (0.32, 0.12, 0.08), 'vai_do', (0, 0.7, Z + 0.055), vuong=3)
        tube('Que_bia', [(0.18, -0.62, Z + 0.14), (0.18, -0.62, Z + 0.44)], 0.004, 'go_sang_z', seg=5)
        box('Bia', (0.06, -0.632, Z + 0.32), (0.3, -0.626, Z + 0.44), 'giay', 0)
        text('Chu_bia', 'CAM NGỌT', 0.04, 'giay_do', (0.18, -0.634, Z + 0.365), (math.pi / 2, 0, 0))
