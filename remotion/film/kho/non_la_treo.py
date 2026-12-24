from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


def non_la_treo(loc, yaw=0):
    """Nón lá Việt Nam treo trên đinh cạnh cửa quán."""
    with khoi('nón lá', loc, yaw, treo=True, chan=False):
        tube('Dinh', [(0, 0, 0), (0, -0.032, 0.005)], 0.003, 'sat', seg=6)
        lathe('Non', [(0, 0.14), (0.08, 0.09), (0.19, 0.01), (0.205, 0), (0.198, -0.004), (0.075, 0.084), (0, 0.132)], 'chieu', (0, -0.035, -0.14), (-1.38, 0, 0), seg=36)
        tube('Quai_non', [(-0.11, -0.04, -0.16), (-0.06, -0.05, -0.28), (0, -0.05, -0.31), (0.06, -0.05, -0.28), (0.11, -0.04, -0.16)], 0.004, 'vai_do', seg=6)
