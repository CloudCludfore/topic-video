from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def _xoa_mat(name):
    """Xóa vật liệu K_<name> cũ (nếu vat_lieu() đã tạo) để không sinh hậu tố .001."""
    m = bpy.data.materials.get('K_' + name)
    if m:
        bpy.data.materials.remove(m)


def kem_trung_mat(name='kem_trung'):
    """Bọt kem trứng vàng béo mịn có bột cacao rắc tự nhiên ở giữa đỉnh (không thành miếng nhựa cứng)."""
    _xoa_mat(name)
    m, nt, o = new(name)
    tc = nd(nt, 'ShaderNodeTexCoord').outputs['Object']
    s = nd(nt, 'ShaderNodeSeparateXYZ')
    nt.links.new(tc, s.inputs[0])
    r2 = _toan(nt, 'ADD', _toan(nt, 'MULTIPLY', s.outputs[0], s.outputs[0]), _toan(nt, 'MULTIPLY', s.outputs[1], s.outputs[1]))
    r = _toan(nt, 'SQRT', r2)
    n_cacao = _nhieu(nt, tc, 95, 6, 0.75)
    n_foam = _nhieu(nt, tc, 180, 5, 0.65)
    tam_mask = _dai(nt, r, 0.026, 0.004, 0.0, 1.0)
    cao_mask = _dai(nt, s.outputs[2], 0.096, 0.106, 0.0, 1.0)
    hat = _dai(nt, n_cacao, 0.36, 0.66, 0.0, 1.0)
    k_cacao = _toan(nt, 'MULTIPLY', _toan(nt, 'MULTIPLY', tam_mask, cao_mask), hat)
    kem = _tron(nt, _dai(nt, n_foam, 0.32, 0.72, 0.0, 0.3), (0.9, 0.68, 0.22), (0.75, 0.52, 0.16))
    mau = _tron(nt, k_cacao, kem, (0.055, 0.02, 0.007))
    nham = _dai(nt, k_cacao, 0.0, 1.0, 0.36, 0.88)
    _pbsdf(nt, o, mau, nham, n_foam, 0.0009, **{'Subsurface Weight': 0.16, 'Subsurface Scale': 0.008})
    return m


def bo_danh_trung(loc, yaw=0):
    """Bộ dụng cụ đánh trứng trên quầy: ca inox đầy kem trứng vàng, phới đánh trứng 4 vòng, rổ trứng gà, 2 lon sữa đặc."""
    with khoi('bộ đánh trứng', loc, yaw, chan=False):
        lathe('Ca_inox', [(0, 0.004), (0.048, 0.004), (0.054, 0.016), (0.058, 0.145), (0.062, 0.15), (0.054, 0.15), (0.051, 0.018), (0, 0.016)], 'inox', seg=32)
        tube('Quai_ca', [(0.058, 0, 0.125), (0.095, 0, 0.118), (0.095, 0, 0.048), (0.054, 0, 0.042)], 0.0055, 'inox', seg=8)
        lathe('Kem_ca', [(0, 0.138), (0.028, 0.136), (0.052, 0.128), (0.053, 0.118), (0, 0.118)], 'kem_trung', seg=28, wob=0.03)
        with_rot = Euler((0.28, -0.18, 0.4)).to_matrix()
        p0 = V((-0.01, 0.005, 0.12))
        tube('Can_phoi', [p0 + with_rot @ V((0, 0, 0.06)), p0 + with_rot @ V((0, 0, 0.19))], [0.009, 0.012], 'go_cu_z', seg=10)
        for k in range(4):
            a = k * math.pi / 4
            pts = []
            for t in range(9):
                u = t / 8 * math.pi
                r_ = 0.028 * math.sin(u)
                zz = 0.06 - 0.105 * (1 - math.cos(u)) / 2
                pts.append(p0 + with_rot @ V((r_ * math.cos(a), r_ * math.sin(a), zz)))
            tube('Day_phoi', pts, 0.0016, 'inox', seg=5)
        rx, ry = (0.18, 0.04)
        basket((rx, ry, 0), 0.095, 0.058, 'bamboo')
        for ex, ey, ez, r_ in ((0, 0, 0.026, 0.2), (0.042, 0.018, 0.03, -0.4), (-0.044, 0.022, 0.029, 0.6), (0.015, -0.042, 0.028, 0.8), (-0.035, -0.034, 0.03, -0.3), (0.038, -0.026, 0.052, 0.5), (-0.015, 0.028, 0.054, -0.6), (0.012, 0.004, 0.058, 0.1)):
            goi('Trung', (0.04, 0.04, 0.054), 'vo_trung', (rx + ex, ry + ey, ez), (0.5, r_, r_ * 1.4), vuong=2.1, n=6)
        for sx, sy in ((-0.11, 0.06), (-0.19, 0.02)):
            lathe('Sua_dac', [(0, 0), (0.037, 0), (0.037, 0.082), (0, 0.082)], 'nhan_sua', (sx, sy, 0), seg=24)
            lathe('Nhan_sd', [(0.038, 0.016), (0.038, 0.06)], 'nhua_do', (sx, sy, 0), seg=24)
            lathe('Nap_sd', [(0, 0.082), (0.036, 0.082), (0.036, 0.085), (0, 0.085)], 'inox', (sx, sy, 0), seg=20)


VAT_LIEU_RIENG = {'go_cu_z': lambda: go('go_cu_' + 'z', (0.25, 0.115, 0.046), 'z', 0.42, 0.62), 'kem_trung': lambda: kem_trung_mat('kem_trung'), 'nhan_sua': lambda: pbr('nhan_sua', (0.72, 0.66, 0.52), r=0.52, var=0.06), 'vo_trung': lambda: pbr('vo_trung', (0.68, 0.5, 0.34), r=0.46, var=0.14, scale=25, sss=0.12)}
