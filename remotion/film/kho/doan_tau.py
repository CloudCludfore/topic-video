from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def _banh_tau(y, z=0.42):
    """Một trục bánh tàu: hai bánh có gờ phía trong, mặt lăn chạm đỉnh ray ở z = 0 (ray ở x = ±.535)."""
    pro = [(0, -0.075), (0.45, -0.075), (0.45, -0.065), (0.42, -0.058), (0.42, 0.055), (0, 0.055)]
    for s in (-1, 1):
        lathe('Banh_tau', pro, 'sat_toi', (s * 0.565, y, z), (0, s * math.pi / 2, 0), seg=24)
    tube('Truc_tau', [(-0.62, y, z), (0.62, y, z)], 0.06, 'sat_toi', seg=8)


def _gia_chuyen(y, truc, d):
    """Giá chuyển hướng (bogie): khung hai bên, xà giữa, hộp trục, `truc` trục cách nhau d."""
    L = (truc - 1) / 2 * d + 0.55
    for k in range(truc):
        yy = y + (k - (truc - 1) / 2) * d
        _banh_tau(yy)
        for s in (-1, 1):
            box('Hop_truc', (s * 0.7 - 0.08, yy - 0.15, 0.28), (s * 0.7 + 0.08, yy + 0.15, 0.58), 'sat_toi', 0.01)
    for s in (-1, 1):
        box('Khung_bogie', (s * 0.7 - 0.06, y - L, 0.36), (s * 0.7 + 0.06, y + L, 0.74), 'sat_toi', 0.01)
        lathe('Lo_xo', [(0.09, 0), (0.09, 0.2), (0, 0.2)], 'sat', (s * 0.7, y, 0.74), seg=10)
    box('Xa_bogie', (-0.76, y - 0.24, 0.6), (0.76, y + 0.24, 0.8), 'sat_toi', 0.01)


def doan_tau(loc, yaw=0):
    """Đoàn tàu khách: đầu máy diesel sơn xanh dải kem chỉ đỏ, mũi kem, kính lái nghiêng, đèn pha, gạt đá, ba bánh mỗi giá; kéo hai toa xe khách
    xanh có dải cửa sổ kem, cửa lên xuống hai đầu, ống nối xếp. Dài 54 m theo +Y, mũi đầu máy ở gốc toạ độ quay về -Y, mặt lăn bánh ở z = 0 (đặt loc lên đỉnh ray)."""
    for n, a in (('son_tau_xanh', dict(c=(0.03, 0.15, 0.38), r=0.42, var=0.12, scale=3, bump=0.0005, coat=0.3)), ('son_tau_kem', dict(c=(0.78, 0.72, 0.55), r=0.45, var=0.12, scale=3, coat=0.3)), ('son_tau_do', dict(c=(0.55, 0.05, 0.035), r=0.45, var=0.12, scale=3)), ('sat_toi', dict(c=(0.06, 0.06, 0.065), r=0.6, metal=0.4, var=0.3, scale=8)), ('mai_tau', dict(c=(0.34, 0.35, 0.36), r=0.6, metal=0.3, var=0.3, scale=6))):
        if n not in MAT:
            pbr(n, **a)
    with khoi('đoàn tàu hoả', loc, yaw, treo=True):
        W = 1.3
        dun('Than_dau_may', [(0.5, 1.25), (13.5, 1.25), (13.5, 3.6), (13.25, 3.82), (1.15, 3.82), (0.85, 3.42), (0.5, 2.4)], 'son_tau_xanh', 2 * W, rot=(0, 0, math.pi / 2), bevel=0.02)
        box('Mui_kem', (-W - 0.005, 0.485, 1.25), (W + 0.005, 0.52, 2.4), 'son_tau_kem', 0.005)
        box('Dai_kem', (-W - 0.01, 0.48, 2.15), (W + 0.01, 13.52, 2.45), 'son_tau_kem', 0.004)
        box('Chi_do', (-W - 0.012, 0.475, 1.55), (W + 0.012, 13.525, 1.68), 'son_tau_do', 0.003)
        th = math.atan2(0.35, 1.02)
        for s in (-1, 1):
            box('Kinh_lai', (s * 0.62 - 0.5, -0.015, -0.36), (s * 0.62 + 0.5, 0.015, 0.36), 'kinh_den', 0.01, rot=(-th, 0, 0))
        for o in [o for o in bo_do.COL.objects if o.name.startswith('Kinh_lai')][-2:]:
            o.location.y, o.location.z = (0.665, 2.92)
        for s in (-1, 1):
            lathe('Den_pha', [(0, 0), (0.11, 0), (0.11, 0.05), (0.08, 0.06), (0, 0.06)], 'inox', (s * 0.82, 0.49, 1.92), (math.pi / 2, 0, 0), seg=16)
            lathe('Kinh_den_pha', [(0, 0), (0.075, 0), (0.07, 0.012), (0, 0.014)], 'nhua_trang', (s * 0.82, 0.43, 1.92), (math.pi / 2, 0, 0), seg=16)
            box('Kinh_ben', (s * W - 0.012, 1.15, 2.6), (s * W + 0.012, 2.05, 3.35), 'kinh_den', 0.006)
            box('Cua_lai', (s * W - 0.014, 2.3, 1.35), (s * W + 0.014, 3.05, 3.4), 'son_tau_xanh', 0.01)
            box('O_cua_lai', (s * W - 0.018, 2.42, 2.6), (s * W + 0.018, 2.93, 3.2), 'kinh_den', 0.005)
            tube('Tay_vin', [(s * (W + 0.05), 2.22, 1.3), (s * (W + 0.05), 2.22, 2.7)], 0.015, 'inox', seg=6)
            for z in (0.62, 0.95):
                box('Bac_len', (s * W - 0.2, 2.3, z), (s * W + 0.05, 3.05, z + 0.03), 'sat_toi', 0.004)
            for g, (a, b) in enumerate(((4.4, 8.2), (9.0, 12.8))):
                n = int((b - a) / 0.12)
                _hop_gop('Luoi_tan_nhiet', [((s * W - 0.016, a + 0.12 * i, 2.72), (s * W + 0.016, a + 0.12 * i + 0.06, 3.48)) for i in range(n)], 'sat_toi')
            box('Cua_may', (s * W - 0.013, 3.4, 1.4), (s * W + 0.013, 4.1, 3.3), 'son_tau_xanh', 0.006)
        lathe('Den_noc', [(0, 0), (0.09, 0), (0.09, 0.06), (0, 0.06)], 'inox', (0, 0.98, 3.6), (math.pi / 2 + th, 0, 0), seg=14)
        box('Cot_kinh', (-0.08, 0.62, 2.42), (0.08, 0.78, 3.42), 'son_tau_xanh', 0.01, rot=(-th, 0, 0))
        for y in (9.6, 11.8):
            ring('Quat_mai', 0.55, 0.04, 'sat_toi', (0, y, 3.84), seg=24)
            lathe('Luoi_quat', [(0, 0), (0.55, 0), (0.55, 0.02), (0, 0.02)], 'sat_toi', (0, y, 3.82), seg=24)
        box('Ong_khoi', (-0.18, 7.6, 3.82), (0.18, 8.2, 4.05), 'sat_toi', 0.01)
        for s in (-1, 1):
            tube('Coi', [(s * 0.25, 1.5, 3.84), (s * 0.25, 1.5, 3.95), (s * 0.25, 1.15, 3.95)], 0.04, 'inox', seg=8)
        box('Duoi_kem', (-W - 0.005, 13.48, 1.25), (W + 0.005, 13.515, 3.6), 'son_tau_kem', 0.004)
        box('Be_dau_may', (-W, 0.4, 0.95), (W, 13.6, 1.25), 'sat_toi', 0.01)
        box('Thung_dau', (-1.0, 5.2, 0.42), (1.0, 8.8, 0.95), 'sat_toi', 0.02)
        dun('Gat_da', [(0.12, 0.22), (0.55, 0.22), (0.55, 0.95), (0.32, 0.95)], 'son_tau_do', 2.3, rot=(0, 0, math.pi / 2), bevel=0.01)
        for s in (-1, 1):
            lathe('Giam_chan', [(0, 0), (0.12, 0), (0.12, 0.2), (0.07, 0.2), (0.07, 0.35), (0, 0.35)], 'sat_toi', (s * 0.85, 0.45, 1.08), (math.pi / 2, 0, 0), seg=14)
        box('Moc_noi', (-0.15, 0.05, 0.98), (0.15, 0.45, 1.16), 'sat_toi', 0.01)
        for y in (3.3, 10.7):
            _gia_chuyen(y, 3, 1.0)
        prev = 13.5
        for c, y0 in enumerate((14.4, 34.4)):
            a, b = (y0 + 0.3, y0 + 19.3)
            box('Ong_noi', (-0.6, prev, 1.3), (0.6, a, 3.3), 'nhua_den', 0.02)
            box('Moc_noi', (-0.15, prev - 0.1, 0.98), (0.15, a + 0.1, 1.16), 'sat_toi', 0.01)
            dun('Than_toa', [(-1.42, 1.2), (1.42, 1.2), (1.42, 3.35), (1.28, 3.62), (0.85, 3.78), (-0.85, 3.78), (-1.28, 3.62), (-1.42, 3.35)], 'son_tau_xanh', b - a, (0, (a + b) / 2, 0), bevel=0.02)
            box('Dai_kem_toa', (-1.428, a + 0.02, 2.05), (1.428, b - 0.02, 3.15), 'son_tau_kem', 0.003)
            box('Chi_do_toa', (-1.43, a + 0.02, 1.8), (1.43, b - 0.02, 1.9), 'son_tau_do', 0.002)
            box('Mai_toa', (-0.82, a, 3.76), (0.82, b, 3.8), 'mai_tau', 0.01)
            for y in (a + 5.0, a + 9.5, a + 14.0):
                box('Thong_gio', (-0.25, y - 0.3, 3.79), (0.25, y + 0.3, 3.92), 'mai_tau', 0.02)
            for s in (-1, 1):
                _hop_gop('Cua_so_toa', [((s * 1.43 - 0.006, a + 2.35 + 1.47 * i - 0.42, 2.22), (s * 1.43 + 0.006, a + 2.35 + 1.47 * i + 0.42, 2.98)) for i in range(10)], 'kinh_den')
                for y in (a + 0.55, b - 1.35):
                    box('Cua_toa', (s * 1.42 - 0.012, y, 1.28), (s * 1.42 + 0.012, y + 0.8, 3.32), 'son_tau_xanh', 0.008)
                    box('O_cua_toa', (s * 1.42 - 0.016, y + 0.14, 2.35), (s * 1.42 + 0.016, y + 0.66, 2.95), 'kinh_den', 0.004)
                    for z in (0.55, 0.85):
                        box('Bac_toa', (s * 1.42 - 0.18, y + 0.05, z), (s * 1.42 + 0.02, y + 0.75, z + 0.03), 'sat_toi', 0.004)
                    tube('Tay_vin', [(s * 1.47, y - 0.06, 1.4), (s * 1.47, y - 0.06, 2.6)], 0.014, 'inox', seg=6)
            box('Be_toa', (-1.3, a + 0.1, 0.95), (1.3, b - 0.1, 1.2), 'sat_toi', 0.01)
            box('Thung_toa', (-0.9, a + 7, 0.55), (0.9, a + 12, 1.0), 'sat_toi', 0.02)
            for y in (a + 2.4, b - 2.4):
                _gia_chuyen(y, 2, 1.9)
            prev = b
