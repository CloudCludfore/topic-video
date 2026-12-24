from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def den_tha_men_xanh(loc, tran_z=3.05, ten='đèn thả quầy'):
    """Đèn thả chao sắt tráng men xanh kiểu Hà Nội xưa (loc = tâm bóng đèn)."""
    x, y, z = loc
    with khoi(ten, (x, y, z), 0, treo=True, chan=False):
        tube('Day_tha', [(0, 0, 0.07), (0, 0, tran_z - z)], 0.0045, 'nhua_den', seg=8)
        lathe('De_tran', [(0, 0), (0.045, 0), (0.038, -0.022), (0, -0.022)], 'nhua_den', (0, 0, tran_z - z), seg=24)
        lathe('Dui_den', [(0, 0.025), (0.022, 0.025), (0.024, 0.075), (0.016, 0.09), (0, 0.09)], 'dong', seg=20)
        lathe('Chao_ngoai', [(0.024, 0.075), (0.055, 0.055), (0.165, -0.012), (0.172, -0.02), (0.168, -0.024), (0.05, 0.048), (0.02, 0.068)], 'men_den', seg=40)
        lathe('Chao_trong', [(0.021, 0.066), (0.052, 0.046), (0.164, -0.022), (0.16, -0.023), (0.048, 0.044), (0.019, 0.064)], 'men_trang', seg=36)


VAT_LIEU_RIENG = {'men_den': lambda: pbr('men_den', (0.022, 0.11, 0.082), r=0.18, var=0.08, scale=14, coat=0.75), 'men_trang': lambda: pbr('men_trang', (0.74, 0.71, 0.63), r=0.16, var=0.06, scale=12, coat=0.65)}
