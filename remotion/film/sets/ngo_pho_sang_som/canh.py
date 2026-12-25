"""Ngõ phố cũ Hà Nội buổi sáng nắng: hai dãy nhà ống san sát, quán phở, tiệm sửa xe, tạp hoá, hàng xôi, cột điện chằng dây, hoa giấy. NGOÀI TRỜI."""
from bo_do import *  # noqa: F403
from ha_noi import *  # noqa: F403
from ngo_pho import *  # noqa: F403
from kho_do import *  # noqa: F403


def build():
    bat_dau("NGO_PHO_SANG_SOM", seed=41)
    vat_lieu()
    vat_lieu_pho()
    nen_ngo("san", (.32, .29, .25), uot=.6)

    # lòng ngõ 15 × 5 m, chạy theo trục x; máy quay đứng trong ngõ
    ngoai_troi(-7.5, 7.5, -2.5, 2.5)
    nen_ngoai((-15, -2.5), (-7.5, 2.5))
    nen_ngoai((7.5, -2.5), (15, 2.5))
    nen_ngoai((-15, -5), (-9.5, -2.5)); nen_ngoai((-15, 2.5), (-9.5, 6))
    nen_ngoai((9.5, -7), (15, -2.5)); nen_ngoai((9.5, 2.5), (15, 5))

    # ---- dãy sau (nhìn thấy nhiều nhất)
    nha_ong("sau", -9.5, -6.1, 3, "go", "voi_ngoc", "chop_nau", "chop_nau", "hoa_sat", 3, "21", seed=11)
    nha_ong("sau", -6.1, -2.3, 3, "quan", "voi_vang", "chop_xanh", ban_cong="hoa_sat", cay=4, so="19", trong=quan_pho, seed=12)
    nha_ong("sau", -2.3, 1.1, 4, "go", "voi_kem", "chop_xanh", "chop_xanh", "cop", 3, "17", seed=13)
    nha_ong("sau", 1.1, 4.7, 3, "quan", "voi_xanh", "chop_nau", ban_cong="hoa_sat", cay=3, so="15", trong=tiem_tap_hoa, seed=14)
    nha_ong("sau", 4.7, 9.5, 3, "cua_xep", "voi_hong", "chop_lam", "chop_xanh", "hoa_sat", 4, "13", seed=15)
    # ---- dãy trước (sau lưng máy, thấy khi quay dọc ngõ)
    nha_ong("truoc", -9.5, -5.6, 3, "cua_cuon", "voi_kem", "chop_xanh", "nhom", "cop", 2, "20", seed=21)
    nha_ong("truoc", -5.6, -1.9, 2, "quan", "voi_xi", "chop_lam", ban_cong="hoa_sat", cay=3, so="18", trong=tiem_sua_xe, seed=22)
    nha_ong("truoc", -1.9, 1.7, 2, "go", "voi_vang", "chop_nau", "chop_nau", "hoa_sat", 4, "16", seed=23)
    nha_ong("truoc", 1.7, 5.5, 3, "cua_xep", "voi_ngoc", "chop_xanh", "chop_lam", "cop", 3, "14", seed=24)
    nha_ong("truoc", 5.5, 9.5, 2, "cua_cuon", "voi_hong", "chop_nau", "ton_xanh", "hoa_sat", 3, "12", seed=25)
    # ---- hai đầu ngõ: ngã ba, nhà chắn ở xa
    for t, us in (("trai", ((-6.5, -2.8), (-2.8, .9), (.9, 4.4), (4.4, 7.6))), ("phai", ((-8.5, -4.6), (-4.6, -1.2), (-1.2, 2.6), (2.6, 6.2)))):
        for i, (a, b) in enumerate(us):
            nha_ong(t, a, b, 3 + (i + (t == "trai")) % 2, ("cua_xep", "go", "cua_cuon", "cua_xep")[i], ("voi_vang", "voi_xanh", "voi_kem", "voi_hong")[(i + 2 * (t == "phai")) % 4],
                    ("chop_xanh", "chop_nau", "chop_xanh", "chop_lam")[i], ("chop_xanh", "chop_nau", "nhom", "chop_lam")[i], "hoa_sat", 1, str(30 + i * 2 + (t == "phai")), seed=50 + i + 7 * (t == "phai"), chi_tiet=False, lui=6.5)

    # ---- mái hiên, biển hiệu
    mai_bat((-4.2, 2.5, 3.05), 0, 3.0, 1.05, ("bat_do", "bat_kem"))
    bien_hieu((-4.2, 2.42, 3.42), 0, "PHỞ BÒ", "Gia truyền - xxx-xxx", 3.0, .60, "bien_do", "bien_vang")
    bien_vay((-6.0, 2.5, 4.6), 0, "PHỞ")
    mai_ton((2.9, 2.5, 3.08), 0, 3.1, 1.0, "ton_xanh")
    bien_hieu((2.9, 2.42, 3.42), 0, "TẠP HOÁ", "Bánh kẹo - Nước ngọt", 2.9, .56, "bien_xanh", "bien_trang", "bien_vang")
    mai_ton((-.95, 2.5, 2.95), 0, 1.9, .8, "ton_gi")
    mai_bat((-3.75, -2.5, 3.05), 180, 3.0, .95, ("bat_xanh", "bat_kem"))
    bien_hieu((-3.75, -2.42, 3.42), 180, "SỬA XE", "Vá săm - Thay dầu", 2.8, .56, "bien_vang", "bien_do", "bien_do")
    mai_ton((3.6, -2.5, 3.05), 180, 2.8, .9, "ton_do")
    gian_hoa_giay((6.6, 1.72, 4.1), 0, 2.4, 1.3, 3)
    gian_hoa_giay((-.4, -1.72, 4.1), 180, 1.8, 1.0, 5, "hoa_vang")
    long_chim((-1.6, 2.0, 2.75)); long_chim((.55, 2.1, 2.8))

    # ---- điện, cây
    cot_dien((-6.25, 2.18, 0), 0)
    cot_dien((5.0, -2.2, 0), 180, seed=5)
    day_vong((-6.25, 2.05, 7.2), (5.0, -2.05, 7.2), 8, .8, 1)
    day_vong((-14, 1.6, 7.0), (-6.25, 2.05, 7.2), 6, .5, 2)
    day_vong((5.0, -2.05, 7.1), (14, -1.2, 7.0), 6, .5, 3)
    day_vong((-6.25, 2.1, 6.4), (6.0, 2.35, 6.2), 7, .45, 4)
    day_vong((-6.25, 2.05, 6.9), (-3.0, -2.45, 5.6), 3, .3, 5)
    day_vong((5.0, -2.05, 6.6), (2.0, 2.45, 5.8), 3, .3, 6)
    cay_pho((7.0, 2.0, 0), 6.0, 1.5, 4)

    # ---- đồ dưới ngõ: để trống dải chạy y -1.0 … 1.0
    with dong("xe1"):
        xe_may((-.95, 1.75, 0), 24, "nhua_do")
    with dong("xe2"):
        xe_may((-.25, 1.75, 0), 24, "nhua_xanh")
    with dong("xe3"):
        xe_may((.45, 1.75, 0), 24, "nhua_den")
    hang_xoi((3.0, 1.55, 0), 0)
    quan_nuoc_via_he((-4.6, 1.50, 0), 0)
    xe_dap_hoa((5.6, 1.75, 0), 80)
    xe_may((-3.1, -1.85, 0), 200, "nhua_trang")
    xe_may((2.6, -1.95, 0), 95, "nhua_xanh")
    thung_xop_rau((-2.0, 2.28, 0), 0, .6, 1)
    thung_xop_rau((1.35, 2.25, 0), 0, .5, 2)
    thung_xop_rau((.9, -2.28, 0), 180, .7, 3)
    cay_la((-1.6, -2.2, 0), 1.2, "ban_to", "dat_nung", 6)
    cay_la((4.75, 2.2, 0), 1.0, "ban_to", "nhua_trang", 9)
    choi_hot_rac((1.5, -2.25, 0), 180)
    thung_nuoc((-5.7, 2.2, 0), 0)
    ghe_nhua((-5.3, -2.1, 0), 170, "nhua_xanh", cao=4)
    nap_cong((-1.4, -.55, 0)); nap_cong((3.9, .3, 0))

    # ---- ánh sáng: nắng sớm xiên dọc ngõ rọi lên dãy sau, trời xanh nhạt
    troi((.56, .72, .95), 2.8)
    nang(None, (-.52, .235, -.80), 8.5, (1, .77, .50))
    den_tuyp("Tuyp_pho", (-4.2, 3.5, 2.60), 1.2, manh=16)
    den_bong("Den_tap_hoa", (2.9, 3.4, 2.45), 14)
    den_nguoi((.4, -1.6, 2.1), (0, .1, 1.0), 12, (1, .90, .78))

    goc = [("doc_ngo_phai", (-5.2, -1.2, 1.5), (3.0, .5, 1.6), 24), ("doc_ngo_trai", (5.6, -1.4, 1.5), (-3.0, .7, 1.6), 24),
           ("hang_xoi", (1.6, -1.6, 1.4), (3.2, 1.9, 1.0), 26), ("xe_may", (-1.2, -1.9, 1.3), (-.1, 2.0, 1.1), 26)]
    xong("Ngõ phố buổi sáng",
         "NGOÀI TRỜI: ngõ phố cũ Hà Nội một sáng nắng, lòng ngõ 15 × 5 m chạy ngang (trục x): dãy nhà ống vôi vàng, xanh, hồng có ban công hoa sắt, chuồng cọp, cục nóng, quần áo phơi; "
         "quán phở nghi ngút khói, tiệm tạp hoá, tiệm sửa xe, hàng xôi vỉa hè, hàng trà đá, xe đạp hoa, ba xe máy dựng cạnh nhau, cột điện chằng dây, hoa giấy. Hợp cảnh đuổi bắt, đi chợ, gặp gỡ.",
         {"giua": cho((0, 0), 0, ghi="giữa ngõ, đẹp nhất cho trung/cận cảnh"),
          "trai": cho((-1.9, .15), 25, ghi="bên trái, nói chuyện với giua"),
          "phai": cho((1.7, .1), -25, ghi="bên phải, trước tạp hoá"),
          "ban_xoi": cho((3.62, 1.85), 0, .27, "bà bán xôi ngồi ghế nhựa thấp sau mẹt xôi"),
          "cua_pho": cho((-3.1, 1.3), 10, ghi="chủ quán phở đứng trước cửa quán"),
          "dau_trai": cho((-6.3, 0), 90, ghi="đầu ngõ bên trái (chạy vào từ đây)"),
          "dau_phai": cho((6.4, -.2), -90, ghi="đầu ngõ bên phải (chạy ra phía này)")}, goc=goc)
