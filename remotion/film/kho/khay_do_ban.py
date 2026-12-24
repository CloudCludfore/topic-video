from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def khay_do_ban(loc, yaw=0, co_tra=True, co_bao=False):
    """Đồ dùng thường ngày trên bàn quán cà phê: hộp giấy ăn gỗ, đĩa hạt hướng dương, ống tăm, cốc trà đá."""
    with khoi('đồ trên bàn', loc, yaw, chan=False):
        box('Hop_giay', (-0.065, -0.055, 0), (0.065, 0.055, 0.062), 'go_cu_x', 0.004)
        box('Khe_giay', (-0.032, -0.006, 0.06), (0.032, 0.006, 0.065), 'nhua_den', 0.001)
        goi('To_giay', (0.055, 0.016, 0.048), 'giay', (0, 0, 0.08), (0.15, 0.08, 0.1), vuong=3, n=5)
        lathe('Ong_tam', [(0, 0), (0.017, 0), (0.018, 0.06), (0.015, 0.06), (0, 0.055)], 'su', (0.105, 0.015, 0), seg=20)
        dx, dy = (-0.13, -0.02)
        lathe('Dia_hd', [(0, 0.004), (0.036, 0.004), (0.064, 0.018), (0.062, 0.021), (0.034, 0.009), (0, 0.008)], 'su', (dx, dy, 0), seg=24)
        r = random.Random(int(abs(loc[0] * 100 + loc[1] * 37)) + 5)
        for _ in range(18):
            a, rr = (r.uniform(0, 6.28), r.uniform(0, 0.04))
            goi('Hat', (0.012, 0.006, 0.004), 'hat_hd', (dx + rr * math.cos(a), dy + rr * math.sin(a), 0.012 + r.uniform(0, 0.006)), (r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2), r.uniform(0, 3.14)), vuong=2.4, n=4)
        if co_tra:
            tx, ty = (0.12, -0.06)
            lathe('Coc_tra', [(0, 0), (0.024, 0), (0.031, 0.092), (0.028, 0.092), (0.022, 0.008), (0, 0.008)], 'tra_da', (tx, ty, 0), seg=20)
            for ix, iy, iz in ((0.006, 0.005, 0.076), (-0.008, -0.004, 0.08), (0.002, -0.009, 0.072)):
                box('Da_v', (tx + ix - 0.009, ty + iy - 0.009, iz - 0.008), (tx + ix + 0.009, ty + iy + 0.009, iz + 0.008), 'da_vien', 0.003, (0.2, 0.3, 0.4))
        if co_bao:
            box('Bao1', (-0.14, -0.1, 0.001), (0.08, 0.09, 0.008), 'bao_giay', 0.001, (0, 0, 0.22))
            box('Bao2', (-0.12, -0.08, 0.008), (0.09, 0.08, 0.013), 'giay', 0.001, (0, 0, 0.28))


VAT_LIEU_RIENG = {'bao_giay': lambda: pbr('bao_giay', (0.56, 0.5, 0.38), r=0.86, var=0.15, scale=18), 'da_vien': lambda: pbr('da_vien', (0.68, 0.73, 0.75), r=0.12, var=0.08, coat=0.75), 'go_cu_x': lambda: go('go_cu_' + 'x', (0.25, 0.115, 0.046), 'x', 0.42, 0.62), 'hat_hd': lambda: pbr('hat_hd', (0.028, 0.026, 0.024), r=0.55, var=0.22, scale=45), 'tra_da': lambda: pbr('tra_da', (0.28, 0.12, 0.025), r=0.08, var=0.08, coat=0.8)}
