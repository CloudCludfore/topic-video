"""Dựng thử một bối cảnh: chạy canh.py, ghi set.json, tự kiểm lỗi, render vài góc nháp bằng Cycles (có người mẫu đúng cỡ nhân vật).

    blender -b --factory-startup -P xem.py -- <thư mục bối cảnh> <thư mục ảnh ra> <nhanh|dep> <RxC> <tất cả | tên góc, tên góc>

Thường gọi qua: python robo_runner/film_sets.py xem <thư mục>. Dòng "! LỖI" phải sửa hết; dòng "! chú ý" thì xem ảnh rồi quyết định.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector as V
from mathutils.bvhtree import BVHTree

SRC, OUT, KIEU, CO, CHON = sys.argv[sys.argv.index("--") + 1:][:5]
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), SRC]
import bo_do  # noqa: E402
import chung  # noqa: E402

T0 = time.time()
LOI = []


def noi(*a):
    print("##", *a, flush=True)


def loi(s, nang=True):
    LOI.append(nang)
    noi("! LỖI:" if nang else "! chú ý:", s)


# ---------- dựng ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
import canh as src  # noqa: E402

src.build()
fn = os.path.join(SRC, "set.json")
if bo_do.CFG_OUT:
    json.dump(bo_do.CFG_OUT, open(fn, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
CFG = json.load(open(fn, encoding="utf-8"))
SC = bpy.context.scene
COL = bpy.data.collections[CFG["collection"]]
(x0, y0, _), (x1, y1, h) = CFG["bounds"]
CAM = {k: [v / 3 for v in CFG["cam"][k]] for k in "xyz"}
PRE = tuple(v for v in CFG["prefix"].values() if v)
bpy.context.view_layer.update()
DG = bpy.context.evaluated_depsgraph_get()
noi(f"dựng xong {len(COL.objects)} vật, {time.time() - T0:.0f} s")


# ---------- kiểm ----------
def luoi(objs):
    """Đỉnh + mặt (toạ độ thế giới) của nhiều vật."""
    vs, fs = [], []
    for o in objs:
        if o.type not in ("MESH", "FONT", "CURVE"):
            continue
        me = o.evaluated_get(DG).to_mesh()
        n, M = len(vs), o.matrix_world
        vs += [M @ v.co for v in me.vertices]
        fs += [[n + i for i in p.vertices] for p in me.polygons]
        o.evaluated_get(DG).to_mesh_clear()
    return vs, fs


def kiem():
    tinh = [o for o in COL.objects if o.type in ("MESH", "FONT", "CURVE") and not o.name.startswith(PRE)]
    mats = {s.material for o in tinh for s in o.material_slots if s.material}
    for o in tinh:
        if not o.material_slots or not o.material_slots[0].material:
            loi(f"vật {o.name} không có vật liệu")
    co_emis = False
    for m in mats:
        ns = m.node_tree.nodes
        b = next((n for n in ns if n.type == "BSDF_PRINCIPLED"), None)
        if not b:
            if not any(n.type == "EMISSION" for n in ns):
                loi(f"vật liệu {m.name} không dùng Principled BSDF")
            elif m.name in CFG["emis"]:
                co_emis = True
            else:
                loi(f"vật liệu phát sáng {m.name} chưa nằm trong emis của set.json")
        elif not b.inputs["Transmission Weight"].is_linked and b.inputs["Transmission Weight"].default_value > .7:
            loi(f"vật liệu {m.name} trong suốt: bản quay không vẽ được kính, dùng vật liệu đặc tối bóng (kinh_den)", False)
    if not co_emis:
        loi("cần ít nhất một vật phát sáng (den_bong / den_tuyp)")
    san = [o for o in tinh if any(s.material and s.material.name == CFG["floorMat"] for s in o.material_slots)]
    if not san:
        loi(f"không có sàn dùng vật liệu {CFG['floorMat']}")
    for o in san:
        z = [(o.matrix_world @ v.co).z for v in o.data.vertices] if o.type == "MESH" else [9]
        if max(abs(q) for q in z) > .001:
            loi(f"{o.name} dùng vật liệu sàn nhưng không nằm phẳng ở z=0: đổi vật liệu khác cho nó")
    if len(CFG["area"]) > 5:
        loi(f"{len(CFG['area'])} đèn lớn (cua_sang + den_phu + den_nguoi); tối đa 5, đổi bớt sang hat(...)")
    ten_den = {o.name for o in COL.objects if o.type == "LIGHT"}
    for k in (*CFG["area"], *CFG["baked"], CFG["sun"], CFG["key"]["light"]):
        if k not in ten_den and not (k in CFG["baked"] and any(q.split(".")[0] == k for q in ten_den)):
            loi(f"set.json nhắc đèn {k} nhưng không có trong cảnh (trùng tên đèn?)")
    if thua := {k for k in ten_den if k.split(".")[0] not in CFG["baked"]} - {*CFG["area"], CFG["sun"]}:
        loi(f"đèn không khai báo, bản quay sẽ bỏ qua: {sorted(thua)} (dùng các hàm đèn của bo_do)")
    vs, fs = luoi(tinh)
    nt = sum(len(f) - 2 for f in fs)
    noi(f"{nt} tam giác, {len(mats)} vật liệu, {len(CFG['solids'])} hộp đồ đạc, đèn lớn {len(CFG['area'])}")
    toi_da = 800000 if CFG.get("ngoai") else 600000  # ngoài trời: hai dãy nhà + hai đầu ngõ
    if nt > toi_da:
        loi(f"{nt} tam giác là quá nhiều (tối đa {toi_da // 1000} 000): giảm seg, bớt lá, nhà xa dùng chi_tiet=False")
    cay = BVHTree.FromPolygons(vs, fs)

    # chỗ đứng / ngồi: khối người rộng .9 sâu .35 không được chạm đồ
    nho = min(.45, (x1 - x0) / 6)
    if len(CFG["spots"]) < 4:
        loi("cần ít nhất 4 chỗ (cho)", False)
    for k, s in CFG["spots"].items():
        x, y = s["at"][0] / 3, s["at"][1] / 3
        if not (x0 + .2 < x < x1 - .2 and y0 + .1 < y < y1 - .1):
            if not (x0 - .4 < x < x1 + .4 and y0 - .4 < y < y1 + .4):
                loi(f"chỗ {k} nằm ngoài phòng")
            continue
        if "sit" in s:
            ghe = cay.ray_cast(V((x, y, s["sit"] / 3 + .35)), V((0, 0, -1)), 2)[0]
            if ghe is None or abs(ghe.z - s["sit"] / 3) > .07:
                loi(f"chỗ ngồi {k}: ngoi = {s['sit'] / 3:.2f} nhưng mặt dưới chỗ đó cao {0 if ghe is None else ghe.z:.2f} m")
            continue
        a = math.radians(s["rotz"])
        ux, uy = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
        hop = [V((x, y, z)) + ux * (sx * .45) + uy * (sy * .17) for z in (.09, 1.5) for sy in (-1, 1) for sx in (-1, 1)]
        t = BVHTree.FromPolygons(hop, [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)])
        if q := cay.overlap(t):
            p = sum((vs[i] for i in fs[q[0][0]]), V()) / len(fs[q[0][0]])
            gan = min(CFG["solids"], key=lambda b: sum(max(b["min"][i] - p[i], 0, p[i] - b["max"][i]) for i in range(3)), default={"name": "tường"})
            loi(f"chỗ {k} ({x:.2f}, {y:.2f}): người (rộng .9 m) đâm vào \"{gan['name']}\" gần ({p.x:.2f}, {p.y:.2f}, {p.z:.2f})")

    # món đồ lơ lửng: không chạm (≤ 1,5 cm) vật nào khác
    for g in bo_do.NHOM:
        if g["treo"] or not g["objs"]:
            continue
        gv, gf = luoi(g["objs"])
        if not gv:
            continue
        zmin = min(v.z for v in gv)
        if zmin < .04:
            if zmin < -.03:
                loi(f"\"{g['ten']}\" chìm dưới sàn {-zmin * 100:.0f} cm", False)
            continue
        bo = {o.name for o in g["objs"]}
        kv, kf = luoi([o for o in tinh if o.name not in bo and o.name not in {i.name for i in san}])
        ng = BVHTree.FromPolygons(kv, kf)
        buoc = max(1, len(gv) // 1500)
        if min((q[3] for q in (ng.find_nearest(v, .5) for v in gv[::buoc]) if q[3] is not None), default=9) > .015:
            loi(f"\"{g['ten']}\" lơ lửng ở cao {zmin:.2f} m (không chạm vật nào)")

    # hở: tia từ giữa phòng thoát ra ngoài mà không gặp gì, hướng ngang hoặc xuống
    rng = np.random.default_rng(1)
    ho = []
    for _ in range(4000):
        o = V([rng.uniform(*CAM[k]) for k in "xyz"])
        d = V(rng.normal(size=3)).normalized()
        if d.z < 0 and cay.ray_cast(o, d, 60)[0] is None:
            ho.append((o, d))
    if len(ho) > 25:
        t = [f"({(o + d * 3).x:.1f}, {(o + d * 3).y:.1f})" for o, d in ho[:3]]
        loi(f"{len(ho) / 40:.1f}% tầm nhìn lọt ra khoảng trống (hướng {', '.join(t)}): thêm pho_doi_dien()/hanh_lang() sau ô cửa", len(ho) > 80)
    del nho


# ---------- người mẫu ----------
def nguoi(k, s):
    """Hình nhân đúng cỡ nhân vật Roblox của kênh: cao 1,63 m, vai rộng .95 m."""
    def mt(n, c):
        m = bpy.data.materials.get(n) or bpy.data.materials.new(n)
        next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*c, 1)
        return m
    z = (s["sit"] / 3 - .47) if "sit" in s else 0
    M = Matrix.Translation((s["at"][0] / 3, s["at"][1] / 3, z)) @ Matrix.Rotation(math.radians(s["rotz"]), 4, "Z")
    ngoi = "sit" in s
    xanh = ((.05, .25, .42), (.45, .10, .06), (.10, .30, .12), (.42, .32, .08))[sum(map(ord, k)) % 4]
    ds = [("than", (0, 0, .76), (.56, .27, .57), xanh), ("dau", (0, 0, 1.24), (.36, .34, .36), (.62, .40, .16)), ("toc", (0, .02, 1.46), (.40, .38, .16), (.03, .02, .015))]
    for i in (-1, 1):
        ds.append(("tay", (i * .385, 0, .78), (.19, .22, .56), (.62, .40, .16)))
        ds.append(("chan", (i * .14, -.22 if ngoi else 0, .47 if ngoi else .24), (.265, .56 if ngoi else .26, .26 if ngoi else .48), (.05, .06, .13)))
    for i in (-1, 1):
        ds.append(("mat", (i * .075, -.172, 1.27), (.035, .01, .07), (.01, .01, .01)))
    for n, c, q, mau in ds:
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.active_object
        o.name, o["cho"] = "NGUOI", k
        o.matrix_world = M @ Matrix.Translation(c) @ Matrix.Diagonal((*q, 1))
        o.data.materials.append(mt("N_" + n + ("" if n != "than" else k), mau))


# ---------- góc xem ----------
def goc_mac_dinh():
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    (a, b), (c, d), z1 = CAM["x"], CAM["y"], CAM["z"][1]
    g = [("toan", (xm, c, 1.35), (xm, y1, 1.0), 24), ("tu_trai", (a, c, 1.5), (x1 - .8, y1, .9), 26), ("tu_phai", (b, c, 1.5), (x0 + .8, y1, .9), 26),
         ("cao", (xm + (b - a) * .25, c, min(z1, 2.3)), (xm - .3, y1 - .6, .5), 26), ("ngang", (a, (c + d) / 2, 1.3), (x1, ym + .3, 1.0), 26)]
    for k, s in list(CFG["spots"].items())[:3]:
        p = V((s["at"][0] / 3, s["at"][1] / 3, 1.05))
        y = max(c, p.y - 2.3)
        g.append(("nguoi_" + k, (min(max(p.x - .5, a), b), y, 1.25), (p.x, p.y, 1.05 if p.y - y > 1.6 else 1.2), 34))
    return g + [tuple(q) for q in CFG.get("goc", [])]


def doi_dong(doi):
    """Dời đồ cử động (dong / movers) cho MỘT góc xem: doi = {mã: {"at": (x, y, z) mét, "rotz": độ}}; món không nêu thì về chỗ cũ."""
    for ma, m in CFG.get("movers", {}).items():
        q = doi.get(ma, {})
        dat = lambda at, r: Matrix.Translation(at) @ Matrix.Rotation(math.radians(r), 4, "Z")  # noqa: E731
        moi = dat(q.get("at", m["at"]), q.get("rotz", m["rotz"])) @ dat(m["at"], m["rotz"]).inverted()
        for o in COL.objects:
            if o.get("dong") == ma:
                if o.name not in GOC_CU:
                    GOC_CU[o.name] = o.matrix_world.copy()
                o.matrix_world = moi @ GOC_CU[o.name]
    if la := [k for k in doi if k not in CFG.get("movers", {})]:
        loi(f"góc xem dời món {la} nhưng không có dong() nào tên đó")
    bpy.context.view_layer.update()


def do_sang(fn, ten):
    im = bpy.data.images.load(fn, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(-1, 4)[:, :3]
    l = a @ np.array([.2126, .7152, .0722], np.float32)
    s = (a.max(1) - a.min(1)).mean()
    noi(f"góc {ten}: sáng tb {l.mean():.2f}, cháy {100 * (l > .97).mean():.1f}%, đen {100 * (l < .03).mean():.1f}%, tương phản {l.std():.2f}, độ màu {s:.2f}")
    if l.mean() < .22 or l.mean() > .66:
        loi(f"góc {ten} quá {'tối' if l.mean() < .22 else 'sáng'} (tb {l.mean():.2f}; căn bếp mẫu .35–.50)", False)
    if (l > .97).mean() > .10:
        loi(f"góc {ten} cháy sáng {100 * (l > .97).mean():.0f}% ảnh", False)
    if l.std() < .13:
        loi(f"góc {ten} phẳng, thiếu tương phản ({l.std():.2f}; bếp mẫu ~.20): bớt den_phu, để một phía tối hơn", False)


kiem()
chung.settings(40 if KIEU == "nhanh" else 160)
SC.cycles.use_adaptive_sampling = True
SC.cycles.adaptive_threshold = .06 if KIEU == "nhanh" else .015
W, H = (int(q) for q in CO.split("x"))
k = .75 if KIEU == "nhanh" else 1
SC.render.resolution_x, SC.render.resolution_y = int(W * k), int(H * k)
s = SC.render.image_settings
s.file_format, s.color_mode = "PNG", "RGB"
os.makedirs(OUT, exist_ok=True)
for n, q in list(CFG["spots"].items()):
    nguoi(n, q)
cam = bpy.data.objects.new("XEM", bpy.data.cameras.new("XEM"))
SC.collection.objects.link(cam)
SC.camera = cam
cam.data.clip_start = .03
ds = goc_mac_dinh()
chon = [] if CHON == "all" else CHON.split(",")
if chon and (la := [c for c in chon if c not in {g[0] for g in ds}]):
    loi(f"không có góc {la}; có: {', '.join(g[0] for g in ds)}")
anh = []
GOC_CU = {}
for ten, mat, nhin, lens, *doi in ds:
    if chon and ten not in chon:
        continue
    t = time.time()
    hien = [ten[6:]] if ten.startswith("nguoi_") else [] if ten in ("toan", "cao") else list(CFG["spots"])[:2]
    for o in bpy.data.objects:  # mỗi góc chỉ hiện vài người, người sát ống kính thì ẩn
        if o.name.startswith("NGUOI"):
            c = CFG["spots"][o["cho"]]["at"]
            o.hide_render = o["cho"] not in hien or math.dist((c[0] / 3, c[1] / 3), mat[:2]) < 1.3
    if CFG.get("movers"):
        doi_dong(doi[0] if doi else {})
        DG = bpy.context.evaluated_depsgraph_get()
    huong = (V(nhin) - V(mat)).normalized()
    if (q := SC.ray_cast(DG, V(mat), huong, distance=.45))[0] and not q[4].name.startswith("NGUOI"):
        loi(f"góc {ten}: máy quay bị \"{q[4].name}\" chắn sát ống kính", False)
    cam.location = mat
    cam.rotation_euler = (V(nhin) - V(mat)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    SC.render.filepath = os.path.join(OUT, ten + ".png")
    bpy.ops.render.render(write_still=True)
    do_sang(SC.render.filepath, ten)
    anh.append(ten)
noi("ẢNH", ",".join(anh))
noi(f"XONG {sum(LOI)} lỗi, {len(LOI) - sum(LOI)} chú ý, {time.time() - T0:.0f} s")
