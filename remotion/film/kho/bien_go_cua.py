from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


HP = math.pi / 2


def bien_go_cua(loc, yaw=0):
    """Tấm biển gỗ nhỏ mộc mạc treo cạnh cửa quán."""
    with khoi('biển gỗ quán', loc, yaw, treo=True, chan=False):
        w, h = (0.44, 0.22)
        box('Tam_bien', (-w / 2, -0.018, -h / 2), (w / 2, 0, h / 2), 'go_x', 0.005)
        box('Vien_bien', (-w / 2 + 0.016, -0.02, -h / 2 + 0.016), (w / 2 - 0.016, -0.016, h / 2 - 0.016), 'khung', 0.002)
        text('B1', 'CÀ PHÊ KHU TẬP THỂ', 0.03, 'phan_trang', (0, -0.022, 0.022), (HP, 0, 0), ext=0.001)
        text('B2', 'Mở cửa: 6h30 – 21h', 0.024, 'phan_vang', (0, -0.022, -0.045), (HP, 0, 0), ext=0.001)


VAT_LIEU_RIENG = {'go_x': lambda: go('go_' + 'x', (0.16, 0.064, 0.023), 'x', 0.3, 0.58), 'khung': lambda: pbr('khung', (0.035, 0.135, 0.105), r=0.48, var=0.26, scale=7, bump=0.0012, bscale=48), 'phan_trang': lambda: pbr('phan_trang', (0.82, 0.79, 0.7), r=0.86, var=0.06), 'phan_vang': lambda: pbr('phan_vang', (0.86, 0.68, 0.24), r=0.82, var=0.06)}
