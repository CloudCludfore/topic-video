"""Mẫu cách viết canh.py (phòng trọ sinh viên Hà Nội, chiều nắng xiên). Chỉ để xem cách dùng bộ đồ nghề, KHÔNG chép lại bối cảnh này."""
import math

from bo_do import *
from ha_noi import *


def vo_mi(loc, yaw=0):
    """Món tự dựng: bát mì tôm úp vung trên bàn (dựng quanh gốc, mặt trước quay về -Y)."""
    with khoi("bát mì", loc, yaw):
        lathe("To", [(0, .008), (.045, .008), (.045, 0), (.055, 0), (.06, .012), (.095, .06), (.10, .085), (.096, .085), (.088, .06), (.04, .02), (0, .018)], "su")
        lathe("Nuoc", [(0, 0), (.090, 0)], "cam", (0, 0, .070))
        for i in range(2):
            tube("Dua", [(-.12, -.02 + .012 * i, .092), (.13, .03 + .016 * i, .090)], [.0025, .0035], "go_sang_x", seg=6)
        hoi_nuoc((0, 0, .085), .10, .35)


def day_phoi():
    """Dây phơi quần áo căng ngang góc phòng: chi tiết kể chuyện."""
    with khoi("dây phơi", treo=True, chan=False):
        tube("Day", [(-2.55 + 1.5 * i / 8, 1.35 + .10 * i / 8, 2.32 - .05 * math.sin(math.pi * i / 8)) for i in range(9)], .003, "nhua_xanh", seg=6)
        for i, m in enumerate(("vai_be", "vai_xanh", "vai_do")):
            goi("Ao", (.36, .035, .52), m, (-2.25 + .45 * i, 1.38 + .03 * i, 2.02), (0, 0, .08 * (-1) ** i), vuong=5)


def build():
    bat_dau("PHONG_TRO", seed=7)
    vat_lieu()
    son_tuong("tuong", (.50, .60, .52), loang=.7, am=.7)
    granito("san")
    anh_ve("ap_phich", ve_pho_co())
    goc = [("giuong", (.9, -1.7, 1.45), (-1.9, 1.2, .8), 28), ("ban_hoc", (-.5, -.9, 1.35), (.8, 1.6, .9), 32)]
    # phòng 5.4 × 4.4 m: máy quay ở phía -Y, cửa sổ + nắng ở tường sau, cửa ra vào bên phải
    cs, cd = lo("sau", -.75, .75, .95, 2.15), lo("phai", -.1, .8, 0, 2.1)
    phong(-2.7, 2.7, -2.5, 1.9, 2.95, [cs, cd], len_chan=("nhua_xanh", .10))
    cua_so(cs, "chuong_cop")
    cua_di(cd, "go", mo=65, ban_le="b")
    hanh_lang(cd)
    pho_doi_dien("sau", 5, 3)
    rem(cs, "vai_xanh", mo=.8)
    # đồ đạc: sát tường sau và hai bên, chừa dải sàn trống sâu ~2 m trước mặt cho nhân vật
    giuong((-1.95, .80, 0), 0, 1.95, 1.2)
    ban((.75, 1.52, 0), 0, 1.25, .6, .75, "go_sang", ten="bàn học")
    ghe_an((.55, .92, 0), 170)
    ke_sach((2.05, 1.72, 0), 0, .8, 1.7, seed=4)
    tranh((-1.55, 1.9, 1.62), 0, .45, .56, "ap_phich", "go_sang_x")
    dong_ho((1.35, 1.9, 2.35), gio=(4, 40))
    o_dien((1.15, 1.9, 1.05))
    day_phoi()
    vo_mi((.55, 1.40, .75), 10)
    bo_wifi((2.05, 1.72, 1.68))
    quat_cay((-.95, 1.35, 0), 25)
    cay_la((1.2, 1.55, .75), .38, "trau_ba", "dat_nung")
    dep((2.2, -.55, 0), -70)
    ghe_nhua((-2.2, -.9, 0), 20, cao=2)
    non_bao_hiem((-2.2, -.9, .32), 30, "nhua_xanh")
    tham((.1, .25, 0), 0, 1.7, 1.0, "chieu", "vai_xanh")
    den_tuyp("Tuyp", (1.3, 1.86, 2.62), 1.2)
    # ánh sáng: một hướng chính (nắng chiều + cửa sổ), phía máy quay tối hơn
    troi((.70, .76, .84), 1.5)
    nang(cs, (.42, -.70, -.50), 6.5, (1, .74, .46))
    cua_sang(cs, 48, (.86, .90, 1))
    den_phu("Phu_tran", (-.6, -2.0, 2.7), (.2, .8, .5), 34, (1, .84, .68), (3, 1.0))
    den_nguoi((-1.2, -1.9, 1.9), (.1, -.35, .95), 15)
    tia_nang(cs, 5, .012)
    bui_nang(cs)
    xong("Phòng trọ sinh viên", "Phòng trọ tầng 4 ở Hà Nội, chiều nắng xiên: giường, bàn học, kệ sách, dây phơi, cửa sổ chuồng cọp nhìn sang nhà ống.",
         {"giua": cho((.1, -.75), 0, ghi="giữa phòng, đẹp nhất cho trung/cận cảnh"),
          "trai": cho((-1.15, -.70), 25, ghi="bên trái, nói chuyện với \"giua\""),
          "phai": cho((1.35, -.80), -25, ghi="bên phải"),
          "cua_ra": cho((1.95, -.45), -75, ghi="vừa bước vào cửa, nhìn vào phòng"),
          "ghe_hoc": cho((.55, .92), 170, .455, "ngồi học, quay lưng về máy quay")}, goc=goc)
