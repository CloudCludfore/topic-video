from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


def tui_nilon(loc, yaw=0):
    """Túi nilon đi chợ về để tạm dưới đất, lấp ló bó rau."""
    with khoi('túi đi chợ', loc, yaw):
        goi('Tui', (0.3, 0.2, 0.26), 'nhua_trang', (0, 0, 0.13), (0, 0, 0.1), vuong=2.6)
        goi('Quai', (0.12, 0.03, 0.1), 'nhua_trang', (0, 0, 0.28), (0, 0, 0.1), vuong=2.4)
        greens((0.03, 0, 0.2), 7, 0.22, 0.5, 'leaf2')
