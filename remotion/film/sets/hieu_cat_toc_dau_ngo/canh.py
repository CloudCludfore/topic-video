"""Hiệu cắt tóc nam nhỏ đầu ngõ Hà Nội, sáng nắng: cửa sắt xếp mở ra ngõ, ghế cắt tóc da đỏ trước bàn gương dài."""
from bo_do import *  # noqa: F403
from ha_noi import *  # noqa: F403
from kho_do import *  # noqa: F403
from do_hieu import *  # noqa: F403


def build():
    bat_dau("HIEU_CAT_TOC_DAU_NGO", seed=21)
    vat_lieu()
    son_tuong("tuong", (.42, .56, .47), c2=(.34, .46, .38), loang=.65, am=.75)
    gach_men("san", (.56, .52, .44), (.36, .30, .22), o_gach=.6, bong=.12)
    gach_op("op_chan", (.60, .60, .55), rong=.20, cao=.20, ban=.6)
    anh_ve("anh_ho", ve_ho_guom(), nham=.6)

    # phòng 5.2 × 4.5 m, cao 3.0: cửa sắt xếp to ở tường trái mở ra ngõ, gương ở tường sau
    cd = lo("trai", -1.75, .45, 0, 2.55)
    phong(-2.6, 2.6, -2.3, 2.2, 3.0, [cd], len_chan=("op_chan", .9))
    cua_di(cd, "sat_xep", "sat", mo=82)
    pho_doi_dien("trai", 5.6, 0, mau=((.70, .50, .18), (.62, .30, .22), (.36, .52, .44), (.72, .64, .46)), seed=14)
    xe_may((-3.7, -.9, 0), 0, "nhua_xanh")

    # ---- tường sau: bàn gương + ghế cắt tóc (chỗ chính)
    ban_guong_cat_toc((-.35, 2.2, 0), 0, 1.9)
    with dong("ghe"):
        ghe_cat_toc((-.35, 1.12, 0), 180)
    dung_cu_cat_toc((-.40, 1.98, .815), 4)
    toc_roi((-.35, 1.05, 0), 70, .7)
    o_dien((.75, 2.2, 1.05))
    den_tuyp("Tuyp_guong", (-.35, 1.98, 2.18), 1.2)

    # góc sau trái: giá khăn, ghế nhựa chồng, cột sọc
    gia_treo_khan((-2.05, 2.2, 1.75))
    ghe_nhua((-2.2, 1.85, 0), 12, "nhua_xanh", cao=3)
    cot_den_cat_toc((-2.6, 1.35, 1.95), 90)
    non_la_treo((-2.6, .85, 1.62), 90)
    choi_hot_rac((-2.35, .95, 0), 80)

    # góc sau phải: tủ thấp, khăn, phích, wifi, bảng giá, đồng hồ, ảnh Hồ Gươm
    tu_ke((1.55, 2.0, 0), 0, 1.15, .40, .92, 2, "go_sang", ho=1, ten="tủ đồ")
    chong_khan((1.25, 1.98, .92), 8)
    phich((1.72, 2.02, .92), 20)
    bo_wifi((2.0, 2.05, .92), -10)
    bang_gia_cat_toc((1.55, 2.2, 1.55), 0)
    dong_ho((1.40, 2.2, 2.42), gio=(8, 10), khung="nhua_trang", R=.14)
    tranh((.75, 2.2, 2.38), 0, .48, .32, "anh_ho", "go_x", .03)
    ke_tuong_phai((2.1, 2.2, 2.0), 0)

    # ---- tường phải: ghế băng chờ, áp phích, điều hoà, lịch
    ghe_bang_cho((2.39, .22, 0), -90, 1.4)
    non_bao_hiem((2.40, .78, .44), 30, "nhua_do")
    poster_kieu_toc((2.6, .05, 1.55), -90)
    dieu_hoa((2.6, .35, 2.28), -90)
    lich_bloc((2.6, 1.45, 1.65), -90, ngay="24", thang="THÁNG MƯỜI HAI")
    o_dien((2.6, -.75, 1.05), -90, n=2)
    tem_quang_cao((2.6, -1.25, 1.35), -90, "KHOAN CẮT BÊ TÔNG", "xxx-xxx")
    quat_cay((2.28, 1.42, 0), -130, 1.25)
    ao_mua((2.6, -1.55, 1.62), -90)
    moc_treo_tui((2.6, -.45, 1.7), -90)
    with khoi("dây điện tường", (0, 0, 0), treo=True, chan=False):
        tube("Day_dien", [(2.58, .75, 2.28), (2.58, 1.95, 2.28), (2.58, 1.95, 2.9), (1.0, 2.18, 2.9)], .006, "nhua_trang", seg=6)
    thung_nuoc((2.28, -1.15, 0), -80)

    # ---- cửa ra ngõ: dép, túi chợ
    dep((-2.25, -1.05, 0), 70, "nhua_xanh")
    dep((-2.05, -.25, 0), 110, "nhua_do")
    tui_nilon((-2.2, -2.0, 0), 30)
    quat_tran((1.1, .3, 3.0), .22)

    # ---- ánh sáng: nắng sáng xiên vào qua cửa sắt bên trái, góc phải và trần tối hơn
    troi((.62, .72, .86), 1.4)
    nang(cd, (.45, .18, -.87), 7, (1, .80, .56))
    cua_sang(cd, 18, (.78, .88, 1), xuong=.25)
    den_phu("Phu", (.6, -2.1, 2.5), (.2, .9, .8), 4, (1, .86, .70), (2.4, 1.0))
    hat("Am_phai", (1.7, .2, 1.3), (2.6, .2, .5), 2.5, (1, .78, .55), (1.0, .5))
    den_nguoi((.6, -1.4, 1.9), (-.35, .9, 1.0), 14)
    bui_nang(cd, 160)

    goc = [("ghe_guong", (-.35, -1.4, 1.45), (-.35, 1.9, 1.15), 30),
           ("ra_ngo", (1.4, -.9, 1.45), (-2.6, -.6, 1.15), 28),
           ("tuong_phai", (-.9, -1.3, 1.5), (2.6, .5, 1.2), 30)]
    xong("Hiệu cắt tóc đầu ngõ",
         "Hiệu cắt tóc nam nhỏ đầu ngõ Hà Nội, sáng nắng: cửa sắt xếp mở ra ngõ với dãy nhà ống đối diện, ghế cắt tóc da đỏ chân bơm trước bàn gương "
         "dài có tông đơ, kéo, chai keo xịt; giá khăn choàng, cột sọc đỏ xanh, bảng giá, áp phích kiểu tóc, ghế băng chờ, điều hoà, tóc vương trên sàn.",
         {"ghe": cho((-.35, 1.12), 180, .555, "Tí ngồi ghế cắt tóc, quay mặt vào gương (quay ra cửa: huong 90)"),
          "tho": cho((.62, .78), -140, ghi="bác Sáu đứng sau-phải ghế cắt tóc"),
          "giua": cho((.05, -.55), 0, ghi="giữa hiệu, đẹp nhất cho trung/cận cảnh"),
          "trai": cho((-1.15, -.45), 25, ghi="bên trái gần cửa, nói chuyện với giua"),
          "phai": cho((1.2, -.6), -25, ghi="bên phải, trước ghế băng"),
          "cua": cho((-2.05, -.75), 70, ghi="ngưỡng cửa sắt ra ngõ (hàng xóm ghé nhìn vào)"),
          "ghe_cho": cho((2.39, .05), -90, .44, "ngồi ghế băng chờ, quay vào giữa hiệu")}, goc=goc)
