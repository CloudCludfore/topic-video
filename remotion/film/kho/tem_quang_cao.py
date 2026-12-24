from bo_do import *
from ha_noi import *
import math
import numpy as np
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf


HP = math.pi / 2


def tem_quang_cao(loc, yaw, dong1, dong2, nen='nhua_trang', chu='giay_do', w=0.16, h=0.07):
    """Tem quảng cáo dán bậy lên tường (khoan cắt bê tông, thông tắc cống…), hơi xiêu."""
    with khoi('tem dán', loc, yaw, treo=True, chan=False):
        box('Tem', (-w / 2, -0.0012, -h / 2), (w / 2, 0, h / 2), nen, 0, rot=(0, math.radians(4), 0))
        text('D1', dong1, h * 0.26, chu, (0, -0.0016, h * 0.08), (HP, math.radians(4), 0))
        text('D2', dong2, h * 0.2, 'nhua_den', (0, -0.0016, -h * 0.3), (HP, math.radians(4), 0))
