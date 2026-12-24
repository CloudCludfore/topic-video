"""Phòng khách tầng trệt nhà ống Hà Nội, buổi tối: cửa sắt xếp mở ra ngõ, xe máy dựng trong nhà, bộ salon gỗ, bàn trà, TV, bàn thờ."""
import math

from bo_do import *
from ha_noi import *
from do_cu import *


def phich(loc, yaw=0):
    """Phích nước nóng vỏ nhựa đỏ, nắp trắng (món tự dựng)."""
    with khoi("phích nước", loc, yaw):
        lathe("Than", [(0, 0), (.058, 0), (.062, .015), (.062, .27), (.05, .30), (.034, .315), (0, .315)], "nhua_do")
        lathe("Dai", [(.064, .04), (.066, .05), (.066, .23), (.064, .24)], "nhua_trang", seg=40)
        lathe("Nap", [(0, .31), (.036, .31), (.04, .33), (.036, .36), (0, .365)], "nhua_trang", seg=32)
        tube("Quai", [(.062, 0, .25), (.10, 0, .23), (.105, 0, .12), (.062, 0, .09)], .009, "nhua_trang", seg=8)


def dieu_khien(loc, yaw=0):
    """Điều khiển TV nằm trên bàn trà."""
    with khoi("điều khiển", loc, yaw, chan=False):
        box("Vo", (-.022, -.085, 0), (.022, .085, .016), "nhua_den", .006)
        for i in range(4):
            for j in range(3):
                box("Nut", (-.016 + .012 * j, -.05 + .022 * i, .016), (-.008 + .012 * j, -.04 + .022 * i, .019), "nhua_xanh" if i == 3 else "nhua_trang", .001)


def ao_mua(loc, yaw=0):
    """Áo mưa cánh dơi treo trên móc cạnh cửa, mũ bảo hiểm treo cùng (món tự dựng, kể chuyện trời sắp mưa)."""
    with khoi("áo mưa", loc, yaw, treo=True, chan=False):
        tube("Moc", [(0, 0, 0), (0, -.06, -.01), (0, -.07, .03)], .006, "sat", seg=6)
        box("De_moc", (-.025, -.008, -.03), (.025, 0, .03), "go_x", .003)
        goi("Than_ao", (.30, .07, .78), "nhua_xanh", (0, -.07, -.40), (0, 0, 0), vuong=2.6)
        goi("Nep_trai", (.16, .05, .62), "nhua_xanh", (-.13, -.075, -.46), (0, .14, 0), vuong=2.4)
        goi("Nep_phai", (.16, .05, .66), "nhua_xanh", (.13, -.08, -.48), (0, -.12, 0), vuong=2.4)
        goi("Mu_ao", (.17, .09, .15), "nhua_xanh", (0, -.06, -.02), vuong=2.4)


def day_dien():
    """Dây điện ghim dọc tường, đi từ trần xuống ổ cắm sau TV."""
    with khoi("dây điện", treo=True, chan=False):
        tube("Day", [(2.45, 2.185, 2.95), (.45, 2.185, 2.95), (.42, 2.185, 2.9), (.42, 2.185, .42)], .005, "nhua_trang", seg=6)
        tube("Day2", [(-2.585, -1.8, 2.95), (-2.585, -.9, 2.95), (-2.585, -.88, 2.45)], .004, "nhua_den", seg=6)
        for i in range(9):
            box("Ghim", (2.3 - .22 * i, 2.18, 2.94), (2.31 - .22 * i, 2.2, 2.96), "nhua_trang", .001)


def build():
    bat_dau("PHONG_KHACH_NHA_ONG", seed=11)
    vat_lieu()
    son_tuong("tuong", (.60, .50, .28), loang=.65, am=.75)
    gach_men("san", (.60, .54, .44), (.42, .34, .24), o_gach=.6, bong=.09)
    anh_ve("hinh_tv", ve_tv())
    anh_ve("tranh_ho", ve_ho_guom())
    anh_ve("anh_gd", ve_anh_gia_dinh())
    anh_ve("anh_be", ve_anh_be())
    anh_ve("giay_khen", ve_giay_khen())
    emis("den_cua", (1, .6, .26), 3.5)
    vat_o("o_chan", (.52, .43, .24), (.16, .12, .05), 1.0, .45)
    vat_o("o_tay", (.55, .46, .26), (.10, .08, .05), 1.0, .35)
    # phòng 5.2 × 4.6 m, cửa sắt xếp ở tường sau mở ra ngõ
    cd = lo("sau", -2.4, .05, 0, 2.45)
    phong(-2.6, 2.6, -2.4, 2.2, 3.1, [cd], len_chan=("go_x", .09))
    khung_cua(cd, "sat", .05, .02)
    cua_di(cd, "sat_xep", "sat", mo=72)
    pho_doi_dien("sau", 3.6, 0, seed=8)
    # bậc cửa đá
    box("Bac_cua", (-2.45, 2.2, -.004), (.1, 2.42, .03), "da", .004)
    # xe máy dựng sát cửa, đồ ra vào
    xe_may((-1.55, 1.58, 0), 90, "nhua_do")
    non_bao_hiem((-2.32, .98, .42), 40, "nhua_trang")
    for i, (x, y, a, m) in enumerate(((-.45, 2.28, -20, "nhua_xanh"), (-.8, 2.34, 35, "nhua_do"), (-1.15, 2.27, 170, "nhua_den"), (-.25, 2.0, 80, "nhua_xanh"))):
        dep((x, y, .03 if y > 2.2 else 0), a, m)
    ao_mua((-2.6, 1.95, 1.75), 90)
    # góc ngồi: băng salon gỗ sát tường trái, bàn trà, ghế đơn bên phải
    salon_go((-2.25, .3, 0), 90, 1.6, "vai_do")
    salon_go((2.25, .15, 0), -90, .65, "vai_do", ten="ghế salon đơn")
    ban((-1.45, .3, 0), 92, 1.0, .55, .42, "go")
    bo_am_chen((-1.45, .42, .42), 95)
    phich((-1.48, -.05, .42), 20)
    dieu_khien((-1.33, .72, .42), 70)
    goi("Goi_tua", (.42, .14, .36), "vai_be", (-2.42, .85, .58), (0, .25, math.radians(90)), vuong=4)
    with khoi("cặp sách", (-2.0, -.55, 0)):
        goi("Cap", (.32, .16, .38), "vai_xanh", (0, 0, .19), (0, 0, .2), vuong=6)
        goi("Tui", (.24, .05, .14), "vai_xanh", (.02, -.09, .14), (0, 0, .2), vuong=5)
    # tường sau phải: kệ TV, TV đang chiếu dự báo thời tiết, bàn thờ trên cao
    tu_ke((1.35, 1.99, 0), 0, 1.6, .4, .5)
    tivi((1.35, 1.97, .5), 0, 43, hinh="hinh_tv")
    bo_wifi((.75, 2.0, .5), 15)
    cay_la((2.3, 1.85, 0), 1.05, "kim_tien", "dat_nung", seed=3)
    ban_tho((1.35, 2.2, 1.95), 0, .95)
    o_dien((.42, 2.2, .35))
    giay_khen((.78, 2.2, 1.42))
    tranh((1.9, 2.2, 1.45), 0, .24, .32, "anh_be", "go_x", .025)
    tu_ke((2.3, 1.05, 0), -90, .7, .32, .95, 2, "go", ten="tủ giày")
    non_bao_hiem((2.3, 1.15, .95), -60, "nhua_den")
    o_dien((2.2, 2.2, 1.2), n=2)
    day_dien()
    lich_bloc((2.6, 1.25, 1.55), -90, ngay="15", thang="THÁNG SÁU")
    dieu_hoa((2.6, .15, 2.35), -90)
    quat_cay((2.2, -.85, 0), -125)
    tranh((-2.6, .3, 1.55), 90, .72, .51, "anh_gd", "go_x", .03)
    dong_ho((-2.6, -1.0, 2.25), 90, gio=(7, 50))
    tranh((1.35, 2.2, 2.62), 0, .5, .34, "tranh_ho", "vang")
    tham((-.75, .25, 0), 6, 1.35, .9, "chieu", "vai_do")
    ghe_nhua((-2.25, -1.3, 0), 15, cao=3)
    # đồ lặt vặt mép sàn phía trước
    thung_nuoc((-1.9, -1.6, 0), 8)
    tui_nilon((-1.45, -1.75, 0), -25)
    chau_quan_ao((1.95, -1.55, 0), 20)
    choi_hot_rac((2.4, -1.85, 0), -90)
    dep((1.45, -1.75, 0), 140, "nhua_den")
    # dấu thời gian trên tường: ố chân tường, bẩn quanh công tắc, tem dán
    vet("O1", "sau", 1.0 + .3, .22, 1.1, .45, "o_chan")
    vet("O2", "trai", 1.6, .28, .8, .55, "o_chan")
    vet("O3", "phai", -.3, .25, 1.4, .5, "o_chan")
    vet("O4", "trai", -1.7, .3, .9, .6, "o_chan")
    vet("O5", "phai", 1.7, .2, .5, .38, "o_chan")
    o_dien((.35, 2.2, 1.3), n=2)
    vet("Ban_cong_tac", "sau", .35, 1.29, .3, .26, "o_tay")
    vet("Ban_o", "sau", 2.2, 1.19, .28, .24, "o_tay")
    tem_quang_cao((.62, 2.2, .95), 0, "KHOAN CẮT BÊ TÔNG", "098 765 4321")
    tem_quang_cao((.3, 2.2, .72), 0, "THÔNG TẮC CỐNG", "091 234 5678", "vang", "nhua_den", .13, .06)
    tem_quang_cao((2.6, -.35, 1.1), -90, "HÚT BỂ PHỐT", "097 111 2233", "nhua_trang", "giay_do", .14, .06)
    tem_tron([(.75, 1.784, .32), (.82, 1.784, .27), (1.9, 1.784, .36)], ("nhua_xanh", "vang", "nhua_do"))
    # nhà đối diện: vài ô cửa sáng đèn vàng
    o_cua_sang("cửa sáng 1", -2.05, -1.35, .95, 2.05, 3.3)
    o_cua_sang("cửa sáng 2", -.75, -.15, 1.25, 2.15, 3.3, rem=False)
    o_cua_sang("cửa sáng 3", -1.6, -1.0, 3.05, 3.7, 3.3)
    # ánh sáng: buổi tối, đèn tuýp trần là chính, ngõ xanh tối ngoài cửa, đèn ngõ vàng
    troi((.03, .045, .09), .35)
    nang(cd, (.15, -.75, -.55), .02)
    cua_sang(cd, 9, (.30, .40, .75))
    den_tuyp("Tuyp", (1.0, 1.3, 3.03), 1.2, manh=1.8)
    quat_tran((-.9, -.2, 3.1), .4)
    with khoi("đèn ngõ", treo=True, chan=False):
        tube("Can_den", [(-.9, 6.0, 2.55), (-.9, 5.7, 2.6)], .012, "sat", seg=6)
        lathe("Chao_den", [(0, 0), (.13, -.06), (.12, -.065), (0, -.005)], "sat", (-.9, 5.7, 2.6))
    den_bong("Den_ngo", (-.9, 5.7, 2.52), 45)
    hat("Ngo_san", (-1.1, 4.0, 2.4), (-1.1, 3.6, 0), 6, (1, .7, .4), (2.4, 1.2))
    hat("Ngo_mat_tien", (-1.1, 3.0, 2.2), (-1.1, 5.8, 1.6), 5, (1, .75, .5), (3.0, 1.5))
    den_phu("Phu", (.4, -2.2, 2.5), (.6, .6, .7), .6, (1, .86, .7), (2.2, 1.0))
    # đèn thả vàng trên bàn trà: vùng sáng ấm chính của phòng
    with khoi("đèn thả", treo=True, chan=False):
        tube("Day_den", [(-1.45, .3, 3.1), (-1.45, .3, 2.3)], .004, "nhua_den", seg=6)
        lathe("Chao", [(.02, 0), (.05, -.02), (.16, -.14), (.165, -.15), (.15, -.15), (.045, -.03), (0, -.025)], "nhua_trang", (-1.45, .3, 2.3), seg=40)
    den_bong("Den_ban_tra", (-1.45, .3, 2.2), 150, (1, .6, .3))
    hat("Ban_tra_vung", (-1.45, .3, 2.1), (-1.45, .3, 0), 22, (1, .62, .32), (1.0, .9))
    hat("Ngo", (-1.2, 4.2, 2.4), (-1.2, 5.8, 1.2), 4, (1, .7, .4), (2.6, 1.5))
    den_nguoi((-1.0, -1.9, 1.9), (.1, -.45, 1.0), 7)
    hat("TV", (1.35, 1.7, .9), (1.1, .2, 0), 18, (.25, .45, 1), (1.0, .6))
    hat("TV_tu", (1.0, .7, .7), (1.6, 1.8, .3), 6, (.3, .5, 1), (.9, .4))
    hat("Ban_tho", (1.35, 1.9, 2.05), (1.35, 1.0, 2.4), 2.5, (1, .4, .2), (.8, .3))
    hat("Ban_tho_tuong", (1.35, 1.5, 2.1), (1.35, 2.2, 2.6), 6, (1, .55, .28), (.9, .3))
    goc = [("ban_tra", (-.3, -1.3, 1.25), (-1.7, .4, .5), 30), ("cua_ngo", (.6, -1.1, 1.5), (-1.2, 2.4, 1.1), 30),
           ("tv_ban_tho", (.2, -1.0, 1.5), (1.4, 2.1, 1.4), 32),
           ("mep_truoc", (.2, -2.2, 1.35), (-1.2, -1.0, .2), 24),
           ("o_tuong", (1.2, -1.0, .9), (2.6, -.3, .3), 30)]
    xong("Phòng khách nhà ống", "Phòng khách tầng trệt một nhà ống trong ngõ Hà Nội, buổi tối trước cơn mưa: cửa sắt xếp mở ra ngõ, xe máy dựng sát cửa, "
         "dép để ở bậc, bộ salon gỗ và bàn trà có ấm chén, phích; TV chiếu dự báo thời tiết, bàn thờ trên cao, quạt cây, điều hoà, đèn tuýp.",
         {"giua": cho((.25, -.65), 0, ghi="giữa phòng, đẹp nhất cho trung/cận cảnh"),
          "trai": cho((-.85, -.6), 25, ghi="bên trái, nói chuyện với \"giua\""),
          "phai": cho((1.3, -.7), -25, ghi="bên phải, cạnh quạt cây"),
          "cua": cho((.1, 1.2), 180, ghi="trước cửa ra ngõ, nhìn ra ngõ; chạy ra: path từ [0.3, -0.5] tới [-0.2, 2.3] (vướng xe máy bên trái)"),
          "ghe_dai": cho((-2.2, .05), 90, .42, "ngồi/nằm trên băng salon gỗ, quay về bàn trà"),
          "ghe_don": cho((2.2, .15), -90, .42, "ngồi ghế salon đơn bên phải, quay vào phòng")}, goc=goc)
