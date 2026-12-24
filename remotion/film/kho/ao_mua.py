from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def ao_mua(loc, yaw=0):
    """Áo mưa cánh dơi treo trên móc cạnh cửa, mũ bảo hiểm treo cùng (món tự dựng, kể chuyện trời sắp mưa)."""
    with khoi('áo mưa', loc, yaw, treo=True, chan=False):
        tube('Moc', [(0, 0, 0), (0, -0.06, -0.01), (0, -0.07, 0.03)], 0.006, 'sat', seg=6)
        box('De_moc', (-0.025, -0.008, -0.03), (0.025, 0, 0.03), 'go_x', 0.003)
        goi('Than_ao', (0.3, 0.07, 0.78), 'nhua_xanh', (0, -0.07, -0.4), (0, 0, 0), vuong=2.6)
        goi('Nep_trai', (0.16, 0.05, 0.62), 'nhua_xanh', (-0.13, -0.075, -0.46), (0, 0.14, 0), vuong=2.4)
        goi('Nep_phai', (0.16, 0.05, 0.66), 'nhua_xanh', (0.13, -0.08, -0.48), (0, -0.12, 0), vuong=2.4)
        goi('Mu_ao', (0.17, 0.09, 0.15), 'nhua_xanh', (0, -0.06, -0.02), vuong=2.4)
