"""Đồ đạc riêng của hiệu cắt tóc nhỏ đầu ngõ Hà Nội (ghế cắt tóc, bàn gương, dụng cụ, bảng giá, áp phích kiểu tóc…)."""
import math
import random

import numpy as np
from bo_do import *  # noqa: F403

HP = math.pi / 2


# ---------------------------------------------------------------- ảnh vẽ
def ve_poster_kieu_toc(w=360, h=480):
    """Áp phích in cũ 6 kiểu tóc nam (đầu vuông kiểu Roblox), dải đỏ trên cùng để chữ, giấy đã bạc màu."""
    y, x = np.mgrid[0:h, 0:w]
    im = np.ones((h, w, 3)) * np.array([.64, .58, .44])
    im[y > h * .86] = [.40, .035, .03]
    da, toc, ao = np.array([.58, .37, .19]), np.array([.03, .025, .02]), np.array([.07, .15, .28])
    s = 34
    for i, k in enumerate(("dinh", "moi", "nhon", "cua", "bat", "dua")):
        cx, cy = w * (.27 + .46 * (i % 2)), h * (.70 - .27 * (i // 2))
        dx, dy = x - cx, y - cy
        o = (np.abs(dx) < s * 2) & (dy > -s * 1.85) & (dy < s * 1.95)
        im[o] = im[o] * .5 + np.array([.72, .68, .56]) * .5
        im[(np.abs(dx) < s * 1.6) & (dy > -s * 1.75) & (dy < -s)] = ao
        im[(np.abs(dx) < s) & (np.abs(dy) < s)] = da
        if k == "dinh":
            m = (np.abs(dx) < s) & (dy > s * .6) & (dy < s * 1.5)
        elif k == "moi":
            m = ((np.abs(dx) < s * 1.05) & (dy > s * .5) & (dy < s * 1.2)) | ((dx < -s * .7) & (dx > -s * 1.05) & (dy > 0) & (dy < s))
        elif k == "nhon":
            saw = 1 - np.abs((dx / (s / 2.5)) % 2 - 1)
            m = (np.abs(dx) < s) & (dy > s * .6) & (dy < s * .6 + s * 1.2 * saw)
        elif k == "cua":
            m = (np.abs(dx) < s) & (dy > s * .75) & (dy < s * 1.05)
        elif k == "bat":
            m = (np.abs(dx) < s * 1.12) & (dy > s * .2) & (dy < s * 1.25)
        else:
            m = ((np.abs(dx + s * .15) < s * .75) & (dy > s * .6) & (dy < s * 1.8)) | ((np.abs(dx) < s) & (dy > s * .6) & (dy < s * .8))
        im[m] = toc if k != "cua" else toc * 3
        for ex in (-.35, .35):
            im[(np.abs(dx - ex * s) < 4) & (np.abs(dy - s * .1) < 5)] = toc
        im[(np.abs(dx) < s * .3) & (np.abs(dy + s * .45) < 2)] = toc * 4
    r = np.random.default_rng(2)
    im = im * r.uniform(.93, 1.05, (h, w, 1))
    X, Y = x / w, y / h
    im = im * .86 + np.array([.07, .06, .03]) * (1 - .4 * Y[..., None])
    im *= (1 - .25 * np.exp(-((X - .85) ** 2 + (Y - .2) ** 2) / .03))[..., None]
    return np.clip(im, 0, 1)


def _vl():
    """Vật liệu riêng của hiệu (tạo một lần)."""
    if "da_do" in MAT:
        return
    pbr("da_do", (.30, .022, .018), .34, var=.12, scale=6, coat=.35, bump=.0004, bscale=90)
    pbr("son_xanh", (.03, .09, .20), .55, var=.18, scale=5)
    pbr("chu_vang", (.78, .58, .16), .5)
    pbr("keo", (.50, .26, .04), .25, metal=.7)
    pbr("toc", (.07, .05, .035), .6, var=.15)
    vai("khan_choang", (.04, .10, .24))
    vai("khan_trang", (.62, .62, .58))
    anh_ve("poster_toc", ve_poster_kieu_toc(), nham=.55)


# ---------------------------------------------------------------- đồ đạc
def ghe_cat_toc(loc, yaw=0, ten="ghế cắt tóc"):
    """Ghế cắt tóc cũ: chân bơm thuỷ lực inox, đệm da đỏ, tựa đầu, bàn để chân, cần bơm (mặt ngồi cao .55)."""
    _vl()
    with khoi(ten, loc, yaw):
        lathe("De", [(0, 0), (.27, 0), (.28, .012), (.26, .035), (.07, .05), (0, .05)], "inox", seg=40)
        lathe("Bom", [(0, .05), (.075, .05), (.078, .09), (.07, .12), (.076, .15), (.068, .18), (.074, .21), (.06, .24), (0, .24)], "cao_su", seg=24)
        lathe("Cot", [(0, .24), (.045, .24), (.045, .40), (.12, .42), (.12, .44), (0, .44)], "inox", seg=28)
        box("Khung_dem", (-.25, -.24, .43), (.25, .24, .46), "inox", .01)
        goi("Dem", (.54, .52, .11), "da_do", (0, 0, .50), vuong=4)
        goi("Lung", (.50, .11, .60), "da_do", (0, .255, .86), (-.12, 0, 0), vuong=4)
        goi("Vo_lung", (.46, .05, .46), "nhua_den", (0, .32, .86), (-.12, 0, 0), vuong=4)
        tube("Can_dau", [(0, .33, 1.10), (0, .33, 1.24)], .012, "inox", seg=8)
        goi("Tua_dau", (.26, .09, .13), "da_do", (0, .31, 1.29), vuong=3)
        for s in (-1, 1):
            tube("Khung_tay", [(s * .27, .20, .46), (s * .30, .17, .70), (s * .30, -.16, .70), (s * .27, -.22, .46)], .011, "inox", seg=8)
            goi("Tay_vin", (.08, .40, .05), "da_do", (s * .30, 0, .725), vuong=4)
        tube("Gia_chan", [(-.12, -.20, .44), (-.12, -.36, .22), (.12, -.36, .22), (.12, -.20, .44)], .011, "inox", seg=8)
        box("Ban_chan", (-.18, -.46, .19), (.18, -.30, .215), "inox", .006)
        for i in range(5):
            box("Ranh", (-.16, -.445 + .03 * i, .215), (.16, -.43 + .03 * i, .221), "cao_su", .001)
        tube("Can_bom", [(.06, -.04, .14), (.20, -.16, .10), (.29, -.21, .08)], .009, "inox", seg=8)
        box("Dap_bom", (.26, -.26, .065), (.35, -.17, .085), "cao_su", .004)


def ban_guong_cat_toc(loc, yaw=0, dai=1.8, ten="bàn gương cắt tóc"):
    """Bàn tủ gỗ dài sát tường có mặt đá, ngăn kéo, gương lớn khung gỗ và gờ kệ dưới gương (loc = giữa mép sau, chân tường)."""
    _vl()
    with khoi(ten, loc, yaw):
        w, d = dai / 2, .44
        box("Than", (-w, -d, .08), (w, 0, .78), "go_sang_x", .006)
        box("Chan_de", (-w + .03, -d + .04, 0), (w - .03, -.02, .08), "nhua_den", .004)
        box("Mat", (-w - .02, -d - .03, .78), (w + .02, 0, .815), "da", .006)
        n, bu = 3, (dai - .04) / 3
        for i in range(n):
            x0 = -w + .02 + i * bu
            x1 = x0 + bu - .02
            xm = (x0 + x1) / 2
            box("Keo", (x0, -d - .012, .60), (x1, -d + .002, .75), "go_sang_x", .008)
            box("Canh", (x0, -d - .012, .12), (x1, -d + .002, .57), "go_sang_x", .008)
            box("Tay_keo", (xm - .06, -d - .03, .665), (xm + .06, -d - .012, .68), "inox", .003)
            box("Tay_canh", (x1 - .05, -d - .03, .30), (x1 - .036, -d - .012, .42), "inox", .003)
        gw, z0, z1, r = dai - .2, .98, 1.92, .045
        box("Lung_guong", (-gw / 2, -.008, z0), (gw / 2, 0, z1), "nhua_den", 0)
        tam_guong(gw, z1 - z0, (0, -.016, (z0 + z1) / 2))
        for a, b in (((-gw / 2 - r, z0 - r), (gw / 2 + r, z0)), ((-gw / 2 - r, z1), (gw / 2 + r, z1 + r)),
                     ((-gw / 2 - r, z0), (-gw / 2, z1)), ((gw / 2, z0), (gw / 2 + r, z1))):
            box("Khung_guong", (a[0], -.03, a[1]), (b[0], 0, b[1]), "go_x", .006)
        box("Go_ke", (-gw / 2, -.14, z0 - r - .02), (gw / 2, 0, z0 - r), "nhua_trang", .004)
        for s in (-1, 1):
            box("Do_ke", (s * gw * .4 - .012, -.10, z0 - r - .10), (s * gw * .4 + .012, 0, z0 - r - .02), "inox", .002)


def dung_cu_cat_toc(loc, yaw=0):
    """Dụng cụ trên bàn thợ cắt tóc: tông đơ có dây, lược, kéo, bình xịt nước, chai keo xịt tóc, hộp sáp, lọ phấn rôm, cốc cắm lược, chổi phủi tóc."""
    _vl()
    with khoi("dụng cụ cắt tóc", loc, yaw, chan=False):
        goi("Tong_do", (.05, .15, .036), "nhua_den", (-.36, 0, .018), vuong=4)
        box("Luoi_tong_do", (-.385, -.088, .004), (-.335, -.072, .032), "inox", .002)
        tube("Day_tong_do", [(-.36, .075, .02), (-.33, .13, .008), (-.24, .11, .004), (-.20, .17, .004), (-.10, .19, .004)], .0032, "nhua_den", seg=6)
        box("Luoc", (-.25, -.10, 0), (-.07, -.074, .006), "nhua_den", .002)
        for i in range(2):
            tube("Luoi_keo", [(-.02, -.02 + .012 * i, .004), (.12, -.035 + .03 * i, .004)], [.006, .001], "inox", seg=6)
            ring("Quai_keo", .016, .0035, "nhua_den", (-.045, -.04 + .04 * i, .004))
        lathe("Binh_xit", [(0, 0), (.034, 0), (.036, .02), (.036, .15), (.02, .175), (.013, .18), (0, .18)], "nhua_trang", (.20, .05, 0), seg=24)
        box("Dau_xit", (.19, .025, .18), (.215, .07, .215), "nhua_xanh", .005)
        box("Co_xit", (.195, .02, .155), (.205, .035, .19), "nhua_xanh", .003)
        lathe("Chai_keo", [(0, 0), (.031, 0), (.032, .17), (.024, .19), (.012, .195), (0, .195)], "keo", (.30, .00, 0), seg=24)
        lathe("Nap_keo", [(0, 0), (.026, 0), (.026, .045), (0, .045)], "nhua_do", (.30, .00, .19), seg=20)
        lathe("Hop_sap", [(0, 0), (.042, 0), (.042, .035), (0, .035)], "nhua_xanh", (.42, -.04, 0), seg=24)
        lathe("Lo_phan", [(0, 0), (.03, 0), (.032, .09), (.018, .11), (0, .112)], "nhua_trang", (.40, .09, 0), seg=20)
        lathe("Coc_luoc", [(0, 0), (.04, 0), (.04, .12), (.036, .12), (.036, .006), (0, .006)], "su", (.10, .13, 0), seg=24)
        for i, (dx, a) in enumerate(((-.012, -.12), (.01, .1), (0, .02))):
            box("Luoc_cam", (-.004, -.03, .02), (.004, .03, .21), "nhua_den" if i != 1 else "nhua_do", .002, rot=(a, 0, 0))
        tube("Can_choi", [(.48, .02, .012), (.60, .06, .012)], .010, "go_sang_x", seg=8)
        goi("Long_choi", (.10, .07, .045), "nhua_den", (.66, .08, .022), (0, 0, .32), vuong=3)


def ghe_bang_cho(loc, yaw=0, dai=1.4, ten="ghế băng chờ"):
    """Ghế băng gỗ ba nan có lưng tựa thấp cho khách ngồi chờ (mặt ngồi cao .44)."""
    with khoi(ten, loc, yaw):
        w, d = dai / 2, .36
        for a, b in ((-.18, -.064), (-.056, .056), (.064, .18)):
            box("Nan", (-w, a, .405), (w, b, .44), "go_sang_x", .005)
        for s in (-1, 1):
            x = s * (w - .08)
            box("Chan_truoc", (x - .025, -.165, 0), (x + .025, -.115, .405), "go_sang_z", .004)
            box("Chan_sau", (x - .025, .125, 0), (x + .025, .175, .88), "go_sang_z", .004)
            box("Gian_ngang", (x - .02, -.15, .12), (x + .02, .16, .16), "go_sang_y", .003)
        box("Gian_doc", (-w + .08, -.01, .12), (w - .08, .02, .16), "go_sang_x", .003)
        for z in (.60, .76):
            box("Tua", (-w + .02, .13, z), (w - .02, .17, z + .08), "go_sang_x", .005)


def bang_gia_cat_toc(loc, yaw=0):
    """Bảng giá tôn sơn xanh chữ vàng/trắng treo đinh: cắt tóc, cạo mặt, gội đầu."""
    _vl()
    with khoi("bảng giá cắt tóc", loc, yaw, treo=True, chan=False):
        w, h = .62, .46
        box("Bang", (-w / 2, -.012, -h / 2), (w / 2, 0, h / 2), "son_xanh", .004)
        for a, b in (((-w / 2 + .02, -h / 2 + .02), (w / 2 - .02, -h / 2 + .03)), ((-w / 2 + .02, h / 2 - .03), (w / 2 - .02, h / 2 - .02)),
                     ((-w / 2 + .02, -h / 2 + .02), (-w / 2 + .03, h / 2 - .02)), ((w / 2 - .03, -h / 2 + .02), (w / 2 - .02, h / 2 - .02))):
            box("Vien", (a[0], -.014, a[1]), (b[0], -.011, b[1]), "giay", .001)
        text("Tieu_de", "CẮT TÓC NAM", .056, "chu_vang", (0, -.015, h / 2 - .10), (HP, 0, 0), ext=.001)
        for i, (mon, gia) in enumerate((("Người lớn", "50.000đ"), ("Trẻ em", "40.000đ"), ("Cạo mặt, ráy tai", "20.000đ"), ("Gội đầu", "30.000đ"))):
            z = .055 - .075 * i
            text(f"Mon_{i}", mon, .036, "giay", (-w / 2 + .05, -.015, z), (HP, 0, 0), ext=.0008, align="LEFT")
            text(f"Gia_{i}", gia, .036, "chu_vang", (w / 2 - .05, -.015, z), (HP, 0, 0), ext=.0008, align="RIGHT")
        tube("Day_treo", [(-.2, -.006, h / 2 - .01), (0, -.006, h / 2 + .10), (.2, -.006, h / 2 - .01)], .0015, "sat", seg=5)
        lathe("Dinh", [(0, 0), (.006, 0), (.006, .004), (0, .004)], "sat", (0, -.004, h / 2 + .10), (HP, 0, 0), seg=8)


def poster_kieu_toc(loc, yaw=0, w=.42, h=.56):
    """Áp phích giấy in các kiểu tóc nam dán băng dính lên tường, dải đỏ chữ trắng, góc hơi quăn."""
    _vl()
    with khoi("áp phích kiểu tóc", loc, yaw, treo=True, chan=False):
        tam("Giay", w, h, "poster_toc", (0, -.003, 0))
        text("Chu", "CÁC KIỂU TÓC NAM", .034, "giay", (0, -.005, h * .43 - .012), (HP, 0, 0), ext=.0005)
        for sx, sz in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
            box("Bang_dinh", (sx * w / 2 - .025, -.006, sz * h / 2 - .012), (sx * w / 2 + .025, -.004, sz * h / 2 + .012), "giay", .001,
                rot=(0, sx * sz * .5, 0))
        tam("Goc_quan", .05, .05, "giay", (w / 2 - .02, -.02, -h / 2 + .03), (-.9, .78, 0))


def gia_treo_khan(loc, yaw=0):
    """Thanh gỗ có móc treo tấm khăn choàng cắt tóc xanh to và chiếc khăn trắng sọc xanh (loc = tâm thanh, lưng chạm tường)."""
    _vl()
    with khoi("giá treo khăn", loc, yaw, treo=True):
        box("Thanh", (-.36, -.025, -.04), (.36, 0, .04), "go_x", .006)
        for x in (-.22, .02, .24):
            tube("Moc", [(x, -.02, 0), (x, -.075, -.005), (x, -.085, .03)], .005, "inox", seg=6)
        goi("Khan_choang", (.50, .035, .78), "khan_choang", (-.20, -.075, -.38), (.05, 0, .06), vuong=6)
        goi("Co_choang", (.18, .05, .06), "khan_choang", (-.22, -.08, 0), vuong=3)
        goi("Khan_trang", (.30, .03, .52), "khan_trang", (.22, -.07, -.25), (0, 0, -.04), vuong=7)
        for z in (-.38, -.42):
            box("Soc", (.075, -.088, z), (.365, -.082, z + .02), "vai_xanh", .001)


def cot_den_cat_toc(loc, yaw=0):
    """Cột đèn xoay sọc đỏ xanh trắng của hiệu cắt tóc, gắn tường bằng hai tay đỡ (loc = điểm gắn tường)."""
    with khoi("cột sọc cắt tóc", loc, yaw, treo=True):
        y = -.13
        lathe("Ong", [(0, -.26), (.055, -.26), (.055, .26), (0, .26)], "nhua_trang", (0, y, 0), seg=28)
        for s in (-1, 1):
            lathe("Nap", [(0, 0), (.068, 0), (.066, .02), (.04, .05), (0, .06)], "inox", (0, y, s * .26), (0 if s > 0 else math.pi, 0, 0), seg=28)
            tube("Tay_do", [(0, 0, s * .24), (0, y + .05, s * .24)], .009, "inox", seg=8)
            box("De_tuong", (-.03, -.012, s * .24 - .03), (.03, 0, s * .24 + .03), "inox", .003)
        for k, m in enumerate(("nhua_do", "nhua_xanh")):
            pts = [(.058 * math.cos(6 * math.pi * t + k * math.pi), y + .058 * math.sin(6 * math.pi * t + k * math.pi), -.25 + .5 * t) for t in np.linspace(0, 1, 46)]
            tube("Soc", pts, .011, m, seg=6)


def chong_khan(loc, yaw=0, n=4):
    """Chồng khăn bông gấp vuông, màu so le, trên nóc tủ."""
    _vl()
    with khoi("chồng khăn", loc, yaw):
        for i in range(n):
            goi("Khan", (.30, .24, .055), ("khan_trang", "vai_xanh", "khan_trang", "vai_be")[i % 4], (.008 * (-1) ** i, .006 * i, .028 + .052 * i),
                (0, 0, .06 * (-1) ** i), vuong=5)


def toc_roi(loc, n=160, R=.75, seed=3):
    """Tóc cắt rơi vương trên sàn quanh ghế: sợi ngắn và vài nhúm tóc."""
    _vl()
    r = random.Random(seed)
    with khoi("tóc rơi", loc, chan=False):
        for i in range(n):
            d, a = R * r.random() ** 1.6, r.uniform(0, 2 * math.pi)
            x, y = d * math.cos(a), d * math.sin(a)
            b, L = r.uniform(0, math.pi), r.uniform(.015, .045)
            tube("Soi", [(x, y, .0015), (x + L * math.cos(b), y + L * math.sin(b), .0015)], .0011, "toc", seg=4)
        for i in range(3):
            d, a = R * .6 * r.random(), r.uniform(0, 2 * math.pi)
            goi("Nhum", (r.uniform(.03, .05), r.uniform(.02, .04), .005), "toc", (d * math.cos(a), d * math.sin(a), .004), (0, 0, a), vuong=2)
