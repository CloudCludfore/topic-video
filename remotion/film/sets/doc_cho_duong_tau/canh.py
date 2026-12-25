"""Dốc chợ ven đê Hà Nội buổi chiều: dốc từ mặt đê xuống phố chợ, sạp cam, hàng nón, cửa hàng kính nhôm, xe ôm, cuối dốc là đường tàu cắt ngang. NGOÀI TRỜI."""
import math
import random

import bo_do
from bo_do import *  # noqa: F403
from ha_noi import *  # noqa: F403
from ngo_pho import *  # noqa: F403
from kho_do import *  # noqa: F403
from ngo_pho import _chop, _dam_la, _hop_gop
from mathutils import Vector as V


# ================================================================ đồ tự dựng
def _cam_dong(x0, x1, y0, y1, z, lop=3, b=.088, seed=1, ten="Cam"):
    """Đống cam xếp tầng trên mặt phẳng z (dùng trong các món đồ bán hoa quả)."""
    r = random.Random(seed)
    for k in range(lop):
        a0, a1, c0, c1 = x0 + k * b * .5, x1 - k * b * .5, y0 + k * b * .5, y1 - k * b * .5
        nx, ny = max(1, int((a1 - a0) / b)), max(1, int((c1 - c0) / b))
        for i in range(nx):
            for j in range(ny):
                p = (a0 + (i + .5) * (a1 - a0) / nx + r.uniform(-.008, .008), c0 + (j + .5) * (c1 - c0) / ny + r.uniform(-.008, .008), z + .040 + k * .068)
                s = r.uniform(.92, 1.06)
                goi(ten, (.084 * s, .084 * s, .078 * s), "quyt" if r.random() < .22 else "cam", p, (0, 0, r.uniform(0, 3)), vuong=2, n=3)


def xe_day_hoa_qua(loc, yaw=0, seed=1, bat=True):
    """Xe đẩy bán hoa quả: sàn ván gỗ có thành, hai bánh xe đạp, hai bánh xoay trước, tay đẩy, cần phanh đỏ, chất đầy cam; bat=True: tấm bạt xanh phủ nửa sau, bat=False: nửa sau là ổ khăn trống (bạt dựng riêng bằng bat_xe_day)."""
    if "bat_xe" not in MAT:
        pbr("bat_xe", (.03, .17, .36), r=.7, var=.25, scale=4, bump=.002, bscale=30)
    with khoi("xe đẩy hoa quả", loc, yaw):
        Z = .58
        for x in (-.42, .42):
            tube("Khung_doc", [(x, -.78, Z - .03), (x, .78, Z - .03)], .016, "sat", seg=8)
        for y in (-.72, -.05, .72):
            tube("Khung_ngang", [(-.42, y, Z - .03), (.42, y, Z - .03)], .014, "sat", seg=8)
        for i in range(6):
            a = -.444 + i * .148
            box("Van_san", (a + .004, -.80, Z - .012), (a + .144, .80, Z + .012), "go_y", .003)
        box("Thanh_trai", (-.462, -.80, Z + .012), (-.438, .80, Z + .15), "go_y", .004)
        box("Thanh_phai", (.438, -.80, Z + .012), (.462, .80, Z + .15), "go_y", .004)
        box("Thanh_dau", (-.462, -.824, Z + .012), (.462, -.800, Z + .15), "go_x", .004)
        box("Thanh_cuoi", (-.462, .800, Z + .012), (.462, .824, Z + .12), "go_x", .004)
        for x in (-.47, .47):  # nẹp sắt góc
            for y in (-.81, .81):
                box("Nep_goc", (x - .018, y - .018, Z + .02), (x + .018, y + .018, Z + .14), "sat", .002)
        # hai bánh xe đạp
        yb = .30
        for s in (-1, 1):
            x = s * .52
            ring("Lop", .235, .025, "cao_su", (x, yb, .26), (0, math.pi / 2, 0), 40)
            ring("Vanh", .203, .010, "inox", (x, yb, .26), (0, math.pi / 2, 0), 36)
            for k in range(12):
                a = k * math.pi / 6
                tube("Nan_hoa", [(x, yb, .26), (x, yb + .198 * math.cos(a), .26 + .198 * math.sin(a))], .0025, "inox", seg=4)
            lathe("Moay_o", [(0, -.035), (.024, -.035), (.024, .035), (0, .035)], "inox", (x, yb, .26), (0, math.pi / 2, 0), seg=12)
            tube("Cang", [(s * .42, yb - .14, Z - .04), (s * .5, yb, .27), (s * .42, yb + .14, Z - .04)], .012, "sat", seg=8)
        tube("Truc", [(-.56, yb, .26), (.56, yb, .26)], .009, "sat", seg=8)
        box("Ma_phanh", (.49, yb - .05, .50), (.55, yb + .05, .53), "cao_su", .004)
        # hai bánh xoay phía trước
        for s in (-1, 1):
            x, y = s * .30, -.62
            tube("Cot_banh", [(x, y, Z - .04), (x, y, .19)], .014, "sat", seg=8)
            box("Chac_banh", (x - .03, y - .025, .17), (x + .03, y + .025, .195), "sat", .002)
            for d in (-.026, .026):
                box("Chac", (x + d - .004, y - .02, .08), (x + d + .004, y + .02, .18), "sat", 0)
            lathe("Banh_xoay", [(0, -.018), (.075, -.018), (.085, 0), (.075, .018), (0, .018)], "cao_su", (x, y, .085), (0, math.pi / 2, 0), seg=20)
        # tay đẩy + cần phanh
        tube("Tay_day", [(-.40, .80, Z + .02), (-.40, 1.00, Z + .34), (-.40, 1.05, Z + .40), (.40, 1.05, Z + .40), (.40, 1.00, Z + .34), (.40, .80, Z + .02)], .017, "sat", seg=10)
        for s in (-1, 1):
            tube("Tay_cam", [(s * .16, 1.05, Z + .40), (s * .36, 1.05, Z + .40)], .023, "cao_su", seg=10)
        tube("Can_phanh", [(.40, .86, Z + .10), (.47, .95, Z + .30)], .010, "sat", seg=8)
        goi("Num_phanh", (.04, .04, .09), "nhua_do", (.475, .955, Z + .34), vuong=3)
        tube("Day_phanh", [(.42, .86, Z + .08), (.50, .70, Z - .02), (.52, .40, .52)], .004, "nhua_den", seg=6)
        # cam chất nửa trước, bạt phủ nửa sau
        _cam_dong(-.43, .43, -.79, -.05, Z + .012, 3, seed=seed)
        if bat:
            goi("Bat", (.95, .84, .30), "bat_xe", (0, .38, Z + .15), vuong=4)
            for y in (.18, .58):
                tube("Day_bat", [(-.48, y, Z + .10), (-.30, y, Z + .29), (.30, y, Z + .29), (.48, y, Z + .10)], .006, "vai_be", seg=6)
        else:  # ổ trống dưới bạt cho mèo con: khăn lót, khăn cuộn vòng, gối cũ
            lathe("Khan_lot", [(0, 0), (.27, 0), (.28, .012), (0, .016)], "vai_xam", (0, .40, Z + .012), seg=24)
            ring("O_khan", .17, .048, "vai_be", (0, .40, Z + .06), (0, 0, 0), 24)
            goi("Goi_o", (.32, .12, .08), "vai_do", (0, .70, Z + .055), vuong=3)
        tube("Que_bia", [(.18, -.62, Z + .14), (.18, -.62, Z + .44)], .004, "go_sang_z", seg=5)
        box("Bia", (.06, -.632, Z + .32), (.30, -.626, Z + .44), "giay", 0)
        text("Chu_bia", "CAM NGỌT", .040, "giay_do", (.18, -.634, Z + .365), (math.pi / 2, 0, 0))


def sap_cam(loc, yaw=0, seed=3):
    """Sạp cam vỉa hè: mặt ván kê trên hai mễ gỗ, hai mẹt cam xếp tháp, két nhựa cam dưới gầm, cân đồng hồ, bìa giá viết tay."""
    with khoi("sạp cam", loc, yaw):
        W, D, H = 1.34, .66, .66
        for s in (-1, 1):
            x = s * .50
            for sy in (-1, 1):
                tube("Chan_me", [(x, sy * .30, 0), (x, sy * .10, H - .05)], .022, "go_z", seg=8)
            box("Ngang_me", (x - .03, -.22, H - .07), (x + .03, .22, H - .03), "go_x", .004)
            box("Giang_me", (x - .015, -.24, .25), (x + .015, .24, .29), "go_x", .003)
        box("Mat_van", (-W / 2, -D / 2, H - .03), (W / 2, D / 2, H), "go_x", .005)
        for i, x in enumerate((-.33, .33)):
            lathe("Met", [(0, 0), (.30, 0), (.315, .03), (.305, .036), (.29, .012), (0, .010)], "bamboo", (x, 0, H), seg=40)
            ring("Vanh_met", .31, .007, "bambood", (x, 0, H + .033), seg=40)
            _cam_dong(x - .21, x + .21, -.21, .21, H + .01, 3, .086, seed + i)
        # két nhựa dưới gầm
        for k, (x, m) in enumerate(((-.25, "nhua_xanh"), (.22, "nhua_do"))):
            cx, cy = x, -.02
            box("Ket_day", (cx - .25, cy - .17, 0), (cx + .25, cy + .17, .02), m, .003)
            for a, b in (((cx - .25, cy - .17, .02), (cx + .25, cy - .155, .27)), ((cx - .25, cy + .155, .02), (cx + .25, cy + .17, .27)),
                         ((cx - .25, cy - .17, .02), (cx - .235, cy + .17, .27)), ((cx + .235, cy - .17, .02), (cx + .25, cy + .17, .27))):
                box("Ket", a, b, m, .003)
            _cam_dong(cx - .22, cx + .22, cy - .14, cy + .14, .17, 1, .09, seed + 5 + k)
        # cân đồng hồ + bìa giá
        box("Can_de", (.42, -.30, H), (.62, -.12, H + .09), "nhua_trang", .01)
        lathe("Can_dia", [(0, 0), (.11, 0), (.12, .012), (0, .016)], "inox", (.52, -.21, H + .09), seg=28)
        lathe("Mat_can", [(0, 0), (.065, 0), (.065, .012), (0, .012)], "su", (.52, -.302, H + .045), (math.pi / 2, 0, 0), seg=24)
        box("Bia_gia", (-.56, -.345, H - .16), (-.20, -.335, H - .02), "giay", 0)
        text("Chu_gia", "CAM CANH", .045, "giay_do", (-.38, -.347, H - .095), (math.pi / 2, 0, 0))


def sap_non(loc, yaw=0, seed=5):
    """Hàng nón lá: ghế băng gỗ thấp xếp ba chồng nón, giá tre phía sau treo nón dựng và quai lụa nhiều màu."""
    if "la_non" not in MAT:
        pbr("la_non", (.66, .55, .32), r=.75, var=.25, scale=40, bump=.0008, bscale=300)
    r = random.Random(seed)
    pro = [(0, .19), (.02, .182), (.20, .012), (.212, 0), (.206, -.004), (.02, .176), (0, .184)]
    with khoi("hàng nón lá", loc, yaw):
        box("Mat_bang", (-.58, -.22, .40), (.58, .22, .44), "go_x", .005)
        for x in (-.52, .52):
            for y in (-.17, .17):
                box("Chan_bang", (x - .025, y - .025, 0), (x + .025, y + .025, .40), "go_z", .004)
            box("Giang", (x - .015, -.17, .12), (x + .015, .17, .15), "go_x", .003)
        for i, x in enumerate((-.36, .02, .38)):
            n = r.randint(5, 8)
            for k in range(n):
                lathe("Non", pro, "la_non", (x + r.uniform(-.008, .008), r.uniform(-.008, .008), .444 + .022 * k), (0, 0, r.uniform(0, 3)), seg=32)
            tube("Quai", [(x - .15, -.13, .45), (x - .05, -.21, .43), (x + .05, -.21, .43), (x + .15, -.13, .45)], .004, ("vai_do", "vai_xanh", "hoa_dao")[i], seg=5)
        # giá tre phía sau
        for x in (-.55, .55):
            tube("Coc_tre", [(x, .24, 0), (x, .24, 1.62)], .02, "bamboo", seg=8)
        tube("Xa_tre", [(-.60, .24, 1.55), (.60, .24, 1.55)], .017, "bamboo", seg=8)
        tube("Xa_tre", [(-.60, .24, 1.0), (.60, .24, 1.0)], .015, "bamboo", seg=8)
        for k, x in enumerate((-.32, .06, .40)):
            lathe("Non_treo", pro, "la_non", (x, .20, 1.30 - .05 * (k % 2)), (-1.45, 0, 0), seg=32)
            tube("Quai_treo", [(x - .1, .19, 1.55), (x, .17, 1.38), (x + .1, .19, 1.55)], .004, ("hoa_dao", "vai_xanh", "vai_do")[k], seg=5)


def cuon_day_thung(loc, yaw=0):
    """Cuộn dây thừng gai to quấn vòng, đầu dây thả ra đất."""
    if "thung_gai" not in MAT:
        pbr("thung_gai", (.42, .32, .17), r=.9, var=.25, scale=40, bump=.0012, bscale=500)
    with khoi("cuộn dây thừng", loc, yaw, chan=False):
        for i in range(8):
            ring("Vong", .16 + .012 * math.sin(i * 1.7), .012, "thung_gai", (.004 * math.cos(i), .004 * math.sin(i), .012 + .021 * i), (0, 0, i * .4), 36)
        tube("Dau_day", [(.17, 0, .02), (.26, -.06, .012), (.34, -.02, .012), (.42, -.10, .012)], .012, "thung_gai", seg=8)


def gia_kinh(loc, yaw=0):
    """Giá chữ A sắt hộp đặt sát tường cửa hàng kính, dựng nghiêng ba tấm kính lớn dán băng dính, góc bọc bìa."""
    if "kinh_tam" not in MAT:
        pbr("kinh_tam", (.09, .15, .15), r=.05, metal=.3, var=.05, coat=.6)
    with khoi("giá kính", loc, yaw):
        for x in (-.62, .62):
            tube("Khung_A", [(x, -.32, 0), (x, .10, 1.62), (x, .30, 0)], .016, "sat", seg=6)
            tube("Giang_A", [(x, -.20, .45), (x, .26, .45)], .012, "sat", seg=6)
        tube("Thanh_de", [(-.66, -.30, .06), (.66, -.30, .06)], .02, "sat", seg=6)
        tube("Thanh_dinh", [(-.66, .10, 1.60), (.66, .10, 1.60)], .016, "sat", seg=6)
        box("Go_lot", (-.62, -.36, 0), (.62, -.24, .05), "go_x", .004)
        for k in range(3):
            y = -.27 + .035 * k
            box("Kinh", (-.70 + .03 * k, y - .004, .04), (.70 - .04 * k, y + .004, 1.80 - .05 * k), "kinh_tam", .002, rot=(0, 0, 0))
        for s in (-1, 1):
            box("Bia_goc", (s * .70 - .08 * (s > 0) - .0, -.29, .04), (s * .70 + .08 * (s < 0), -.21, .14), "giay", .003)
        box("Bang_dinh", (-.705, -.282, .9), (.705, -.270, .95), "nhua_trang", 0)
        text("Chu_kinh", "KÍNH 8 LY", .06, "giay_do", (0, -.284, 1.25), (math.pi / 2, 0, 0))


def duong_ray(loc, yaw=0, dai=30.0, qua=None):
    """Đường sắt khổ mét: nền đá dăm, tà vẹt bê tông, hai ray thép gỉ mặt sáng, đoạn đường ngang lát tấm bê tông (qua = (a, b) dọc ray)."""
    for n, a in (("da_dam", dict(c=(.24, .23, .21), r=.95, var=.45, scale=70, bump=.008, bscale=140)), ("ta_vet", dict(c=(.40, .39, .36), r=.9, var=.2, scale=10, bump=.002)),
                 ("ray_gi", dict(c=(.20, .09, .04), r=.7, metal=.5, var=.4, scale=20)), ("ray_mat", dict(c=(.62, .62, .63), r=.22, metal=1, var=.1)),
                 ("be_tong_ngang", dict(c=(.30, .29, .27), r=.9, var=.3, scale=6, bump=.002, bscale=50))):
        if n not in MAT:
            pbr(n, **a)
    L = dai / 2
    with khoi("đường ray", loc, yaw, chan=False):
        vs = [(-L, -1.35, 0), (L, -1.35, 0), (L, 1.35, 0), (-L, 1.35, 0), (-L, -.98, .075), (L, -.98, .075), (L, .98, .075), (-L, .98, .075)]
        obj("Nen_da", vs, [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)], "da_dam", smooth=False)
        x, xa, cc = -L + .3, [], []
        while x < L:
            if not qua or not (qua[0] - .2 < x < qua[1] + .2):
                if abs(x) < 9:  # gần: tà vẹt vát cạnh, có cóc ray
                    box("Ta_vet", (x - .11, -1.0, .05), (x + .11, 1.0, .125), "ta_vet", .01)
                    cc += [((x - .03, y + d - .02, .125), (x + .03, y + d + .02, .15)) for y in (-.535, .535) for d in (-.08, .08)]
                else:
                    xa.append(((x - .11, -1.0, .05), (x + .11, 1.0, .125)))
            x += .62
        if xa:
            _hop_gop("Ta_vet_xa", xa, "ta_vet")
        if cc:
            _hop_gop("Coc", cc, "sat")
        for y in (-.535, .535):
            box("Ray_de", (-L, y - .06, .125), (L, y + .06, .14), "ray_gi", 0)
            box("Ray_than", (-L, y - .009, .14), (L, y + .009, .24), "ray_gi", 0)
            box("Ray_dau", (-L, y - .032, .24), (L, y + .032, .272), "ray_mat", .003)
        if qua:
            a, b = qua
            for y0, y1 in ((-.47, .47), (-1.25, -.60), (.60, 1.25)):
                box("Tam_ngang", (a, y0, .0), (b, y1, .262), "be_tong_ngang", .006)
            for s in (-1, 1):  # dốc dẫn lên đường ngang
                y0, y1 = s * 1.25, s * 2.1
                vs = [(a, y0, .262), (b, y0, .262), (b, y1, 0), (a, y1, 0)]
                obj("Doc_ngang", vs if s > 0 else vs[::-1], [(0, 1, 2, 3)], "be_tong_ngang", smooth=False)
                obj("Doc_ngang_mat", [(a, y0, 0), (a, y0, .262), (a, y1, 0)] if s > 0 else [(a, y1, 0), (a, y0, .262), (a, y0, 0)], [(0, 1, 2)], "be_tong_ngang", smooth=False)
                obj("Doc_ngang_mat", [(b, y1, 0), (b, y0, .262), (b, y0, 0)] if s > 0 else [(b, y0, 0), (b, y0, .262), (b, y1, 0)], [(0, 1, 2)], "be_tong_ngang", smooth=False)


def bien_bao_duong_tau(loc, yaw=0):
    """Cột biển báo giao nhau với đường sắt: cột sơn sọc đỏ trắng, biển tam giác hình đầu tàu, biển chéo, bảng chữ CHÚ Ý TÀU HOẢ."""
    for n, c in (("son_do", (.55, .03, .025)), ("son_trang", (.75, .74, .70)), ("son_den", (.02, .02, .02))):
        if n not in MAT:
            pbr(n, c, r=.45, var=.12, scale=6)
    with khoi("biển báo đường tàu", loc, yaw):
        lathe("De_cot", [(0, 0), (.16, 0), (.16, .08), (.05, .10), (0, .10)], "ta_vet" if "ta_vet" in MAT else "da", seg=16)
        for k in range(9):
            tube("Cot", [(0, 0, .08 + .28 * k), (0, 0, .08 + .28 * (k + 1))], .038, "son_do" if k % 2 else "son_trang", seg=12)
        # biển tam giác
        dun("Tam_giac", [(-.40, 2.22), (.40, 2.22), (0, 2.91)], "son_do", .02, (0, -.05, 0))
        dun("Tam_giac_trong", [(-.31, 2.27), (.31, 2.27), (0, 2.80)], "son_trang", .006, (0, -.062, 0))
        for a, b in (((-.17, -.068, 2.31), (.10, -.064, 2.40)), ((-.15, -.068, 2.40), (.02, -.064, 2.50)), ((.04, -.068, 2.40), (.09, -.064, 2.56)),
                     ((-.17, -.068, 2.30), (.17, -.064, 2.32))):
            box("Dau_tau", a, b, "son_den", 0)
        for x in (-.12, -.02, .07):
            lathe("Banh_tau", [(0, 0), (.032, 0), (.032, .004), (0, .004)], "son_den", (x, -.070, 2.31), (math.pi / 2, 0, 0), seg=12)
        # biển chéo
        for s in (-1, 1):
            box("Bien_cheo", (-.55, -.10, -.06), (.55, -.08, .06), "son_trang", .004, rot=(0, s * .62, 0))
        for o in [o for o in bo_do.COL.objects if o.name.startswith("Bien_cheo")][-2:]:
            o.location.z = 1.88
        for s in (-1, 1):
            for t in (-.36, 0, .36):
                box("Soc_cheo", (t - .07, -.104, -.062), (t + .07, -.098, .062), "son_do", 0, rot=(0, s * .62, 0))
        for o in [o for o in bo_do.COL.objects if o.name.startswith("Soc_cheo")][-6:]:
            o.location.x = o.location.x * math.cos(.62)
            o.location.z = 1.88 + (-1 if o.rotation_euler.y > 0 else 1) * 0
        # bảng chữ
        box("Bang", (-.34, -.07, 1.28), (.34, -.04, 1.62), "son_do", .006)
        box("Vien", (-.31, -.075, 1.31), (.31, -.071, 1.59), "son_trang", 0)
        box("Nen_bang", (-.29, -.078, 1.33), (.29, -.075, 1.57), "son_do", 0)
        text("Chu1", "CHÚ Ý", .085, "son_trang", (0, -.080, 1.47), (math.pi / 2, 0, 0))
        text("Chu2", "TÀU HOẢ", .075, "son_trang", (0, -.080, 1.36), (math.pi / 2, 0, 0))
        box("Dai_om", (-.05, -.045, 1.40), (.05, .045, 1.44), "sat", .002)


def bat_xe_day(loc, yaw=0):
    """Tấm bạt xanh trùm nửa sau xe đẩy, dựng riêng để lật mở: mép bản lề nằm dọc trục x ở gốc toạ độ, bạt phủ về phía +Y (pitch thì lật qua mép trước)."""
    if "bat_xe" not in MAT:
        pbr("bat_xe", (.03, .17, .36), r=.7, var=.25, scale=4, bump=.002, bscale=30)
    with khoi("tấm bạt xanh", loc, yaw, treo=True):  # nằm trên sàn xe đẩy
        goi("Bat", (.95, .86, .30), "bat_xe", (0, .43, .15), vuong=4)
        for x in (-.22, .22):
            tube("Day_bat", [(x, .02, .10), (x, .20, .28), (x, .66, .28), (x, .84, .10)], .006, "vai_be", seg=6)
        goi("Nep_bat", (.92, .05, .05), "bat_xe", (0, .015, .045), vuong=2)


def tam_kinh_khung_go(loc, yaw=0):
    """Tấm kính lớn 1,8 × 1,2 m lồng khung gỗ để hai người khiêng: kính sẫm dán băng dính chéo hai mặt, góc bọc bìa, hai con kê gỗ dưới chân. Gốc = giữa mép dưới."""
    if "kinh_tam" not in MAT:
        pbr("kinh_tam", (.09, .15, .15), r=.05, metal=.3, var=.05, coat=.6)
    W, H, t, d = 1.8, 1.2, .06, .028
    with khoi("tấm kính khung gỗ", loc, yaw):
        box("Khung_duoi", (-W / 2, -d, .04), (W / 2, d, .04 + t), "go_x", .005)
        box("Khung_tren", (-W / 2, -d, H - t), (W / 2, d, H), "go_x", .005)
        for s in (-1, 1):
            box("Khung_dung", (s * W / 2 - t * (s > 0), -d, .04), (s * W / 2 + t * (s < 0), d, H), "go_z", .005)
            box("Ke_go", (s * .62 - .07, -.09, 0), (s * .62 + .07, .09, .04), "go_x", .004)
        box("Kinh", (-W / 2 + t, -.005, .04 + t), (W / 2 - t, .005, H - t), "kinh_tam", .001)
        L, a = math.hypot(W - 2 * t, H - .04 - 2 * t) / 2 - .03, math.atan2(H - .04 - 2 * t, W - 2 * t)
        zc = (.04 + H) / 2
        for y in (-.0075, .0075):
            for s in (-1, 1):
                box("Bang_dinh", (-L, y - .0015, zc - .024), (L, y + .0015, zc + .024), "nhua_trang", 0, rot=(0, s * a, 0))
        for x in (-W / 2, W / 2):
            for z in (.04, H):
                box("Bia_goc", (x - .07, -d - .006, z - .07), (x + .07, d + .006, z + .07), "giay", .003)


def _vet_loang(ten, x, z0, dai, rong, mat, seed, len_tren=False):
    """Vệt ố/loang trên mặt tường (toạ độ tường: mặt ở y = 0, nhìn từ -Y): chảy xuống từ (x, z0) dài `dai`, hoặc len_tren = mảng ẩm từ chân tường lên."""
    r = random.Random(seed)
    n = 9
    if len_tren:
        top = [(x - rong / 2 + rong * i / n, z0 + dai * r.uniform(.45, 1)) for i in range(n + 1)]
        pts = [(x - rong / 2, z0), (x + rong / 2, z0)] + top[::-1]
    else:
        L = [(x - rong * (.5 + .25 * i / n) + r.uniform(-.03, .03), z0 - dai * i / n) for i in range(n + 1)]
        R = [(x + rong * (.5 + .25 * i / n) + r.uniform(-.03, .03), z0 - dai * i / n * r.uniform(.6, 1)) for i in range(n + 1)]
        pts = L[::-1][:-1] + [L[-1]] + [(x + r.uniform(-.1, .1), z0 - dai * 1.05)] + [R[-1]] + R[::-1][1:]
        pts = pts[::-1]
    dun(ten, pts, mat, .003, (0, -.0225, 0), bevel=0)


def tuong_hoi(loc, yaw=0, w=3.2, tang=2, seed=1):
    """Ốp lên mặt tường hồi trơn nhìn ra đường tàu (mặt tường ở y = 0 nhìn về -Y, rộng w, tang tầng × 3,2 m): lớp vữa xám cũ,
    mỗi tầng một ô cửa sổ nhỏ có song sắt, vệt ố chảy dưới bậu, chân tường ẩm rêu, dây leo bò từ đất lên."""
    for n, a in (("voi_hoi", dict(c=(.47, .46, .43), r=.92, var=.4, scale=2.5, bump=.003, bscale=12, c2=(.36, .35, .31))),
                 ("vet_o", dict(c=(.20, .19, .16), r=.95, var=.5, scale=3, bump=.001)),
                 ("am_reu", dict(c=(.13, .15, .09), r=.95, var=.5, scale=4, bump=.002, c2=(.20, .19, .13)))):
        if n not in MAT:
            pbr(n, **a)
    r = random.Random(seed)
    h = 3.2 * tang
    with khoi("tường hồi", loc, yaw, chan=False, treo=True):
        box("Vua_hoi", (-w / 2, -.02, 0), (w / 2, 0, h), "voi_hoi", 0)
        _vet_loang("Am_chan", 0, 0, r.uniform(.6, .9), w - .02, "am_reu", seed, True)
        for f in range(tang):
            x = r.uniform(-.25, .25) * (w - 1.4)
            z0, z1 = 3.2 * f + (1.55 if f == 0 else 1.0), 3.2 * f + 2.25
            box("Lo_toi", (x - .34, -.03, z0), (x + .34, -.02, z1), "toi", 0)
            for a, b in (((x - .40, -.06, z0 - .02), (x - .34, -.02, z1 + .06)), ((x + .34, -.06, z0 - .02), (x + .40, -.02, z1 + .06)),
                         ((x - .40, -.06, z1), (x + .40, -.02, z1 + .06))):
                box("Khung_cs", a, b, "voi_kem", .004)
            box("Bau_cs", (x - .44, -.085, z0 - .07), (x + .44, -.02, z0), "voi_kem", .005)
            for i in range(5):
                xx = x - .27 + .135 * i
                tube("Song_cs", [(xx, -.045, z0), (xx, -.045, z1)], .007, "sat", seg=5)
            tube("Song_ngang", [(x - .34, -.045, (z0 + z1) / 2), (x + .34, -.045, (z0 + z1) / 2)], .006, "sat", seg=5)
            _vet_loang("Vet_o", x + r.uniform(-.1, .1), z0 - .07, r.uniform(.9, 1.6), .32, "vet_o", seed * 7 + f)
        for k in range(2):  # vệt ố dưới phào / máng mái
            _vet_loang("Vet_o", r.uniform(-w / 2 + .3, w / 2 - .3), h - .05, r.uniform(1.0, 2.2), r.uniform(.25, .5), "vet_o", seed * 11 + k)
        # dây leo: thân bò ngoằn ngoèo từ chân tường, lá bám dọc thân
        x0 = r.choice((-1, 1)) * (w / 2 - .35)
        pts, z = [], 0.0
        while z < h * .62:
            pts.append((x0 + .25 * math.sin(z * 1.7 + seed), -.035, z))
            z += .45
        tube("Than_leo", pts, [.022] + [.012] * (len(pts) - 2) + [.005], "than_cay", seg=6)
        for i, p in enumerate(pts[1::2]):
            _dam_la("La_leo", ("la", "la_dam")[i % 2], (p[0], -.09, p[2]), (.42, .06, .42), 55, (.06, .11), seed * 13 + i, .7)
        tube("Nhanh_leo", [pts[len(pts) // 2], (pts[len(pts) // 2][0] - .7 * (1 if x0 > 0 else -1), -.035, pts[len(pts) // 2][2] + .6)], .007, "than_cay", seg=5)


def _banh_tau(y, z=.42):
    """Một trục bánh tàu: hai bánh có gờ phía trong, mặt lăn chạm đỉnh ray ở z = 0 (ray ở x = ±.535)."""
    pro = [(0, -.075), (.45, -.075), (.45, -.065), (.42, -.058), (.42, .055), (0, .055)]
    for s in (-1, 1):
        lathe("Banh_tau", pro, "sat_toi", (s * .565, y, z), (0, s * math.pi / 2, 0), seg=24)
    tube("Truc_tau", [(-.62, y, z), (.62, y, z)], .06, "sat_toi", seg=8)


def _gia_chuyen(y, truc, d):
    """Giá chuyển hướng (bogie): khung hai bên, xà giữa, hộp trục, `truc` trục cách nhau d."""
    L = (truc - 1) / 2 * d + .55
    for k in range(truc):
        yy = y + (k - (truc - 1) / 2) * d
        _banh_tau(yy)
        for s in (-1, 1):
            box("Hop_truc", (s * .70 - .08, yy - .15, .28), (s * .70 + .08, yy + .15, .58), "sat_toi", .01)
    for s in (-1, 1):
        box("Khung_bogie", (s * .70 - .06, y - L, .36), (s * .70 + .06, y + L, .74), "sat_toi", .01)
        lathe("Lo_xo", [(.09, 0), (.09, .2), (0, .2)], "sat", (s * .70, y, .74), seg=10)
    box("Xa_bogie", (-.76, y - .24, .60), (.76, y + .24, .80), "sat_toi", .01)


def doan_tau(loc, yaw=0):
    """Đoàn tàu khách: đầu máy diesel sơn xanh dải kem chỉ đỏ, mũi kem, kính lái nghiêng, đèn pha, gạt đá, ba bánh mỗi giá; kéo hai toa xe khách
    xanh có dải cửa sổ kem, cửa lên xuống hai đầu, ống nối xếp. Dài 54 m theo +Y, mũi đầu máy ở gốc toạ độ quay về -Y, mặt lăn bánh ở z = 0 (đặt loc lên đỉnh ray)."""
    for n, a in (("son_tau_xanh", dict(c=(.03, .15, .38), r=.42, var=.12, scale=3, bump=.0005, coat=.3)), ("son_tau_kem", dict(c=(.78, .72, .55), r=.45, var=.12, scale=3, coat=.3)),
                 ("son_tau_do", dict(c=(.55, .05, .035), r=.45, var=.12, scale=3)), ("sat_toi", dict(c=(.06, .06, .065), r=.6, metal=.4, var=.3, scale=8)),
                 ("mai_tau", dict(c=(.34, .35, .36), r=.6, metal=.3, var=.3, scale=6))):
        if n not in MAT:
            pbr(n, **a)
    with khoi("đoàn tàu hoả", loc, yaw, treo=True):  # đứng trên ray: mặt lăn chạm đỉnh ray
        W = 1.3
        # ---- đầu máy y 0 … 14
        dun("Than_dau_may", [(.5, 1.25), (13.5, 1.25), (13.5, 3.6), (13.25, 3.82), (1.15, 3.82), (.85, 3.42), (.5, 2.4)], "son_tau_xanh", 2 * W, rot=(0, 0, math.pi / 2), bevel=.02)
        box("Mui_kem", (-W - .005, .485, 1.25), (W + .005, .52, 2.4), "son_tau_kem", .005)
        box("Dai_kem", (-W - .01, .48, 2.15), (W + .01, 13.52, 2.45), "son_tau_kem", .004)
        box("Chi_do", (-W - .012, .475, 1.55), (W + .012, 13.525, 1.68), "son_tau_do", .003)
        th = math.atan2(.35, 1.02)
        for s in (-1, 1):
            box("Kinh_lai", (s * .62 - .5, -.015, -.36), (s * .62 + .5, .015, .36), "kinh_den", .01, rot=(-th, 0, 0))
        for o in [o for o in bo_do.COL.objects if o.name.startswith("Kinh_lai")][-2:]:
            o.location.y, o.location.z = .665, 2.92
        for s in (-1, 1):
            lathe("Den_pha", [(0, 0), (.11, 0), (.11, .05), (.08, .06), (0, .06)], "inox", (s * .82, .49, 1.92), (math.pi / 2, 0, 0), seg=16)
            lathe("Kinh_den_pha", [(0, 0), (.075, 0), (.07, .012), (0, .014)], "nhua_trang", (s * .82, .43, 1.92), (math.pi / 2, 0, 0), seg=16)
            box("Kinh_ben", (s * W - .012, 1.15, 2.6), (s * W + .012, 2.05, 3.35), "kinh_den", .006)
            box("Cua_lai", (s * W - .014, 2.3, 1.35), (s * W + .014, 3.05, 3.4), "son_tau_xanh", .01)
            box("O_cua_lai", (s * W - .018, 2.42, 2.6), (s * W + .018, 2.93, 3.2), "kinh_den", .005)
            tube("Tay_vin", [(s * (W + .05), 2.22, 1.3), (s * (W + .05), 2.22, 2.7)], .015, "inox", seg=6)
            for z in (.62, .95):
                box("Bac_len", (s * W - .2, 2.3, z), (s * W + .05, 3.05, z + .03), "sat_toi", .004)
            for g, (a, b) in enumerate(((4.4, 8.2), (9.0, 12.8))):
                n = int((b - a) / .12)
                _hop_gop("Luoi_tan_nhiet", [((s * W - .016, a + .12 * i, 2.72), (s * W + .016, a + .12 * i + .06, 3.48)) for i in range(n)], "sat_toi")
            box("Cua_may", (s * W - .013, 3.4, 1.4), (s * W + .013, 4.1, 3.3), "son_tau_xanh", .006)
        lathe("Den_noc", [(0, 0), (.09, 0), (.09, .06), (0, .06)], "inox", (0, .98, 3.6), (math.pi / 2 + th, 0, 0), seg=14)
        box("Cot_kinh", (-.08, .62, 2.42), (.08, .78, 3.42), "son_tau_xanh", .01, rot=(-th, 0, 0))
        for y in (9.6, 11.8):
            ring("Quat_mai", .55, .04, "sat_toi", (0, y, 3.84), seg=24)
            lathe("Luoi_quat", [(0, 0), (.55, 0), (.55, .02), (0, .02)], "sat_toi", (0, y, 3.82), seg=24)
        box("Ong_khoi", (-.18, 7.6, 3.82), (.18, 8.2, 4.05), "sat_toi", .01)
        for s in (-1, 1):
            tube("Coi", [(s * .25, 1.5, 3.84), (s * .25, 1.5, 3.95), (s * .25, 1.15, 3.95)], .04, "inox", seg=8)
        box("Duoi_kem", (-W - .005, 13.48, 1.25), (W + .005, 13.515, 3.6), "son_tau_kem", .004)
        box("Be_dau_may", (-W, .4, .95), (W, 13.6, 1.25), "sat_toi", .01)
        box("Thung_dau", (-1.0, 5.2, .42), (1.0, 8.8, .95), "sat_toi", .02)
        dun("Gat_da", [(.12, .22), (.55, .22), (.55, .95), (.32, .95)], "son_tau_do", 2.3, rot=(0, 0, math.pi / 2), bevel=.01)
        for s in (-1, 1):
            lathe("Giam_chan", [(0, 0), (.12, 0), (.12, .2), (.07, .2), (.07, .35), (0, .35)], "sat_toi", (s * .85, .45, 1.08), (math.pi / 2, 0, 0), seg=14)
        box("Moc_noi", (-.15, .05, .98), (.15, .45, 1.16), "sat_toi", .01)
        for y in (3.3, 10.7):
            _gia_chuyen(y, 3, 1.0)
        # ---- hai toa xe khách
        prev = 13.5
        for c, y0 in enumerate((14.4, 34.4)):
            a, b = y0 + .3, y0 + 19.3
            box("Ong_noi", (-.6, prev, 1.3), (.6, a, 3.3), "nhua_den", .02)
            box("Moc_noi", (-.15, prev - .1, .98), (.15, a + .1, 1.16), "sat_toi", .01)
            dun("Than_toa", [(-1.42, 1.2), (1.42, 1.2), (1.42, 3.35), (1.28, 3.62), (.85, 3.78), (-.85, 3.78), (-1.28, 3.62), (-1.42, 3.35)],
                "son_tau_xanh", b - a, (0, (a + b) / 2, 0), bevel=.02)
            box("Dai_kem_toa", (-1.428, a + .02, 2.05), (1.428, b - .02, 3.15), "son_tau_kem", .003)
            box("Chi_do_toa", (-1.43, a + .02, 1.80), (1.43, b - .02, 1.90), "son_tau_do", .002)
            box("Mai_toa", (-.82, a, 3.76), (.82, b, 3.80), "mai_tau", .01)
            for y in (a + 5.0, a + 9.5, a + 14.0):
                box("Thong_gio", (-.25, y - .3, 3.79), (.25, y + .3, 3.92), "mai_tau", .02)
            for s in (-1, 1):
                _hop_gop("Cua_so_toa", [((s * 1.43 - .006, a + 2.35 + 1.47 * i - .42, 2.22), (s * 1.43 + .006, a + 2.35 + 1.47 * i + .42, 2.98)) for i in range(10)], "kinh_den")
                for y in (a + .55, b - 1.35):
                    box("Cua_toa", (s * 1.42 - .012, y, 1.28), (s * 1.42 + .012, y + .8, 3.32), "son_tau_xanh", .008)
                    box("O_cua_toa", (s * 1.42 - .016, y + .14, 2.35), (s * 1.42 + .016, y + .66, 2.95), "kinh_den", .004)
                    for z in (.55, .85):
                        box("Bac_toa", (s * 1.42 - .18, y + .05, z), (s * 1.42 + .02, y + .75, z + .03), "sat_toi", .004)
                    tube("Tay_vin", [(s * 1.47, y - .06, 1.4), (s * 1.47, y - .06, 2.6)], .014, "inox", seg=6)
            box("Be_toa", (-1.3, a + .1, .95), (1.3, b - .1, 1.2), "sat_toi", .01)
            box("Thung_toa", (-.9, a + 7, .55), (.9, a + 12, 1.0), "sat_toi", .02)
            for y in (a + 2.4, b - 2.4):
                _gia_chuyen(y, 2, 1.9)
            prev = b


def _nha_xa_ven_ray(seed=5):
    """Dãy nhà xa hai bên đường tàu (khối đơn giản, mặt quay ra đường ray có ô cửa tối và phào), để nhìn dọc đường tàu không trống và che tàu đang chờ."""
    r = random.Random(seed)
    ds = {}
    them = lambda m, a, b: ds.setdefault(m, []).append((a, b))  # noqa: E731
    for xa, xb, mat_x in ((-1.0, 5.1, 5.1), (8.5, 14.5, 8.5)):
        hu = 1 if mat_x == 5.1 else -1  # mặt nhà quay về đường ray: +x hoặc -x
        for y0, y1 in ((7.0, 64.0), (-64.0, -7.0)):
            y = y0
            while y < y1 - 2:
                w = min(r.uniform(3.4, 5.6), y1 - y)
                tang = r.choice((2, 3, 3, 4))
                m = r.choice(("voi_kem", "voi_vang", "voi_xanh", "voi_hong", "voi_ngoc", "voi_xi"))
                lui = r.uniform(0, .5)
                f0 = mat_x - hu * lui
                them(m, (xa, y + .02, 0), (f0, y + w - .02, 3.2 * tang)) if hu > 0 else them(m, (f0, y + .02, 0), (xb, y + w - .02, 3.2 * tang))
                for f in range(tang):
                    z = 3.2 * f
                    if f:
                        them("voi_kem", (f0 - .06, y + .02, z - .1) if hu < 0 else (f0, y + .02, z - .1), (f0, y + w - .02, z + .02) if hu < 0 else (f0 + .06, y + w - .02, z + .02))
                    for k in range(max(1, int(w / 2.2))):
                        cy = y + w * (k + .5) / max(1, int(w / 2.2))
                        z0, z1 = z + (.9 if f else .2), z + 2.4
                        them("toi" if f or r.random() < .5 else "chop_xanh", (f0 - .02, cy - .55, z0) if hu < 0 else (f0, cy - .55, z0), (f0, cy + .55, z1) if hu < 0 else (f0 + .02, cy + .55, z1))
                y += w
    with khoi("dãy nhà xa ven đường tàu", chan=False, treo=True):
        for m, q in ds.items():
            _hop_gop("Nha_xa", q, m)


def _bot_la(tien_to, giu, seed=1, phong=1.3):
    """Bớt lá cho các đám lá dựng bằng _dam_la (mỗi lá 9 đỉnh, 4 mặt): giữ tỉ lệ `giu`, phóng to lá còn lại cho tán khỏi thưa."""
    import bmesh
    r = random.Random(seed)
    for o in list(bo_do.COL.objects):
        if o.type != "MESH" or not o.name.startswith(tien_to) or len(o.data.vertices) % 9:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        bo = []
        for i in range(0, len(bm.verts), 9):
            nhom = bm.verts[i:i + 9]
            if r.random() > giu:
                bo += nhom
                continue
            g = sum((v.co for v in nhom), V((0, 0, 0))) / 9
            for v in nhom:
                v.co = g + (v.co - g) * phong
        bmesh.ops.delete(bm, geom=bo, context="VERTS")
        bm.to_mesh(o.data)
        bm.free()


def _bay_kinh(cw):
    """Bày cửa hàng kính nhôm trong toạ độ nhà: kính dựng tường hậu, bó thanh nhôm, bàn cắt kính."""
    a = -cw / 2
    for k in range(5):
        box("Kinh_dung", (a + .2 + .02 * k, 1.50 - .05 * k, .10), (a + 1.6 - .03 * k, 1.508 - .05 * k, 2.0 - .1 * k), "kinh_den", .002)
    for k in range(9):
        tube("Nhom_thanh", [(cw / 2 - .25 - .03 * k, 1.60, .10), (cw / 2 - .32 - .05 * k, 1.45, 2.45)], .014, "nhom", seg=4)
    box("Ban_cat", (-.55, .55, .78), (.75, 1.25, .82), "go_x", .006)
    for x in (-.5, .7):
        for y in (.6, 1.2):
            box("Chan_ban", (x - .025, y - .025, .10), (x + .025, y + .025, .78), "sat", .003)
    box("Kinh_ban", (-.45, .62, .82), (.55, 1.15, .826), "kinh_den", .001)
    box("Thuoc", (-.40, .70, .826), (.50, .74, .832), "nhom", 0)


# ================================================================ bối cảnh
def _len_cao(dz):
    """Nâng món vừa dựng lên mặt đê."""
    for o in bo_do.NHOM[-1]["objs"]:
        o.location.z += dz


def build():
    bat_dau("DOC_CHO_DUONG_TAU", seed=27)
    vat_lieu()
    vat_lieu_pho()
    nen_ngo("san", (.30, .285, .255), uot=.15, ranh=-2.8)
    nen_ngo("doc_duong", (.27, .26, .245), uot=.05)
    pbr("co_de", (.08, .17, .035), r=.85, var=.55, scale=5, bump=.012, bscale=25, c2=(.17, .16, .05))

    # lòng phố chợ 16 × 6 m theo trục x: -x là chân dốc đê, +x là đường tàu
    X0, X1, Y0, Y1 = -8.0, 8.0, -3.0, 3.0
    ngoai_troi(X0, X1, Y0, Y1)
    nen_ngoai((-12.2, -24), (24, 24))

    # ---- dốc lên đê và mặt đê (cao 3 m)
    H = 3.0
    obj("Doc_de", [(-8, -3, 0), (-8, 3, 0), (-16, 3, H), (-16, -3, H)], [(0, 1, 2, 3)], "doc_duong", smooth=False)
    obj("Mat_de", [(-30, -25, H), (-16, -25, H), (-16, 25, H), (-30, 25, H)], [(0, 1, 2, 3)], "doc_duong", smooth=False)
    obj("Mai_de", [(-16, -25, H), (-12, -25, 0), (-12, 25, 0), (-16, 25, H)], [(0, 1, 2, 3)], "co_de", smooth=False)
    for y in (-3.125, 3.125):
        dun("Tuong_doc", [(-8, 0), (-8, .3), (-16, H + .3), (-16, H), (-12, 0)], "be_tong", .25, (0, y, 0))
    for s in (-1, 1):  # lan can mặt đê
        y0, y1 = s * 3.3, s * 25
        for y in [y0 + s * 2.2 * k for k in range(11)]:
            tube("Cot_lan_can", [(-16.15, y, H), (-16.15, y, H + .9)], .03, "sat", seg=8)
        tube("Lan_can", [(-16.15, y0, H + .88), (-16.15, y1, H + .88)], .025, "sat", seg=8)
        tube("Lan_can", [(-16.15, y0, H + .45), (-16.15, y1, H + .45)], .018, "sat", seg=8)
    # nhà trên mặt đê nhìn xuống dốc
    for i, (a, b) in enumerate(((-7.6, -3.6), (-3.6, .4), (.4, 4.1), (4.1, 7.8))):
        nha_ong("trai", a, b, 3 + i % 2, ("cua_xep", "go", "cua_cuon", "quan", "cua_xep", "go")[i], ("voi_kem", "voi_vang", "voi_xanh", "voi_hong", "voi_ngoc", "voi_kem")[i],
                ("chop_xanh", "chop_nau", "chop_lam", "chop_xanh", "chop_nau", "chop_xanh")[i], ("nhom", "chop_nau", "chop_lam", "chop_xanh", "ton_xanh", "chop_xanh")[i],
                "hoa_sat", 2, str(101 + 2 * i), seed=60 + i, chi_tiet=False, lui=16.5)
        _len_cao(H)
    for p, s in (((-19.5, -6.5, 0), 3), ((-19.0, 8.0, 0), 7)):
        cay_pho(p, 6.5, 2.0, s)
        _len_cao(H)
    cay_pho((-10.8, -5.5, 0), 5.5, 1.6, 11)
    cay_pho((-11.0, 6.2, 0), 6.0, 1.8, 12)

    # ---- dãy sau (+Y)
    nha_ong("sau", -11.5, -6.6, 3, "go", "voi_ngoc", "chop_nau", "chop_nau", "hoa_sat", 3, "47", seed=11)
    nha_ong("sau", -6.6, -3.4, 3, "quan", "voi_vang", "chop_xanh", ban_cong="hoa_sat", cay=4, so="45", trong=tiem_tap_hoa, seed=12)
    nha_ong("sau", -3.4, -.4, 4, "quan", "voi_kem", "chop_lam", ban_cong="cop", cay=2, so="43", trong=_bay_kinh, seed=13)
    nha_ong("sau", -.4, 2.6, 3, "go", "voi_hong", "chop_xanh", "chop_xanh", "hoa_sat", 3, "41", seed=14)
    nha_ong("sau", 2.6, 5.4, 3, "cua_xep", "voi_xanh", "chop_nau", "chop_nau", "cop", 3, "39", seed=15)
    nha_ong("sau", 8.3, 11.6, 2, "cua_cuon", "voi_vang", "chop_xanh", "nhom", "hoa_sat", 2, "37", seed=16)
    # ---- dãy trước (-Y, phía nắng: 2 tầng)
    nha_ong("truoc", -11.5, -6.0, 2, "cua_cuon", "voi_kem", "chop_xanh", "nhom", "cop", 2, "46", seed=21)
    nha_ong("truoc", -6.0, -2.6, 2, "quan", "voi_xi", "chop_lam", ban_cong="hoa_sat", cay=3, so="44", trong=tiem_sua_xe, seed=22)
    nha_ong("truoc", -2.6, .8, 2, "go", "voi_vang", "chop_nau", "chop_nau", "hoa_sat", 4, "42", seed=23)
    nha_ong("truoc", .8, 3.1, 2, "quan", "voi_hong", "chop_xanh", ban_cong="hoa_sat", cay=3, so="40", trong=quan_pho, seed=24)
    nha_ong("truoc", 3.1, 5.4, 2, "cua_xep", "voi_ngoc", "chop_lam", "chop_lam", "cop", 2, "38", seed=25)
    nha_ong("truoc", 8.3, 11.6, 2, "go", "voi_kem", "chop_nau", "chop_nau", "hoa_sat", 3, "36", seed=26)
    # ---- bên kia đường tàu, và hai đầu đường ray
    for i, (a, b) in enumerate(((-8.5, -4.8), (-4.8, -1.2), (-1.2, 2.5), (2.5, 6.4))):
        nha_ong("phai", a, b, 2 + i % 2, ("cua_xep", "go", "cua_cuon", "go")[i], ("voi_hong", "voi_kem", "voi_vang", "voi_xanh")[i], ("chop_xanh", "chop_nau", "chop_lam", "chop_xanh")[i],
                ("chop_xanh", "chop_nau", "nhom", "chop_lam")[i], "hoa_sat", 2, str(2 + 2 * i), seed=70 + i, chi_tiet=False, lui=6.5)
    _nha_xa_ven_ray()
    duong_ray((6.8, 0, 0), 90, 170, (-3.0, 3.0))
    # tường hồi hai dãy nhà sát đường ray: cửa sổ song sắt, vệt ố, rêu chân tường, dây leo
    tuong_hoi((5.4, 4.7, 0), 90, 2.9, 3, seed=3)
    tuong_hoi((5.4, -4.7, 0), 90, 2.9, 2, seed=4)
    tuong_hoi((8.3, 4.7, 0), -90, 2.9, 2, seed=5)
    tuong_hoi((8.3, -4.7, 0), -90, 2.9, 2, seed=6)
    bien_bao_duong_tau((5.15, -2.55, 0), -90)
    bien_bao_duong_tau((8.45, 2.6, 0), 90)

    # ---- mái hiên, biển hiệu
    mai_ton((-5.0, 3.0, 3.0), 0, 3.0, 1.0, "ton_xanh")
    bien_hieu((-5.0, 2.92, 3.40), 0, "TẠP HOÁ", "Gạo - Mắm - Nước ngọt", 2.9, .56, "bien_xanh", "bien_trang", "bien_vang")
    bien_hieu((-1.9, 2.92, 3.40), 0, "KÍNH NHÔM", "Cắt kính - Lắp đặt: xxx-xxx", 2.8, .60, "bien_trang", "bien_xanh", "bien_do")
    mai_bat((1.1, 3.0, 2.95), 0, 2.8, 1.25, ("bat_do", "bat_kem"))
    mai_ton((4.0, 3.0, 2.90), 0, 2.6, 1.1, "ton_gi")
    bien_vay((2.45, 3.0, 4.7), 0, "HOA QUẢ", "bien_do", "bien_vang", 1.4)
    mai_bat((-4.3, -3.0, 3.0), 180, 3.2, 1.0, ("bat_xanh", "bat_kem"))
    bien_hieu((-4.3, -2.92, 3.40), 180, "SỬA XE MÁY", "Rửa xe - Thay nhớt", 3.0, .56, "bien_vang", "bien_do", "bien_do")
    bien_hieu((1.95, -2.92, 3.35), 180, "PHỞ GÀ", "Phở trộn - Miến trộn", 2.1, .55, "bien_do", "bien_vang", "bien_trang")
    mai_ton((1.95, -3.0, 2.95), 180, 2.2, .9, "ton_do")
    gian_hoa_giay((4.2, -1.72 - 1.28, 6.3), 180, 1.8, 1.4, 6)
    gian_hoa_giay((-8.0, 1.72 + 1.28, 4.0), 0, 2.0, 1.2, 8, "hoa_vang")
    long_chim((-.2, 2.1, 2.6))
    # bớt lá cây phố, giàn hoa, ban công (tam giác dồn cho tàu và tường hồi)
    _bot_la("Tan_la", .38, 1, 1.35)
    _bot_la("La_giay", .5, 2, 1.2)
    _bot_la("Hoa_giay", .5, 3, 1.2)
    _bot_la("La_bc", .55, 4, 1.2)

    # ---- điện, cây
    cot_dien((-6.75, -2.75, 0), 180, seed=7)
    cot_dien((5.05, 2.75, 0), 0, seed=8)
    day_vong((-6.75, -2.6, 7.2), (5.05, 2.6, 7.2), 8, .9, 1)
    day_vong((-6.75, -2.6, 6.8), (-15.5, -2.0, 8.0), 5, .5, 2)
    day_vong((5.05, 2.6, 7.0), (14, 1.4, 6.6), 6, .6, 3)
    day_vong((-6.75, -2.55, 6.4), (5.05, -2.75, 6.0), 4, .4, 4)
    day_vong((5.05, 2.6, 6.5), (2.0, -2.9, 5.4), 3, .3, 5)

    # ---- đồ dưới phố: dải trống y -1.1 … 1.1
    # đồ cử động: truyện cần xe đẩy lăn dốc, bạt lật mở (mèo con ngủ dưới), tấm kính hai người khiêng,
    # sạp cam bị húc đổ, xe ôm lạng tay lái, đoàn tàu lao qua đường ngang
    with dong("xe_day"):
        xe_day_hoa_qua((-2.3, .15, 0), 90, bat=False)
    with dong("bat"):  # bản lề ở giữa sàn xe, bạt phủ về phía tay đẩy
        bat_xe_day((-2.26, .15, .592), 90)
    with dong("kinh"):
        tam_kinh_khung_go((-3.0, 1.75, .03), 0)
    with dong("sap_cam"):
        sap_cam((1.0, 2.2, 0), 0)
    with dong("xe_om"):
        xe_may((-4.5, -2.15, 0), 78, "nhua_xanh")
    with dong("tau"):  # chờ khuất sau dãy nhà xa, mũi ở y = 30; lúc quay dời dọc ray (x = 6.8) qua đường ngang
        doan_tau((6.8, 30.0, .272), 0)
    sap_non((3.65, 2.35, 0), 0)
    ghe_thap((4.75, 1.80, 0), 15)
    cuon_day_thung((2.85, 2.55, 0), 0)
    non_la_treo((5.0, 2.99, 1.75), 0)
    gia_kinh((-2.1, 2.50, 0), 0)
    thung_xop_rau((-6.1, 2.5, 0), 0, .6, 4)
    tui_nilon((-4.0, 2.35, 0), 20)
    ghe_nhua((-3.55, 2.55, 0), 10, "nhua_do", cao=3)
    thung_nuoc((-5.3, 2.35, 0), 8)
    xe_dap_hoa((-.6, -2.25, 0), 84)
    quan_nuoc_via_he((-7.0, 2.1, 0), 0)
    thung_xop_rau((3.0, -2.5, 0), 180, .5, 5)
    choi_hot_rac((4.85, -2.7, 0), 180)
    non_bao_hiem((-3.2, -2.5, 0), 30, "nhua_do")
    dep((4.3, 1.55, 0), 30)
    tem_quang_cao((-1.3, -2.995, 1.45), 180, "KHOAN CẮT BÊ TÔNG", "xxx-xxx")
    nap_cong((-.8, .55, 0)); nap_cong((3.3, -.4, 0))

    # ---- ánh sáng: chiều, mặt trời phía đường tàu xiên dọc phố, rọi lên dãy sau và nhà trên đê
    troi((.58, .70, .90), 2.6)
    nang(None, (-.58, .24, -.78), 8.0, (1, .70, .44))
    den_tuyp("Tuyp_kinh", (-1.9, 4.5, 2.55), 1.2, manh=14)
    den_bong("Den_sap_cam", (1.1, 2.35, 2.45), 10)
    den_nguoi((.4, -1.8, 2.0), (.3, .1, 1.0), 12, (1, .88, .74))

    goc = [("len_doc", (5.2, -1.5, 1.5), (-4.0, .6, 2.0), 24), ("ve_duong_tau", (-4.6, -1.3, 1.5), (4.0, .3, 1.1), 24),
           ("xe_day", (-.7, -1.7, 1.3), (-2.4, .3, .8), 28), ("hang_non", (2.3, -.9, 1.4), (3.9, 2.2, .9), 28),
           ("duong_ray", (4.0, -.9, 1.5), (7.4, .5, .2), 24),
           ("tau_duong_ngang", (.6, -2.3, 1.7), (6.8, .4, 1.9), 20, {"tau": {"at": (6.8, -9.0, .272), "rotz": 0}}),
           ("bat_mo", (-1.3, -1.1, 1.5), (-2.5, .2, .65), 30, {"bat": {"at": (-2.26, .15, .592), "rotz": 270}}),
           ("tuong_hoi", (4.4, -1.2, 1.6), (5.4, 4.7, 2.6), 24)]
    xong("Dốc chợ ven đê có đường tàu",
         "NGOÀI TRỜI: phố chợ dưới chân đê Hà Nội một buổi chiều nắng vàng, lòng phố 16 × 6 m chạy ngang (trục x): đầu trái là con dốc từ mặt đê đổ xuống (nhà trên đê, lan can), "
         "đầu phải là đường tàu cắt ngang có đường ngang lát bê tông và biển CHÚ Ý TÀU HOẢ. Hai bên: sạp cam dưới mái bạt đỏ, hàng nón lá, cửa hàng kính nhôm có giá kính, tạp hoá, "
         "tiệm sửa xe, quán phở gà, xe đạp hoa, hàng trà đá; xe đẩy hoa quả chất cam giữa phố có tấm bạt xanh rời lật mở được (dưới bạt là ổ khăn trống cho mèo con), tấm kính lớn khung gỗ cho hai người khiêng, xe máy xe ôm. Tường hồi hai dãy nhà sát ray có cửa sổ song sắt, vệt ố, dây leo. Đoàn tàu hoả (đầu máy + 2 toa) chờ khuất sau dãy nhà xa phía +Y, shot dời mã tau dọc ray x = 6,8 m để lao qua đường ngang. Hợp cảnh rượt đuổi, chợ đông, đường tàu.",
         {"giua": cho((.4, -.2), 0, ghi="giữa phố chợ, đẹp nhất cho trung/cận cảnh"),
          "trai": cho((-.25, .1), 25, ghi="bên trái, nói chuyện với giua (cạnh xe đẩy)"),
          "phai": cho((1.3, .05), -25, ghi="bên phải, trước sạp cam"),
          "xe_day": cho((-3.65, .15), 90, ghi="đứng sau tay đẩy xe hoa quả, quay về phía đường tàu"),
          "ban_non": cho((4.75, 1.80), -15, .27, "bà bán nón ngồi ghế nhựa thấp cạnh hàng nón"),
          "sap_cam": cho((1.0, 1.25), 0, ghi="đứng trước sạp cam"),
          "truoc_ray": cho((4.6, -.2), 90, ghi="sát đường ngang, nhìn sang đường ray"),
          "dau_doc": cho((-7.3, 0), 90, ghi="chân dốc đê (chạy xuống từ đây)")}, goc=goc)
