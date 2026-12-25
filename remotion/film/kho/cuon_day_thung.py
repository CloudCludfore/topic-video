from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def cuon_day_thung(loc, yaw=0):
    """Cuộn dây thừng gai to quấn vòng, đầu dây thả ra đất."""
    if 'thung_gai' not in MAT:
        pbr('thung_gai', (0.42, 0.32, 0.17), r=0.9, var=0.25, scale=40, bump=0.0012, bscale=500)
    with khoi('cuộn dây thừng', loc, yaw, chan=False):
        for i in range(8):
            ring('Vong', 0.16 + 0.012 * math.sin(i * 1.7), 0.012, 'thung_gai', (0.004 * math.cos(i), 0.004 * math.sin(i), 0.012 + 0.021 * i), (0, 0, i * 0.4), 36)
        tube('Dau_day', [(0.17, 0, 0.02), (0.26, -0.06, 0.012), (0.34, -0.02, 0.012), (0.42, -0.1, 0.012)], 0.012, 'thung_gai', seg=8)
