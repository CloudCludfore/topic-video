"""Đồ đạc, ảnh cũ và chi tiết riêng của quán cà phê trứng trong khu tập thể cũ Hà Nội."""
import math
import random

import bpy
import numpy as np
from bo_do import *  # noqa: F403
from bo_do import _dai, _nhieu, _pbsdf, _toan, _tron, _vi_tri, nd, new

HP = math.pi / 2


def _xoa_mat(name):
    """Xóa vật liệu K_<name> cũ (nếu vat_lieu() đã tạo) để không sinh hậu tố .001."""
    m = bpy.data.materials.get("K_" + name)
    if m:
        bpy.data.materials.remove(m)


# ---------------------------------------------------------------- vật liệu riêng & tường tập thể cũ
def tuong_tap_the(name="tuong"):
    """Tường vôi vàng Hà Nội cũ có mảng loang vôi sáng/sẫm hữu cơ, vệt ẩm chân tường và mặt vữa sần (không dán tấm chữ nhật)."""
    _xoa_mat(name)
    m, nt, o = new(name)
    P = _vi_tri(nt)
    n1 = _nhieu(nt, P, 1.15, 10, .66, .35)   # mảng loang lớn kiểu vôi cũ
    n2 = _nhieu(nt, P, 5.2, 8, .70, .15)     # loang vừa
    n3 = _nhieu(nt, P, 110, 4, .55)          # hạt vữa lăn sơn
    mix_n = _toan(nt, "MULTIPLY_ADD", n2, .28, n1)
    # Bảng màu vôi vàng cũ Hà Nội: vàng đất ấm, mảng vôi bạc sáng & mảng ố sẫm
    ramp = nd(nt, "ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = .34, (.33, .23, .085, 1)
    e[1].position, e[1].color = .82, (.64, .51, .25, 1)
    q1 = e.new(.52)
    q1.color = (.49, .36, .14, 1)
    q2 = e.new(.68)
    q2.color = (.56, .43, .175, 1)
    nt.links.new(mix_n, ramp.inputs[0])
    mau = ramp.outputs[0]
    # Vệt ẩm nồm sẫm tự nhiên bò từ chân tường lên ~0.55 m (nhấp nhô theo nhiễu 3D)
    s = nd(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(P, s.inputs[0])
    chan_h = _toan(nt, "MULTIPLY_ADD", n1, -.58, s.outputs[2])
    chan = _dai(nt, chan_h, -.18, .28, .72, 0.0)
    mau = _tron(nt, chan, mau, (.19, .135, .055))
    # Vùng sát trần hơi tối khói cũ
    tran_m = _dai(nt, _toan(nt, "MULTIPLY_ADD", n2, .18, s.outputs[2]), 2.65, 3.12, 0.0, .35)
    mau = _tron(nt, tran_m, mau, (.24, .18, .08))
    nham = _dai(nt, n2, .30, .75, .80, .94)
    _pbsdf(nt, o, mau, nham, _toan(nt, "MULTIPLY_ADD", n3, .30, n2), .0026)
    return m


def kem_trung_mat(name="kem_trung"):
    """Bọt kem trứng vàng béo mịn có bột cacao rắc tự nhiên ở giữa đỉnh (không thành miếng nhựa cứng)."""
    _xoa_mat(name)
    m, nt, o = new(name)
    tc = nd(nt, "ShaderNodeTexCoord").outputs["Object"]
    s = nd(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc, s.inputs[0])
    # Bán kính ngang từ tâm cốc: r = hypot(x, y)
    r2 = _toan(nt, "ADD", _toan(nt, "MULTIPLY", s.outputs[0], s.outputs[0]), _toan(nt, "MULTIPLY", s.outputs[1], s.outputs[1]))
    r = _toan(nt, "SQRT", r2)
    n_cacao = _nhieu(nt, tc, 95, 6, .75)
    n_foam = _nhieu(nt, tc, 180, 5, .65)
    # Rắc cacao tập trung ở giữa đỉnh cốc, tán hạt lấm tấm tự nhiên rõ nét
    tam_mask = _dai(nt, r, .026, .004, 0.0, 1.0)
    cao_mask = _dai(nt, s.outputs[2], .096, .106, 0.0, 1.0)
    hat = _dai(nt, n_cacao, .36, .66, 0.0, 1.0)
    k_cacao = _toan(nt, "MULTIPLY", _toan(nt, "MULTIPLY", tam_mask, cao_mask), hat)
    kem = _tron(nt, _dai(nt, n_foam, .32, .72, 0.0, .30), (.90, .68, .22), (.75, .52, .16))
    mau = _tron(nt, k_cacao, kem, (.055, .020, .007))
    nham = _dai(nt, k_cacao, 0.0, 1.0, .36, .88)
    _pbsdf(nt, o, mau, nham, n_foam, .0009, **{"Subsurface Weight": .16, "Subsurface Scale": .008})
    return m


def vat_lieu_quan():
    """Tạo vật liệu đặc trưng quán cà phê cũ Hà Nội (xóa bản trùng tên trước khi ghi đè)."""
    for t in "xyz":
        _xoa_mat("go_" + t)
        go("go_" + t, (.16, .064, .023), t, .30, .58)
        go("go_cu_" + t, (.25, .115, .046), t, .42, .62)
    _xoa_mat("khung")
    pbr("khung", (.035, .135, .105), r=.48, var=.26, scale=7, bump=.0012, bscale=48)
    pbr("men_den", (.022, .110, .082), r=.18, var=.08, scale=14, coat=.75)
    pbr("men_trang", (.74, .71, .63), r=.16, var=.06, scale=12, coat=.65)
    # Thủy tinh màu hổ phách / xanh chai (đặc bóng, KHÔNG trong suốt)
    pbr("kinh_nau", (.045, .016, .005), r=.07, var=.05, coat=.85)
    pbr("kinh_xanh", (.018, .055, .030), r=.08, var=.05, coat=.80)
    # Cà phê, bọt trứng, trứng gà, trà đá, chữ phấn bảng thực đơn (KHÔNG metallic để luôn sáng rõ!)
    pbr("ca_phe", (.018, .007, .003), r=.08, var=.06, coat=.65)
    kem_trung_mat("kem_trung")
    pbr("vo_trung", (.68, .50, .34), r=.46, var=.14, scale=25, sss=.12)
    pbr("tra_da", (.28, .12, .025), r=.08, var=.08, coat=.80)
    pbr("da_vien", (.68, .73, .75), r=.12, var=.08, coat=.75)
    pbr("phan_vang", (.86, .68, .24), r=.82, var=.06)
    pbr("phan_trang", (.82, .79, .70), r=.86, var=.06)
    pbr("nhan_sua", (.72, .66, .52), r=.52, var=.06)
    pbr("bao_giay", (.56, .50, .38), r=.86, var=.15, scale=18)
    pbr("bep_xanh", (.08, .22, .20), r=.35, metal=.35, var=.14, scale=12)
    pbr("hat_hd", (.028, .026, .024), r=.55, var=.22, scale=45)
    pbr("sen_kho", (.26, .15, .07), r=.82, var=.25, scale=20)
    # Sàn hành lang khu tập thể (granito riêng biệt với sàn phòng)
    _xoa_mat("hanh_lang")
    granito("hanh_lang", nen=(.30, .29, .26), bong=.28)
    # Trần vôi cũ hơi sẫm tự nhiên để tạo độ sâu trên cao
    _xoa_mat("tran")
    pbr("tran", (.40, .37, .31), r=.94, var=.25, scale=1.9, bump=.0016, bscale=26)
    # Gạch ốp sau quầy men kem ấm
    gach_op("gach_quay", c=(.66, .63, .54), c2=(.56, .52, .43), rong=.15, cao=.15, mach=(.22, .18, .13), bong=.20, ban=.48)
    # Đá mặt quầy tối mài cũ
    da_hat("da_quay", c=(.075, .070, .065), hat=(.34, .30, .26), min_=.007, bong=.18)
    # Bóng đèn vàng ấm cho chao men xanh trên quầy (tên sạch, không trùng)
    _xoa_mat("bong_den")
    emis("bong_den", (1.0, .68, .30), 32)


# ---------------------------------------------------------------- ảnh cũ & mặt bảng vẽ bằng numpy
def _grid(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return (x + .5) / w, (y + .5) / h


def _box_blur(im, k=1):
    """Làm mềm nhẹ mép pixel kiểu ảnh phim xưa bằng trung bình lân cận numpy thuần."""
    out = im.copy()
    for _ in range(k):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        out = (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:]
               + 2 * p[1:-1, :-2] + 4 * p[1:-1, 1:-1] + 2 * p[1:-1, 2:]
               + p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) / 16.0
    return out


def _sepia_finish(im, seed=7, border=18, mat_w=10):
    """Hoàn thiện kiểu ảnh phim đen trắng ngả nâu ấm (sepia) với bo giấy kem kép và hạt phim."""
    h, w = im.shape[:2]
    x, y = _grid(w, h)
    r = np.random.default_rng(seed)
    im = _box_blur(im, 2)
    # Vignette ống kính cổ
    vig = 1.0 - .42 * (((x - .5) * 1.48) ** 2 + ((y - .5) * 1.38) ** 2)
    im = im * np.clip(vig, .50, 1.0)[..., None]
    # Hạt phim & vệt ố góc ảnh cũ
    grain = r.uniform(.91, 1.08, (h, w, 1))
    stain = 1.0 - .14 * np.exp(-((x - .82) ** 2 + (y - .15) ** 2) / .055) - .09 * np.exp(-((x - .18) ** 2 + (y - .84) ** 2) / .06)
    im = np.clip(im * grain * stain[..., None], 0, 1)
    # Lớp bo giấy ảnh kép (ngoài màu kem sáng, trong rãnh bo tối mảnh)
    b = border
    im[:b] = np.array([.69, .62, .48])
    im[-b:] = np.array([.69, .62, .48])
    im[:, :b] = np.array([.69, .62, .48])
    im[:, -b:] = np.array([.69, .62, .48])
    if mat_w > 0:
        b2 = b + mat_w
        mcol = np.array([.58, .50, .37])
        im[b:b2, b:w - b] = mcol
        im[h - b2:h - b, b:w - b] = mcol
        im[b:h - b, b:b2] = mcol
        im[b:h - b, w - b2:w - b] = mcol
        b = b2
    im[b:b + 2, b:w - b] = .14
    im[h - b - 2:h - b, b:w - b] = .14
    im[b:h - b, b:b + 2] = .14
    im[b:h - b, w - b - 2:w - b] = .14
    return im


def ve_anh_cau_be_bot_trung(w=512, h=640):
    """Ảnh cũ nhân vật chính: cậu bé (ông hồi nhỏ) cười rạng rỡ với vệt bọt trứng dính tròn trên mũi, tay giơ thìa bên cốc cà phê trứng."""
    x, y = _grid(w, h)
    # Nền sepia ấm trong quán xưa: tường sáng ấm bên phải + cửa sổ song gỗ mờ
    im = np.ones((h, w, 3)) * np.array([.16, .115, .072]) + .13 * (x * .5 + y * .5)[..., None] * np.array([1.0, .80, .54])
    sun = (x > .64) & (y > .42) & (y < .91)
    im = np.where(sun[..., None], im + np.array([.22, .17, .10]), im)
    for k in range(3):
        bar = np.abs(x - (.71 + .075 * k)) < .009
        im = np.where((bar & sun)[..., None], np.array([.13, .09, .055]), im)
    # Mặt bàn gỗ tiền cảnh đậm hơn tạo chiều sâu
    im = np.where((y < .24)[..., None], np.array([.11, .075, .042]) * (.85 + .35 * y[..., None] / .24), im)
    im = np.where((np.abs(y - .24) < .009)[..., None], np.array([.28, .20, .12]), im)

    # Cậu bé (tỷ lệ khối dễ thương đồng bộ nhân vật phim, vai liền mạch)
    # Áo kẻ sọc xưa liền vai (x = 0.22..0.76, y = 0.19..0.47)
    ao = (x > .22) & (x < .76) & (y > .19) & (y < .47)
    soc = (np.sin(y * 88) > .10)[..., None]
    ao_col = np.where(soc, np.array([.46, .35, .21]), np.array([.19, .14, .085]))
    im = np.where(ao[..., None], ao_col, im)
    # Hai cánh tay nối liền vai (tay phải hơi giơ cầm thìa)
    tay_t = (x > .16) & (x < .24) & (y > .21) & (y < .465)
    tay_p = (x > .73) & (x < .83) & (y > .23) & (y < .50)
    im = np.where(tay_t[..., None], np.array([.39, .29, .17]), im)
    im = np.where(tay_p[..., None], np.array([.48, .36, .22]), im)
    # Cổ áo trắng ngà
    co = (np.abs(x - .49) < .13) & (y > .415) & (y < .475) & (np.abs(x - .49) > (.475 - y) * 1.15)
    im = np.where(co[..., None], np.array([.62, .51, .35]), im)

    # Đầu cậu bé (sáng mặt nhẹ từ phía cửa sổ phải)
    dau = (x > .31) & (x < .67) & (y > .465) & (y < .795)
    shade = .84 + .28 * np.clip((x - .31) / .36, 0, 1)
    im = np.where(dau[..., None], np.array([.56, .43, .26]) * shade[..., None], im)
    # Tóc mái bằng xưa hơi lệch tự nhiên
    toc = (x > .295) & (x < .685) & (y > .735) & (y < .865)
    mai = (x > .31) & (x < .65) & (y > .705) & (y < .745) & (np.sin(x * 52 + .4) > -.25)
    im = np.where((toc | mai)[..., None], np.array([.065, .048, .028]), im)
    # Mắt đen có đốm sáng long lanh + má ửng nhẹ
    for ex in (.42, .56):
        mat = (np.abs(x - ex) < .024) & (y > .615) & (y < .680)
        im = np.where(mat[..., None], np.array([.035, .026, .016]), im)
        cham = (np.abs(x - (ex + .008)) < .007) & (y > .656) & (y < .670)
        im = np.where(cham[..., None], np.array([.80, .70, .50]), im)
    for mx in (.37, .61):
        ma = np.hypot((x - mx) * 1.2, (y - .565) * 1.6) < .042
        im = np.where(ma[..., None], im * np.array([.96, .88, .82]), im)
    # Nụ cười tươi rạng rỡ
    dy_m = y - (.530 + .22 * (x - .49) ** 2)
    mieng = (np.abs(x - .49) < .072) & (dy_m > -.024) & (dy_m < .008)
    im = np.where(mieng[..., None], np.array([.07, .048, .028]), im)
    rang = (np.abs(x - .49) < .054) & (dy_m > -.003) & (dy_m < .007)
    im = np.where(rang[..., None], np.array([.76, .66, .48]), im)

    # BỌT TRỨNG SÁNG KEM PHỒNG TRÒN DÍNH NGAY TRÊN MŨI (nổi bật rõ rệt!)
    foam = (
        (np.hypot((x - .49) * 1.0, (y - .588) * 1.15) < .052)
        | (np.hypot((x - .452) * 1.1, (y - .578) * 1.2) < .032)
        | (np.hypot((x - .530) * 1.1, (y - .580) * 1.2) < .030)
        | (np.hypot((x - .495) * 1.2, (y - .615) * 1.3) < .026)
    )
    foam_sh = (np.hypot((x - .49) * 1.0, (y - .582) * 1.15) < .061) & (~foam)
    im = np.where(foam_sh[..., None], im * .68, im)
    im = np.where(foam[..., None], np.array([.92, .82, .58]) * (.90 + .12 * (y - .54) / .08)[..., None], im)

    # Thìa inox nhỏ tay phải giơ lên, đầu thìa dính tí bọt trứng
    can_thia = (np.abs((x - .76) - (y - .42) * .18) < .008) & (y > .38) & (y < .565)
    dau_thia = np.hypot((x - .785) * 1.2, (y - .578) * .9) < .024
    im = np.where((can_thia | dau_thia)[..., None], np.array([.68, .58, .42]), im)
    bot_thia = np.hypot((x - .785) * 1.3, (y - .586) * 1.1) < .016
    im = np.where(bot_thia[..., None], np.array([.92, .82, .58]), im)

    # Cốc cà phê trứng đặt trong bát nước nóng phía trước
    bat = (np.abs(x - .485) < .105 - (.155 - y).clip(0) * .48) & (y > .085) & (y < .170)
    im = np.where(bat[..., None], np.array([.68, .58, .40]), im)
    coc = (np.abs(x - .485) < .068) & (y > .155) & (y < .265)
    im = np.where(coc[..., None], np.array([.22, .15, .08]), im)
    bot_coc = (np.hypot((x - .485) * .85, (y - .272) * 1.6) < .062) & (y > .252)
    im = np.where(bot_coc[..., None], np.array([.90, .79, .54]), im)
    for sx in (.455, .515):
        hoi = (np.abs(x - (sx + .012 * np.sin(y * 55))) < .005) & (y > .30) & (y < .40)
        im = np.where(hoi[..., None], im * .68 + np.array([.28, .22, .15]), im)

    return _sepia_finish(im, seed=19, border=16, mat_w=10)


def ve_anh_pho_xua(w=520, h=360):
    """Ảnh cũ sepia: dãy mái ngói phố cổ & dây tàu điện Hà Nội xưa."""
    x, y = _grid(w, h)
    r = np.random.default_rng(14)
    im = np.ones((h, w, 3)) * np.array([.64, .54, .37]) - .18 * y[..., None]
    for n, base, shade in ((6, .58, .34), (5, .44, .24)):
        for i in range(n):
            a, b = i / n + r.uniform(-.02, .02), (i + 1) / n + r.uniform(-.02, .02)
            t = base + r.uniform(-.04, .07)
            c = np.array([.44, .34, .22]) * r.uniform(.75, 1.05) * (shade / .28)
            im = np.where(((x > a) & (x < b) & (y < t))[..., None], c, im)
            mai = (x > a - .015) & (x < b + .015) & (y > t) & (y < t + .075 * (1 - np.abs((x - (a + b) / 2) / max(.05, b - a))))
            im = np.where(mai[..., None], np.array([.16, .11, .07]), im)
            for k in range(2):
                cx = a + (b - a) * (.32 + .36 * k)
                im = np.where(((np.abs(x - cx) < .020) & (y > t - .13) & (y < t - .04))[..., None], np.array([.07, .05, .03]), im)
    im = np.where((y < .20)[..., None], np.array([.26, .20, .13]) + .05 * np.sin(y * 110)[..., None], im)
    cay = (x < .24) & (y > .22) & (np.hypot((x - .05) * 1.1, (y - .72) * 1.0) < .30)
    im = np.where(cay[..., None], np.array([.11, .08, .05]), im)
    for dy in (.78, .82):
        day = np.abs(y - (dy - .04 * (1 - (2 * x - 1) ** 2))) < .0035
        im = np.where(day[..., None], np.array([.10, .08, .05]), im)
    return _sepia_finish(im, seed=14, border=14, mat_w=6)


def ve_anh_tap_the_xua(w=360, h=460):
    """Ảnh đen trắng ngả màu: sân khu tập thể Hà Nội với ban công, cầu thang và hàng cây."""
    x, y = _grid(w, h)
    im = np.ones((h, w, 3)) * np.array([.60, .52, .38]) - .14 * y[..., None]
    nha = (x > .22) & (y < .86) & (y > .16)
    im = np.where(nha[..., None], np.array([.44, .36, .24]), im)
    for zf in (.26, .48, .70):
        hl = (x > .22) & (y > zf) & (y < zf + .16)
        im = np.where(hl[..., None], np.array([.14, .10, .07]), im)
        lan = (x > .22) & (y > zf) & (y < zf + .06)
        im = np.where(lan[..., None], np.array([.54, .44, .30]), im)
        for k in range(6):
            cot = (np.abs(x - (.28 + .12 * k)) < .014) & (y > zf) & (y < zf + .16)
            im = np.where(cot[..., None], np.array([.48, .39, .26]), im)
    im = np.where((y < .16)[..., None], np.array([.24, .19, .12]), im)
    than = (np.abs(x - .15) < .024) & (y > .14) & (y < .56)
    tan = np.hypot((x - .16) * 1.1, (y - .64) * .85) < .19
    im = np.where((than | tan)[..., None], np.array([.10, .08, .05]), im)
    return _sepia_finish(im, seed=23, border=12, mat_w=6)


def ve_tranh_phin(w=340, h=420):
    """Bức tranh vẽ tay mộc mạc kiểu cổ điển: phin cà phê nhỏ giọt trên nền giấy kraft."""
    x, y = _grid(w, h)
    im = np.ones((h, w, 3)) * np.array([.64, .54, .36])
    vien = ((np.abs(x - .08) < .009) | (np.abs(x - .92) < .009) | (np.abs(y - .07) < .008) | (np.abs(y - .93) < .008)) & (x > .07) & (x < .93) & (y > .06) & (y < .94)
    im = np.where(vien[..., None], np.array([.18, .08, .04]), im)
    ly = (np.abs(x - .50) < .14 + (y - .20) * .12) & (y > .20) & (y < .44)
    im = np.where(ly[..., None], np.array([.42, .22, .08]), im)
    bot = (np.abs(x - .50) < .155) & (y > .38) & (y < .44)
    im = np.where(bot[..., None], np.array([.80, .62, .24]), im)
    dia = (np.abs(x - .50) < .23) & (y > .45) & (y < .48)
    phin = (np.abs(x - .50) < .13) & (y > .48) & (y < .66)
    nap = (np.abs(x - .50) < .15) & (y > .66) & (y < .695)
    num = np.hypot(x - .50, y - .715) < .024
    im = np.where((dia | phin | nap | num)[..., None], np.array([.12, .18, .15]), im)
    for sx in (.42, .50, .58):
        khoi_ = (np.abs(x - (sx + .022 * np.sin(y * 38))) < .009) & (y > .75) & (y < .87)
        im = np.where(khoi_[..., None], np.array([.30, .18, .09]), im)
    r = np.random.default_rng(31)
    return np.clip(_box_blur(im, 1) * r.uniform(.93, 1.05, (h, w, 1)), 0, 1)


def ve_nen_bang_gia(w=640, h=400):
    """Nền bảng thực đơn sơn xanh đen cũ, có viền kẻ vàng đất và dấu phấn lau nhẹ."""
    x, y = _grid(w, h)
    r = np.random.default_rng(42)
    im = np.ones((h, w, 3)) * np.array([.024, .050, .038])
    smudge = np.exp(-((x - .5) ** 2 / .18 + (y - .5) ** 2 / .14)) * .016
    im = im + smudge[..., None] * np.array([.7, .75, .65])
    k = ((np.abs(x - .035) < .006) | (np.abs(x - .965) < .006) | (np.abs(y - .055) < .009) | (np.abs(y - .945) < .009))
    k &= (x > .03) & (x < .97) & (y > .05) & (y < .95)
    im = np.where(k[..., None], np.array([.66, .50, .20]), im)
    line = (np.abs(y - .74) < .008) & (x > .09) & (x < .91)
    im = np.where(line[..., None], np.array([.66, .50, .20]), im)
    return np.clip(im * r.uniform(.92, 1.08, (h, w, 1)), 0, 1)


# ---------------------------------------------------------------- bàn ghế gỗ thấp & tủ phụ
def ban_go_thap(loc, yaw=0, dai=.80, rong=.56, cao=.50, ten="bàn gỗ thấp"):
    """Bàn gỗ thấp quán cà phê Hà Nội: mặt ghép 4 ván, chân vuông bo cạnh, giằng chắc."""
    with khoi(ten, loc, yaw):
        w, d = dai / 2, rong / 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx, cy = sx * (w - .055), sy * (d - .055)
                box("Chan", (cx - .022, cy - .022, 0), (cx + .022, cy + .022, cao - .026), "go_z", .005)
        for sy in (-1, 1):
            cy = sy * (d - .055)
            box("Yem_x", (-w + .05, cy - .011, cao - .095), (w - .05, cy + .011, cao - .026), "go_x", .003)
            box("Giang_x", (-w + .05, cy - .011, .11), (w - .05, cy + .011, .14), "go_x", .003)
        for sx in (-1, 1):
            cx = sx * (w - .055)
            box("Yem_y", (cx - .011, -d + .05, cao - .095), (cx + .011, d - .05, cao - .026), "go_y", .003)
            box("Giang_y", (cx - .011, -d + .05, .11), (cx + .011, d - .05, .14), "go_y", .003)
        n = 4
        b = rong / n
        for i in range(n):
            y0, y1 = -d + b * i + .0015, -d + b * (i + 1) - .0015
            m = "go_x" if i % 2 == 0 else "go_cu_x"
            box("Van_mat", (-w, y0, cao - .026), (w, y1, cao), m, .004)


def ghe_go_thap(loc, yaw=0, cao=.34, ten="ghế gỗ thấp"):
    """Ghế đẩu gỗ thấp quán cà phê Hà Nội (mặt ngồi cao 0.34 m): chân choãi nhẹ, mặt ghép nan."""
    with khoi(ten, loc, yaw):
        a, b = .125, .148
        for sx in (-1, 1):
            for sy in (-1, 1):
                tube("Chan", [(sx * a, sy * a, cao - .022), (sx * b, sy * b, .004)], [.016, .014], "go_z", seg=8)
                box("De_chan", (sx * b - .013, sy * b - .013, 0), (sx * b + .013, sy * b + .013, .012), "go_z", .002)
        for z, k in ((.10, .136), (cao - .055, .122)):
            for s in (-1, 1):
                box("Giang_x", (-k, s * k - .009, z - .012), (k, s * k + .009, z + .012), "go_x", .002)
                box("Giang_y", (s * k - .009, -k, z - .012), (s * k + .009, k, z + .012), "go_y", .002)
        for i in range(3):
            y0, y1 = -.148 + .099 * i + .0015, -.148 + .099 * (i + 1) - .0015
            box("Mat_ghe", (-.155, y0, cao - .024), (.155, y1, cao), "go_cu_x" if i == 1 else "go_x", .004)


def ke_thap_ky_niem(loc, yaw=0):
    """Tủ/kệ gỗ thấp mộc sát tường dưới mảng ảnh cũ: đặt sách báo cũ, bình gốm cắm sen khô, hộp gỗ, giỏ đan (lấp đầy tầm thấp!)."""
    with khoi("kệ gỗ thấp", loc, yaw):
        w, d, H = .54, .16, .66
        # 4 chân gỗ thanh mảnh + 2 tầng ván + hậu hở
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("Chan_k", (sx * (w - .03) - .018, sy * (d - .03) - .018, 0),
                    (sx * (w - .03) + .018, sy * (d - .03) + .018, H - .024), "go_z", .004)
        for zz in (.10, .37, H - .024):
            box("Tang_k", (-w, -d, zz), (w, d, zz + .024), "go_x", .004)
        # Chồng sách & tạp chí cũ tầng giữa
        r = random.Random(21)
        x = -w + .05
        for c_i, m in enumerate(("vai_do", "khung", "bao_giay", "go_cu_z", "vai_xanh", "giay", "vai_do", "bao_giay")):
            t, h = r.uniform(.018, .034), r.uniform(.17, .23)
            box("Sach_k", (x, -d + .025, .394), (x + t, d - .03, .394 + h), m, .002)
            x += t + .003
        # Sách nằm ngang + hộp thiếc cũ
        box("Sach_n1", (.06, -d + .03, .394), (.28, d - .03, .420), "vai_xanh", .002, (0, 0, .06))
        box("Sach_n2", (.08, -d + .04, .420), (.26, d - .04, .442), "bao_giay", .002, (0, 0, -.05))
        box("Hop_go", (.32, -d + .03, .394), (.48, d - .03, .49), "go_cu_x", .004)
        # Giỏ mây đan đựng cuộn khăn / báo cũ ở tầng dưới
        basket((-.24, 0, .124), .115, .17, "bamboo")
        basket((.18, .01, .124), .105, .15, "bambood")
        # Trên mặt kệ (z = H): bình gốm men xanh cắm cành sen khô + chồng tạp chí + đèn dầu cổ trang trí
        vx, vy = -.32, .01
        lathe("Binh_gom", [(0, 0), (.042, 0), (.072, .08), (.075, .15), (.038, .22), (.046, .25), (.040, .25), (.032, .22), (0, .20)], "men_xanh", (vx, vy, H), seg=32)
        for dx, dy, hh in ((-.04, -.02, .22), (.05, .01, .26), (-.01, .03, .29), (.03, -.03, .19)):
            tube("Cuong_sen", [(vx, vy, H + .21), (vx + dx * .5, vy + dy * .5, H + .21 + hh * .5), (vx + dx, vy + dy, H + .21 + hh)], .003, "sen_kho", seg=6)
            lathe("Dai_sen", [(0, 0), (.005, .005), (.022, .026), (.018, .032), (0, .030)], "sen_kho", (vx + dx, vy + dy, H + .21 + hh), (.3, dx * 4, 0), seg=14)
        # Chồng báo giấy cũ giữa kệ
        box("Bao_k1", (-.06, -.09, H), (.18, .10, H + .018), "bao_giay", .002, (0, 0, .08))
        box("Bao_k2", (-.05, -.08, H + .018), (.16, .09, H + .032), "giay", .002, (0, 0, -.04))
        # Lọ cà phê hạt trang trí bên phải mặt kệ
        lathe("Lo_hat", [(0, 0), (.046, 0), (.050, .02), (.050, .14), (.036, .165), (0, .165)], "kinh_nau", (.36, .01, H), seg=24)
        lathe("Nap_lh", [(0, .16), (.040, .16), (.040, .185), (0, .185)], "go_cu_z", (.36, .01, H), seg=20)


# ---------------------------------------------------------------- quầy pha chế & kệ sau
def quay_pha_che(loc=(0, 0, 0)):
    """Quầy pha chế gỗ nan dọc kiểu quán cũ Hà Nội + giá hở đầu quầy + tủ phụ & 2 kệ tường sau."""
    with khoi("quầy pha chế", loc):
        x0, x1, y0, y1, H = -2.78, -.52, .88, 1.35, .92
        box("Chan_de", (x0 + .02, y0 + .05, 0), (x1 - .02, y1 - .02, .08), "go_x", .002)
        box("Than_quay", (x0 + .01, y0 + .03, .08), (x1 - .01, y1 - .02, H - .036), "go_x", .004)
        for cx in (x0 + .035, x1 - .035):
            box("Tru_goc", (cx - .032, y0 + .005, .07), (cx + .032, y0 + .065, H - .03), "go_z", .005)
        n = 14
        w = (x1 - x0 - .14) / n
        for i in range(n):
            xa = x0 + .07 + w * i + .004
            xb = xa + w - .008
            m = "go_cu_z" if i % 3 == 0 else "go_z"
            box("Nan_mat", (xa, y0 + .008, .12), (xb, y0 + .032, H - .07), m, .003)
        for zz in (.08, H - .072):
            box("Nep_ngang", (x0 + .01, y0, zz), (x1 - .01, y0 + .036, zz + .036), "go_x", .004)
        box("Hong_phai", (x1 - .03, y0 + .02, .08), (x1, y1 - .02, H - .036), "go_y", .004)
        box("Mat_quay", (x0, y0 - .035, H - .036), (x1 + .025, y1 + .01, H), "da_quay", .006)
        # Giá gỗ hở 2 tầng mảnh (4 cột góc + 2 mặt đợt, KHÔNG đóng vách kín để thấy rõ lọ cà phê bên trong!)
        kx0, kx1, ky0, ky1 = x0 + .06, x0 + .54, y0 + .06, y1 - .06
        for sx in (kx0, kx1 - .020):
            for sy in (ky0, ky1 - .020):
                box("Cot_gia", (sx, sy, H), (sx + .020, sy + .020, H + .38), "go_z", .003)
        box("Dot_giua", (kx0, ky0, H + .19), (kx1, ky1, H + .210), "go_x", .003)
        box("Dot_tren", (kx0 - .008, ky0 - .008, H + .37), (kx1 + .008, ky1 + .008, H + .392), "go_x", .004)
        for i, (px, pz, m, nap) in enumerate((
            (kx0 + .12, H, "kinh_nau", "nhua_do"),
            (kx0 + .26, H, "kinh_xanh", "dong"),
            (kx0 + .40, H, "kinh_nau", "nhua_do"),
            (kx0 + .15, H + .21, "su", "men_xanh"),
            (kx0 + .34, H + .21, "kinh_nau", "dong"),
        )):
            lathe("Lo_tu", [(0, 0), (.040, 0), (.044, .015), (.044, .115), (.032, .138), (.032, .15), (0, .15)], m, (px, (ky0 + ky1) / 2, pz), seg=24)
            lathe("Nap_tu", [(0, .145), (.036, .145), (.036, .168), (0, .168)], nap, (px, (ky0 + ky1) / 2, pz), seg=24)

    # Tủ sau quầy sát tường y = 2.20
    with khoi("tủ sau quầy", loc):
        x0, x1, y0, y1, H = -2.78, -.52, 1.88, 2.20, .85
        box("Than_sau", (x0, y0 + .01, .06), (x1, y1, H - .03), "go_x", .004)
        box("Mat_sau", (x0, y0 - .015, H - .03), (x1 + .015, y1, H), "da_quay", .005)
        for i in range(4):
            cx0 = x0 + .04 + (x1 - x0 - .08) * i / 4
            cx1 = x0 + .04 + (x1 - x0 - .08) * (i + 1) / 4 - .012
            box("Canh_tu", (cx0, y0 - .008, .08), (cx1, y0 + .012, H - .04), "go_cu_z", .004)
            tube("Tay_tu", [((cx0 + cx1) / 2, y0 - .008, H * .66), ((cx0 + cx1) / 2, y0 - .026, H * .66)], .006, "dong", seg=8)

    # Gạch ốp tường sau quầy
    with khoi("gạch ốp quầy", loc, treo=True, chan=False):
        box("Op_gach", (-2.79, 2.186, .84), (-.46, 2.20, 1.58), "gach_quay", .002)
        box("Nep_gach", (-2.79, 2.178, 1.58), (-.46, 2.20, 1.605), "go_x", .003)

    # Hai kệ gỗ treo tường sau quầy (hạ nhẹ để toàn bộ bảng thực đơn phía trên trọn khung nguoi_quay)
    with khoi("kệ sau quầy", loc, treo=True, chan=False):
        for kz in (1.24, 1.60):
            box("Van_ke", (-2.68, 1.94, kz), (-.58, 2.19, kz + .026), "go_x", .004)
            for bx in (-2.48, -1.62, -.76):
                tube("Gia_sat", [(bx, 2.18, kz - .14), (bx, 2.18, kz), (bx, 1.97, kz), (bx, 2.18, kz - .14)], .007, "sat", seg=6)
        z1 = 1.266
        for i in range(4):
            sx = -2.56 + .095 * i
            lathe("Lon_sua", [(0, 0), (.037, 0), (.037, .082), (0, .082)], "nhan_sua", (sx, 2.04, z1), seg=24)
            lathe("Dai_sua", [(.038, .016), (.038, .062)], "nhua_do" if i % 2 == 0 else "nhua_xanh", (sx, 2.04, z1), seg=24)
        for i in range(2):
            lathe("Lon_sua_t", [(0, 0), (.037, 0), (.037, .082), (0, .082)], "nhan_sua", (-2.51 + .095 * i, 2.04, z1 + .082), seg=24)
            lathe("Dai_sua_t", [(.038, .016), (.038, .062)], "nhua_do", (-2.51 + .095 * i, 2.04, z1 + .082), seg=24)
        for bx in (-2.05, -1.86):
            for k in range(4):
                lathe("Bat_xep", [(0, 0), (.030, 0), (.048, .038), (.045, .038), (.027, .006), (0, .006)], "su", (bx, 2.05, z1 + .022 * k), seg=24)
                ring("Vien_b", .047, .0016, "men_xanh", (bx, 2.05, z1 + .022 * k + .037), seg=24)
        # Đài cát-xét cũ
        rx, ry = -1.42, 2.06
        box("Dai_than", (rx - .19, ry - .06, z1), (rx + .19, ry + .06, z1 + .17), "nhua_den", .008)
        for s in (-1, 1):
            ring("Loa", .052, .005, "inox", (rx + s * .115, ry - .061, z1 + .075), (HP, 0, 0), 24)
            lathe("Mang_loa", [(0, 0), (.048, 0), (.048, .004), (0, .004)], "sat", (rx + s * .115, ry - .059, z1 + .075), (HP, 0, 0), seg=20)
        box("Cua_bang", (rx - .048, ry - .063, z1 + .035), (rx + .048, ry - .055, z1 + .105), "nhom", .003)
        box("Thang_song", (rx - .14, ry - .062, z1 + .125), (rx + .14, ry - .056, z1 + .152), "giay", .002)
        box("Kim_dai", (rx - .02, ry - .064, z1 + .126), (rx - .014, ry - .058, z1 + .151), "nhua_do", 0)
        tube("Quai_dai", [(rx - .15, ry, z1 + .17), (rx - .15, ry, z1 + .22), (rx + .15, ry, z1 + .22), (rx + .15, ry, z1 + .17)], .006, "inox", seg=6)
        tube("Ang_ten", [(rx + .16, ry + .04, z1 + .17), (rx + .25, ry + .02, z1 + .39)], [.003, .0015], "inox", seg=6)
        for px, r_, hh, m, nap in ((-1.02, .052, .16, "kinh_nau", "nhua_do"), (-.85, .048, .15, "kinh_xanh", "dong"), (-.69, .050, .14, "kinh_nau", "nhua_trang")):
            lathe("Lo_k1", [(0, 0), (r_ * .9, 0), (r_, .015), (r_, hh - .03), (r_ * .75, hh), (0, hh)], m, (px, 2.05, z1), seg=24)
            lathe("Nap_k1", [(0, hh - .005), (r_ * .8, hh - .005), (r_ * .8, hh + .022), (0, hh + .022)], nap, (px, 2.05, z1), seg=24)
            box("Nhan_lo", (px - .025, 2.05 - r_ - .002, z1 + .04), (px + .025, 2.05 - r_ + .004, z1 + .10), "giay", .001)

        z2 = 1.626
        for px, r_, hh, m, nap in (
            (-2.52, .060, .20, "kinh_nau", "nhua_do"),
            (-2.32, .056, .19, "kinh_nau", "nhua_do"),
            (-2.12, .054, .17, "kinh_xanh", "dong"),
            (-1.90, .058, .20, "kinh_nau", "nhua_trang"),
            (-1.62, .054, .18, "su", "men_xanh"),
            (-1.38, .056, .19, "kinh_nau", "nhua_do"),
            (-1.14, .052, .16, "dat_nung", "go_x"),
            (-.88, .060, .20, "kinh_xanh", "nhua_do"),
        ):
            lathe("Lo_k2", [(0, 0), (r_ * .9, 0), (r_, .018), (r_, hh - .03), (r_ * .72, hh), (0, hh)], m, (px, 2.06, z2), seg=24)
            lathe("Nap_k2", [(0, hh - .005), (r_ * .78, hh - .005), (r_ * .78, hh + .022), (0, hh + .022)], nap, (px, 2.06, z2), seg=24)
            if m.startswith("kinh"):
                box("Nhan_k2", (px - .028, 2.06 - r_ - .002, z2 + .055), (px + .028, 2.06 - r_ + .004, z2 + .115), "giay", .001)
        box("Hop_banh", (-.74, 1.98, z2), (-.58, 2.14, z2 + .17), "nhua_do", .008)
        box("Nap_hop", (-.745, 1.975, z2 + .15), (-.575, 2.145, z2 + .18), "phan_vang", .006)


# ---------------------------------------------------------------- đồ pha chế & cốc cà phê trứng
def coc_ca_phe_trung(loc, yaw=0, co_hoi=True, co_thia=True, ten="cốc cà phê trứng"):
    """Cốc cà phê trứng Hà Nội trong bát nước nóng viền xanh, bọt trứng vàng kem rắc cacao tự nhiên, thìa inox."""
    with khoi(ten, loc, yaw, chan=False):
        # Bát sứ nước nóng
        lathe("Bat_nuoc", [(0, .005), (.028, .005), (.030, 0), (.035, 0), (.056, .038), (.060, .050), (.056, .050), (.051, .038), (.027, .010), (0, .009)], "su", seg=32)
        ring("Vien_bat", .0585, .0016, "men_xanh", (0, 0, .049), seg=32)
        # Cốc cà phê dày viền xanh ngồi trong bát
        lathe("Coc", [(0, .012), (.028, .012), (.039, .090), (.042, .100), (.038, .100), (.035, .090), (.024, .018), (0, .018)], "su", seg=32)
        ring("Vien_coc", .0405, .0013, "men_xanh", (0, 0, .094), seg=32)
        tube("Quai_coc", [(.038, 0, .084), (.057, 0, .080), (.057, 0, .048), (.033, 0, .044)], .0042, "su", seg=8)
        # Cà phê & chỏm bọt trứng kem phồng mềm (có rắc bột cacao hữu cơ trong vật liệu kem_trung)
        lathe("Ca_phe", [(0, .074), (.036, .074)], "ca_phe", seg=24)
        lathe("Bot_trung", [(0, .110), (.014, .109), (.027, .105), (.036, .098), (.038, .090), (0, .090)], "kem_trung", seg=32, wob=.025)
        if co_thia:
            # Tờ giấy ăn gấp nhỏ lót dưới thìa inox
            box("Giay_lot", (.048, -.068, .001), (.108, .042, .004), "giay", .001, (0, 0, -.12))
            tube("Can_thia", [(.065, -.045, .007), (.098, .036, .008)], [.0022, .0032], "inox", seg=6)
            goi("Muong_thia", (.018, .026, .005), "inox", (.060, -.056, .007), (0, 0, .4), vuong=3, n=5)
        if co_hoi:
            hoi_nuoc((0, 0, .114), .058, .22)


def bo_danh_trung(loc, yaw=0):
    """Bộ dụng cụ đánh trứng trên quầy: ca inox đầy kem trứng vàng, phới đánh trứng 4 vòng, rổ trứng gà, 2 lon sữa đặc."""
    with khoi("bộ đánh trứng", loc, yaw, chan=False):
        lathe("Ca_inox", [(0, .004), (.048, .004), (.054, .016), (.058, .145), (.062, .150), (.054, .150), (.051, .018), (0, .016)], "inox", seg=32)
        tube("Quai_ca", [(.058, 0, .125), (.095, 0, .118), (.095, 0, .048), (.054, 0, .042)], .0055, "inox", seg=8)
        lathe("Kem_ca", [(0, .138), (.028, .136), (.052, .128), (.053, .118), (0, .118)], "kem_trung", seg=28, wob=.03)
        with_rot = Euler((.28, -.18, .4)).to_matrix()
        p0 = V((-.01, .005, .12))
        tube("Can_phoi", [p0 + with_rot @ V((0, 0, .06)), p0 + with_rot @ V((0, 0, .19))], [.009, .012], "go_cu_z", seg=10)
        for k in range(4):
            a = k * math.pi / 4
            pts = []
            for t in range(9):
                u = t / 8 * math.pi
                r_ = .028 * math.sin(u)
                zz = .06 - .105 * (1 - math.cos(u)) / 2
                pts.append(p0 + with_rot @ V((r_ * math.cos(a), r_ * math.sin(a), zz)))
            tube("Day_phoi", pts, .0016, "inox", seg=5)
        rx, ry = .18, .04
        basket((rx, ry, 0), .095, .058, "bamboo")
        for ex, ey, ez, r_ in ((0, 0, .026, .2), (.042, .018, .030, -.4), (-.044, .022, .029, .6),
                               (.015, -.042, .028, .8), (-.035, -.034, .030, -.3), (.038, -.026, .052, .5),
                               (-.015, .028, .054, -.6), (.012, .004, .058, .1)):
            goi("Trung", (.040, .040, .054), "vo_trung", (rx + ex, ry + ey, ez), (.5, r_, r_ * 1.4), vuong=2.1, n=6)
        for sx, sy in ((-.11, .06), (-.19, .02)):
            lathe("Sua_dac", [(0, 0), (.037, 0), (.037, .082), (0, .082)], "nhan_sua", (sx, sy, 0), seg=24)
            lathe("Nhan_sd", [(.038, .016), (.038, .060)], "nhua_do", (sx, sy, 0), seg=24)
            lathe("Nap_sd", [(0, .082), (.036, .082), (.036, .085), (0, .085)], "inox", (sx, sy, 0), seg=20)


def bo_phin_ca_phe(loc, yaw=0):
    """Khay gỗ xếp các phin cà phê nhôm truyền thống Hà Nội."""
    with khoi("khay phin cà phê", loc, yaw, chan=False):
        box("Khay", (-.16, -.10, 0), (.16, .10, .012), "go_x", .003)
        for a, b in (((-.16, -.10), (.16, -.090)), ((-.16, .090), (.16, .10)), ((-.16, -.10), (-.150, .10)), ((.150, -.10), (.16, .10))):
            box("Vien_k", (a[0], a[1], .010), (b[0], b[1], .024), "go_x", .002)
        z = .012

        def phin(px, py, pz, co_nap=True):
            lathe("De_phin", [(0, 0), (.042, 0), (.042, .004), (0, .004)], "alu", (px, py, pz), seg=24)
            lathe("Than_phin", [(0, .004), (.029, .004), (.033, .056), (.035, .059), (.031, .059), (.026, .008), (0, .008)], "alu", (px, py, pz), seg=24)
            tube("Quai_phin", [(px + .031, py, pz + .046), (px + .046, py, pz + .042), (px + .046, py, pz + .020), (px + .029, py, pz + .018)], .0025, "alu", seg=6)
            if co_nap:
                lathe("Nap_phin", [(.036, 0), (.036, .005), (.022, .012), (.007, .015), (.009, .024), (0, .026)], "alu", (px, py, pz + .058), seg=24)
        phin(-.085, .015, z)
        phin(-.085, .015, z + .078)
        phin(.005, -.020, z)
        lathe("Ly_phin", [(0, 0), (.026, 0), (.032, .085), (.029, .085), (.023, .008), (0, .008)], "kinh_nau", (.095, .01, z), seg=24)
        phin(.095, .01, z + .085)


def bep_am_nuoc(loc, yaw=0):
    """Bếp ga mini cũ + ấm nhôm đang đun nước sôi bốc hơi cho quán pha cà phê."""
    with khoi("bếp ấm nước", loc, yaw, chan=False):
        box("Than_bep", (-.15, -.12, .015), (.15, .12, .072), "bep_xanh", .008)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("Chan_bep", (sx * .12 - .015, sy * .09 - .015, 0), (sx * .12 + .015, sy * .09 + .015, .018), "nhua_den", .002)
        ring("Kieng", .072, .006, "sat", (-.03, 0, .082), seg=24)
        box("Num_ga", (.08, -.128, .028), (.115, -.116, .056), "nhua_do", .004)
        ax, ay, az = -.03, 0, .084
        lathe("Am_nhom", [(0, 0), (.072, 0), (.085, .024), (.088, .085), (.064, .125), (.042, .135), (0, .135)], "alu", (ax, ay, az), seg=32)
        lathe("Nap_am", [(0, .135), (.043, .135), (.035, .148), (.012, .156), (0, .162)], "black", (ax, ay, az), seg=24)
        tube("Voi_am", [(ax + .078, ay, az + .055), (ax + .115, ay, az + .095), (ax + .135, ay, az + .142)], [.016, .012, .009], "alu", seg=10)
        tube("Quai_am", [(ax - .065, ay, az + .11), (ax - .06, ay, az + .19), (ax, ay, az + .205), (ax + .06, ay, az + .19), (ax + .065, ay, az + .11)], .007, "black", seg=8)
        hoi_nuoc((ax + .135, ay, az + .145), .08, .36)


def phich_rang_dong(loc, yaw=0):
    """Phích nước nóng vỏ đỏ nắp trắng kiểu cũ Hà Nội."""
    with khoi("phích nước", loc, yaw, chan=False):
        lathe("Than_phich", [(0, 0), (.056, 0), (.060, .016), (.060, .255), (.048, .285), (.032, .30), (0, .30)], "nhua_do", seg=32)
        lathe("Dai_phich", [(.062, .04), (.063, .05), (.063, .21), (.062, .22)], "giay", seg=32)
        lathe("Nap_phich", [(0, .295), (.034, .295), (.038, .318), (.034, .348), (0, .352)], "nhua_trang", seg=24)
        tube("Quai_phich", [(.060, 0, .235), (.096, 0, .22), (.100, 0, .115), (.060, 0, .088)], .008, "nhua_trang", seg=8)


def khay_do_ban(loc, yaw=0, co_tra=True, co_bao=False):
    """Đồ dùng thường ngày trên bàn quán cà phê: hộp giấy ăn gỗ, đĩa hạt hướng dương, ống tăm, cốc trà đá."""
    with khoi("đồ trên bàn", loc, yaw, chan=False):
        box("Hop_giay", (-.065, -.055, 0), (.065, .055, .062), "go_cu_x", .004)
        box("Khe_giay", (-.032, -.006, .060), (.032, .006, .065), "nhua_den", .001)
        goi("To_giay", (.055, .016, .048), "giay", (0, 0, .080), (.15, .08, .1), vuong=3, n=5)
        lathe("Ong_tam", [(0, 0), (.017, 0), (.018, .060), (.015, .060), (0, .055)], "su", (.105, .015, 0), seg=20)
        dx, dy = -.13, -.02
        lathe("Dia_hd", [(0, .004), (.036, .004), (.064, .018), (.062, .021), (.034, .009), (0, .008)], "su", (dx, dy, 0), seg=24)
        r = random.Random(int(abs(loc[0] * 100 + loc[1] * 37)) + 5)
        for _ in range(18):
            a, rr = r.uniform(0, 6.28), r.uniform(0, .040)
            goi("Hat", (.012, .006, .004), "hat_hd", (dx + rr * math.cos(a), dy + rr * math.sin(a), .012 + r.uniform(0, .006)),
                (r.uniform(-.2, .2), r.uniform(-.2, .2), r.uniform(0, 3.14)), vuong=2.4, n=4)
        if co_tra:
            tx, ty = .12, -.06
            lathe("Coc_tra", [(0, 0), (.024, 0), (.031, .092), (.028, .092), (.022, .008), (0, .008)], "tra_da", (tx, ty, 0), seg=20)
            for ix, iy, iz in ((.006, .005, .076), (-.008, -.004, .080), (.002, -.009, .072)):
                box("Da_v", (tx + ix - .009, ty + iy - .009, iz - .008), (tx + ix + .009, ty + iy + .009, iz + .008), "da_vien", .003, (.2, .3, .4))
        if co_bao:
            box("Bao1", (-.14, -.10, .001), (.08, .09, .008), "bao_giay", .001, (0, 0, .22))
            box("Bao2", (-.12, -.08, .008), (.09, .08, .013), "giay", .001, (0, 0, .28))


# ---------------------------------------------------------------- biển, bảng giá, đèn, dây điện, cây
def bang_thuc_don(loc, yaw=0):
    """Bảng thực đơn gỗ sơn xanh đen treo sau quầy, chữ phấn vàng & kem sáng rõ đầy đủ dấu tiếng Việt."""
    with khoi("bảng thực đơn", loc, yaw, treo=True, chan=False):
        w, h = 1.06, .58
        for a, b in (((-w / 2 - .030, -h / 2 - .030), (w / 2 + .030, -h / 2)), ((-w / 2 - .030, h / 2), (w / 2 + .030, h / 2 + .030)),
                     ((-w / 2 - .030, -h / 2), (-w / 2, h / 2)), ((w / 2, -h / 2), (w / 2 + .030, h / 2))):
            box("Khung_td", (a[0], -.026, a[1]), (b[0], 0, b[1]), "go_x", .005)
        tam("Mat_td", w, h, "nen_bang_gia", (0, -.012, 0))
        text("Tieu_de", "CÀ PHÊ TRỨNG", .072, "phan_vang", (0, -.016, .178), (HP, 0, 0), ext=.0015)
        items = [
            ("Cà phê trứng nóng", "25k"),
            ("Cà phê trứng đá", "25k"),
            ("Cà phê nâu / đen", "20k"),
            ("Bạc xỉu nóng / đá", "25k"),
            ("Trà đá / Hướng dương", "5k"),
        ]
        for i, (mon, gia) in enumerate(items):
            zz = .080 - .075 * i
            text(f"Mon_{i}", mon, .039, "phan_trang", (-.44, -.016, zz), (HP, 0, 0), ext=.001, align="LEFT")
            text(f"Gia_{i}", gia, .041, "phan_vang", (.44, -.016, zz), (HP, 0, 0), ext=.001, align="RIGHT")


def bien_go_cua(loc, yaw=0):
    """Tấm biển gỗ nhỏ mộc mạc treo cạnh cửa quán."""
    with khoi("biển gỗ quán", loc, yaw, treo=True, chan=False):
        w, h = .44, .22
        box("Tam_bien", (-w / 2, -.018, -h / 2), (w / 2, 0, h / 2), "go_x", .005)
        box("Vien_bien", (-w / 2 + .016, -.020, -h / 2 + .016), (w / 2 - .016, -.016, h / 2 - .016), "khung", .002)
        text("B1", "CÀ PHÊ KHU TẬP THỂ", .030, "phan_trang", (0, -.022, .022), (HP, 0, 0), ext=.001)
        text("B2", "Mở cửa: 6h30 – 21h", .024, "phan_vang", (0, -.022, -.045), (HP, 0, 0), ext=.001)


def den_tha_men_xanh(loc, tran_z=3.05, ten="đèn thả quầy"):
    """Đèn thả chao sắt tráng men xanh kiểu Hà Nội xưa (loc = tâm bóng đèn)."""
    x, y, z = loc
    with khoi(ten, (x, y, z), 0, treo=True, chan=False):
        tube("Day_tha", [(0, 0, .07), (0, 0, tran_z - z)], .0045, "nhua_den", seg=8)
        lathe("De_tran", [(0, 0), (.045, 0), (.038, -.022), (0, -.022)], "nhua_den", (0, 0, tran_z - z), seg=24)
        lathe("Dui_den", [(0, .025), (.022, .025), (.024, .075), (.016, .09), (0, .09)], "dong", seg=20)
        lathe("Chao_ngoai", [(.024, .075), (.055, .055), (.165, -.012), (.172, -.020), (.168, -.024), (.050, .048), (.020, .068)], "men_den", seg=40)
        lathe("Chao_trong", [(.021, .066), (.052, .046), (.164, -.022), (.160, -.023), (.048, .044), (.019, .064)], "men_trang", seg=36)


def bang_dien_day_noi():
    """Bảng điện gỗ cũ + dây điện nổi ghim dọc tường (đặc trưng khu tập thể cũ)."""
    with khoi("bảng điện cũ", (-2.795, .62, 1.56), 90, treo=True, chan=False):
        box("De_go", (-.11, -.020, -.15), (.11, 0, .15), "go_x", .004)
        box("Cong_to", (-.065, -.075, .01), (.065, -.020, .125), "nhua_den", .006)
        box("Mat_so", (-.042, -.077, .055), (.042, -.073, .085), "giay", .001)
        for sx in (-.048, 0, .048):
            box("Cau_dao", (sx - .016, -.036, -.095), (sx + .016, -.020, -.045), "nhua_trang", .003)
            box("Can_cd", (sx - .005, -.046, -.078), (sx + .005, -.034, -.062), "nhua_do" if sx < 0 else "nhua_den", .001)
    with khoi("dây điện nổi", treo=True, chan=False):
        tube("Day_trai", [(-2.785, .62, 1.71), (-2.785, .62, 2.86), (-2.785, 2.18, 2.86), (-1.58, 2.18, 2.86)], .0055, "nhua_den", seg=6)
        tube("Day_sau", [(-1.58, 2.18, 2.86), (.15, 2.18, 2.86), (.15, 2.18, 1.25)], .0045, "nhua_trang", seg=6)
        for i in range(7):
            box("Ghim_t", (-2.79, .80 + .20 * i, 2.85), (-2.776, .816 + .20 * i, 2.875), "nhua_trang", .001)
        for i in range(9):
            box("Ghim_s", (-2.55 + .32 * i, 2.176, 2.85), (-2.535 + .32 * i, 2.192, 2.875), "nhua_trang", .001)


def non_la_treo(loc, yaw=0):
    """Nón lá Việt Nam treo trên đinh cạnh cửa quán."""
    with khoi("nón lá", loc, yaw, treo=True, chan=False):
        tube("Dinh", [(0, 0, 0), (0, -.032, .005)], .003, "sat", seg=6)
        lathe("Non", [(0, .14), (.08, .09), (.19, .01), (.205, 0), (.198, -.004), (.075, .084), (0, .132)],
              "chieu", (0, -.035, -.14), (-1.38, 0, 0), seg=36)
        tube("Quai_non", [(-.11, -.04, -.16), (-.06, -.05, -.28), (0, -.05, -.31), (.06, -.05, -.28), (.11, -.04, -.16)], .004, "vai_do", seg=6)


def choi_goc(loc, yaw=0):
    """Chổi chít cán tre & hót rác nhựa gọn góc quán."""
    with khoi("chổi góc", loc, yaw, chan=False):
        a = math.radians(12)
        tube("Can_choi", [(0, 0, .28), (0, math.sin(a) * .95, .28 + math.cos(a) * .95)], .011, "bamboo", seg=8)
        lathe("Bui_choi", [(.011, .32), (.048, .22), (.088, .08), (.095, 0), (0, 0)], "bambood", (0, -.02, 0), seg=16, wob=.12)
        box("Hot_rac", (.14, -.12, 0), (.38, .10, .010), "nhua_xanh", .003)
        box("Thanh_hr", (.14, .09, 0), (.38, .11, .09), "nhua_xanh", .003)
        tube("Can_hr", [(.26, .11, .09), (.26, .16, .58)], .009, "nhua_xanh", seg=8)


def chau_cay_cua_so(loc, seed=1, cao=.32):
    """Chậu cây đất nung nhỏ đặt trên bậu/chuồng cọp cửa sổ."""
    r = random.Random(seed)
    with khoi("chậu cây cửa sổ", loc, r.uniform(0, 360), treo=True, chan=False):
        lathe("Chau_nho", [(0, 0), (.058, 0), (.078, .12), (.082, .135), (.072, .135), (.068, .11), (0, .11)], "dat_nung", seg=28)
        lathe("Dat_nho", [(0, .114), (.068, .110)], "than_cay", seg=16)
        vs, fs = [], []
        for i in range(14):
            ang = i * 2.399 + r.uniform(-.2, .2)
            L = (cao - .10) * r.uniform(.65, 1.15)
            d = V((math.cos(ang) * r.uniform(.55, 1.0), math.sin(ang) * r.uniform(.55, 1.0), r.uniform(.55, 1.2))).normalized()
            p0 = V((math.cos(ang) * .025, math.sin(ang) * .025, .112))
            p1 = p0 + d * L * .55
            p2 = p0 + d * L + V((0, 0, -.06 * L))
            tube("Cuong_l", [p0, p1, p2], .0025, "la_dam", seg=5)
            a_, b_ = leafmesh(r.uniform(.065, .105), r.uniform(.024, .036), r.uniform(.25, .65))
            R = Euler((r.uniform(-.5, .5), r.uniform(-.6, .2), ang)).to_matrix()
            o = len(vs)
            vs += [p2 + R @ V(v) for v in a_]
            fs += [tuple(q + o for q in f) for f in b_]
        obj("La_cs", vs, fs, "la" if seed % 2 else "la_dam", sharp=3)


def ke_treo_chau_cay(loc, yaw=0):
    """Giá gỗ góc treo chậu trầu bà rủ cạnh cửa sổ."""
    with khoi("kệ treo cây", loc, yaw, treo=True, chan=False):
        box("Van_g", (-.14, -.26, 0), (.14, 0, .022), "go_x", .004)
        for sx in (-.10, .10):
            tube("Ke_g", [(sx, -.01, -.14), (sx, -.01, 0), (sx, -.22, 0), (sx, -.01, -.14)], .006, "sat", seg=6)


def tam_tham_cua(loc, yaw=0):
    """Chiếu/thảm chùi chân mộc đặt sát ngưỡng cửa."""
    with khoi("thảm cửa", loc, yaw, chan=False):
        box("De_tham", (-.32, -.20, .001), (.32, .20, .012), "bambood", .004)
        box("Long_tham", (-.28, -.16, .010), (.28, .16, .015), "chieu", .002)


def anh_khung_co_bang_ten(loc, yaw, w, h, hinh, khung="go_x", chu=None):
    """Khung ảnh cổ điển treo tường, có viền gỗ chạm nhẹ, chỉ đồng trong và (tùy chọn) nhãn năm chụp."""
    with khoi("ảnh cũ trên tường", loc, yaw, treo=True, chan=False):
        r = .034
        for a, b in (((-w / 2 - r, -h / 2 - r), (w / 2 + r, -h / 2)), ((-w / 2 - r, h / 2), (w / 2 + r, h / 2 + r)),
                     ((-w / 2 - r, -h / 2), (-w / 2, h / 2)), ((w / 2, -h / 2), (w / 2 + r, h / 2))):
            box("Khung_anh", (a[0], -.030, a[1]), (b[0], 0, b[1]), khung, .006)
        r2 = .008
        for a, b in (((-w / 2, -h / 2), (w / 2, -h / 2 + r2)), ((-w / 2, h / 2 - r2), (w / 2, h / 2)),
                     ((-w / 2, -h / 2), (-w / 2 + r2, h / 2)), ((w / 2 - r2, -h / 2), (w / 2, h / 2))):
            box("Chi_trong", (a[0], -.024, a[1]), (b[0], -.012, b[1]), "dong", .002)
        tam("Anh_mat", w - .006, h - .006, hinh, (0, -.014, 0))
        if chu:
            box("Bang_nam", (-.10, -.018, -h / 2 - r - .046), (.10, -.002, -h / 2 - r - .010), "go_cu_x", .002)
            text("Chu_nam", chu, .018, "phan_trang", (0, -.020, -h / 2 - r - .034), (HP, 0, 0), ext=.0006)


def dam_tran_tap_the():
    """Dầm bê tông sơn vôi chạy ngang trần (kiến trúc đặc trưng khu tập thể cũ Hà Nội, tạo chiều sâu trần)."""
    with khoi("dầm trần", treo=True, chan=False):
        box("Dam_sau", (-2.80, 2.02, 2.88), (2.80, 2.20, 3.05), "tuong", .004)
        box("Dam_giua", (-2.80, .02, 2.88), (2.80, .22, 3.05), "tuong", .004)


def met_tre_treo(loc, yaw=0, R=.18):
    """Mẹt tre đan mộc treo trang trí trên tường quán cũ."""
    with khoi("mẹt tre", loc, yaw, treo=True, chan=False):
        lathe("Long_met", [(0, .004), (R * .85, .004), (R, .026), (R * .97, .026), (R * .82, .009), (0, .009)],
              "bamboo", (0, -.028, 0), (HP, 0, 0), seg=36)
        ring("Vanh_met", R, .007, "bambood", (0, -.026, 0), (HP, 0, 0), 36)


def ke_tuong_phai(loc, yaw=-90):
    """Kệ gỗ nhỏ treo trên mảng tường phải (trước cửa sổ) đựng hộp trà, bình gốm nhỏ & ấm cũ."""
    with khoi("kệ tường phải", loc, yaw, treo=True, chan=False):
        box("Van_p", (-.42, -.19, 0), (.42, 0, .024), "go_x", .004)
        for sx in (-.30, .30):
            tube("Gia_p", [(sx, -.01, -.13), (sx, -.01, 0), (sx, -.17, 0), (sx, -.01, -.13)], .006, "sat", seg=6)
        z = .024
        # Hộp trà thiếc xanh, đỏ và bình gốm mộc
        box("Hop_tra_1", (-.34, -.15, z), (-.22, -.04, z + .14), "khung", .006)
        box("Nap_t1", (-.345, -.155, z + .13), (-.215, -.035, z + .152), "dong", .004)
        box("Hop_tra_2", (-.18, -.14, z), (-.07, -.04, z + .12), "nhua_do", .006)
        box("Nap_t2", (-.185, -.145, z + .11), (-.065, -.035, z + .132), "phan_vang", .004)
        lathe("Binh_dat", [(0, 0), (.035, 0), (.052, .06), (.048, .12), (.026, .16), (.032, .18), (0, .18)], "dat_nung", (.06, -.09, z), seg=24)
        # Ấm tích sứ cũ
        lathe("Am_cu", [(0, 0), (.042, 0), (.062, .04), (.060, .11), (.032, .14), (0, .14)], "su", (.24, -.09, z), seg=24)
        ring("Vien_am_c", .058, .002, "men_xanh", (.24, -.09, z + .09), seg=24)
        tube("Quai_am_c", [(.20, -.09, z + .12), (.24, -.09, z + .19), (.28, -.09, z + .12)], .004, "dong", seg=6)


def moc_treo_tui(loc, yaw=-90):
    """Thanh gỗ đóng móc sắt trên tường phải, treo một chiếc túi vải cói mộc của khách/chủ quán."""
    with khoi("móc treo túi", loc, yaw, treo=True, chan=False):
        box("Thanh_moc", (-.24, -.020, -.032), (.24, 0, .032), "go_x", .004)
        for sx in (-.16, 0, .16):
            tube("Moc_sat", [(sx, -.020, 0), (sx, -.058, -.005), (sx, -.066, .022)], .005, "sat", seg=6)
        # Túi vải bố mộc treo rủ ở móc giữa
        tube("Quai_tui", [(0, -.060, .016), (-.09, -.055, -.14), (.09, -.055, -.14), (0, -.060, .016)], .008, "vai_be", seg=6)
        goi("Than_tui", (.28, .055, .32), "vai_be", (0, -.052, -.29), (0, .06, 0), vuong=4.5)
        box("Vien_tui", (-.135, -.080, -.165), (.135, -.025, -.135), "vai_xanh", .004, (0, .06, 0))

