"""Phố và ngõ Hà Nội NGOÀI TRỜI cho bối cảnh "film": nền ngõ, nhà ống có mặt tiền chi tiết, cửa hàng, cột điện, cây, hàng rong.

Dùng cùng bo_do.ngoai_troi(...) thay cho phong(...). Gọi vat_lieu() rồi vat_lieu_pho() một lần. loc = (x, y, z) chân món đồ, yaw độ (0 = mặt trước quay về -Y).
"""
from bo_do import *  # noqa: F403
from bo_do import _dai, _nhieu, _o_gach, _pbsdf, _toan, _tron, _vi_tri
from ha_noi import *  # noqa: F403
import bo_do


# ---------------------------------------------------------------- khối gộp (phố có hàng nghìn chi tiết: gộp lại cho nhẹ)
def _hop_gop(ten, ds, mat):
    """Nhiều hộp trong MỘT vật: ds = [(góc a, góc b[, xoay (rx, ry, rz) quanh tâm hộp])…]."""
    vs, fs = [], []
    for a, b, *g in ds:
        a, b = V(a), V(b)
        c, h, n = (a + b) / 2, (b - a) / 2, len(vs)
        R = Euler(g[0]).to_matrix() if g else None
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    q = V((sx * h.x, sy * h.y, sz * h.z))
                    vs.append(c + (R @ q if R else q))
        fs += [tuple(n + i for i in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    return obj(ten, vs, fs, mat, smooth=False)


def _vong(ten, R, r, mat, loc, rot=(0, 0, 0), seg=14):
    """Vòng mảnh ít mặt."""
    return tube(ten, [(R * math.cos(2 * math.pi * i / seg), R * math.sin(2 * math.pi * i / seg), 0) for i in range(seg)], r, mat, loc, rot, 4, True)


def _chu(ten, s, co, mat, loc, rot, noi=.0004):
    """Chữ trên biển, ít mặt hơn text()."""
    o = text(ten, s, co, mat, loc, rot, noi)
    o.data.resolution_u = 3
    return o


# ---------------------------------------------------------------- vật liệu
def nen_ngo(name="san", c=(.30, .285, .26), uot=.5, ranh=None):
    """Mặt ngõ bê tông cũ: tấm đổ từng ô, vết nứt, dải vá đường ống, vết dầu, chỗ còn ướt phản chiếu trời. uot 0–1 = ướt nhiều hay ít;
    ranh = toạ độ y của rãnh nước chạy dọc ngõ (None: không có)."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    n1, n2, n3 = _nhieu(nt, P, .55, 8, .6), _nhieu(nt, P, 3.4, 9, .7), _nhieu(nt, P, 55, 5, .7)
    mask, rd = _o_gach(nt, P, 2.7, 1.75, .5, .010)
    mau = _tron(nt, _dai(nt, n1, .35, .7), tuple(x * .78 for x in c), c)
    mau = _tron(nt, _toan(nt, "MULTIPLY", rd, .35), mau, tuple(x * 1.25 for x in c))
    mau = _tron(nt, _dai(nt, n2, .5, .78, 0, .55), mau, tuple(x * .55 for x in c))
    mau = _tron(nt, _dai(nt, n3, .35, .75, 0, .3), mau, tuple(x * 1.4 for x in c))
    s = nd(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(P, s.inputs[0])
    va = _toan(nt, "ABSOLUTE", _toan(nt, "MULTIPLY_ADD", n2, .10, _toan(nt, "ADD", s.outputs[1], .62)))  # dải vá nhựa dọc ngõ
    va = _dai(nt, va, .25, .28, 1, 0)
    mau = _tron(nt, _toan(nt, "MULTIPLY", va, .8), mau, (.085, .082, .08))
    meo = nd(nt, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    nz = nd(nt, "ShaderNodeTexNoise", {"Scale": 1.6, "Detail": 6})
    nt.links.new(P, nz.inputs["Vector"])
    nt.links.new(nz.outputs["Color"], meo.inputs[0])
    meo.inputs[1].default_value = (.7, .7, 0)
    nt.links.new(P, meo.inputs[2])
    vo = nd(nt, "ShaderNodeTexVoronoi", {"Scale": .55}, feature="DISTANCE_TO_EDGE")
    nt.links.new(meo.outputs[0], vo.inputs["Vector"])
    nut = _toan(nt, "MULTIPLY", _dai(nt, vo.outputs[0], .002, .009, 1, 0), _dai(nt, n1, .45, .55))
    ho = _toan(nt, "MAXIMUM", mask, nut)
    mau = _tron(nt, _toan(nt, "MULTIPLY", ho, .85), mau, (.03, .028, .025))
    w = _dai(nt, _toan(nt, "MULTIPLY_ADD", n2, .16, _nhieu(nt, P, .8, 4, .5)), .74 - .16 * uot, .80 - .16 * uot)
    if ranh is not None:
        d = _toan(nt, "ABSOLUTE", _toan(nt, "SUBTRACT", s.outputs[1], ranh))
        w = _toan(nt, "MAXIMUM", w, _dai(nt, _toan(nt, "MULTIPLY_ADD", n1, .5, d), .30, .42, 1, 0))
    mau = _tron(nt, _toan(nt, "MULTIPLY", w, .55), mau, (.05, .048, .045))
    nham = _tron(nt, w, (.86, .86, .86), (.07, .07, .07))
    cao = _toan(nt, "MULTIPLY", _toan(nt, "SUBTRACT", _toan(nt, "MULTIPLY_ADD", n3, .5, n2), _toan(nt, "MULTIPLY", ho, 1.5)), _toan(nt, "SUBTRACT", 1, w))
    _pbsdf(nt, o, mau, nham, cao, .006)
    return m


def tuong_cu(name, c, cu=.5):
    """Tường mặt tiền quét vôi lâu năm: loang, vệt nước mưa chảy dọc, chân tường ẩm rêu. cu 0–1 = mức cũ."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    mp = nd(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (7, 7, .35)
    nt.links.new(P, mp.inputs[0])
    n1, n2, n3, vet = _nhieu(nt, P, .9, 9, .65), _nhieu(nt, P, 6, 8, .7), _nhieu(nt, P, 120, 3, .5), _nhieu(nt, mp.outputs[0], 1, 6, .65)
    toi, sang = tuple(x * .5 for x in c), tuple(min(.8, x * 1.12 + .02) for x in c)
    mau = _tron(nt, _dai(nt, n1, .35, .68), c, sang)
    mau = _tron(nt, _dai(nt, n2, .56, .8, 0, cu), mau, toi)
    mau = _tron(nt, _dai(nt, vet, .52, .78, 0, cu * .95), mau, tuple(x * .42 for x in c))
    s = nd(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(P, s.inputs[0])
    chan = _dai(nt, _toan(nt, "MULTIPLY_ADD", n1, -1.5, s.outputs[2]), -.75, .0, 1, 0)
    mau = _tron(nt, _toan(nt, "MULTIPLY", chan, .35 + cu * .6), mau, (.075, .085, .055))
    _pbsdf(nt, o, mau, .86, _toan(nt, "MULTIPLY_ADD", n3, .35, n2), .003)
    return m


def vat_lieu_pho():
    """Vật liệu mặt phố, gọi sau vat_lieu(): voi_vang voi_kem voi_hong voi_xanh voi_ngoc voi_xi (tường cũ), chop_xanh chop_nau (cửa chớp), ton_xanh ton_do ton_gi
    (mái tôn), bat_do bat_xanh bat_kem (bạt), be_tong, ngo_xa (nền ngõ phía xa), toi (trong nhà tối), hoa_giay, xop, bien_do bien_xanh bien_vang bien_trang."""
    for n, c, cu in (("voi_vang", (.62, .41, .13), .6), ("voi_kem", (.60, .53, .38), .5), ("voi_hong", (.55, .26, .17), .5), ("voi_xanh", (.24, .40, .46), .45),
                     ("voi_ngoc", (.33, .50, .40), .5), ("voi_xi", (.34, .33, .31), .8)):
        tuong_cu(n, c, cu)
    nen_ngo("ngo_xa", uot=.35)
    for n, a in {
        "chop_xanh": dict(c=(.045, .20, .13), r=.5, var=.3, scale=14, bump=.0006), "chop_nau": dict(c=(.16, .075, .035), r=.5, var=.3, scale=14),
        "chop_lam": dict(c=(.06, .17, .27), r=.5, var=.3, scale=14),
        "ton_xanh": dict(c=(.05, .17, .24), r=.42, metal=.2, var=.35, scale=5), "ton_do": dict(c=(.36, .06, .035), r=.45, metal=.2, var=.35, scale=5),
        "ton_gi": dict(c=(.30, .27, .24), r=.5, metal=.5, var=.4, scale=6, c2=(.24, .10, .04)),
        "bat_do": dict(c=(.52, .035, .03), r=.75, var=.2, scale=3), "bat_xanh": dict(c=(.03, .16, .40), r=.7, var=.2, scale=3), "bat_kem": dict(c=(.66, .60, .46), r=.8, var=.15, scale=3),
        "be_tong": dict(c=(.36, .35, .33), r=.9, var=.25, scale=5, bump=.002, bscale=40), "khuat": dict(c=(.20, .19, .17), r=.9), "toi": dict(c=(.045, .040, .034), r=.8), "xop": dict(c=(.66, .66, .63), r=.9, var=.08, bump=.001, bscale=200),
        "hoa_giay": dict(c=(.62, .045, .24), r=.6, var=.3, scale=30, sss=.2), "hoa_vang": dict(c=(.80, .46, .03), r=.6, var=.2, scale=30, sss=.2), "hoa_trang": dict(c=(.76, .74, .68), r=.6, var=.1, scale=30, sss=.2),
        "bien_do": dict(c=(.48, .02, .018), r=.4, var=.08), "bien_xanh": dict(c=(.02, .10, .30), r=.4, var=.08), "bien_vang": dict(c=(.74, .46, .05), r=.4, var=.06), "bien_trang": dict(c=(.70, .70, .66), r=.4, var=.06),
        "cap": dict(c=(.012, .012, .013), r=.6), "than": dict(c=(.02, .018, .016), r=.95, bump=.002, bscale=90), "tre": dict(c=(.45, .30, .11), r=.55, var=.25, scale=20),
    }.items():
        if n not in MAT:
            pbr(n, a.pop("c"), **a)
    if "op_quan" not in MAT:
        gach_op("op_quan", (.62, .64, .60), rong=.20, cao=.20, ban=.6)


# ---------------------------------------------------------------- lá, hoa
def _dam_la(ten, mat, tam_, kich, n, L=(.06, .12), seed=1, rong=.32):
    """Đám lá n chiếc trong khối bầu dục tâm tam_, bán trục kich (dày ở vỏ, thưa ở lõi)."""
    r = random.Random(seed)
    vs, fs = [], []
    for _ in range(n):
        d = V((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized() * r.uniform(.55, 1) ** .6
        p = V(tam_) + V((d.x * kich[0], d.y * kich[1], d.z * kich[2]))
        l = r.uniform(*L)
        a, b = leafmesh(l, l * rong, r.uniform(.2, .9), 3)
        R = Euler((r.uniform(-1, 1), r.uniform(-.9, 1.1), r.uniform(0, 6.283))).to_matrix()
        o = len(vs)
        vs += [p + R @ V(q) for q in a]
        fs += [tuple(i + o for i in q) for q in b]
    return obj(ten, vs, fs, mat, sharp=3)


def cay_pho(loc, cao=6.5, tan=1.9, seed=1, ten="cây bóng mát"):
    """Cây bóng mát trồng hè phố (bàng, sấu): gốc xây bo, thân nghiêng, tán lá dày đổ bóng lốm đốm. tan = bán kính tán (m)."""
    r = random.Random(seed)
    with khoi(ten, loc, r.uniform(-20, 20)):
        lathe("Bo_goc", [(.30, 0), (.42, 0), (.42, .20), (.33, .20), (.33, .10), (0, .11)], "be_tong", seg=24)
        tube("Than", [(0, 0, .05), (.03, .02, cao * .2), (.10, .03, cao * .42), (.06, .10, cao * .62), (.12, .06, cao * .8)], [.17, .135, .115, .085, .045], "than_cay", seg=14)
        dinh = []
        for i in range(7):
            a, z = i * 2.4 + r.uniform(-.3, .3), cao * r.uniform(.44, .7)
            q = V((math.cos(a) * tan * .72, math.sin(a) * tan * .72, z + cao * r.uniform(.10, .24)))
            tube("Canh", [(.09, .05, z), (q.x * .5, q.y * .5, (z + q.z) / 2 + .1), q], [.05, .032, .014], "than_cay", seg=8)
            dinh.append(q)
        dinh.append(V((.1, .05, cao * .92)))
        for i, q in enumerate(dinh):
            _dam_la("Tan_la", ("la", "la_dam")[i % 2], q, (tan * .55, tan * .55, tan * .38), 620, (.12, .21), seed * 31 + i, .38)


def gian_hoa_giay(loc, yaw=0, rong=1.6, ru=1.0, seed=1, hoa="hoa_giay"):
    """Khóm hoa giấy rủ từ ban công/bờ tường xuống; loc = giữa mép trên, dày chừng .5 m, rủ xuống `ru` mét."""
    with khoi("giàn hoa giấy", loc, yaw, chan=False, treo=True):
        r = random.Random(seed)
        for i in range(max(3, int(rong / .32))):
            x = -rong / 2 + rong * (i + .5) / max(3, int(rong / .32)) + r.uniform(-.08, .08)
            L = ru * r.uniform(.45, 1.05)
            tube("Canh_giay", [(x, .05, .05), (x + r.uniform(-.1, .1), -.22, .12), (x + r.uniform(-.15, .15), -.36, -L * .5), (x + r.uniform(-.2, .2), -.32, -L)], [.010, .008, .006, .003], "than_cay", seg=6)
            _dam_la("La_giay", "la", (x, -.24, -L * .35), (.24, .20, L * .55 + .1), 110, (.04, .075), seed * 17 + i, .42)
            _dam_la("Hoa_giay", hoa, (x, -.30, -L * .42), (.25, .20, L * .58 + .08), 150, (.030, .055), seed * 19 + i, .55)


def thung_xop_rau(loc, yaw=0, dai=.6, seed=1):
    """Thùng xốp trồng rau/hành trước cửa nhà (rất Hà Nội)."""
    with khoi("thùng xốp rau", loc, yaw):
        w = dai / 2
        for a, b in (((-w, -.17, 0), (w, -.145, .26)), ((-w, .145, 0), (w, .17, .26)), ((-w, -.145, 0), (-w + .025, .145, .26)), ((w - .025, -.145, 0), (w, .145, .26))):
            box("Xop", a, b, "xop", .006)
        box("Dat", (-w + .02, -.15, 0), (w - .02, .15, .21), "than_cay", 0)
        _dam_la("Rau_xop", "leaf2", (0, 0, .33), (w * .9, .15, .13), 130, (.08, .15), seed, .30)


# ---------------------------------------------------------------- mặt tiền
def _chop(x, z0, z1, w, mat, mo=0, y=0.0):
    """Một cánh cửa chớp bản lề ở x (w âm = cánh nằm bên trái bản lề), mở `mo` độ ra ngoài."""
    cu = set(bo_do.COL.objects)
    a, b = min(0, w), max(0, w)
    ds = [((q, -.02, z0), (q + .045, .02, z1)) for q in (a, b - .045)]
    ds += [((a, -.02, z), (b, .02, z + .05)) for z in (z0, (z0 + z1) / 2 - .025, z1 - .05)]
    n = max(6, int((z1 - z0) / .062))
    for i in range(n):
        z = z0 + .06 + (z1 - z0 - .1) * i / n
        ds.append(((a + .04, -.012, z), (b - .04, .012, z + .036), (.6, 0, 0)))
    _hop_gop("Canh_chop", ds, mat)
    T = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(-mo if w > 0 else mo), 4, "Z")
    for o in set(bo_do.COL.objects) - cu:
        o.matrix_basis = T @ o.matrix_basis


def _cuc_nong(x, z, y=-.42):
    box("Cuc_nong", (x, y, z), (x + .78, y + .30, z + .54), "nhua_trang", .015)
    ring("Luoi_quat", .20, .010, "nhom", (x + .31, y - .008, z + .27), (math.pi / 2, 0, 0), 24)
    lathe("Mat_quat", [(0, 0), (.19, 0), (.19, .006), (0, .006)], "nhua_den", (x + .31, y - .001, z + .27), (math.pi / 2, 0, 0), seg=24)
    for k in range(6):
        a = k * math.pi / 6
        tube("Nan_quat", [(x + .31 - .19 * math.cos(a), y - .012, z + .27 - .19 * math.sin(a)), (x + .31 + .19 * math.cos(a), y - .012, z + .27 + .19 * math.sin(a))], .003, "nhom", seg=4)
    for s in (.10, .66):
        box("Gia_do", (x + s, y, z - .04), (x + s + .03, 0, z - .005), "sat", 0)
    tube("Ong_dong", [(x + .74, y + .2, z + .1), (x + .86, y + .3, z - .05), (x + .86, y + .38, z - 1.1)], .018, "nhua_trang", seg=6)


def _ban_cong(w, z, r, kieu, cay, mat):
    a, b = -w / 2 + .12, w / 2 - .12
    box("San_bc", (a, -.80, z - .10), (b, 0, z + .02), mat, .008)
    box("Phao_bc", (a - .03, -.84, z - .02), (b + .03, 0, z + .04), "voi_kem", .008)
    cao = 2.35 if kieu == "cop" else .95
    n = int((b - a) / .115)
    ds = []
    for i in range(n + 1):
        x = a + .02 + (b - a - .04) * i / n
        ds.append(((x - .007, -.787, z + .04), (x + .007, -.773, z + cao)))
    for s in (a + .02, b - .02):
        ds += [((s - .007, -.78 + .13 * i - .007, z + .04), (s + .007, -.78 + .13 * i + .007, z + cao)) for i in range(6)]
    _hop_gop("Song_bc", ds, "sat")
    for q in ((.93, .50, cao) if kieu == "cop" else (.93, .14)):
        box("Tay_bc", (a, -.80, z + q), (b, -.76, z + q + .035), "sat", 0)
    if kieu == "hoa_sat":
        for i in range(int((b - a) / .34)):
            _vong("Hoa_sat", .10, .007, "sat", (a + .22 + .34 * i, -.79, z + .53), (math.pi / 2, 0, 0), 12)
    if kieu == "cop":
        box("Noc_cop", (a - .05, -.92, z + cao), (b + .05, 0, z + cao + .03), "ton_xanh", 0, (0, 0, 0))
    for i in range(cay):
        x = r.uniform(a + .25, b - .25)
        R = r.uniform(.10, .14)
        lathe("Chau_bc", [(0, 0), (R * .7, 0), (R, R * 1.5), (R * 1.08, R * 1.5), (R * 1.08, R * 1.75), (R * .9, R * 1.7), (0, R * 1.5)], r.choice(("dat_nung", "nhua_trang", "men_xanh")), (x, -.60, z + .04), seg=12)
        _dam_la("La_bc", r.choice(("la", "la_dam", "leaf2")), (x, -.62, z + .04 + R * 1.7 + .24), (.24, .20, .28), 60, (.10, .18), r.randrange(9999), .3)
    if kieu != "cop" and r.random() < .45:  # dây phơi quần áo
        zz = z + 1.95
        tube("Sao_phoi", [(a, -.62, zz), (b, -.62, zz)], .012, "inox", seg=6)
        x = a + .18
        while x < b - .45:
            k = r.uniform(.30, .46)
            _ao_phoi(x, -.62, zz, k, r.choice(("vai_do", "vai_xanh", "vai_be", "vai_xam", "bien_vang", "bien_trang")), r)
            x += k + r.uniform(.05, .22)


def _ao_phoi(x, y, z, w, mat, r):
    h, n, m = r.uniform(.50, .75), 7, 5
    vs = [(x + w * i / n + .012 * math.sin(j * 1.7), y + .035 * math.sin(i * 1.9 + j * .5) * (j / m), z - h * j / m) for j in range(m + 1) for i in range(n + 1)]
    q = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(m) for i in range(n)]
    o = obj("Ao_phoi", vs, q, mat, sharp=3)
    return o


def nha_ong(t, u0, u1, tang=3, tret="cua_xep", tuong="voi_vang", chop="chop_xanh", mau_cua="chop_xanh", ban_cong="hoa_sat", cay=3, so="12", trong=None, seed=1, chi_tiet=True, lui=0.0):
    """Một ngôi nhà ống có mặt tiền chi tiết, đứng dọc mép t ("sau" | "truoc" | "trai" | "phai") của ngõ từ u0 đến u1.
    tret = tầng trệt: "cua_xep" (cửa sắt xếp đóng), "cua_cuon" (cửa cuốn), "go" (cửa gỗ cũ + cửa sổ), "quan" (cửa hàng mở, trong nhà sâu 1.7 m; trong = hàm bày đồ
    trong toạ độ nhà: x giữa nhà = 0, mặt tiền y = 0, trong nhà y dương). ban_cong: "hoa_sat" | "cop" (chuồng cọp) | "" (không có). tang = tổng số tầng, mỗi tầng cao 3.2 m.
    lui = đẩy nhà ra xa khỏi mép ngõ (m): nhà chặn cuối ngõ thì lui 4–8. chi_tiet=False: bản nhẹ cho nhà ở xa. Nhà không chắn người (đứng ngoài lòng ngõ)."""
    q = bo_do.PHONG
    um = (u0 + u1) / 2
    loc, yaw = {"sau": ((um, q["y1"] + lui, 0), 0), "truoc": ((um, q["y0"] - lui, 0), 180), "trai": ((q["x0"] - lui, um, 0), 90), "phai": ((q["x1"] + lui, um, 0), -90)}[t]
    r, w, H = random.Random(seed), u1 - u0 - .03, 3.2
    with khoi("nhà " + so, loc, yaw, chan=False, treo=True):
        X = w / 2
        # ---- tầng trệt
        cw, ch = (w - .5, 2.65) if tret in ("quan", "cua_xep", "cua_cuon") else (1.25, 2.45)
        cx = 0 if tret != "go" else -X + .95
        for a, b in ((-X, cx - cw / 2), (cx + cw / 2, X)):
            if tret == "go" and b == X:  # cửa sổ thấp cạnh cửa gỗ
                s0, s1 = cx + cw / 2 + .30, min(X - .25, cx + cw / 2 + 1.35)
                box("Tuong_tret", (a, 0, 0), (s0, .25, H), tuong, 0)
                box("Tuong_tret", (s1, 0, 0), (X, .25, H), tuong, 0)
                box("Tuong_tret", (s0, 0, 0), (s1, .25, .95), tuong, 0)
                box("Tuong_tret", (s0, 0, 2.25), (s1, .25, H), tuong, 0)
                box("Trong_toi", (s0, .20, .95), (s1, .24, 2.25), "toi", 0)
                box("Bau", (s0 - .06, -.07, .90), (s1 + .06, .05, .96), "voi_kem", .006)
                for i in range(int((s1 - s0) / .11)):
                    tube("Song_cs", [(s0 + .06 + .11 * i, .06, .95), (s0 + .06 + .11 * i, .06, 2.25)], .008, "sat", seg=6)
                _chop(s0, .97, 2.23, -(s1 - s0) / 2, chop, -8, -.03)
                _chop(s1, .97, 2.23, (s1 - s0) / 2, chop, -14, -.03)
            else:
                box("Tuong_tret", (a, 0, 0), (b, .25, H), tuong, 0)
        box("Lanh_to", (cx - cw / 2, 0, ch), (cx + cw / 2, .25, H), tuong, 0)
        box("Bac_them", (cx - cw / 2 - .12, -.20, 0), (cx + cw / 2 + .12, .30, .10), "da", .008)
        for s in (-1, 1):  # chân cột ốp gạch
            xx = cx + s * (cw / 2 + .02)
            box("Op_cot", (min(xx, xx + s * .2), -.014, 0), (max(xx, xx + s * .2), 0, 1.15), "op_quan" if r.random() < .5 else "be_tong", .002)
        if tret == "cua_xep":
            n = int(cw / .105)
            _hop_gop("La_xep", [((cx - cw / 2 + cw * (i + .5) / n - .05, .06, .10), (cx - cw / 2 + cw * (i + .5) / n + .05, .075, ch), (0, 0, .55 * (-1) ** i)) for i in range(n)], mau_cua)
            for z in (.55, 1.35, 2.15):
                box("Thanh_xep", (cx - cw / 2, .025, z), (cx + cw / 2, .04, z + .03), "sat", 0)
            box("Khoa", (cx - .04, .0, 1.15), (cx + .05, .04, 1.27), "vang", .006)
        elif tret == "cua_cuon":
            n = int(ch / .085)
            for i in range(n):
                box("La_cuon", (cx - cw / 2, .05, .10 + (ch - .1) * i / n), (cx + cw / 2, .085, .10 + (ch - .1) * (i + .86) / n), mau_cua, .008 if chi_tiet else 0)
            box("Hop_cuon", (cx - cw / 2 - .05, -.16, ch - .02), (cx + cw / 2 + .05, .02, ch + .30), "nhom", .01)
        elif tret == "go":
            box("Khung_go", (cx - cw / 2, -.02, .10), (cx - cw / 2 + .08, .12, ch), "go_z", .005)
            box("Khung_go", (cx + cw / 2 - .08, -.02, .10), (cx + cw / 2, .12, ch), "go_z", .005)
            box("Khung_go", (cx - cw / 2, -.02, ch - .08), (cx + cw / 2, .12, ch), "go_x", .005)
            for s in (-1, 1):
                a, b = sorted((cx, cx + s * (cw / 2 - .08)))
                box("Canh_go", (a + .004, .05, .11), (b - .004, .09, ch - .08), mau_cua, .004)
                for z0, z1 in ((.22, .85), (.98, 1.65), (1.78, 2.28)):
                    box("Pa_no", (a + .09, .035, z0), (b - .09, .055, z1), mau_cua, .012)
            ring("Vong_cua", .045, .008, "dong", (cx + .09, .03, 1.15), (math.pi / 2, 0, 0), 20)
        else:
            D = 1.7
            box("Vach", (cx - cw / 2 - .02, .25, 0), (cx - cw / 2, D, ch + .1), "voi_kem", 0)
            box("Vach", (cx + cw / 2, .25, 0), (cx + cw / 2 + .02, D, ch + .1), "voi_kem", 0)
            box("Hau", (cx - cw / 2, D, 0), (cx + cw / 2, D + .03, ch + .1), "voi_kem", 0)
            box("Op_hau", (cx - cw / 2, D - .012, 0), (cx + cw / 2, D, 1.4), "op_quan", 0)
            box("Tran_quan", (cx - cw / 2, .2, ch + .05), (cx + cw / 2, D, ch + .1), "tran", 0)
            box("San_quan", (cx - cw / 2, .25, .0), (cx + cw / 2, D, .10), "da", 0)
            if trong:
                trong(cw)
        # ---- số nhà, ổ điện, ống nước
        box("Bien_so", (X - .30, -.012, 1.95), (X - .10, 0, 2.08), "bien_xanh", .003)
        _chu("So_nha", so, .085, "bien_trang", (X - .20, -.014, 1.985), (math.pi / 2, 0, 0))
        tube("Ong_nuoc", [(-X + .07, -.05, .0), (-X + .07, -.05, H * tang - .2)], .032, "nhua_trang" if r.random() < .5 else "nhua_xanh", seg=8)
        # ---- các tầng trên
        for f in range(1, tang):
            z = H * f
            box("Phao", (-X, -.07, z - .10), (X, .02, z + .02), "voi_kem", .010)
            bw = min(w - .9, r.uniform(1.5, 1.9))
            bx = r.uniform(-.25, .25) * (w - bw - .5)
            d0 = z + (.06 if ban_cong else .85)
            box("Tuong_tren", (-X, 0, z), (bx - bw / 2, .25, z + H), tuong, 0)
            box("Tuong_tren", (bx + bw / 2, 0, z), (X, .25, z + H), tuong, 0)
            box("Tuong_tren", (bx - bw / 2, 0, z + 2.45), (bx + bw / 2, .25, z + H), tuong, 0)
            if d0 > z + .1:
                box("Tuong_tren", (bx - bw / 2, 0, z), (bx + bw / 2, .25, d0), tuong, 0)
                box("Bau", (bx - bw / 2 - .06, -.08, d0 - .06), (bx + bw / 2 + .06, .04, d0), "voi_kem", .006)
            box("Trong_toi", (bx - bw / 2, .20, d0), (bx + bw / 2, .24, z + 2.45), "toi", 0)
            box("Mi_cua", (bx - bw / 2 - .10, -.10, z + 2.45), (bx + bw / 2 + .10, .0, z + 2.55), "voi_kem", .01)
            mo = r.choice((-6, 25, 70, 105))
            _chop(bx - bw / 2, d0 + .02, z + 2.43, bw / 2, chop, mo, .02)
            _chop(bx + bw / 2, d0 + .02, z + 2.43, -bw / 2, chop, r.choice((-6, 35, 95)), .02)
            if ban_cong:
                _ban_cong(w, z, r, ban_cong if f == 1 or r.random() < .7 else "hoa_sat", cay, tuong)
            if chi_tiet and (f == 1 or r.random() < .6):
                xx = -X + .15 if bx > 0 else X - 1.0
                _cuc_nong(xx, z + 2.52)
        # ---- mái
        z = H * tang
        box("Phao_mai", (-X - .02, -.22, z - .06), (X + .02, .25, z + .08), "voi_kem", .015)
        box("Lan_can_mai", (-X, -.02, z + .08), (X, .10, z + .62), tuong, 0)
        box("Tay_mai", (-X, -.06, z + .62), (X, .14, z + .70), "voi_kem", .01)
        box("Khoi_nha", (-X, .25 if tret != "quan" else 1.75, 0), (X, 3.2, z), "khuat", 0)
        if tret == "quan":
            box("Khoi_tren", (-X, .25, H), (X, 1.8, z), "khuat", 0)
        if chi_tiet and r.random() < .7:
            xx = r.uniform(-X + .7, X - .7)
            lathe("Bon_nuoc", [(0, 0), (.46, 0), (.50, .05), (.50, .95), (.44, 1.08), (.12, 1.16), (0, 1.16)], "inox", (xx, 1.0, z + .55), seg=28)
            for s in (-.35, .35):
                box("Chan_bon", (xx + s - .03, .7, z), (xx + s + .03, 1.3, z + .56), "sat", 0)


# ---------------------------------------------------------------- bày đồ trong cửa hàng (truyền vào nha_ong(trong=...))
def quan_pho(cw):
    """Bày quán phở: nồi nước dùng bốc hơi, tủ kính gánh phở, bát chồng, bàn inox, bảng giá. Dùng: nha_ong(..., tret="quan", trong=quan_pho)."""
    a = -cw / 2
    box("Tu_pho", (a + .10, -.15, .10), (a + 1.35, .45, .86), "inox", .01)
    box("Mat_tu", (a + .06, -.19, .86), (a + 1.39, .49, .90), "inox", .006)
    for x in (a + .12, a + .72, a + 1.33):
        box("Khung_tu", (x - .012, .02, .90), (x + .012, .045, 1.52), "inox", 0)
    box("Noc_tu", (a + .10, .0, 1.50), (a + 1.35, .45, 1.53), "inox", .004)
    for i in range(4):  # thịt bò treo
        goi("Thit", (.09, .05, .24), "chili", (a + .80 + .13 * i, .20, 1.34), (0, .1 * (-1) ** i, 0), 3, 5)
        tube("Moc_thit", [(a + .80 + .13 * i, .2, 1.50), (a + .80 + .13 * i, .2, 1.44)], .004, "inox", seg=5)
    for i in range(3):
        for k in range(5 - i):
            bowl((a + .22 + .17 * i, .30, .90 + .035 * k), .078)
    pot((a + .42, -.02, .90), .19, .34, lid=False)
    lathe("Nuoc_dung", [(0, 0), (.175, 0)], "tre", (a + .42, -.02, 1.20), seg=24)
    hoi_nuoc((a + .42, -.02, 1.24), .30, 1.0)
    lathe("Bep_lo", [(0, 0), (.24, 0), (.26, .10), (.22, .62), (.19, .62), (.19, .1), (0, .1)], "dat_nung", (cw / 2 - .45, .05, .10), seg=28)
    pot((cw / 2 - .45, .05, .72), .25, .46, lid=True)
    hoi_nuoc((cw / 2 - .45, .0, 1.22), .32, 1.1)
    for x in (.25, .95):
        box("Ban_inox", (x - .32, .85, .72), (x + .32, 1.35, .75), "inox", .006)
        for sx in (-.28, .28):
            for sy in (.89, 1.31):
                box("Chan_ban", (x + sx - .012, sy - .012, .10), (x + sx + .012, sy + .012, .72), "inox", 0)
        lathe("Ong_dua", [(0, 0), (.035, 0), (.035, .13), (.030, .13), (.030, .01), (0, .01)], "nhua_do", (x - .1, 1.2, .75), seg=14)
        lathe("Lo_ot", [(0, 0), (.03, 0), (.034, .07), (.02, .09), (0, .09)], "chili", (x + .06, 1.22, .75), seg=14)
    box("Bang_gia", (-.55, 1.66, 1.55), (.75, 1.69, 2.35), "bien_xanh", .006)
    for i, s in enumerate(("PHỞ BÒ", "Tái  45.000đ", "Chín  45.000đ", "Quẩy  5.000đ")):
        _chu("Chu_gia", s, .13 if i == 0 else .095, "bien_vang" if i == 0 else "bien_trang", (.10, 1.655, 2.17 - .165 * i), (math.pi / 2, 0, 0))


def tiem_sua_xe(cw):
    """Bày tiệm sửa xe máy: lốp treo, giá đồ nghề, bình nén khí, can dầu, ghế nhựa."""
    a = -cw / 2
    for i in range(4):
        ring("Lop_treo", .25, .045, "cao_su", (a + .42 + .58 * i, .30, 2.18), (math.pi / 2, 0, .1 * (-1) ** i), 28)
    tube("Sao_lop", [(a, .30, 2.42), (cw / 2, .30, 2.42)], .015, "sat", seg=6)
    for i in range(5):
        ring("Lop_chong", .24, .05, "cao_su", (cw / 2 - .42, .55, .16 + .10 * i), (0, 0, 0), 28)
    box("Bang_do", (a + .15, 1.64, .95), (a + 1.75, 1.67, 2.05), "go_sang_x", .004)
    r = random.Random(4)
    for i in range(22):
        x, z, l = a + .28 + (i % 8) * .18, 1.85 - (i // 8) * .32, r.uniform(.12, .24)
        box("Do_nghe", (x - .012, 1.615, z - l), (x + .012, 1.64, z), r.choice(("inox", "sat", "nhua_do", "nhua_xanh")), .003, (0, r.uniform(-.1, .1), 0))
        ring("Dau_khoa", .022, .007, "inox", (x, 1.63, z), (math.pi / 2, 0, 0), 12)
    lathe("Binh_khi", [(0, 0), (.15, .02), (.17, .08), (.17, .62), (.15, .68), (0, .70)], "nhua_do", (-.15, 1.25, .30), (0, math.pi / 2, 0), seg=24)
    box("May_nen", (.05, 1.12, .48), (.42, 1.38, .72), "sat", .02)
    for i, m in enumerate(("nhua_do", "nhua_xanh", "nhua_trang", "bien_vang")):
        box("Can_dau", (cw / 2 - 1.35 + .19 * i, 1.35, .10), (cw / 2 - 1.20 + .19 * i, 1.55, .38), m, .015)
        lathe("Nap_can", [(0, 0), (.022, 0), (.022, .04), (0, .04)], "nhua_den", (cw / 2 - 1.28 + .19 * i, 1.45, .38), seg=12)
    box("Tu_do_nghe", (a + .25, .75, .10), (a + .85, 1.15, .72), "bien_do", .012)
    for i in range(4):
        box("Ngan_keo", (a + .28, .738, .15 + .14 * i), (a + .82, .75, .27 + .14 * i), "bien_do", .005)
        box("Tay_nam", (a + .45, .725, .22 + .14 * i), (a + .65, .74, .235 + .14 * i), "inox", 0)


def tiem_tap_hoa(cw):
    """Bày tiệm tạp hoá: kệ gói mì, chai lọ nhiều màu, dây bim bim treo, thùng nước ngọt, tủ kem."""
    r = random.Random(8)
    ms = ("nhua_do", "bien_vang", "nhua_xanh", "leaf2", "bien_trang", "giay_do", "cam", "bat_xanh", "hoa_giay")
    a = -cw / 2
    for k in range(5):
        z = .35 + .43 * k
        box("Ke", (a + .05, 1.25, z), (cw / 2 - .05, 1.66, z + .025), "go_sang_x", .002)
        x = a + .10
        while x < cw / 2 - .2:
            w, h, m, n = r.uniform(.07, .17), r.uniform(.16, .34), r.choice(ms), r.randint(1, 3)
            for i in range(n):
                if x > cw / 2 - .2:
                    break
                if r.random() < .5:
                    box("Goi_hang", (x, 1.30, z + .025), (x + w - .008, 1.44, z + .025 + h), m, .008)
                else:
                    q = min(w, .09) / 2
                    lathe("Chai", [(0, 0), (q, 0), (q, h * .62), (q * .4, h * .8), (q * .4, h), (0, h)], m, (x + w / 2, 1.38, z + .025), seg=12)
                x += w
    for i in range(int(cw / .16)):  # dây gói bim bim, dầu gội treo trước cửa
        x = a + .1 + .16 * i
        for k in range(r.randint(2, 6)):
            box("Goi_treo", (x - .055, .10, 2.42 - .15 * k), (x + .055, .125, 2.55 - .15 * k), ms[(i * 2 + k // 3) % len(ms)], .008, (r.uniform(-.1, .1), 0, r.uniform(-.2, .2)))
    box("Tu_kem", (a + .10, .10, .10), (a + 1.15, .70, .92), "bien_trang", .03)
    box("Nap_kem", (a + .12, .12, .92), (a + 1.13, .68, .95), "kinh_den", .006)
    box("Dai_kem", (a + .098, .096, .55), (a + 1.152, .10, .75), "bien_xanh", 0)
    _chu("Chu_kem", "KEM MÁT LẠNH", .11, "bien_trang", (a + .62, .092, .61), (math.pi / 2, 0, 0))
    for i in range(3):
        box("Thung_nuoc", (cw / 2 - .85 + .06 * i, .25, .10 + .25 * i), (cw / 2 - .42 + .06 * i, .62, .34 + .25 * i), ("bien_do", "bien_vang", "bat_xanh")[i], .008)


# ---------------------------------------------------------------- mái che, biển hiệu
def mai_bat(loc, yaw=0, rong=2.6, sau=1.0, mau=("bat_do", "bat_kem")):
    """Mái hiên bạt sọc hai màu, viền lượn sóng, khung sắt; loc = giữa mép trong (chạm tường), cao độ mép trên."""
    with khoi("mái bạt", loc, yaw, chan=False, treo=True):
        n = max(6, int(rong / .24))
        for i in range(n):
            a, b = -rong / 2 + rong * i / n, -rong / 2 + rong * (i + 1) / n
            k, vs = 6, []
            for j in range(k + 1):
                t = j / k
                y, z = -sau * t, -.42 * t - .05 * math.sin(math.pi * t)
                vs += [(a, y, z), (b, y, z)]
            vs += [(a, -sau - .01, -.56), ((a + b) / 2, -sau - .012, -.64), (b, -sau - .01, -.56)]
            fs = [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) for j in range(k)] + [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 4, 2 * k + 1)]
            o = obj("Bat", vs, fs, mau[i % 2], sharp=1.2)
            s = o.modifiers.new("day", "SOLIDIFY")
            s.thickness = .008
        for s in (-1, 1):
            tube("Khung_bat", [(s * (rong / 2 - .03), 0, -.75), (s * (rong / 2 - .03), -sau + .03, -.45)], .012, "sat", seg=6)
        tube("Khung_bat", [(-rong / 2, -sau + .02, -.45), (rong / 2, -sau + .02, -.45)], .012, "sat", seg=6)


def mai_ton(loc, yaw=0, rong=2.8, sau=1.1, mat="ton_xanh"):
    """Mái hiên tôn múi dốc nhẹ trên cửa nhà; loc = giữa mép trong (chạm tường), cao độ mép trên."""
    with khoi("mái tôn", loc, yaw, chan=False, treo=True):
        n = int(rong / .045)
        vs = [(-rong / 2 + rong * i / n, -sau * j, -.24 * j + .022 * math.sin(i * math.pi / 2)) for j in (0, 1) for i in range(n + 1)]
        o = obj("Ton", vs, [(i, i + n + 1, i + n + 2, i + 1) for i in range(n)], mat, sharp=2)
        s = o.modifiers.new("day", "SOLIDIFY")
        s.thickness = .006
        for q in (-1, 0, 1):
            x = q * (rong / 2 - .08)
            box("Ke_ton", (x - .015, -sau + .05, -.30), (x + .015, 0, -.27), "sat", 0, (.21, 0, 0))
            tube("Chong_ton", [(x, 0, -.80), (x, -sau * .8, -.25)], .011, "sat", seg=6)


def bien_hieu(loc, yaw=0, chu="PHỞ BÒ", phu="", rong=2.4, cao=.62, nen="bien_do", mau="bien_vang", mau_phu="bien_trang"):
    """Biển hiệu hộp gắn mặt tiền, chữ nổi + dòng phụ, viền inox; loc = tâm biển, lưng chạm tường. Số điện thoại viết xxx-xxx."""
    with khoi("biển hiệu " + chu.lower(), loc, yaw, chan=False, treo=True):
        box("Hop_bien", (-rong / 2, -.12, -cao / 2), (rong / 2, 0, cao / 2), nen, .01)
        for z in (-cao / 2, cao / 2 - .02):
            box("Vien_bien", (-rong / 2 - .01, -.13, z), (rong / 2 + .01, -.115, z + .02), "inox", 0)
        s = min(cao * (.52 if phu else .66), rong / max(3, len(chu)) * 1.38)
        _chu("Chu_bien", chu, s, mau, (0, -.124, (.04 if phu else -s * .34)), (math.pi / 2, 0, 0), .006)
        if phu:
            _chu("Chu_phu", phu, min(cao * .17, rong / len(phu) * 1.5), mau_phu, (0, -.124, -cao * .34), (math.pi / 2, 0, 0), .003)


def bien_vay(loc, yaw=0, chu="PHỞ", nen="bien_vang", mau="bien_do", cao=1.1):
    """Biển vẫy dọc nhô ra khỏi tường, chữ xếp dọc hai mặt; loc = điểm gắn tường (mép trên)."""
    with khoi("biển vẫy", loc, yaw, chan=False, treo=True):
        for z in (-.08, -cao + .08):
            tube("Tay_bien", [(0, 0, z), (0, -.62, z)], .012, "sat", seg=6)
        box("Bien", (-.035, -.62, -cao), (.035, -.14, 0), nen, .008)
        n = len(chu)
        for i, k in enumerate(chu):
            for s in (-1, 1):
                _chu("Chu_vay", k, min(.36, cao / n * .85), mau, (s * .038, -.38, -cao * (i + .5) / n - .11), (math.pi / 2, 0, s * math.pi / 2), .002)


# ---------------------------------------------------------------- điện, dây
def day_vong(p0, p1, n=6, vong=.5, seed=1, r=.010):
    """Bó n dây điện/cáp võng giữa hai điểm, mỗi dây võng một khác."""
    q = random.Random(seed)
    with khoi("dây điện", (0, 0, 0), chan=False, treo=True):
        for i in range(n):
            d = V((q.uniform(-.10, .10), q.uniform(-.10, .10), q.uniform(-.16, .16)))
            v = vong * q.uniform(.6, 1.35)
            tube("Day", [V(p0).lerp(V(p1), t / 10) + d - V((0, 0, v * (1 - (t / 5 - 1) ** 2))) for t in range(11)], r * q.uniform(.7, 1.5), "cap", seg=5)


def cot_dien(loc, yaw=0, cao=8.0, seed=2):
    """Cột điện bê tông với mớ dây cáp cuộn, hộp công tơ, loa phường, tem quảng cáo dán chồng."""
    r = random.Random(seed)
    with khoi("cột điện", loc, yaw):
        box("Cot", (-.13, -.13, 0), (.13, .13, cao), "be_tong", .02)
        for z in (cao - .5, cao - 1.1):
            box("Xa", (-.75, -.05, z), (.75, .05, z + .08), "sat", .005)
            for x in (-.65, -.35, .35, .65):
                lathe("Su_cach", [(0, 0), (.035, 0), (.05, .03), (.03, .06), (.045, .09), (0, .12)], "su", (x, 0, z + .08), seg=12)
        for i in range(9):
            ring("Cuon_cap", r.uniform(.20, .38), r.uniform(.008, .014), "cap", (r.uniform(-.08, .08), -.17 - .012 * i, cao - 2.2 + r.uniform(-.25, .25)), (math.pi / 2 + r.uniform(-.2, .2), 0, r.uniform(-.2, .2)), 26)
        for i in range(4):
            x, z = (-.36 if i % 2 else .06), 2.75 + .42 * (i // 2)
            box("Cong_to", (x, -.30, z), (x + .30, -.13, z + .37), "nhom" if i % 3 else "nhua_trang", .012)
            box("Mat_cong_to", (x + .06, -.306, z + .16), (x + .24, -.30, z + .30), "kinh_den", 0)
        for i in range(7):
            tube("Day_cot", [(-.10 + .03 * i, -.14, 2.7), (-.11 + .034 * i, -.15 - .01 * (i % 3), cao * .6), (-.09 + .03 * i, -.14, cao - .6)], .009, "cap", seg=5)
        lathe("Loa", [(.03, 0), (.05, .10), (.09, .20), (.19, .34), (.185, .34), (.08, .20), (0, .12)], "nhua_trang", (.2, -.1, cao - 1.75), (math.pi / 2 - .15, 0, .6), seg=28)
        for i, (s, m) in enumerate((("KHOAN CẮT BÊ TÔNG", "bien_trang"), ("THÔNG TẮC CỐNG", "bien_vang"), ("CHO THUÊ NHÀ", "bien_trang"))):
            z = 1.05 + .24 * i
            box("Tem", (-.115, -.134, z), (.115, -.1305, z + .17), m, 0, (0, r.uniform(-.06, .06), 0))
            _chu("Chu_tem", s, .021, "giay_do", (0, -.1355, z + .105), (math.pi / 2, 0, 0))
            _chu("Chu_tem", "xxx-xxx", .038, "giay_do", (0, -.1355, z + .04), (math.pi / 2, 0, 0))


# ---------------------------------------------------------------- đồ dưới lòng ngõ
def ghe_thap(loc, yaw=0, mat="redpl"):
    """Ghế nhựa đẩu thấp hàng nước, mặt ngồi cao .27."""
    with khoi("ghế nhựa thấp", loc, yaw):
        box("Mat_ghe", (-.135, -.135, .245), (.135, .135, .27), mat, .012)
        ds = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for k in range(5):  # chân choãi dần
                    z1, z0 = .248 - .0496 * k, .248 - .0496 * (k + 1)
                    q = .116 + .006 * k
                    ds += [((sx * q - .016, sy * q - .004, z0), (sx * q + .016, sy * q + .004, z1)), ((sx * q - .004, sy * q - .016, z0), (sx * q + .004, sy * q + .016, z1))]
        for z, q in ((.175, .122), (.085, .134)):
            ds += [((-q, s * q - .004, z - .012), (q, s * q + .004, z + .012)) for s in (-1, 1)] + [((s * q - .004, -q, z - .012), (s * q + .004, q, z + .012)) for s in (-1, 1)]
        _hop_gop("Chan_ghe", ds, mat)


def hang_xoi(loc, yaw=0):
    """Hàng xôi sáng vỉa hè: ghế đẩu kê mẹt (mẹt để shot tự đặt lên, cao .30), thúng xôi phủ vải, bếp than, lá chuối, ghế nhựa cho khách; mặt ghế người bán cao .27 ở (.62, .30)."""
    with khoi("hàng xôi", loc, yaw):
        box("Ke_met", (-.24, -.24, .27), (.24, .24, .30), "go_sang_x", .008)
        for sx in (-.2, .2):
            for sy in (-.2, .2):
                box("Chan_ke", (sx - .02, sy - .02, 0), (sx + .02, sy + .02, .27), "go_sang_z", .004)
        basket((.12, .72, 0), .27, .32)
        goi("Vai_phu", (.56, .56, .16), "vai_be", (.12, .72, .36), (0, 0, .3), 3)
        lathe("Bep_than", [(0, 0), (.13, 0), (.16, .20), (.13, .20), (.11, .08), (0, .08)], "dat_nung", (-.52, .42, 0), seg=26)
        lathe("Than_do", [(0, 0), (.11, 0)], "than", (-.52, .42, .16), seg=16)
        pot((-.52, .42, .20), .14, .17)
        for i in range(5):
            a, b = leafmesh(.55, .10, .15, 6)
            obj("La_chuoi", a, b, "leaf2", (-.45, -.18 + .02 * i, .10 + .012 * i), (0, 0, .15 * i - .3), sharp=3)
    ghe_thap((loc[0] + .62, loc[1] + .30, loc[2]), 12, "redpl")


def xe_dap_hoa(loc, yaw=90, ten="xe đạp hoa"):
    """Xe đạp chở hoa bán rong (hình ảnh quen của Hà Nội): hai sọt hoa giấy gói nhiều màu, nón lá treo ghi đông. yaw=90 để thấy ngang thân."""
    with khoi(ten, loc, yaw):
        q = (0, math.pi / 2, 0)
        for y in (-.52, .52):
            ring("Lop", .315, .017, "cao_su", (0, y, .335), q, 44)
            ring("Vanh", .295, .009, "inox", (0, y, .335), q, 44)
            for i in range(14):
                a = i * math.pi / 7
                tube("Nan", [(0, y, .335), (0, y + .29 * math.cos(a), .335 + .29 * math.sin(a))], .0014, "inox", seg=4)
        K = lambda *p: tube("Khung_xe", p, .014, "nhua_xanh", seg=8)  # noqa: E731
        K((0, .10, .30), (0, .20, .86)); K((0, .10, .30), (0, -.36, .78)); K((0, .17, .74), (0, -.36, .80)); K((0, -.52, .335), (0, -.35, .92))
        for s in (-.05, .05):
            K((s, .52, .335), (s * .5, .10, .30)); K((s, .52, .335), (s * .5, .19, .76))
        goi("Yen_xe", (.16, .25, .06), "nhua_den", (0, .22, .90), (0, 0, 0), 3)
        tube("Ghi_dong", [(-.26, -.20, .98), (-.20, -.33, 1.0), (0, -.36, .97), (.20, -.33, 1.0), (.26, -.20, .98)], .011, "inox", seg=8)
        box("Gac_ba_ga", (-.07, .30, .74), (.07, .82, .76), "sat", .004)
        tube("Chan_chong", [(-.03, .45, .33), (-.26, .50, .012)], .010, "inox", seg=6)
        for s, hs in ((-1, ("hoa_giay", "hoa_trang", "hoa_vang")), (1, ("hoa_vang", "hoa_giay", "hoa_trang"))):
            basket((s * .30, .56, .42), .22, .30)
            for i, h in enumerate(hs):
                for k in range(3):
                    a = 2.1 * (i * 3 + k)
                    x, y = s * .30 + .15 * math.cos(a), .56 + .15 * math.sin(a)
                    lathe("Giay_goi", [(.02, 0), (.05, .20), (.10, .36), (.097, .36), (.045, .20), (.015, 0)], ("giay", "bat_kem", "bien_trang")[k], (x, y, .56), (.22 * math.sin(a) * -1, .22 * math.cos(a), 0), seg=14)
                    _dam_la("Bong_hoa", h, (x + .07 * math.cos(a), y + .07 * math.sin(a), .97), (.10, .10, .07), 70, (.035, .06), i * 9 + k + 40 * (s + 2), .55)
                    _dam_la("La_hoa", "la", (x + .05 * math.cos(a), y + .05 * math.sin(a), .90), (.09, .09, .06), 22, (.06, .10), i * 9 + k + 90 * (s + 2), .25)
        lathe("Non_treo", [(0, .16), (.205, 0), (.20, 0), (0, .15)], "tre", (0, -.42, .84), (1.35, 0, 0), seg=36)


def nap_cong(loc, yaw=0):
    """Nắp cống gang tròn giữa ngõ (phẳng, đi qua được)."""
    with khoi("nắp cống", loc, yaw, chan=False, treo=True):
        lathe("Nap", [(0, .006), (.30, .006), (.31, 0)], "sat", seg=40)
        for i in range(-4, 5):
            k = math.sqrt(max(0, .27 ** 2 - (i * .055) ** 2))
            box("Van_nap", (-k, i * .055 - .008, .006), (k, i * .055 + .008, .010), "nhom", 0)


def long_chim(loc, yaw=0):
    """Lồng chim nan tre treo dưới mái hiên; loc = điểm treo."""
    with khoi("lồng chim", loc, yaw, chan=False, treo=True):
        tube("Moc", [(0, 0, 0), (0, 0, -.14)], .004, "sat", seg=5)
        for i in range(20):
            a = i * math.pi / 10
            tube("Nan_long", [(0, 0, -.14), (.09 * math.cos(a), .09 * math.sin(a), -.17), (.15 * math.cos(a), .15 * math.sin(a), -.26), (.15 * math.cos(a), .15 * math.sin(a), -.52)], .0025, "tre", seg=4)
        for z in (-.26, -.40, -.52):
            ring("Vanh_long", .15, .005, "tre", (0, 0, z), seg=28)
        lathe("Day_long", [(0, 0), (.15, 0), (.15, .012), (0, .012)], "tre", (0, 0, -.53), seg=24)
        goi("Chim", (.05, .09, .055), "bien_vang", (0, 0, -.42), (.3, 0, .5), 2.4, 5)


def quan_nuoc_via_he(loc, yaw=0):
    """Hàng trà đá vỉa hè: bàn thấp bày cốc, lọ kẹo lạc, phích, ấm ủ, bốn ghế nhựa quanh bàn."""
    with khoi("hàng trà đá", loc, yaw):
        box("Mat_ban", (-.36, -.24, .36), (.36, .24, .385), "go_sang_x", .006)
        for sx in (-.31, .31):
            for sy in (-.19, .19):
                box("Chan_ban", (sx - .02, sy - .02, 0), (sx + .02, sy + .02, .36), "go_sang_z", .004)
        for i in range(6):
            lathe("Coc", [(0, 0), (.026, 0), (.032, .09), (.029, .09), (.024, .008), (0, .008)], "su", (-.27 + .085 * (i % 3), -.13 + .09 * (i // 3), .385), seg=14)
        for i, m in enumerate(("cam", "bien_vang", "chili")):
            lathe("Lo_keo", [(0, 0), (.05, 0), (.052, .12), (.04, .14), (0, .14)], m, (.05 + .12 * i, .12, .385), seg=18)
            lathe("Nap_lo", [(0, 0), (.044, 0), (.044, .025), (0, .025)], "nhua_do", (.05 + .12 * i, .12, .525), seg=18)
        lathe("Am_u", [(0, 0), (.10, 0), (.115, .10), (.09, .19), (.03, .215), (0, .22)], "tre", (.20, -.08, .385), seg=26)
    for i, (x, y) in enumerate(((-.62, .1), (.60, .16), (-.15, -.52), (.35, -.50))):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        ghe_thap((loc[0] + x * c - y * s, loc[1] + x * s + y * c, loc[2]), 23 * i, ("redpl", "nhua_xanh")[i % 2])


def nen_ngoai(a, b):
    """Nền ngõ phía ngoài vùng ngoai_troi (đoạn ngõ chạy tiếp ra xa): a, b = hai góc (x, y). Đặt thấp hơn 4 mm để không chồng mặt nền chính."""
    obj("Nen_ngoai", [(a[0], a[1], -.004), (b[0], a[1], -.004), (b[0], b[1], -.004), (a[0], b[1], -.004)], [(0, 1, 2, 3)], "ngo_xa", smooth=False)
