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


def coc_ca_phe_trung(loc, yaw=0, co_hoi=True, co_thia=True, ten='cốc cà phê trứng'):
    """Cốc cà phê trứng Hà Nội trong bát nước nóng viền xanh, bọt trứng vàng kem rắc cacao tự nhiên, thìa inox."""
    with khoi(ten, loc, yaw, chan=False):
        lathe('Bat_nuoc', [(0, 0.005), (0.028, 0.005), (0.03, 0), (0.035, 0), (0.056, 0.038), (0.06, 0.05), (0.056, 0.05), (0.051, 0.038), (0.027, 0.01), (0, 0.009)], 'su', seg=32)
        ring('Vien_bat', 0.0585, 0.0016, 'men_xanh', (0, 0, 0.049), seg=32)
        lathe('Coc', [(0, 0.012), (0.028, 0.012), (0.039, 0.09), (0.042, 0.1), (0.038, 0.1), (0.035, 0.09), (0.024, 0.018), (0, 0.018)], 'su', seg=32)
        ring('Vien_coc', 0.0405, 0.0013, 'men_xanh', (0, 0, 0.094), seg=32)
        tube('Quai_coc', [(0.038, 0, 0.084), (0.057, 0, 0.08), (0.057, 0, 0.048), (0.033, 0, 0.044)], 0.0042, 'su', seg=8)
        lathe('Ca_phe', [(0, 0.074), (0.036, 0.074)], 'ca_phe', seg=24)
        lathe('Bot_trung', [(0, 0.11), (0.014, 0.109), (0.027, 0.105), (0.036, 0.098), (0.038, 0.09), (0, 0.09)], 'kem_trung', seg=32, wob=0.025)
        if co_thia:
            box('Giay_lot', (0.048, -0.068, 0.001), (0.108, 0.042, 0.004), 'giay', 0.001, (0, 0, -0.12))
            tube('Can_thia', [(0.065, -0.045, 0.007), (0.098, 0.036, 0.008)], [0.0022, 0.0032], 'inox', seg=6)
            goi('Muong_thia', (0.018, 0.026, 0.005), 'inox', (0.06, -0.056, 0.007), (0, 0, 0.4), vuong=3, n=5)
        if co_hoi:
            hoi_nuoc((0, 0, 0.114), 0.058, 0.22)


VAT_LIEU_RIENG = {'ca_phe': lambda: pbr('ca_phe', (0.018, 0.007, 0.003), r=0.08, var=0.06, coat=0.65), 'kem_trung': lambda: kem_trung_mat('kem_trung')}
