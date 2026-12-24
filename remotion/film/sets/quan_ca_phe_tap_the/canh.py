"""Quán cà phê trứng nhỏ trong khu tập thể cũ Hà Nội, sáng Chủ nhật nắng vàng."""
import math

from bo_do import *  # noqa: F403
from ha_noi import *  # noqa: F403
from do_quan import *  # noqa: F403


def build():
    bat_dau("QUAN_CA_PHE_TAP_THE", seed=17)
    vat_lieu()
    vat_lieu_quan()

    # Tường vôi vàng Hà Nội cũ có mảng loang hữu cơ & vệt ẩm chân tường (không dùng tấm dán vuông); sàn gạch bông sao cổ điển
    tuong_tap_the("tuong")
    gach_bong("san", kieu="sao", mau=((.62, .55, .42), (.042, .115, .118), (.36, .115, .058), (.48, .35, .16)), o_gach=.20, cu=.54)

    # Các bức ảnh cũ, tranh phố cổ & nền bảng thực đơn riêng của quán
    anh_ve("anh_cau_be", ve_anh_cau_be_bot_trung(), nham=.50)
    anh_ve("anh_pho_xua", ve_anh_pho_xua(), nham=.55)
    anh_ve("anh_tap_the", ve_anh_tap_the_xua(), nham=.55)
    anh_ve("tranh_phin", ve_tranh_phin(), nham=.65)
    anh_ve("tranh_pho_co", ve_pho_co(), nham=.62)
    anh_ve("nen_bang_gia", ve_nen_bang_gia(), nham=.80)

    # Phòng 5.6 × 4.6 m, cao 3.05 m: cửa sổ chuồng cọp bên phải đón nắng sáng, cửa gỗ xanh bên trái ra hành lang khu tập thể
    cs = lo("phai", .05, 1.75, .78, 2.15)
    cd = lo("trai", -1.10, -.20, 0, 2.12)
    phong(-2.8, 2.8, -2.4, 2.2, 3.05, [cs, cd], len_chan=("go_x", .09))

    # Cửa sổ chuồng cọp khu tập thể + cửa gỗ pa-nô xanh mở sát tường + khung cảnh ngoài cửa
    cua_so(cs, "chuong_cop", khung="khung", sat="sat", so_song=9, bau="da")
    cua_di(cd, "go", mat="khung", mo=155, tay="sat", ban_le="b")
    hanh_lang(cd, sau=1.8, san="hanh_lang", rong=.7)
    pho_doi_dien("phai", xa=6.0, tang=1, seed=12)
    rem(cs, "rem", mo=.86, du=.14, cham=.65)
    chau_cay_cua_so((3.18, .38, .77), seed=3, cao=.34)
    chau_cay_cua_so((3.22, 1.42, .77), seed=8, cao=.38)

    # ---------------- QUẦY PHA CHẾ (GÓC SAU-TRÁI) ----------------
    quay_pha_che()
    bo_danh_trung((-1.62, 1.12, .92), yaw=8)
    bo_phin_ca_phe((-1.08, 1.10, .92), yaw=-6)
    coc_ca_phe_trung((-.76, 1.02, .92), yaw=15, co_hoi=True, co_thia=True, ten="cốc quầy 1")
    coc_ca_phe_trung((-.68, 1.18, .92), yaw=-20, co_hoi=False, co_thia=True, ten="cốc quầy 2")
    bep_am_nuoc((-2.35, 2.02, .85), yaw=5)
    phich_rang_dong((-1.88, 2.04, .85), yaw=35)
    bo_am_chen((-1.15, 2.03, .85), yaw=-8)
    # Bảng thực đơn hạ vừa tầm để tròn khung nguoi_quay + đèn thả men xanh lệch trái không che chữ
    bang_thuc_don((-1.62, 2.20, 2.18), yaw=0)
    den_tha_men_xanh((-1.88, 1.05, 2.22), tran_z=3.05)

    # ---------------- BỘ BÀN GHẾ CẠNH CỬA SỔ (CHỖ BỐNG & ÔNG NGỒI) ----------------
    ban_go_thap((2.02, 1.02, 0), yaw=3, dai=.80, rong=.56, cao=.50, ten="bàn cạnh cửa sổ")
    ghe_go_thap((2.02, 1.80, 0), yaw=-8, cao=.34, ten="ghế Bống cạnh cửa sổ")
    ghe_go_thap((1.12, 1.02, 0), yaw=82, cao=.34, ten="ghế ông")
    coc_ca_phe_trung((2.06, 1.15, .50), yaw=-18, co_hoi=True, co_thia=True, ten="cốc cà phê Bống")
    coc_ca_phe_trung((1.84, .98, .50), yaw=18, co_hoi=True, co_thia=True, ten="cốc cà phê ông")
    khay_do_ban((2.24, .88, .50), yaw=-12, co_tra=True)

    # ---------------- BỘ BÀN GHẾ PHỤ & MẢNG TƯỜNG PHẢI (3 TẦNG ĐẦY ĐỦ) ----------------
    ban_go_thap((2.24, -.78, 0), yaw=-8, dai=.60, rong=.48, cao=.48, ten="bàn gỗ nhỏ phải")
    ghe_go_thap((2.18, -.20, 0), yaw=-16, cao=.34, ten="ghế phụ 1")
    ghe_go_thap((2.20, -1.32, 0), yaw=165, cao=.34, ten="ghế phụ 2")
    khay_do_ban((2.24, -.76, .48), yaw=14, co_tra=True, co_bao=True)
    cay_la((2.58, .36, 0), cao=.66, kieu="luoi_ho", chau="dat_nung", seed=9)
    # Tranh phố cổ + kệ gỗ đựng hộp trà/ấm cũ + móc treo túi vải bố lấp đầy mảng tường phải
    anh_khung_co_bang_ten((2.80, -.82, 1.44), -90, .42, .50, "tranh_pho_co", khung="go_x")
    ke_tuong_phai((2.80, -.82, 2.08), -90)
    moc_treo_tui((2.80, -1.52, 1.54), -90)

    ban_go_thap((-2.12, -1.62, 0), yaw=11, dai=.54, rong=.46, cao=.46, ten="bàn gỗ góc trái")
    ghe_go_thap((-1.62, -1.58, 0), yaw=-72, cao=.34, ten="ghế góc trái")
    ghe_nhua((-2.52, -1.46, 0), yaw=22, mat="nhua_do", cao=2)

    # ---------------- TƯỜNG KỶ NIỆM SAU-PHẢI (BỨC ẢNH CŨ CẬU BÉ DÍNH BỌT TRỨNG!) ----------------
    # Kệ gỗ thấp sát tường dưới mảng ảnh (tạo tầng thấp ấm áp với bình sen khô, sách báo, giỏ mây)
    ke_thap_ky_niem((.86, 2.02, 0), yaw=0)
    # Tấm ảnh nhân vật chính ngang tầm mắt, hứng ánh nắng sáng rọi xiên từ cửa sổ phải
    anh_khung_co_bang_ten((1.18, 2.20, 1.54), 0, .44, .54, "anh_cau_be", khung="go_x", chu="Hà Nội, 1972")
    anh_khung_co_bang_ten((.42, 2.20, 1.66), 0, .48, .34, "anh_pho_xua", khung="go_cu_x")
    anh_khung_co_bang_ten((.46, 2.20, 1.16), 0, .28, .36, "anh_tap_the", khung="nhua_den")
    anh_khung_co_bang_ten((1.90, 2.20, 1.62), 0, .30, .38, "tranh_phin", khung="khung")
    # Đồng hồ (8h25 sáng Chủ nhật) và lịch bloc đặt cao hơn đầu quạt cây để không bị che
    dong_ho((-.18, 2.20, 2.48), 0, R=.16, gio=(8, 25), khung="go_x")
    lich_bloc((-.18, 2.20, 1.76), 0, ngay="15", thang="THÁNG MƯỜI")
    quat_cay((-.16, 1.86, 0), yaw=-20, cao=1.18, mat="nhua_trang", canh="nhua_xanh")
    ke_treo_chau_cay((2.46, 2.20, 1.74), 0)
    cay_la((2.46, 2.06, 1.762), cao=.42, kieu="trau_ba", chau="dat_nung", seed=5)

    # ---------------- TƯỜNG TRÁI, LỐI RA VÀO, DẦM TRẦN & CHI TIẾT THỜI GIAN ----------------
    dam_tran_tap_the()
    bang_dien_day_noi()
    # Biển gỗ treo cao trên bảng điện (thoát hẳn mép trên cánh cửa mở) + cặp mẹt tre đan trang trí tường trái
    bien_go_cua((-2.80, .92, 2.24), 90)
    met_tre_treo((-2.80, 1.50, 1.94), 90, R=.19)
    met_tre_treo((-2.80, 1.82, 1.62), 90, R=.13)
    non_la_treo((-2.80, -1.36, 1.58), 90)
    o_dien((.15, 2.20, 1.24), 0, n=3)
    o_dien((2.80, -.32, 1.18), -90, n=2)
    tam_tham_cua((-2.48, -.65, 0), yaw=90)
    dep((-2.56, -.96, 0), yaw=68, mat="nhua_xanh")
    cay_la((-2.52, .62, 0), cao=.88, kieu="kim_tien", chau="dat_nung", seed=11)
    choi_goc((-2.58, -1.96, 0), yaw=88)
    quat_tran((.22, .12, 2.88), day=.32, mat="khung")

    # ---------------- ÁNH SÁNG: TƯƠNG PHẢN SÂU (PHẢI NẮNG VÀNG RỰC, TRÁI & TRẦN TỐI ẤM + ĐÈN QUẦY) ----------------
    troi((.54, .70, .90), 1.25)
    nang(cs, huong=(-.78, -.16, -.60), manh=12.8, mau=(1.0, .77, .48), mem=.013)
    cua_sang(cs, manh=30, mau=(.78, .88, 1.0), ngang=-.10, xuong=.36)
    den_phu("Phu_mem", (-.80, -2.10, 2.25), (.60, .80, .70), manh=2.5, mau=(1.0, .85, .68), co=(2.2, 1.0))
    den_nguoi((-.65, -1.85, 1.85), (.05, -.55, 1.05), manh=11, mau=(1.0, .86, .68), co=(.7, .7))
    den_bong("Den_quay", (-1.88, 1.05, 2.18), manh=65, mau=(1.0, .62, .25), mat="bong_den", R=.030)
    hat("Hat_quay", (-1.58, 1.10, 2.02), (-1.55, 1.10, .90), manh=26, mau=(1.0, .66, .30), co=(1.1, .55))
    hat("Hat_bang", (-1.62, 1.48, 2.14), (-1.62, 2.20, 2.18), manh=12, mau=(1.0, .74, .40), co=(1.1, .35))
    hat("Hat_anh", (2.55, 1.25, 1.98), (1.18, 2.20, 1.42), manh=20, mau=(1.0, .82, .54), co=(.55, 1.15))
    hat("Hat_hl", (-3.55, -.65, 2.35), (-3.05, -.65, .50), manh=8, mau=(.72, .82, .95), co=(.8, .8))
    tia_nang(cs, khe=6, manh=.015, day_duoi=.48)
    bui_nang(cs, n=220)

    goc = [
        ("quay_pha", (-.55, -.85, 1.38), (-1.65, 1.45, 1.20), 28),
        ("ban_nang", (.55, -.45, 1.28), (2.02, 1.12, .65), 32),
        ("anh_cu", (1.18, .62, 1.54), (1.18, 2.20, 1.52), 44),
    ]

    xong(
        "Quán cà phê trứng khu tập thể cũ",
        "Quán cà phê trứng nhỏ trong khu tập thể cũ Hà Nội, sáng Chủ nhật nắng vàng: tường vôi vàng ố cũ, sàn gạch bông sao cổ điển, "
        "quầy pha chế gỗ nan dọc với bảng thực đơn, bộ đánh trứng, phin cà phê và đèn thả men xanh; kệ gỗ thấp bình sen khô, bàn ghế gỗ thấp "
        "cạnh cửa sổ chuồng cọp đón vệt nắng sáng rơi lên hai cốc cà phê trứng bốc hơi, và mảng tường treo tấm ảnh cũ cậu bé dính bọt trứng.",
        {
            "giua": cho((.05, -.55), 0, ghi="giữa quán, rìa vệt nắng — đẹp nhất cho trung/cận cảnh"),
            "ghe_cua_so": cho((2.02, 1.80), 0, .34, "Bống ngồi ghế gỗ thấp cạnh cửa sổ đón nắng, nhìn mặt bàn và ảnh cũ"),
            "quay": cho((-1.62, 1.63), 0, ghi="cô chủ quán đứng sau quầy pha chế đánh trứng"),
            "ghe_ong": cho((1.12, 1.02), 82, .34, "ông ngồi ghế gỗ thấp cạnh bàn cửa sổ, quay sang Bống"),
            "trai": cho((-1.00, -.35), 28, ghi="bên trái giữa quán, đối thoại với giua hoặc nhìn về quầy"),
            "phai": cho((1.12, -.62), -25, ghi="bên phải gần vệt nắng trên sàn gạch bông"),
            "cua": cho((-2.12, -.65), 85, ghi="vừa bước qua cửa gỗ xanh từ hành lang khu tập thể vào quán"),
        },
        goc=goc,
    )
