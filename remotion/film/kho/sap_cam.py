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


def sap_cam(loc, yaw=0, seed=3):
    """Sạp cam vỉa hè: mặt ván kê trên hai mễ gỗ, hai mẹt cam xếp tháp, két nhựa cam dưới gầm, cân đồng hồ, bìa giá viết tay."""
    with khoi('sạp cam', loc, yaw):
        W, D, H = (1.34, 0.66, 0.66)
        for s in (-1, 1):
            x = s * 0.5
            for sy in (-1, 1):
                tube('Chan_me', [(x, sy * 0.3, 0), (x, sy * 0.1, H - 0.05)], 0.022, 'go_z', seg=8)
            box('Ngang_me', (x - 0.03, -0.22, H - 0.07), (x + 0.03, 0.22, H - 0.03), 'go_x', 0.004)
            box('Giang_me', (x - 0.015, -0.24, 0.25), (x + 0.015, 0.24, 0.29), 'go_x', 0.003)
        box('Mat_van', (-W / 2, -D / 2, H - 0.03), (W / 2, D / 2, H), 'go_x', 0.005)
        for i, x in enumerate((-0.33, 0.33)):
            lathe('Met', [(0, 0), (0.3, 0), (0.315, 0.03), (0.305, 0.036), (0.29, 0.012), (0, 0.01)], 'bamboo', (x, 0, H), seg=40)
            ring('Vanh_met', 0.31, 0.007, 'bambood', (x, 0, H + 0.033), seg=40)
            _cam_dong(x - 0.21, x + 0.21, -0.21, 0.21, H + 0.01, 3, 0.086, seed + i)
        for k, (x, m) in enumerate(((-0.25, 'nhua_xanh'), (0.22, 'nhua_do'))):
            cx, cy = (x, -0.02)
            box('Ket_day', (cx - 0.25, cy - 0.17, 0), (cx + 0.25, cy + 0.17, 0.02), m, 0.003)
            for a, b in (((cx - 0.25, cy - 0.17, 0.02), (cx + 0.25, cy - 0.155, 0.27)), ((cx - 0.25, cy + 0.155, 0.02), (cx + 0.25, cy + 0.17, 0.27)), ((cx - 0.25, cy - 0.17, 0.02), (cx - 0.235, cy + 0.17, 0.27)), ((cx + 0.235, cy - 0.17, 0.02), (cx + 0.25, cy + 0.17, 0.27))):
                box('Ket', a, b, m, 0.003)
            _cam_dong(cx - 0.22, cx + 0.22, cy - 0.14, cy + 0.14, 0.17, 1, 0.09, seed + 5 + k)
        box('Can_de', (0.42, -0.3, H), (0.62, -0.12, H + 0.09), 'nhua_trang', 0.01)
        lathe('Can_dia', [(0, 0), (0.11, 0), (0.12, 0.012), (0, 0.016)], 'inox', (0.52, -0.21, H + 0.09), seg=28)
        lathe('Mat_can', [(0, 0), (0.065, 0), (0.065, 0.012), (0, 0.012)], 'su', (0.52, -0.302, H + 0.045), (math.pi / 2, 0, 0), seg=24)
        box('Bia_gia', (-0.56, -0.345, H - 0.16), (-0.2, -0.335, H - 0.02), 'giay', 0)
        text('Chu_gia', 'CAM CANH', 0.045, 'giay_do', (-0.38, -0.347, H - 0.095), (math.pi / 2, 0, 0))
