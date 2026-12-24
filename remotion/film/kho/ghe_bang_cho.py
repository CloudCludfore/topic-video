from bo_do import *
from ha_noi import *
import math
import random
import numpy as np


def ghe_bang_cho(loc, yaw=0, dai=1.4, ten='ghế băng chờ'):
    """Ghế băng gỗ ba nan có lưng tựa thấp cho khách ngồi chờ (mặt ngồi cao .44)."""
    with khoi(ten, loc, yaw):
        w, d = (dai / 2, 0.36)
        for a, b in ((-0.18, -0.064), (-0.056, 0.056), (0.064, 0.18)):
            box('Nan', (-w, a, 0.405), (w, b, 0.44), 'go_sang_x', 0.005)
        for s in (-1, 1):
            x = s * (w - 0.08)
            box('Chan_truoc', (x - 0.025, -0.165, 0), (x + 0.025, -0.115, 0.405), 'go_sang_z', 0.004)
            box('Chan_sau', (x - 0.025, 0.125, 0), (x + 0.025, 0.175, 0.88), 'go_sang_z', 0.004)
            box('Gian_ngang', (x - 0.02, -0.15, 0.12), (x + 0.02, 0.16, 0.16), 'go_sang_y', 0.003)
        box('Gian_doc', (-w + 0.08, -0.01, 0.12), (w - 0.08, 0.02, 0.16), 'go_sang_x', 0.003)
        for z in (0.6, 0.76):
            box('Tua', (-w + 0.02, 0.13, z), (w - 0.02, 0.17, z + 0.08), 'go_sang_x', 0.005)
