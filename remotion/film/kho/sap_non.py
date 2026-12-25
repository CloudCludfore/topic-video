from bo_do import *
from ha_noi import *
import math
import random
import bo_do
from ngo_pho import *
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


def sap_non(loc, yaw=0, seed=5):
    """Hàng nón lá: ghế băng gỗ thấp xếp ba chồng nón, giá tre phía sau treo nón dựng và quai lụa nhiều màu."""
    if 'la_non' not in MAT:
        pbr('la_non', (0.66, 0.55, 0.32), r=0.75, var=0.25, scale=40, bump=0.0008, bscale=300)
    r = random.Random(seed)
    pro = [(0, 0.19), (0.02, 0.182), (0.2, 0.012), (0.212, 0), (0.206, -0.004), (0.02, 0.176), (0, 0.184)]
    with khoi('hàng nón lá', loc, yaw):
        box('Mat_bang', (-0.58, -0.22, 0.4), (0.58, 0.22, 0.44), 'go_x', 0.005)
        for x in (-0.52, 0.52):
            for y in (-0.17, 0.17):
                box('Chan_bang', (x - 0.025, y - 0.025, 0), (x + 0.025, y + 0.025, 0.4), 'go_z', 0.004)
            box('Giang', (x - 0.015, -0.17, 0.12), (x + 0.015, 0.17, 0.15), 'go_x', 0.003)
        for i, x in enumerate((-0.36, 0.02, 0.38)):
            n = r.randint(5, 8)
            for k in range(n):
                lathe('Non', pro, 'la_non', (x + r.uniform(-0.008, 0.008), r.uniform(-0.008, 0.008), 0.444 + 0.022 * k), (0, 0, r.uniform(0, 3)), seg=32)
            tube('Quai', [(x - 0.15, -0.13, 0.45), (x - 0.05, -0.21, 0.43), (x + 0.05, -0.21, 0.43), (x + 0.15, -0.13, 0.45)], 0.004, ('vai_do', 'vai_xanh', 'hoa_dao')[i], seg=5)
        for x in (-0.55, 0.55):
            tube('Coc_tre', [(x, 0.24, 0), (x, 0.24, 1.62)], 0.02, 'bamboo', seg=8)
        tube('Xa_tre', [(-0.6, 0.24, 1.55), (0.6, 0.24, 1.55)], 0.017, 'bamboo', seg=8)
        tube('Xa_tre', [(-0.6, 0.24, 1.0), (0.6, 0.24, 1.0)], 0.015, 'bamboo', seg=8)
        for k, x in enumerate((-0.32, 0.06, 0.4)):
            lathe('Non_treo', pro, 'la_non', (x, 0.2, 1.3 - 0.05 * (k % 2)), (-1.45, 0, 0), seg=32)
            tube('Quai_treo', [(x - 0.1, 0.19, 1.55), (x, 0.17, 1.38), (x + 0.1, 0.19, 1.55)], 0.004, ('hoa_dao', 'vai_xanh', 'vai_do')[k], seg=5)
