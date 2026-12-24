from bo_do import *
from ha_noi import *
import math
import random
import bpy
import numpy as np
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new


HP = math.pi / 2


def met_tre_treo(loc, yaw=0, R=0.18):
    """Mẹt tre đan mộc treo trang trí trên tường quán cũ."""
    with khoi('mẹt tre', loc, yaw, treo=True, chan=False):
        lathe('Long_met', [(0, 0.004), (R * 0.85, 0.004), (R, 0.026), (R * 0.97, 0.026), (R * 0.82, 0.009), (0, 0.009)], 'bamboo', (0, -0.028, 0), (HP, 0, 0), seg=36)
        ring('Vanh_met', R, 0.007, 'bambood', (0, -0.026, 0), (HP, 0, 0), 36)
