"""Đồ riêng của phòng khách nhà ống: ảnh gia đình, giấy khen, vệt ố, tem dán, ô cửa sáng nhà đối diện, đồ lặt vặt mép sàn."""
import math

import numpy as np
from bo_do import *
from bo_do import new, nd, _toan, _tron, _dai, _nhieu, _pbsdf

HP = math.pi / 2


# ---------------------------------------------------------------- ảnh vẽ
def _nen(h, w, c0, c1):
    t = np.linspace(0, 1, h)[:, None, None]
    return np.broadcast_to(np.array(c0) * (1 - t) + np.array(c1) * t, (h, w, 3)).copy()


def _nguoi(a, cx, y0, s, ao, toc=(.03, .02, .015), da=(.55, .36, .2)):
    """Một người khối (vai, đầu, tóc) trong ảnh; cx, y0 tính theo pixel, s = cỡ."""
    h, w = a.shape[:2]
    r = lambda x0, x1, y_0, y_1, c: a.__setitem__((slice(max(0, int(y_0)), min(h, int(y_1))), slice(max(0, int(x0)), min(w, int(x1)))), c)  # noqa: E731
    r(cx - s * .55, cx + s * .55, y0, y0 + s * .9, ao)
    r(cx - s * .3, cx + s * .3, y0 + s * .9, y0 + s * 1.45, da)
    r(cx - s * .33, cx + s * .33, y0 + s * 1.38, y0 + s * 1.6, toc)
    for e in (-1, 1):
        r(cx + e * s * .12 - s * .04, cx + e * s * .12 + s * .04, y0 + s * 1.12, y0 + s * 1.24, (.02, .02, .02))


def ve_anh_gia_dinh(w=480, h=340):
    """Ảnh cả nhà chụp ở hiệu ảnh: nền xanh xám, bố mẹ đứng, hai con đứng trước, viền trắng."""
    a = _nen(h, w, (.10, .16, .22), (.30, .38, .45))
    _nguoi(a, w * .33, h * .05, 120, (.35, .07, .05))
    _nguoi(a, w * .66, h * .05, 128, (.06, .09, .16))
    _nguoi(a, w * .25, -10, 80, (.55, .55, .5))
    _nguoi(a, w * .52, -20, 66, (.05, .25, .12), toc=(.04, .03, .02))
    a[:14], a[-14:], a[:, :14], a[:, -14:] = .72, .72, .72, .72
    a *= np.random.default_rng(3).uniform(.96, 1.02, (h, w, 1))
    return a.clip(0, 1)


def ve_anh_be(w=260, h=340):
    """Ảnh thẻ to của đứa con đeo khăn quàng đỏ, nền vàng nhạt, đã ngả màu."""
    a = _nen(h, w, (.45, .38, .2), (.62, .55, .34))
    _nguoi(a, w * .5, -30, 170, (.68, .68, .64))
    a[int(h * .12):int(h * .3), int(w * .38):int(w * .62)] = (.5, .04, .03)
    a[:10], a[-10:], a[:, :10], a[:, -10:] = .7, .7, .7, .7
    return (a * np.array((1.0, .95, .85))).clip(0, 1)


def ve_giay_khen(w=420, h=300):
    """Nền giấy khen: giấy kem, viền hoa văn đỏ, quốc huy được thay bằng ngôi sao vàng đơn giản."""
    a = _nen(h, w, (.70, .60, .40), (.76, .67, .46))
    for k, c in ((8, (.45, .06, .04)), (18, (.62, .44, .12)), (22, (.45, .06, .04))):
        a[k:k + 4, k:w - k] = c
        a[h - k - 4:h - k, k:w - k] = c
        a[k:h - k, k:k + 4] = c
        a[k:h - k, w - k - 4:w - k] = c
    y, x = np.mgrid[0:h, 0:w]
    cx, cy = w / 2, h * .78
    ang = np.arctan2(y - cy, x - cx)
    rr = np.hypot(x - cx, y - cy)
    sao = rr < 20 * (.55 + .45 * np.abs(np.cos(2.5 * ang + HP)))
    a[sao] = (.75, .5, .08)
    return a


# ---------------------------------------------------------------- vật liệu vệt bẩn
def vat_o(name, nen, ban, manh=1.0, sac=.5):
    """Vệt ố/bẩn mờ dần ra mép (theo UV của tam): giữa = màu `ban`, mép = màu `nen` (trùng màu tường)."""
    m, nt, o = new(name)
    uv = nd(nt, "ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    sub = nd(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
    nt.links.new(uv.outputs[0], sub.inputs[0])
    sub.inputs[1].default_value = (.5, .5, 0)
    ln = nd(nt, "ShaderNodeVectorMath", operation="LENGTH")
    nt.links.new(sub.outputs[0], ln.inputs[0])
    n = _nhieu(nt, uv.outputs[0], 5, 7, .7, .6)
    d = _toan(nt, "MULTIPLY_ADD", n, sac, ln.outputs[1])
    k = _dai(nt, d, .48 + sac * .5, .12 + sac * .5, 0, manh)
    k2 = _toan(nt, "MULTIPLY", k, _dai(nt, _nhieu(nt, uv.outputs[0], 18, 4, .6), .3, .7, .6, 1.0))
    _pbsdf(nt, o, _tron(nt, k2, nen, ban), .88)
    return m


def vet(name, t, u, z, w, h, mat, d=.003):
    """Đặt một tấm vệt lên tường t ("sau" | "trai" | "phai"), u = toạ độ dọc tường, z = tâm."""
    from bo_do import PHONG
    if t == "sau":
        return tam(name, w, h, mat, (u, PHONG["y1"] - d, z))
    if t == "trai":
        return tam(name, w, h, mat, (PHONG["x0"] + d, u, z), (0, 0, HP))
    return tam(name, w, h, mat, (PHONG["x1"] - d, u, z), (0, 0, -HP))


# ---------------------------------------------------------------- món đồ
def giay_khen(loc, nam="NĂM HỌC 2025 – 2026"):
    """Giấy khen học sinh giỏi lồng khung kính đen mỏng (món tự dựng)."""
    with khoi("giấy khen", loc, 0, treo=True, chan=False):
        w, h = .42, .30
        for a, b in (((-w / 2 - .02, -h / 2 - .02), (w / 2 + .02, -h / 2)), ((-w / 2 - .02, h / 2), (w / 2 + .02, h / 2 + .02)),
                     ((-w / 2 - .02, -h / 2), (-w / 2, h / 2)), ((w / 2, -h / 2), (w / 2 + .02, h / 2))):
            box("Khung", (a[0], -.018, a[1]), (b[0], 0, b[1]), "nhua_den", .003)
        tam("Giay", w, h, "giay_khen", (0, -.008, 0))
        text("Tieu_de", "GIẤY KHEN", .045, "giay_do", (0, -.0095, .02), (HP, 0, 0))
        text("Dong1", "HỌC SINH GIỎI", .02, "nhua_den", (0, -.0095, -.035), (HP, 0, 0))
        text("Dong2", nam, .014, "nhua_den", (0, -.0095, -.075), (HP, 0, 0))
        for i in range(3):
            box("Ke", (-.13 + .02 * i, -.009, -.11), (.13 - .02 * i, -.0088, -.108), "nhua_den", 0)


def tem_quang_cao(loc, yaw, dong1, dong2, nen="nhua_trang", chu="giay_do", w=.16, h=.07):
    """Tem quảng cáo dán bậy lên tường (khoan cắt bê tông, thông tắc cống…), hơi xiêu."""
    with khoi("tem dán", loc, yaw, treo=True, chan=False):
        box("Tem", (-w / 2, -.0012, -h / 2), (w / 2, 0, h / 2), nen, 0, rot=(0, math.radians(4), 0))
        text("D1", dong1, h * .26, chu, (0, -.0016, h * .08), (HP, math.radians(4), 0))
        text("D2", dong2, h * .2, "nhua_den", (0, -.0016, -h * .3), (HP, math.radians(4), 0))


def tem_tron(pts, mats):
    """Mấy cái tem tròn trẻ con dán lên tủ (x, y_mặt, z)."""
    with khoi("tem trẻ con", treo=True, chan=False):
        for i, (x, y, z) in enumerate(pts):
            lathe("Tem", [(0, 0), (.022, 0), (.022, .0012), (0, .0012)], mats[i % len(mats)], (x, y, z), (HP, 0, 0), seg=20)


def o_cua_sang(name, x0, x1, z0, z1, d, rem=True):
    """Ô cửa nhà đối diện đang sáng đèn vàng: khung, kính sáng, song sắt, rèm kéo một nửa. d = cách tường sau (m)."""
    from bo_do import PHONG
    y = PHONG["y1"] + d
    with khoi(name, treo=True, chan=False):
        box("Vach", (x0 - .1, y + .02, z0 - .1), (x1 + .1, y + .1, z1 + .1), "khung", 0)
        box("Kinh", (x0, y, z0), (x1, y + .02, z1), "den_cua", 0)
        for i in range(1, int((x1 - x0) / .12)):
            x = x0 + (x1 - x0) * i / int((x1 - x0) / .12)
            box("Song", (x - .008, y - .03, z0), (x + .008, y - .014, z1), "sat", 0)
        if rem:
            box("Rem", (x0, y - .01, z0), (x0 + (x1 - x0) * .42, y - .002, z1), "rem", 0)


def chau_quan_ao(loc, yaw=0):
    """Chậu nhựa đỏ đựng quần áo vừa rút vào chưa gấp (món tự dựng)."""
    with khoi("chậu quần áo", loc, yaw):
        lathe("Chau", [(0, 0), (.17, 0), (.2, .02), (.25, .2), (.26, .21), (.245, .21), (.19, .025), (0, .02)], "nhua_do", seg=40)
        goi("Ao1", (.34, .3, .14), "vai_xanh", (0, 0, .19), (0, 0, .3), vuong=3)
        goi("Ao2", (.26, .22, .1), "vai_be", (.05, -.04, .25), (.2, .1, -.4), vuong=3)
        goi("Khan", (.3, .08, .05), "vai_do", (-.12, .07, .26), (0, .5, .9), vuong=3)


def choi_hot_rac(loc, yaw=0):
    """Chổi chít cán tre dựng nghiêng vào tường + hót rác nhựa (món tự dựng)."""
    with khoi("chổi", loc, yaw, chan=False):
        a = math.radians(14)
        tube("Can", [(0, 0, .3), (0, math.sin(a) * 1.0, .3 + math.cos(a) * 1.0)], .012, "bamboo", seg=8)
        lathe("Bui", [(.012, .34), (.05, .25), (.09, .1), (.1, 0), (0, 0)], "bambood", (0, -.03, 0), (0, 0, 0), sc=1, seg=16, wob=.15)
        box("Hot", (.14, -.14, 0), (.42, .1, .012), "nhua_xanh", .004)
        box("Thanh_hot", (.14, .1, 0), (.42, .12, .1), "nhua_xanh", .004)
        tube("Can_hot", [(.28, .12, .1), (.28, .18, .6)], .01, "nhua_xanh", seg=8)


def tui_nilon(loc, yaw=0):
    """Túi nilon đi chợ về để tạm dưới đất, lấp ló bó rau."""
    with khoi("túi đi chợ", loc, yaw):
        goi("Tui", (.3, .2, .26), "nhua_trang", (0, 0, .13), (0, 0, .1), vuong=2.6)
        goi("Quai", (.12, .03, .1), "nhua_trang", (0, 0, .28), (0, 0, .1), vuong=2.4)
        greens((.03, 0, .2), 7, .22, .5, "leaf2")


def thung_nuoc(loc, yaw=0):
    """Thùng 24 chai nước bọc màng co, có chai đã rút ra."""
    with khoi("thùng nước", loc, yaw):
        box("Thung", (-.2, -.13, 0), (.2, .13, .22), "nhua_trang", .01)
        for i in range(6):
            for j in range(4):
                if (i, j) in ((5, 0), (4, 0)):
                    continue
                lathe("Nap", [(0, 0), (.014, 0), (.014, .012), (0, .012)], "nhua_xanh", (-.165 + .066 * i, -.1 + .066 * j, .22), seg=12)
