"""Đồ đạc nhà Hà Nội ngày nay cho bối cảnh "film". Mỗi hàm đặt MỘT món: loc = (x, y, z) chân món đồ, yaw độ (0 = mặt trước quay về máy quay -Y).

Gọi vat_lieu() một lần (sau bat_dau) để có sẵn mọi vật liệu các món này dùng; muốn đổi màu thì gọi lại pbr/go/vai với cùng tên SAU đó.
"""
from bo_do import *  # noqa: F403
from bo_do import _anh_np, _p  # noqa: F401
import bo_do


def vat_lieu():
    """Tạo bộ vật liệu chung. Tên dùng được: khung sat inox nhom go_x go_y go_z go_sang_x go_sang_z veneer nhua_trang nhua_den nhua_xanh nhua_do
    kinh_den man_hinh su men_xanh dat_nung vang dong giay giay_do vai_be vai_xam vai_do vai_xanh rem chieu la la_dam than_cay hoa_dao cam quyt
    da hanh_lang tran cao_su bong_den tuyp den_do; nồi bát rổ rau: alu black ceramic cobalt bamboo bambood leaf leaf2 stem redpl garlic chili."""
    for n, a in {
        "khung": dict(c=(.045, .15, .13), r=.42, var=.18, scale=9, bump=.0006), "sat": dict(c=(.03, .04, .04), r=.5, metal=.3, var=.3, scale=30, bump=.0004, bscale=120),
        "inox": dict(c=(.62, .62, .62), r=.2, metal=1, var=.05, rvar=.1), "nhom": dict(c=(.10, .10, .105), r=.35, metal=.6, var=.05),
        "nhua_trang": dict(c=(.68, .68, .65), r=.35, var=.04), "nhua_den": dict(c=(.02, .02, .022), r=.4, var=.1), "nhua_xanh": dict(c=(.02, .16, .36), r=.32, var=.08),
        "nhua_do": dict(c=(.55, .022, .014), r=.30, var=.10, scale=3, coat=.2), "kinh_den": dict(c=(.012, .014, .016), r=.05, var=0, rvar=.02, coat=.4),
        "man_hinh": dict(c=(.010, .011, .014), r=.09, var=0, rvar=.03), "su": dict(c=(.74, .74, .70), r=.10, var=.04, coat=.5), "men_xanh": dict(c=(.02, .06, .26), r=.12, coat=.5),
        "dat_nung": dict(c=(.40, .16, .08), r=.8, var=.25, bump=.0015), "vang": dict(c=(.72, .45, .13), r=.28, metal=.9, var=.1), "dong": dict(c=(.42, .22, .09), r=.32, metal=.9, var=.3, scale=14),
        "giay": dict(c=(.72, .68, .58), r=.85, var=.06), "giay_do": dict(c=(.50, .02, .015), r=.6), "la": dict(c=(.09, .24, .035), r=.38, var=.3, scale=9, sss=.1),
        "la_dam": dict(c=(.03, .11, .025), r=.32, var=.3, scale=12, sss=.08), "than_cay": dict(c=(.13, .075, .04), r=.85, var=.35, scale=18, bump=.003, bscale=30),
        "hoa_dao": dict(c=(.80, .22, .32), r=.6, var=.2, scale=40, sss=.2), "cam": dict(c=(.78, .27, .02), r=.42, var=.12, scale=20, bump=.0004, bscale=300, sss=.1),
        "quyt": dict(c=(.70, .36, .03), r=.4, var=.15, scale=18, sss=.1), "hanh_lang": dict(c=(.25, .22, .18), r=.6, var=.2), "tran": dict(c=(.66, .65, .60), r=.9, var=.05, bump=.0006),
        "cao_su": dict(c=(.018, .018, .018), r=.75, var=.15, scale=30), "den_hau": dict(c=(.45, .01, .008), r=.12, coat=.6), "kem": dict(c=(.60, .55, .45), r=.55, var=.08)}.items():
        pbr(n, a.pop("c"), **a)
    pbr("alu", (.72, .72, .70), .30, 1, var=.10, scale=20, rvar=.2, bump=.0003, bscale=25); pbr("black", (.015, .015, .016), .35)
    pbr("ceramic", (.72, .72, .68), .10, var=.04, coat=.5); pbr("cobalt", (.02, .06, .28), .12, coat=.5); pbr("redpl", (.60, .022, .014), .30, var=.10, scale=3, sss=.12, coat=.2)
    pbr("leaf", (.075, .21, .03), .42, var=.25, scale=20, sss=.15); pbr("leaf2", (.12, .30, .045), .42, var=.3, scale=9, sss=.2); pbr("stem", (.20, .36, .10), .45, sss=.2)
    pbr("garlic", (.70, .62, .52), .5, var=.15, scale=30, sss=.25); pbr("chili", (.55, .018, .010), .18, coat=.6)
    weave("bamboo", (.62, .42, .18), (.16, .085, .03), 70, 22); weave("bambood", (.40, .23, .09), (.07, .035, .015), 46, 14)
    for t in "xyz":
        go("go_" + t, (.20, .075, .028), t, .26)  # gỗ gụ/hương sẫm đánh vecni: salon, tủ thờ
        go("go_sang_" + t, (.46, .28, .13), t, .42)  # sồi/tần bì, gỗ công nghiệp nhà mới
    go("veneer", (.34, .19, .09), "x", .34)
    vai("vai_be", (.52, .45, .34)); vai("vai_xam", (.24, .25, .26)); vai("vai_do", (.40, .06, .04)); vai("vai_xanh", (.07, .20, .20)); vai("rem", (.60, .52, .38), soi=190)
    weave("chieu", (.62, .50, .26), (.30, .22, .09), 60, 90)
    da_hat("da")
    emis("bong_den", (1, .72, .42), 26); emis("tuyp", (.90, .96, 1), 9); emis("den_do", (1, .10, .04), 10)


def _tien(r, h, *, day=.004):
    """Biên dạng cốc/chậu rỗng đơn giản."""
    return [(0, 0), (r * .8, 0), (r, h * .15), (r, h), (r - day, h), (r - day, h * .16), (0, .006)]


# ---------------------------------------------------------------- ngồi, nằm
def salon_go(loc, yaw=0, dai=1.75, dem="vai_do", ten="ghế salon gỗ"):
    """Ghế trường kỷ gỗ sẫm kiểu salon gỗ Hà Nội, đệm mỏng, tay vịn cong. dai .65 = ghế đơn; 1.75 = băng dài. Mặt ngồi cao .42."""
    with khoi(ten, loc, yaw):
        w, d = dai / 2, .60
        for s in (-1, 1):
            box("Chan", (s * w - .035, -d / 2, 0), (s * w + .035, -d / 2 + .07, .60), "go_z", .010)
            box("Chan", (s * w - .035, d / 2 - .07, 0), (s * w + .035, d / 2, .98), "go_z", .010)
            tube("Tay_vin", [(s * w, -d / 2 - .05, .585), (s * w, -d / 2 + .02, .625), (s * w, 0, .635), (s * w, d / 2 - .03, .66)], [.030, .036, .032, .028], "go_y", seg=14)
            for k in range(4):
                box("Nan", (s * w - .012, -.17 + .11 * k, .40), (s * w + .012, -.135 + .11 * k, .62), "go_z", .004)
            box("Do", (s * w - .02, -d / 2, .12), (s * w + .02, d / 2, .17), "go_y", .005)
        box("Mat", (-w, -d / 2 + .005, .33), (w, d / 2 - .02, .375), "go_x", .010)
        box("Yem", (-w, -d / 2 + .015, .265), (w, -d / 2 + .04, .33), "go_x", .006)
        box("Lung_tren", (-w, d / 2 - .055, .90), (w, d / 2 - .015, 1.0), "go_x", .016)
        box("Lung_duoi", (-w, d / 2 - .05, .46), (w, d / 2 - .02, .52), "go_x", .006)
        n = max(3, int(dai / .145))
        for i in range(n):
            x = -w + .07 + (dai - .14) * (i + .5) / n
            box("Nan_lung", (x - .024, d / 2 - .045, .51), (x + .024, d / 2 - .025, .91), "go_z", .005)
        dun("Moc", [(-.16, 0), (.16, 0), (.10, .055), (.03, .075), (-.03, .075), (-.10, .055)], "go_x", .035, (0, d / 2 - .035, .99), bevel=.006)
        k = 1 if dai < 1 else 3
        for i in range(k):
            x = -w + .04 + (dai - .08) * (i + .5) / k
            goi("Dem", ((dai - .10) / k - .012, .50, .065), dem, (x, -.025, .402), vuong=7)


def sofa_ni(loc, yaw=0, dai=1.9, mat="vai_xam", goi_mau=("vai_xanh", "vai_be"), ten="sofa nỉ"):
    """Sofa bọc vải kiểu chung cư mới, có gối tựa. dai .85 = ghế đơn. Mặt ngồi cao .43."""
    with khoi(ten, loc, yaw):
        w, k = dai / 2, 1 if dai < 1.1 else 2 if dai < 2 else 3
        for sx in (-1, 1):
            for sy in (-1, 1):
                tube("Chan", [(sx * (w - .09), sy * .30, .12), (sx * (w - .06), sy * .34, 0)], [.022, .013], "go_sang_z", seg=12)
        goi("Than", (dai, .82, .20), mat, (0, 0, .20), vuong=12)
        goi("Lung", (dai - .02, .20, .56), mat, (0, .32, .53), (-.10, 0, 0), vuong=9)
        for s in (-1, 1):
            goi("Tay", (.17, .82, .40), mat, (s * (w - .085), 0, .36), vuong=8)
        g = (dai - .36) / k
        for i in range(k):
            x = -w + .18 + g * (i + .5)
            goi("Dem", (g - .008, .60, .16), mat, (x, -.10, .355), vuong=6)
            goi("Tua", (g - .02, .17, .40), mat, (x, .17, .62), (-.20, 0, 0), vuong=4)
        for s, m in zip((-1, 1), goi_mau or ()):
            goi("Goi", (.40, .13, .40), m, (s * (w - .36), .0, .60), (-.32, s * .22, s * -.12), vuong=3.2)


def ghe_an(loc, yaw=0, mat="go_sang", ten="ghế"):
    """Ghế gỗ có lưng tựa (bàn ăn, bàn học). Mặt ngồi cao .45."""
    with khoi(ten, loc, yaw):
        for sx in (-1, 1):
            box("Chan", (sx * .19 - .017, -.19, 0), (sx * .19 + .017, -.155, .43), mat + "_z", .005)
            tube("Chan_sau", [(sx * .19, .19, 0), (sx * .19, .18, .45), (sx * .185, .24, .92)], [.017, .019, .014], mat + "_z", seg=10)
            box("Giang", (sx * .19 - .01, -.16, .20), (sx * .19 + .01, .18, .225), mat + "_y", .003)
        box("Mat", (-.225, -.215, .43), (.225, .205, .455), mat + "_x", .010)
        for z in (.60, .72, .84):
            box("Tua", (-.185, .195 + (z - .45) * .10, z), (.185, .215 + (z - .45) * .10, z + .055), mat + "_x", .006)


def ghe_nhua(loc, yaw=0, mat="nhua_do", cao=1):
    """Ghế nhựa thấp quán vỉa hè (mặt ngồi .27); cao = số ghế chồng lên nhau."""
    with khoi("ghế nhựa", loc, yaw):
        s = stool((0, 0, 0), 0, mat)
        for i in range(1, cao):
            copy(s, (.004 * i, .003 * i, .045 * i), (0, 0, .03 * (-1) ** i))


def giuong(loc, yaw=0, dai=1.95, rong=1.5, mat="go_sang", ga="vai_xanh"):
    """Giường gỗ + đệm + chăn gối; đầu giường ở phía +Y."""
    with khoi("giường", loc, yaw):
        w, d = rong / 2, dai / 2
        for x in (-w, w - .07):
            for y in (-d, d - .07):
                box("Chan", (x, y, 0), (x + .07, y + .07, .42 if y < 0 else 1.0), mat + "_z", .006)
        box("Thanh", (-w, -d, .20), (w, -d + .04, .36), mat + "_x", .006)
        for x in (-w, w - .04):
            box("Thanh", (x, -d, .20), (x + .04, d, .36), mat + "_y", .006)
        box("Dau", (-w, d - .05, .30), (w, d - .015, .96), mat + "_x", .012)
        goi("Dem", (rong - .08, dai - .10, .22), "vai_be", (0, -.01, .43), vuong=14)
        goi("Chan_bong", (rong + .02, dai * .60, .13), ga, (0, -dai * .17, .53), vuong=7, n=14)
        for s in (-1, 1):
            goi("Goi", (.60, .38, .16), "vai_be", (s * rong * .235, d - .33, .61), (.16, 0, s * .06), vuong=3.4)


# ---------------------------------------------------------------- bàn, tủ
def ban(loc, yaw=0, dai=1.1, rong=.6, cao=.42, mat="go", mat_ban=None, tang_duoi=True, ten="bàn"):
    """Bàn gỗ chữ nhật: cao .42 = bàn trà, .75 = bàn ăn/bàn học. mat_ban="da" cho mặt đá."""
    with khoi(ten, loc, yaw):
        w, d = dai / 2, rong / 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("Chan", (sx * (w - .05) - .03, sy * (d - .05) - .03, 0), (sx * (w - .05) + .03, sy * (d - .05) + .03, cao - .035), mat + "_z", .007)
        box("Mat", (-w, -d, cao - .035), (w, d, cao), mat_ban or mat + "_x", .008)
        for s in (-1, 1):
            box("Yem", (-w + .05, s * (d - .05) - .011, cao - .11), (w - .05, s * (d - .05) + .011, cao - .035), mat + "_x", .003)
            box("Yem", (s * (w - .05) - .011, -d + .05, cao - .11), (s * (w - .05) + .011, d - .05, cao - .035), mat + "_y", .003)
        if tang_duoi and cao < .6:
            for i in range(5):
                y = -d + .09 + (rong - .18) * i / 4
                box("Tang", (-w + .05, y - .035, .12), (w - .05, y + .035, .135), mat + "_x", .003)


def tu_ke(loc, yaw=0, dai=1.6, sau=.40, cao=.50, canh=4, mat="go", ho=1, chan=.09, ten="kệ tivi"):
    """Tủ/kệ có cánh, tay nắm, `ho` khoang hở ở giữa. Dùng cho kệ TV (.50), tủ giày (.95), tủ bếp, tủ thờ (1.15), tủ quần áo (2.1)."""
    with khoi(ten, loc, yaw):
        w, d = dai / 2, sau / 2
        for x in (-w + .03, w - .09):
            for y in (-d + .03, d - .09):
                box("Chan", (x, y, 0), (x + .06, y + .06, chan), mat + "_z", .004)
        X, Z, Y = mat + "_x", mat + "_z", mat + "_y"
        box("Noc", (-w - .012, -d - .012, cao - .03), (w + .012, d, cao), X, .008)
        box("Day", (-w, -d, chan), (w, d, chan + .025), X, .004)
        for x in (-w, w - .02):
            box("Hoi", (x, -d, chan), (x + .02, d, cao - .03), Z, .003)
        box("Hau", (-w, d - .012, chan), (w, d, cao - .03), X, 0)
        c = dai / canh
        gi = [i for i in range(canh) if abs(i - (canh - 1) / 2) < ho / 2]
        for i in range(canh):
            x0, x1 = -w + c * i, -w + c * (i + 1)
            box("Vach", (x0 if i else x0 + .001, -d + .01, chan + .02), (x0 + .018, d - .01, cao - .03), Z, .002)
            if i in gi:
                zz = (chan + cao) / 2
                box("Ngan", (x0, -d + .02, zz), (x1, d - .01, zz + .016), Y, .002)
                continue
            box("Canh", (x0 + .006, -d - .018, chan + .006), (x1 - .006, -d + .002, cao - .036), Z, .004)
            if cao - chan > .3:
                box("Pano", (x0 + .05, -d - .023, chan + .055), (x1 - .05, -d - .010, cao - .085), Z, .007)
            s = x1 - .035 if i % 2 == 0 else x0 + .035
            tube("Nam", [(s, -d - .02, cao * .60), (s, -d - .042, cao * .60 + .01), (s, -d - .042, cao * .60 + .09), (s, -d - .02, cao * .60 + .10)], .005, "vang", seg=8)


def ke_sach(loc, yaw=0, dai=.9, cao=1.8, tang=5, mat="go_sang", seed=1, day=.8):
    """Kệ sách nhiều tầng có sách, đồ lặt vặt. day 0–1 = mức đầy."""
    r = random.Random(seed)
    for i, c in enumerate(((.42, .07, .05), (.06, .16, .28), (.60, .50, .30), (.08, .22, .14), (.55, .30, .08), (.66, .64, .58))):
        if f"bia_{i}" not in MAT:
            pbr(f"bia_{i}", c, .6, var=.1)
    with khoi("kệ sách", loc, yaw):
        w, d = dai / 2, .14
        for x in (-w, w - .022):
            box("Hoi", (x, -d, 0), (x + .022, d, cao), mat + "_z", .003)
        box("Hau", (-w, d - .008, 0), (w, d, cao), mat + "_z", 0)
        b = (cao - .06) / tang
        for i in range(tang + 1):
            box("Ngan", (-w, -d, .04 + b * i - (.02 if i == tang else 0)), (w, d, .06 + b * i - (.02 if i == tang else 0)), mat + "_x", .002)
        for i in range(tang):
            x, z = -w + .03, .061 + b * i
            while x < w - .06:
                if r.random() > day:
                    x += r.uniform(.06, .16)
                    continue
                t, h = r.uniform(.014, .042), r.uniform(.6, .88) * (b - .03)
                ng = r.uniform(-.03, .03)
                box("Sach", (x, -d + .02 + r.uniform(0, .02), z), (x + t, d - .03, z + h), f"bia_{r.randrange(6)}", .0015, (0, 0, ng * .2))
                x += t + .0015


def tu_lanh(loc, yaw=0, cao=1.65, mat="nhom"):
    """Tủ lạnh hai cánh có nam châm, giấy nhớ."""
    with khoi("tủ lạnh", loc, yaw):
        box("Than", (-.30, -.28, .03), (.30, .30, cao), mat, .02)
        z = cao * .66
        for a, b in ((.05, z - .006), (z + .006, cao - .005)):
            box("Canh", (-.298, -.335, a), (.298, -.285, b), mat, .014)
        for a, b in ((z - .42, z - .06), (z + .06, z + .32)):
            tube("Tay", [(-.25, -.335, a), (-.25, -.375, a + .02), (-.25, -.375, b - .02), (-.25, -.335, b)], .009, "inox", seg=8)
        for x, zz, m in ((.05, 1.2, "giay"), (.16, 1.27, "giay_do"), (.02, 1.36, "nhua_xanh")):
            box("Nam_cham", (x, -.340, zz), (x + .07, -.335, zz + .08), m, .001, (0, .08, 0))


# ---------------------------------------------------------------- điện máy
def tivi(loc, yaw=0, inch=50, chan=True, hinh=None):
    """TV phẳng. chan=True: đứng trên kệ (loc = mặt kệ); False: treo tường (loc = tâm màn, lưng chạm tường). hinh = vật liệu anh_ve đang chiếu."""
    w = inch * .0254 * .872
    h = w * 9 / 16
    with khoi("tivi", loc, yaw, treo=not chan):
        z = h / 2 + .06 if chan else 0
        y = 0 if chan else -.05
        box("Vo", (-w / 2, y - .018, z - h / 2), (w / 2, y + .03, z + h / 2), "nhua_den", .006)
        tam("Man", w - .018, h - .022, hinh or "man_hinh", (0, y - .0195, z + .003))
        if chan:
            for s in (-1, 1):
                tube("Chan", [(s * w * .36, -.12, .006), (s * w * .36, 0, .055), (s * w * .36, .12, .006)], .008, "nhua_den", seg=8)


def quat_cay(loc, yaw=0, cao=1.2, mat="nhua_trang", canh="nhua_xanh"):
    """Quạt cây (món không thể thiếu ở nhà Hà Nội)."""
    with khoi("quạt cây", loc, yaw):
        lathe("De", [(0, 0), (.19, 0), (.20, .012), (.18, .03), (.05, .05), (.03, .07), (0, .07)], mat)
        tube("Cot", [(0, 0, .05), (0, 0, cao - .22)], .014, "inox")
        box("Hop_nut", (-.05, -.045, cao * .52), (.05, .035, cao * .52 + .13), mat, .012)
        for i in range(4):
            box("Nut", (-.036 + .019 * i, -.052, cao * .52 + .03), (-.024 + .019 * i, -.044, cao * .52 + .05), canh, .002)
        z, y = cao, -.03
        goi("Mo_to", (.13, .19, .13), mat, (0, .06, z), vuong=3)
        tube("Co", [(0, .03, cao - .24), (0, .05, z - .05)], .022, mat)
        for i in range(3):
            a = i * 2.094
            vs = [(0, 0, .03), (.055, -.018, .06), (.085, -.03, .13), (.055, -.026, .175), (-.03, .012, .175), (-.045, .016, .10), (-.03, .008, .03)]
            obj("Canh_quat", [Euler((0, a, 0)).to_matrix() @ V(q) + V((0, y - .02, z)) for q in vs], [tuple(range(7))], canh, sharp=3)
        lathe("Tam", [(0, 0), (.035, 0), (.03, .02), (0, .026)], canh, (0, y - .035, z), (math.pi / 2, 0, 0), seg=24)
        for yy, k in ((-.10, 1), (.035, -1)):
            for R in (.20, .07) if k > 0 else (.20,):
                ring("Vanh", R, .004 if R > .1 else .0025, "inox", (0, y + (yy if R < .1 else 0), z), (math.pi / 2, 0, 0), 48)
            for i in range(40):
                a = i / 40 * 2 * math.pi
                c, s = math.cos(a), math.sin(a)
                tube("Nan", [(.05 * c, y + yy, z + .05 * s), (.16 * c, y + yy * .85, z + .16 * s), (.20 * c, y, z + .20 * s)], .0013, "inox", seg=5)
        lathe("Logo", [(0, 0), (.05, 0), (.05, .006), (0, .008)], mat, (0, y - .10, z), (math.pi / 2, 0, 0), seg=28)


def quat_tran(loc, day=.35, mat="nhua_trang"):
    """Quạt trần 3 cánh; loc = điểm treo trên trần."""
    with khoi("quạt trần", loc, 20, treo=True):
        lathe("Chup", [(0, 0), (.06, 0), (.05, -.05), (.016, -.07), (0, -.07)], mat)
        tube("Ty", [(0, 0, 0), (0, 0, -day)], .010, mat)
        lathe("Bau", [(0, .05), (.09, .04), (.13, 0), (.12, -.05), (.05, -.08), (0, -.085)], mat, (0, 0, -day))
        for i in range(3):
            box("Canh", (.10, -.065, -.004), (.66, .065, .004), mat, .003).matrix_basis = Matrix.Translation((0, 0, -day - .01)) @ Matrix.Rotation(i * 2.094, 4, "Z") @ Matrix.Translation((.38, 0, 0)) @ Matrix.Rotation(.18, 4, "X")


def dieu_hoa(loc, yaw=0, rong=.82):
    """Cục lạnh điều hoà treo tường; loc = giữa cạnh sau (chạm tường), cao độ đáy."""
    with khoi("điều hoà", loc, yaw, treo=True):
        w = rong / 2
        pts = [(0, .02), (0, .285), (-.12, .285), (-.195, .25), (-.205, .10), (-.17, .03), (-.10, 0), (-.02, 0)]
        vs = [(s * w, y, z) for s in (-1, 1) for y, z in pts]
        n = len(pts)
        obj("Vo", vs, [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)][::1], "nhua_trang", bevel=.012)
        box("Khe", (-w + .05, -.192, .028), (w - .05, -.10, .040), "nhua_den", .002, (.35, 0, 0))
        box("Canh_gio", (-w + .05, -.206, .045), (w - .05, -.198, .085), "nhua_trang", .003, (.25, 0, 0))
        box("Den_bao", (w - .10, -.2075, .13), (w - .06, -.2035, .14), "nhua_xanh", .001)


def cay_nuoc(loc, yaw=0):
    """Cây nước nóng lạnh có bình 20 lít úp ngược."""
    with khoi("cây nước", loc, yaw):
        box("Than", (-.155, -.15, .02), (.155, .15, .96), "nhua_trang", .018)
        box("Hoc", (-.12, -.156, .60), (.12, -.146, .80), "nhua_den", .006)
        for s, m in ((-1, "nhua_do"), (1, "nhua_xanh")):
            box("Voi", (s * .05 - .014, -.185, .755), (s * .05 + .014, -.15, .785), m, .004)
        lathe("Binh", [(0, .0), (.03, 0), (.035, .05), (.125, .11), (.135, .13), (.130, .17), (.135, .21), (.130, .25), (.135, .30), (.13, .36), (.10, .385), (0, .38)], "nhua_xanh", (0, 0, .95))


def o_dien(loc, yaw=0, n=3):
    """Mặt công tắc/ổ cắm trên tường; loc = tâm, lưng chạm tường."""
    with khoi("ổ điện", loc, yaw, treo=True, chan=False):
        box("Mat", (-.06, -.009, -.037), (.06, 0, .037), "nhua_trang", .003)
        for i in range(n):
            x = -.04 + .08 * (i + .5) / n
            box("Phim", (x - .010, -.013, -.016), (x + .010, -.008, .016), "nhua_trang", .002)


def bo_wifi(loc, yaw=0):
    """Cục phát wifi có râu, đặt trên kệ/nóc tủ."""
    with khoi("wifi", loc, yaw, chan=False):
        box("Hop", (-.09, -.06, 0), (.09, .06, .028), "nhua_trang", .008)
        for s in (-1, 1):
            tube("Rau", [(s * .08, .055, .015), (s * .085, .06, .19)], [.006, .005], "nhua_trang", seg=8)


# ---------------------------------------------------------------- treo tường, thờ cúng
def tranh(loc, yaw=0, w=.9, h=.6, hinh="giay", khung="vang", rong=.035):
    """Tranh/ảnh treo tường có khung; loc = tâm, lưng chạm tường; hinh = vật liệu anh_ve(...)."""
    with khoi("tranh", loc, yaw, treo=True, chan=False):
        for a, b in (((-w / 2 - rong, -h / 2 - rong), (w / 2 + rong, -h / 2)), ((-w / 2 - rong, h / 2), (w / 2 + rong, h / 2 + rong)),
                     ((-w / 2 - rong, -h / 2), (-w / 2, h / 2)), ((w / 2, -h / 2), (w / 2 + rong, h / 2))):
            box("Khung", (a[0], -.028, a[1]), (b[0], 0, b[1]), khung, .006)
        tam("Hinh", w, h, hinh, (0, -.012, 0))


def dong_ho(loc, yaw=0, R=.15, gio=(10, 9), khung="go_x"):
    """Đồng hồ treo tường tròn; gio = (giờ, phút)."""
    with khoi("đồng hồ", loc, yaw, treo=True, chan=False):
        x90 = (math.pi / 2, 0, 0)
        lathe("Mat", [(0, 0), (R, 0), (R, .018), (R * .9, .018), (0, .017)], "giay", (0, 0, 0), x90)
        ring("Vanh", R, .013, khung, (0, -.014, 0), x90, 56)
        for i in range(12):
            a = i * math.pi / 6
            box("Vach", (-.003, -.0195, R * .74), (.003, -.0175, R * .85), "nhua_den", 0).matrix_basis = Matrix.Rotation(a, 4, "Y") @ Matrix.Translation((0, -.0185, R * .8))
        for a, l, r_ in (((gio[0] + gio[1] / 60) * math.pi / 6, .5, .005), (gio[1] * math.pi / 30, .74, .0035)):
            tube("Kim", [(0, -.021, 0), (R * l * math.sin(a), -.021, R * l * math.cos(a))], r_, "nhua_den", seg=6)


def lich_bloc(loc, yaw=0, ngay="24", thang="THÁNG MƯỜI HAI"):
    """Lịch bloc treo tường đỏ–vàng; loc = tâm, lưng chạm tường."""
    with khoi("lịch bloc", loc, yaw, treo=True, chan=False):
        hp = math.pi / 2
        box("Bia", (-.14, -.010, -.24), (.14, 0, .24), "giay_do", .002)
        box("Bloc", (-.09, -.038, -.20), (.09, -.010, .02), "giay", .001)
        text("Ngay", ngay, .12, "giay_do", (0, -.039, -.13), (hp, 0, 0))
        text("Thang", thang, .015, "giay_do", (0, -.039, -.02), (hp, 0, 0))
        text("Loc", "PHÚC", .075, "vang", (0, -.0105, .10), (hp, 0, 0))


def ban_tho(loc, yaw=0, dai=.95, treo=True):
    """Bàn thờ gia tiên: bát hương, hai lọ hoa, đèn đỏ, chén nước, mâm quả. treo=True: loc = giữa cạnh sau ở cao độ mặt bàn (thường 1.75–1.9)."""
    with khoi("bàn thờ", loc, yaw, treo=treo):
        w, d = dai / 2, .42
        box("Mat", (-w, -d, -.035), (w, 0, 0), "go_x", .006)
        box("Diem", (-w + .02, -d + .01, -.10), (w - .02, -d + .03, -.035), "go_x", .004)
        for s in (-1, 1):
            dun("Con_son", [(-.0, -.30), (.03, -.30), (.36, -.06), (.36, -.035), (0, -.035)], "go_x", .035, (s * (w - .08), 0, 0), (0, 0, -math.pi / 2), .004)
        lathe("Bat_huong", [(0, 0), (.045, 0), (.05, .012), (.075, .05), (.085, .10), (.078, .10), (.07, .08), (0, .08)], "su", (0, -.17, 0))
        ring("Vien", .0835, .003, "men_xanh", (0, -.17, .093))
        for i in range(7):
            tube("Huong", [(rnd.gauss(0, .022), -.17 + rnd.gauss(0, .02), .08), (rnd.gauss(0, .035), -.17 + rnd.gauss(0, .03), .27)], .0014, "giay_do", seg=5)
        for s in (-1, 1):
            x = s * w * .72
            lathe("Lo_hoa", [(0, 0), (.035, 0), (.05, .05), (.055, .10), (.025, .17), (.035, .20), (.03, .20), (.02, .17), (0, .16)], "su", (x, -.15, 0))
            for i in range(9):
                a, l = rnd.uniform(0, 6.28), rnd.uniform(.12, .22)
                p = V((x + .07 * math.cos(a), -.15 + .06 * math.sin(a), .19 + l))
                tube("Cuong", [(x, -.15, .18), p], .002, "la_dam", seg=5)
                goi("Hoa", (.045, .045, .032), ("cam", "hoa_dao", "vang")[i % 3] if i % 3 < 2 else "quyt", p, vuong=2, n=5)
            lathe("Den", [(0, 0), (.022, 0), (.010, .02), (.010, .06), (.02, .075), (.014, .11), (0, .13)], "vang", (s * w * .38, -.20, 0), seg=24)
            lathe("Lua", [(0, 0), (.009, .008), (.006, .026), (0, .036)], "den_do", (s * w * .38, -.20, .128), seg=14)
            lathe("Chen", _tien(.022, .035, day=.002), "su", (s * .06, -.31, 0), seg=24)
        mam_qua((0, -.045 - .02, 0), .8)


def mam_qua(loc, s=1.0):
    """Đĩa quả: cam, quýt, chuối (đặt trên bàn thờ, bàn trà)."""
    x, y, z = loc
    lathe("Dia", [(0, .02), (.05, .02), (.05, 0), (.06, 0), (.07, .022), (.12, .04), (.12, .044), (.07, .027), (0, .026)], "su", loc, sc=s)
    for i, (a, r, h, m) in enumerate(((0, .055, .055, "cam"), (1.6, .055, .055, "quyt"), (3.1, .055, .055, "cam"), (4.7, .055, .055, "quyt"), (.8, .02, .115, "cam"))):
        goi("Qua", (.066 * s, .066 * s, .060 * s), m, (x + r * s * math.cos(a), y + r * s * math.sin(a), z + h * s), vuong=2.05, n=7)
        tube("Cuong", [(x + r * s * math.cos(a), y + r * s * math.sin(a), z + (h + .028) * s), (x + r * s * math.cos(a) + .004, y + r * s * math.sin(a), z + (h + .040) * s)], .002, "la_dam", seg=5)


# ---------------------------------------------------------------- trên bàn, dưới sàn
def bo_am_chen(loc, yaw=0, mat="su"):
    """Khay trà: ấm, 4 chén, đĩa kẹo lạc; loc = mặt bàn."""
    with khoi("bộ ấm chén", loc, yaw):
        box("Khay", (-.20, -.13, 0), (.20, .13, .010), "go_x", .004)
        for a, b in (((-.20, -.13), (.20, -.118)), ((-.20, .118), (.20, .13)), ((-.20, -.13), (-.188, .13)), ((.188, -.13), (.20, .13))):
            box("Vien", (a[0], a[1], .008), (b[0], b[1], .028), "go_x", .003)
        z = .0105
        lathe("Am", [(0, 0), (.035, 0), (.055, .02), (.062, .045), (.052, .072), (.028, .084), (.028, .088), (0, .088)], mat, (-.08, .03, z))
        lathe("Nap", [(.027, 0), (.018, .010), (.005, .013), (.008, .022), (0, .026)], mat, (-.08, .03, z + .087), seg=28)
        tube("Voi", [(-.025, .03, z + .035), (.0, .03, z + .05), (.015, .03, z + .083)], [.013, .009, .006], mat, seg=12)
        tube("Quai", [(-.128, .03, z + .068), (-.165, .03, z + .066), (-.168, .03, z + .035), (-.136, .03, z + .024)], .005, mat, seg=10)
        ring("Vien_am", .0615, .0014, "men_xanh", (-.08, .03, z + .05))
        for x, y in ((.06, .06), (.13, .055), (.07, -.02), (.14, -.03)):
            lathe("Chen", [(0, .003), (.012, .003), (.013, 0), (.016, 0), (.017, .005), (.027, .022), (.029, .036), (.027, .036), (.024, .021), (.012, .008), (0, .007)], mat, (x, y, z), seg=30)
            lathe("Tra", [(0, 0), (.0255, 0)], "dong", (x, y, z + .028), seg=24)
        for i in range(5):
            box("Keo_lac", (-.10 + .028 * i, -.10, z), (-.078 + .028 * i, -.055, z + .012), "quyt", .002, (0, 0, .12 * (-1) ** i))


def cay_la(loc, cao=1.1, kieu="ban_to", chau="su", seed=2):
    """Cây cảnh trong chậu: "ban_to" (bàng Singapore lá to), "luoi_ho", "kim_tien" (lá nhỏ, thân cong), "trau_ba" (rủ, để trên nóc tủ/treo)."""
    r = random.Random(seed)
    with khoi("chậu cây", loc, r.uniform(0, 360)):
        R = .15 if kieu != "trau_ba" else .08
        H = R * 1.7
        lathe("Chau", [(0, 0), (R * .72, 0), (R * .78, .01), (R, H * .9), (R * 1.03, H * .92), (R * 1.03, H), (R * .92, H), (R * .9, H * .86), (0, H * .86)], chau, seg=48)
        lathe("Dat", [(0, .004), (R * .6, .003), (R * .9, 0)], "than_cay", (0, 0, H * .87), seg=24)
        vs, fs = [], []

        def la(p, d, L, W, cong):
            d = d.normalized()
            n0, up = 7, V((0, 0, 1))
            s = d.cross(up).normalized() if abs(d.z) < .98 else V((1, 0, 0))
            o = len(vs)
            q = p.copy()
            for i in range(n0):
                t = i / (n0 - 1)
                w = W * math.sin(math.pi * min(1, t ** .8 * .95 + .04)) ** .8
                nn = s.cross(d).normalized()
                vs.extend([q - s * w + nn * w * .3, q.copy(), q + s * w + nn * w * .3])
                q = q + d * L / (n0 - 1)
                d = (d + V((0, 0, -cong / n0))).normalized()
            for i in range(n0 - 1):
                a = o + i * 3
                fs.extend([(a, a + 3, a + 4, a + 1), (a + 1, a + 4, a + 5, a + 2)])
        if kieu == "luoi_ho":
            for i in range(17):
                a = r.uniform(0, 6.28)
                p = V((math.cos(a), math.sin(a), 0)) * r.uniform(0, R * .6)
                la(V((p.x, p.y, H * .85)), V((p.x * 1.6 + r.uniform(-.06, .06), p.y * 1.6, 1)), (cao - H) * r.uniform(.55, 1), .032, .1)
        elif kieu == "ban_to":
            tube("Than", [(0, 0, H * .8), (.02, .01, cao * .5), (-.01, .02, cao * .86)], [.018, .014, .008], "than_cay")
            for i in range(24):
                t = .38 + .60 * i / 23
                a = i * 2.4 + r.uniform(-.3, .3)
                la(V((.01, .015, cao * t)), V((math.cos(a), math.sin(a), r.uniform(.25, .9) + t * .5)), r.uniform(.22, .32), r.uniform(.07, .10), 1.3)
        else:
            n = 9 if kieu == "kim_tien" else 12
            for i in range(n):
                a = i * 2.4 + r.uniform(-.2, .2)
                ra = V((math.cos(a), math.sin(a), 0))
                L = cao - H if kieu == "kim_tien" else cao
                ps = [V((0, 0, H * .85)) + ra * .03 + (ra * (.10 + .42 * t * t) * L * r.uniform(.8, 1.1) + V((0, 0, L * (t - .22 * t * t) if kieu == "kim_tien" else .10 * math.sin(3 * t) - L * .9 * t * t)))
                      for t in (0, .25, .5, .75, 1)]
                tube("Canh", ps, .005 if kieu == "kim_tien" else .003, "la_dam", seg=6)
                m = 13
                for k in range(2, m):
                    f = k / m * 4
                    j = min(3, int(f))
                    p = ps[j].lerp(ps[j + 1], f - j)
                    side = ra.cross(V((0, 0, 1))) * (1 if k % 2 else -1)
                    la(p, side + ra * .5 + V((0, 0, .35 if kieu == "kim_tien" else -.3)), .085, .026, .5)
        obj("La", vs, fs, "la" if kieu in ("ban_to", "trau_ba") else "la_dam", sharp=3)


def canh_dao(loc, cao=1.5, seed=4, chau="men_xanh"):
    """Cành đào Tết trong lọ (chỉ dùng khi chuyện vào dịp Tết)."""
    r = random.Random(seed)
    with khoi("cành đào", loc):
        lathe("Lo", [(0, 0), (.10, 0), (.15, .12), (.14, .26), (.07, .36), (.09, .42), (.08, .42), (.06, .36), (0, .34)], chau, seg=56)
        ng = []

        def canh(p, d, L, R, sau):
            ps, q = [p], p
            for _ in range(5):
                d = (d + V((r.gauss(0, .22), r.gauss(0, .22), r.gauss(.03, .1)))).normalized()
                q = q + d * L / 5
                ps.append(q)
            tube("Canh", ps, [R * (1 - .13 * i) for i in range(6)], "than_cay", seg=7)
            ng.extend(ps[2:] if sau else ps[4:])
            if sau < 3:
                for _ in range(4 if sau == 0 else 3):
                    k = r.randrange(1, 6)
                    canh(ps[k], (d + V((r.uniform(-1.1, 1.1), r.uniform(-1.0, 1.0), r.uniform(-.1, .7)))).normalized(), L * r.uniform(.42, .62), R * .5, sau + 1)
        canh(V((0, 0, .30)), V((.08, 0, 1)), (cao - .3) * .8, .016, 0)
        vs, fs = [], []
        for p in ng:
            for _ in range(2):
                c = p + V((r.gauss(0, .018), r.gauss(0, .018), r.gauss(0, .018)))
                M = Euler((r.uniform(-1.3, 1.3), r.uniform(-1.3, 1.3), r.uniform(0, 6))).to_matrix()
                for k in range(5):
                    a, o = k * 1.2566, len(vs)
                    vs += [c + M @ V(v) for v in ((0, 0, 0), (.011 * math.cos(a - .5), .011 * math.sin(a - .5), .004), (.018 * math.cos(a), .018 * math.sin(a), .007), (.011 * math.cos(a + .5), .011 * math.sin(a + .5), .004))]
                    fs.append((o, o + 1, o + 2, o + 3))
        obj("Hoa", vs, fs, "hoa_dao", sharp=3)


def dep(loc, yaw=0, mat="nhua_xanh"):
    """Đôi dép tổ ong/dép lê bỏ ở cửa."""
    with khoi("dép", loc, yaw, chan=False):
        for s in (-1, 1):
            goi("De", (.095, .25, .024), mat, (s * .06, .02 * s, .013), (0, 0, s * .08), vuong=3.4)
            tube("Quai", [(s * .06 - .042, -.03, .02), (s * .06 - .03, -.04, .055), (s * .06, -.045, .066), (s * .06 + .03, -.04, .055), (s * .06 + .042, -.03, .02)], .011, mat, seg=8)


def tham(loc, yaw=0, dai=1.9, rong=1.25, mat="vai_do", vien="vai_be"):
    """Thảm vải trải sàn, có viền."""
    with khoi("thảm", loc, yaw, chan=False):
        box("Tham", (-dai / 2, -rong / 2, .001), (dai / 2, rong / 2, .012), vien, .004)
        box("Long", (-dai / 2 + .07, -rong / 2 + .07, .010), (dai / 2 - .07, rong / 2 - .07, .0145), mat, .002)


def non_bao_hiem(loc, yaw=0, mat="nhua_do"):
    """Mũ bảo hiểm nửa đầu."""
    with khoi("mũ bảo hiểm", loc, yaw, chan=False):
        lathe("Mu", [(0, .15), (.06, .143), (.105, .11), (.128, .06), (.13, .01), (.124, .006), (.12, .06), (.10, .10), (0, .135)], mat, sc=(.95, 1.1, 1))
        dun("Luoi", [(-.10, 0), (.10, 0), (.07, .012), (-.07, .012)], "nhua_den", .06, (0, -.145, .022), (.25, 0, 0))


def xe_may(loc, yaw=90, mat="nhua_do", yen="nhua_den"):
    """Xe máy số để trong nhà/vỉa hè (đầu xe quay về -Y khi yaw=0; yaw=90 để thấy ngang thân). Dài 1.9, cao 1.05."""
    with khoi("xe máy", loc, yaw):
        for y in (-.62, .62):
            q = (0, math.pi / 2, 0)
            ring("Lop", .245, .038, "cao_su", (0, y, .283), q, 56)
            ring("Vanh", .205, .014, "inox", (0, y, .283), q, 48)
            lathe("May_o", [(0, -.05), (.05, -.05), (.055, -.03), (.055, .03), (.05, .05), (0, .05)], "inox", (0, y, .283), q, seg=24)
            for i in range(16):
                a = i * math.pi / 8
                tube("Nan_hoa", [(.02 * (-1) ** i, y + .05 * math.cos(a), .283 + .05 * math.sin(a)), (0, y + .2 * math.cos(a + .3), .283 + .2 * math.sin(a + .3))], .0018, "inox", seg=5)
        S = lambda n, k, l, m, rot=(0, 0, 0), v=4: goi(n, k, m, l, rot, v)  # noqa: E731
        for s in (-1, 1):
            tube("Phuoc", [(s * .075, -.62, .283), (s * .075, -.52, .62)], .019, "inox")
            tube("Giam_xoc", [(s * .13, .60, .30), (s * .12, .50, .60)], .022, "vang")
            tube("Gap", [(s * .10, .62, .283), (s * .10, .10, .30)], .018, "nhua_den")
            tube("Guong", [(s * .20, -.40, 1.0), (s * .27, -.42, 1.12), (s * .30, -.42, 1.17)], .006, "nhua_den", seg=8)
            S("Mat_guong", (.12, .022, .075), (s * .31, -.42, 1.20), "nhua_den", v=3)
            tube("Tay_lai", [(0, -.42, .93), (s * .20, -.38, .98), (s * .34, -.32, .96)], .013, "inox")
            tube("Tay_nam", [(s * .24, -.365, .975), (s * .35, -.315, .957)], .019, "nhua_den")
            tube("De_chan", [(s * .08, .02, .27), (s * .22, .02, .265)], .016, "nhua_den")
            S("Op_suon", (.05, .62, .20), (s * .115, .33, .60), mat, (-.10, 0, 0), 5)
            S("Yem", (.10, .10, .56), (s * .175, -.40, .58), mat, (.18, s * .10, s * .35), 4)
            S("Xi_nhan", (.075, .06, .045), (s * .13, -.545, .80), "quyt", v=3)
        S("Chan_bun", (.12, .36, .13), (0, -.62, .53), mat, (-.12, 0, 0), 4)
        S("Chan_bun_sau", (.12, .30, .10), (0, .70, .53), "nhua_den", (.35, 0, 0), 4)
        S("Dau", (.26, .20, .20), (0, -.46, .90), mat, (.25, 0, 0), 3.2)
        S("Den_pha", (.16, .09, .11), (0, -.56, .885), "su", (.25, 0, 0), 3)
        S("Mat_yem", (.26, .08, .50), (0, -.42, .64), mat, (.18, 0, 0), 5)
        S("Than", (.15, .62, .16), (0, .0, .46), mat, (.18, 0, 0), 5)
        S("May", (.20, .32, .20), (0, .02, .32), "inox", (.0, 0, 0), 5)
        S("Yen", (.25, .74, .11), (0, .30, .765), yen, (.05, 0, 0), 4.5)
        S("Duoi", (.20, .26, .13), (0, .70, .70), mat, (.28, 0, 0), 4)
        S("Den_hau", (.15, .05, .07), (0, .835, .715), "den_hau", (.3, 0, 0), 3)
        tube("Tay_dat", [(.10, .50, .77), (.115, .72, .80), (0, .80, .815), (-.115, .72, .80), (-.10, .50, .77)], .012, "inox")
        tube("Ong_xa", [(.10, -.05, .24), (.12, .20, .20), (.14, .40, .24), (.145, .78, .33)], [.018, .02, .036, .036], "inox", seg=16)
        tube("Chan_chong", [(-.09, .10, .24), (-.20, .16, .012)], .011, "nhua_den")
        box("Bien_so", (-.07, .865, .52), (.07, .872, .62), "giay", .002, (.2, 0, 0))


# ---------------------------------------------------------------- tranh vẽ sẵn (dùng với anh_ve)
def _luoi(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return (x + .5) / w, (y + .5) / h


def ve_ho_guom(w=768, h=512):
    """Mảng ảnh: Hồ Gươm, Tháp Rùa lúc hoàng hôn → anh_ve("tranh_ho", ve_ho_guom())."""
    x, y = _luoi(w, h)
    r = np.random.default_rng(3)
    ho = .40
    tr = np.clip((y - ho) / .6, 0, 1)[..., None]
    im = (1 - tr) * np.array([.72, .34, .13]) + tr * np.array([.16, .22, .34])
    im += np.exp(-((x - .68) ** 2 + (y - .52) ** 2) / .008)[..., None] * np.array([.5, .28, .08])
    cay = ho + .06 + .05 * np.interp(x, np.linspace(0, 1, 40), r.random(40)) + .02 * np.interp(x, np.linspace(0, 1, 160), r.random(160))
    im = np.where(((y > ho) & (y < cay))[..., None], np.array([.045, .075, .06]), im)
    thap = np.zeros_like(x, bool)
    for cx, a, b, ww in ((.40, ho - .005, ho + .03, .085), (.40, ho + .03, ho + .11, .055), (.40, ho + .11, ho + .17, .042), (.40, ho + .17, ho + .215, .026)):
        thap |= (np.abs(x - cx) < ww) & (y > a) & (y < b)
        thap |= (np.abs(x - cx) < ww * 1.12) & (y > b - .008) & (y < b + .002)
    thap |= (np.abs(x - .40) < (.255 + ho - y) * .55) & (y > ho + .215) & (y < ho + .255)
    im = np.where(thap[..., None], np.array([.20, .15, .10]), im)
    for z0, n, ww in ((ho + .045, 3, .05), (ho + .125, 3, .036)):
        for i in range(n):
            cx = .40 + (i - 1) * ww * .62
            im = np.where(((np.abs(x - cx) < .0085) & (y > z0) & (y < z0 + .038))[..., None], np.array([.03, .03, .03]), im)
    lat = np.clip(((2 * ho - y) * h).astype(int), 0, h - 1)
    ix = np.clip(((x + .004 * np.sin(y * 260 + np.sin(x * 30) * 2)) * w).astype(int), 0, w - 1)
    im = np.where((y < ho)[..., None], im[lat, ix] * .72 + np.array([.01, .02, .03]), im)
    lieu = (x > .80) & (y > .35) & (np.sin(x * 420 + y * 9) > .1) & (y > .95 - (1 - x) * 1.6 - .35 * np.abs(np.sin(x * 37)))
    im = np.where(lieu[..., None], np.array([.03, .055, .02]), im)
    return np.clip(im * (.93 + .1 * r.random((h, w, 1))), 0, 1)


def ve_pho_co(w=512, h=640):
    """Mảng ảnh: phố cổ Hà Nội mái ngói xiêu, kiểu tranh sơn dầu mảng màu."""
    x, y = _luoi(w, h)
    r = np.random.default_rng(8)
    im = np.ones((h, w, 3)) * np.array([.55, .52, .44]) - .12 * y[..., None]
    for tang, (n, base) in enumerate(((5, .62), (4, .44), (3, .22))):
        for i in range(n):
            a, b = i / n + r.uniform(-.03, .03), (i + 1) / n + r.uniform(-.02, .03)
            t = base + r.uniform(-.05, .09)
            c = np.array([(.55, .36, .12), (.50, .43, .30), (.42, .25, .16), (.34, .38, .32)][r.integers(4)]) * r.uniform(.75, 1.1)
            im = np.where(((x > a) & (x < b) & (y < t))[..., None], c * (.75 + .5 * y[..., None]), im)
            mai = (x > a - .02) & (x < b + .02) & (y > t) & (y < t + .07 * (1 - np.abs((x - (a + b) / 2) / (b - a)) * 1.1))
            im = np.where(mai[..., None], np.array([.30, .10, .05]) * (.8 + .4 * (np.sin(x * 260) > 0))[..., None], im)
            for k in range(2):
                cx = a + (b - a) * (.3 + .4 * k)
                im = np.where(((np.abs(x - cx) < .022) & (y > t - .12) & (y < t - .04))[..., None], np.array([.05, .08, .07]), im)
    im = np.where((y < .10)[..., None], np.array([.20, .18, .16]) + .1 * np.sin(x * 50)[..., None] * .2, im)
    n = r.random((h // 6 + 1, w // 14 + 1))
    return np.clip(im * (.82 + .3 * np.kron(n, np.ones((6, 14)))[:h, :w, None]), 0, 1)


def ve_tv(w=640, h=360):
    """Mảng ảnh: chương trình dự báo thời tiết trên TV (không logo, không tên đài)."""
    x, y = _luoi(w, h)
    im = np.ones((h, w, 3)) * np.array([.03, .12, .32]) + .16 * y[..., None] * np.array([.3, .7, 1])
    vn = np.abs(x - (.66 + .05 * np.sin(y * 7 + .6))) < (.035 + .05 * (y > .72) + .018 * np.sin(y * 17))
    im = np.where((vn & (y > .10) & (y < .92))[..., None], np.array([.20, .50, .16]), im)
    im = np.where((np.hypot((x - .24) * 16 / 9, y - .62) < .13)[..., None], np.array([.95, .62, .08]), im)
    im = np.where(((y < .13) & (y > .04))[..., None], np.array([.75, .10, .05]), im)
    return im
