from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def ke_thap_ky_niem(loc, yaw=0):
    """Tủ/kệ gỗ thấp mộc sát tường dưới mảng ảnh cũ: đặt sách báo cũ, bình gốm cắm sen khô, hộp gỗ, giỏ đan (lấp đầy tầm thấp!)."""
    with khoi('kệ gỗ thấp', loc, yaw):
        w, d, H = (0.54, 0.16, 0.66)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box('Chan_k', (sx * (w - 0.03) - 0.018, sy * (d - 0.03) - 0.018, 0), (sx * (w - 0.03) + 0.018, sy * (d - 0.03) + 0.018, H - 0.024), 'go_z', 0.004)
        for zz in (0.1, 0.37, H - 0.024):
            box('Tang_k', (-w, -d, zz), (w, d, zz + 0.024), 'go_x', 0.004)
        r = random.Random(21)
        x = -w + 0.05
        for c_i, m in enumerate(('vai_do', 'khung', 'bao_giay', 'go_cu_z', 'vai_xanh', 'giay', 'vai_do', 'bao_giay')):
            t, h = (r.uniform(0.018, 0.034), r.uniform(0.17, 0.23))
            box('Sach_k', (x, -d + 0.025, 0.394), (x + t, d - 0.03, 0.394 + h), m, 0.002)
            x += t + 0.003
        box('Sach_n1', (0.06, -d + 0.03, 0.394), (0.28, d - 0.03, 0.42), 'vai_xanh', 0.002, (0, 0, 0.06))
        box('Sach_n2', (0.08, -d + 0.04, 0.42), (0.26, d - 0.04, 0.442), 'bao_giay', 0.002, (0, 0, -0.05))
        box('Hop_go', (0.32, -d + 0.03, 0.394), (0.48, d - 0.03, 0.49), 'go_cu_x', 0.004)
        basket((-0.24, 0, 0.124), 0.115, 0.17, 'bamboo')
        basket((0.18, 0.01, 0.124), 0.105, 0.15, 'bambood')
        vx, vy = (-0.32, 0.01)
        lathe('Binh_gom', [(0, 0), (0.042, 0), (0.072, 0.08), (0.075, 0.15), (0.038, 0.22), (0.046, 0.25), (0.04, 0.25), (0.032, 0.22), (0, 0.2)], 'men_xanh', (vx, vy, H), seg=32)
        for dx, dy, hh in ((-0.04, -0.02, 0.22), (0.05, 0.01, 0.26), (-0.01, 0.03, 0.29), (0.03, -0.03, 0.19)):
            tube('Cuong_sen', [(vx, vy, H + 0.21), (vx + dx * 0.5, vy + dy * 0.5, H + 0.21 + hh * 0.5), (vx + dx, vy + dy, H + 0.21 + hh)], 0.003, 'sen_kho', seg=6)
            lathe('Dai_sen', [(0, 0), (0.005, 0.005), (0.022, 0.026), (0.018, 0.032), (0, 0.03)], 'sen_kho', (vx + dx, vy + dy, H + 0.21 + hh), (0.3, dx * 4, 0), seg=14)
        box('Bao_k1', (-0.06, -0.09, H), (0.18, 0.1, H + 0.018), 'bao_giay', 0.002, (0, 0, 0.08))
        box('Bao_k2', (-0.05, -0.08, H + 0.018), (0.16, 0.09, H + 0.032), 'giay', 0.002, (0, 0, -0.04))
        lathe('Lo_hat', [(0, 0), (0.046, 0), (0.05, 0.02), (0.05, 0.14), (0.036, 0.165), (0, 0.165)], 'kinh_nau', (0.36, 0.01, H), seg=24)
        lathe('Nap_lh', [(0, 0.16), (0.04, 0.16), (0.04, 0.185), (0, 0.185)], 'go_cu_z', (0.36, 0.01, H), seg=20)


VAT_LIEU_RIENG = {'bao_giay': lambda: pbr('bao_giay', (0.56, 0.5, 0.38), r=0.86, var=0.15, scale=18), 'go_cu_x': lambda: go('go_cu_' + 'x', (0.25, 0.115, 0.046), 'x', 0.42, 0.62), 'go_cu_z': lambda: go('go_cu_' + 'z', (0.25, 0.115, 0.046), 'z', 0.42, 0.62), 'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58), 'go_z': lambda: go('go_' + 'z', (0.16, 0.064, 0.023), 'z', 0.3, 0.58), 'khung': lambda: pbr('khung', (0.035, 0.135, 0.105), r=0.48, var=0.26, scale=7, bump=0.0012, bscale=48), 'kinh_nau': lambda: pbr('kinh_nau', (0.045, 0.016, 0.005), r=0.07, var=0.05, coat=0.85), 'sen_kho': lambda: pbr('sen_kho', (0.26, 0.15, 0.07), r=0.82, var=0.25, scale=20)}
