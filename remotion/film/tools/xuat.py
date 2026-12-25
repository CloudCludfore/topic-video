"""Nướng một bối cảnh Blender thành gói dữ liệu cho renderer "film" (three.js).

    blender -b [canh.blend | gop.blend] -P xuat.py -- <tên bối cảnh> <canh|hinh|tex|probe|lm|hop>

Thường không gọi tay: `python -m robo_runner.film_sets build <tên>` chạy đủ các bước theo thứ tự.
  canh   chạy sets/<tên>/canh.py build() → work/canh.blend
  hinh   gộp đồ tĩnh thành 3 lưới (san = sàn phản chiếu, do = mọi đồ đạc, em = vật phát sáng), trải UV, lưới tia nắng/bụi/
         hơi nước, đèn, LUT màu AgX → data/<tên>/*.bin + canh.json; lưu work/gop.blend cho ba bước sau
  hop    chia mỗi món đồ thành nhiều hộp nhỏ theo hình thật → hop.json (bước kiểm biết chỗ nào của ghế là lưng, chỗ nào trống)
  tex    nướng màu, pháp tuyến + độ nhám     lm   nướng ánh sáng dội     probe  lưới ánh sáng cho nhân vật + ảnh phản chiếu
Toạ độ giữ nguyên theo Blender: mét, Z hướng lên. Thông số riêng của bối cảnh nằm trong sets/<tên>/set.json
(bối cảnh kết thúc bằng bo_do.xong() thì bước canh tự ghi file này).
"""
import json
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

TOOLS = os.path.dirname(os.path.abspath(__file__))
FILM = os.path.dirname(TOOLS)
NAME, STEP = sys.argv[sys.argv.index("--") + 1:][:2]
SRC = os.path.join(FILM, "sets", NAME)
OUT = os.path.join(FILM, "data", NAME)
WORK = os.path.join(FILM, "data", ".work", NAME)
for p in (OUT, WORK):
    os.makedirs(p, exist_ok=True)
sys.path[:0] = [TOOLS, SRC]
import chung  # noqa: E402

CFG = json.load(open(os.path.join(SRC, "set.json"), encoding="utf-8")) if STEP != "canh" else {}
PRE = CFG.get("prefix", {})
SC = bpy.context.scene
T0 = time.time()
TEX = {"san": (8192, 4864), "do": (8192, 8192)}  # cỡ texture; sàn theo tỉ lệ dài:rộng ~ 1.7
LM = {"san": (2048, 1216), "do": (4096, 4096)}
TEX_DONG = (2048, 2048)  # mỗi đồ cử động một bộ texture riêng
TEX_DONG_TO = (4096, 4096)  # đồ cử động to (đoàn tàu, xe tải: hơn 60 m2 mặt)
LUT = 48


def log(*a):
    print("##", round(time.time() - T0, 1), *a, flush=True)


def dong():
    """Mã các đồ cử động của bối cảnh: lưới + vân bề mặt riêng, không có trong ánh sáng nướng (tính lúc render)."""
    return list(CFG.get("movers", {}))


def col():
    return bpy.data.collections[CFG["collection"]]


def out(name):
    return os.path.join(OUT, name)


def pbsdf(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.node_tree else None


def mat_row(m):
    """Vật liệu thường: [kim loại, lớp phủ, tán xạ, IOR]; vật phát sáng: [r, g, b, 0] đã nhân độ mạnh."""
    b = pbsdf(m)
    if not b:
        e = next(n for n in m.node_tree.nodes if n.type == "EMISSION")
        c, s = e.inputs[0].default_value, e.inputs[1].default_value
        return [c[0] * s, c[1] * s, c[2] * s, 0]
    r = [b.inputs[k].default_value for k in ("Metallic", "Coat Weight", "Subsurface Weight", "IOR")]
    if (trong := b.inputs["Transmission Weight"].default_value) > .05:  # kính: số âm = độ trong (đồ cử động vẽ nhìn xuyên được)
        r[2] = -min(trong, .95)
    return r


# ---------- lưới ----------
def tri_dump(me, mw, uvname, extra):
    """Mỗi góc tam giác một dòng: vị trí 3, pháp tuyến 3, uv 2, thông số vật liệu 4."""
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    lt = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("loops", lt)
    mi = np.empty(nt, np.int32)
    me.loop_triangles.foreach_get("material_index", mi)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    nr = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", nr)
    m = np.array(mw, np.float32)
    p = co.reshape(-1, 3)[vi[lt]] @ m[:3, :3].T + m[:3, 3]
    n = nr.reshape(-1, 3)[lt] @ np.linalg.inv(m[:3, :3])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    uv = np.zeros((nt * 3, 2), np.float32)
    if uvname:
        u = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[uvname].data.foreach_get("uv", u)
        uv = u.reshape(-1, 2)[lt]
    return np.concatenate([p, n, uv, extra[np.repeat(mi, 3)]], 1).astype(np.float32)


def save_mesh(name, row):
    q = np.round(row * np.array([2e4] * 3 + [2e3] * 3 + [1e5] * 2 + [1e3] * 4)).astype(np.int64)
    _, ix, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    row[ix].astype("<f4").tofile(out(name + ".v.bin"))
    inv.reshape(-1).astype("<u4").tofile(out(name + ".i.bin"))
    log("lưới", name, len(ix), "đỉnh", len(inv) // 3, "tam giác")


def fix_flipped(o):
    """Khối kín bị lật mặt (pháp tuyến quay vào trong) → lật lại, nếu không mặt đó nướng ra đen."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    seen, n = set(), 0
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, comp = [f], []
        seen.add(f.index)
        while stack:
            q = stack.pop()
            comp.append(q)
            for e in q.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        if len(comp) < 4:
            continue
        area = [g.calc_area() for g in comp]
        cen = [g.calc_center_median() for g in comp]
        mid = sum((c * a for c, a in zip(cen, area)), Vector((0, 0, 0))) / (sum(area) + 1e-12)
        w = [(c - mid).dot(g.normal) * a for c, g, a in zip(cen, comp, area)]
        tot = sum(abs(x) for x in w)
        if tot > 1e-9 and sum(w) < -0.6 * tot:
            bmesh.ops.reverse_faces(bm, faces=comp)
            n += 1
    bm.to_mesh(o.data)
    bm.free()
    log("lật lại", n, "khối")


def join_static():
    dg = bpy.context.evaluated_depsgraph_get()
    skip = tuple(v for v in PRE.values() if v)
    groups = {"san": [], "do": [], "em": [], "guong": [], **{"dong_" + k: [] for k in dong()}}
    for o in col().objects:
        if o.type not in ("MESH", "FONT", "CURVE") or o.name.startswith(skip) or o.hide_render:
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        if not len(me.polygons):
            continue
        # texture thủ tục bám theo toạ độ gốc của từng vật: giữ lại trong thuộc tính "oc" trước khi gộp
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        me.attributes.new("oc", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", co)
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        mats = [s.material.name for s in o.material_slots if s.material]
        g = "san" if CFG["floorMat"] in mats else "em" if mats and mats[0] in CFG["emis"] else "do"
        if o.get("dong"):
            if g != "do":
                raise SystemExit(f"đồ cử động {o['dong']} không được dùng vật liệu sàn hay vật liệu phát sáng ({o.name})")
            g = "dong_" + o["dong"]
        if o.get("guong"):
            g = "guong"  # mặt gương: không vân, không ánh sáng nướng; lúc render mới soi
        no = bpy.data.objects.new("J_" + o.name, me)
        SC.collection.objects.link(no)
        no.matrix_world = o.matrix_world
        groups[g].append(no)
    for g, objs in groups.items():
        if not objs:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        objs[0].name = "TINH_" + g
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        log("gộp", g, len(objs), "vật")
    for m in {m for g in ("san", "do", *("dong_" + k for k in dong())) if "TINH_" + g in bpy.data.objects for m in bpy.data.objects["TINH_" + g].data.materials}:
        for n in list(m.node_tree.nodes):
            if n.type == "TEX_COORD":
                for l in list(n.outputs["Object"].links):
                    a = m.node_tree.nodes.get("OC") or m.node_tree.nodes.new("ShaderNodeAttribute")
                    a.name, a.attribute_name = "OC", "oc"
                    m.node_tree.links.new(a.outputs["Vector"], l.to_socket)


def view_points():
    v = CFG["view"]
    ax = [np.linspace(v["min"][i], v["max"][i], v["n"][i]) for i in range(3)]
    return np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)


def quanh_do(o):
    """Điểm nhìn cho đồ cử động dựng ở chỗ khuất ngoài vùng máy quay (đoàn tàu chờ sau dãy nhà): vòng quanh món đồ, cách 2 m, vì lúc quay nó sẽ chạy
    tới gần máy. Đồ đã nằm trong vùng quay thì trả None (đo từ vùng máy quay như đồ thường)."""
    bb = np.array([v.co[:] for v in o.data.vertices])
    lo, hi, v = bb.min(0), bb.max(0), CFG["view"]
    if all(lo[i] < v["max"][i] + 1.5 and hi[i] > v["min"][i] - 1.5 for i in (0, 1)):
        return None
    (a, b), (c, d) = ((lo[i] - 2, hi[i] + 2) for i in (0, 1))
    xs, ys = (np.linspace(p, q, max(2, int((q - p) / 3) + 1)) for p, q in ((a, b), (c, d)))
    vong = [(x, y) for x in xs for y in (c, d)] + [(x, y) for y in ys[1:-1] for x in (a, b)]
    return np.array([(x, y, z) for x, y in vong for z in (lo[2] + 1.2, hi[2] + 1.0)], np.float32)


def uv_floor(o):
    uv = o.data.uv_layers.new(name="atlas")
    bb = np.array([v.co[:] for v in o.data.vertices])
    lo, hi = bb.min(0), bb.max(0)
    for l in o.data.loops:
        c = o.data.vertices[l.vertex_index].co
        uv.data[l.index].uv = ((c.x - lo[0]) / (hi[0] - lo[0]), (c.y - lo[1]) / (hi[1] - lo[1]))


def uv_atlas(o, nhin=None):
    """Trải UV cả đồ đạc vào một atlas; mật độ điểm ảnh theo khoảng cách tới vùng máy quay (CFG.view), mặt khuất rất thấp."""
    me = o.data
    uv = me.uv_layers.new(name="atlas")
    me.uv_layers.active = uv
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0, correct_aspect=False, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = o.data
    uv = me.uv_layers["atlas"]
    log("đã trải UV")
    n = len(me.polygons)
    cen, nor, ar = np.empty(n * 3, np.float32), np.empty(n * 3, np.float32), np.empty(n, np.float32)
    me.polygons.foreach_get("center", cen)
    me.polygons.foreach_get("normal", nor)
    me.polygons.foreach_get("area", ar)
    cen, nor = cen.reshape(-1, 3), nor.reshape(-1, 3)
    # điểm đo: tâm mặt, mặt lớn thêm nhiều điểm rải đều
    rng = np.random.default_rng(1)
    pts, own = [cen], [np.arange(n)]
    for i in np.nonzero(ar > 0.01)[0]:
        vs = np.array([me.vertices[k].co[:] for k in me.polygons[i].vertices])
        w = rng.dirichlet(np.ones(len(vs)) * 0.6, min(200, int(ar[i] * 200) + 12))
        pts.append(w @ vs)
        own.append(np.full(len(w), i))
    pts, own = np.concatenate(pts), np.concatenate(own)
    # cự ly gần nhất tới một điểm nhìn THẤY được mặt đó (dò tia: sau tường, trong gầm, sau lưng đồ đạc = khuất)
    bvh = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])
    near = np.full(len(pts), np.inf)
    for c in view_points() if nhin is None else nhin:
        d = c - pts
        dist = np.linalg.norm(d, axis=1)
        cand = np.nonzero(((d * nor[own]).sum(1) > 0) & (dist < near * 0.8))[0]  # chỉ dò khi gần hơn hẳn điểm đã có
        cv = Vector(c)
        vis = [i for i in cand if (h := bvh.ray_cast(cv, Vector(-d[i] / dist[i]), dist[i] - 0.004))[0] is None or h[2] == own[i]]
        near[vis] = dist[vis]
    # mỗi điểm một mật độ mong muốn; mặt lớn chỉ thấy một góc (sân sau cửa, tường bị che) thì lấy trung bình nên không phí chỗ
    want = np.where(np.isfinite(near), np.clip(2.0 / np.maximum(near, 0.1), 0.4, 1.25), 0.04) ** 2
    want = np.bincount(own, want, n) / np.bincount(own, minlength=n)
    # đảo UV = cụm mặt nối nhau qua cùng đỉnh + cùng uv
    nl = len(me.loops)
    u = np.empty(nl * 2, np.float32)
    uv.data.foreach_get("uv", u)
    u = u.reshape(-1, 2)
    vi, ls, lt = np.empty(nl, np.int32), np.empty(n, np.int32), np.empty(n, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    me.polygons.foreach_get("loop_start", ls)
    me.polygons.foreach_get("loop_total", lt)
    lp = np.repeat(np.arange(n), lt)
    key = np.concatenate([vi[:, None], np.round(u * 1e5).astype(np.int64)], 1)
    inv = np.unique(key, axis=0, return_inverse=True)[1].reshape(-1)
    lab = np.arange(n)
    for _ in range(400):
        mn = np.full(inv.max() + 1, n)
        np.minimum.at(mn, inv, lab[lp])
        nx = lab.copy()
        np.minimum.at(nx, lp, mn[inv])
        if (nx == lab).all():
            break
        lab = nx
    w = np.sqrt((np.bincount(lab, want * ar, n) / np.maximum(np.bincount(lab, ar, n), 1e-12))[lab])
    k = np.array([CFG.get("texScale", {}).get(m.name, 1.0) for m in me.materials])  # vữa, trần mịn: cần ít điểm ảnh hơn
    mi = np.empty(n, np.int32)
    me.polygons.foreach_get("material_index", mi)
    w = w * k[mi]
    log("thấy được", round(float(ar[w > 0.1].sum()), 1), "/", round(float(ar.sum()), 1), "m2")

    use = np.bincount(mi, ar * w * w, len(me.materials))
    log("tốn chỗ nhất:", [(me.materials[k].name[2:], round(float(use[k] / use.sum()), 2), round(float(ar[mi == k].sum()), 1)) for k in np.argsort(-use)[:9]])

    def uv_area(q):
        a = np.zeros(n)
        for k in range(2, lt.max()):
            m = lt > k
            s, t = q[(ls + k - 1)[m]] - q[ls[m]], q[(ls + k)[m]] - q[ls[m]]
            a[m] += 0.5 * np.abs(s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0])
        return a

    sa, su = np.zeros(n), np.zeros(n)
    np.add.at(sa, lab, ar)
    np.add.at(su, lab, uv_area(u))
    sc = np.minimum(np.sqrt(sa / np.maximum(su, 1e-14)), 1e4)
    u = u * (sc[lab] * w)[lp][:, None] * 0.05
    uv.data.foreach_set("uv", u.astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", scale=True, margin_method="FRACTION", margin=0.0009, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    q = np.empty(nl * 2, np.float32)
    o.data.uv_layers["atlas"].data.foreach_get("uv", q)
    ua = uv_area(q.reshape(-1, 2))
    big = (w > 0.9) & (ar > 1e-4)
    log("xếp UV: lấp", round(float(ua.sum()), 3), "| điểm ảnh/m ở cự ly 2 m:", round(float(np.median(np.sqrt(ua[big] / ar[big]) / w[big])) * TEX["do"][0]) if big.any() else "không mặt nào ở gần")


# ---------- các bước ----------
def canh():
    import canh as src
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src.build()
    if cfg := getattr(sys.modules.get("bo_do"), "CFG_OUT", None):  # bối cảnh dựng bằng bo_do.xong(): set.json tự sinh
        json.dump(cfg, open(os.path.join(SRC, "set.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    chung.settings()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "canh.blend"))


def hinh():
    chung.settings()
    join_static()
    man = {}
    for g in ("san", "do", "em", *("dong_" + k for k in dong())):
        o = bpy.data.objects.get("TINH_" + g)
        if not o:
            continue
        if g == "do" or g.startswith("dong_"):
            fix_flipped(o)
            uv_atlas(o, quanh_do(o) if g != "do" else None)
        elif g == "san":
            uv_floor(o)
        if g != "em":
            o.data.uv_layers["UVMap"].active_render = True
        save_mesh(g, tri_dump(o.data, Matrix(), None if g == "em" else "atlas", np.array([mat_row(m) for m in o.data.materials], np.float32)))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "gop.blend"))
    if ds := [o for o in col().objects if o.get("guong")]:
        mat, rows = [], []  # các tấm cùng một mặt phẳng dùng chung một lượt soi
        for o in ds:
            M = o.matrix_world
            n = (M.to_3x3() @ Vector((0, -1, 0))).normalized()
            d = n.dot(M.translation)
            k = next((i for i, q in enumerate(mat) if n.dot(q[0]) > .99999 and abs(d - q[1]) < .002), len(mat))
            if k == len(mat):
                mat.append((n, d))
            rows.append(tri_dump(o.data, M, "UVMap", np.array([[k, *o["co"], o["guong"] - 1]], np.float32)))
        save_mesh("guong", np.concatenate(rows))
        man["mirrors"] = [{"n": list(n), "d": d} for n, d in mat]
    for kind, name in (("beam", "tia"), ("dust", "bui"), ("steam", "hoi")):
        objs = [o for o in col().objects if PRE.get(kind) and o.name.startswith(PRE[kind])]
        if not objs:
            continue
        rows = []
        for k, o in enumerate(objs):
            ex = [[k, 0, 0, 0]]
            if kind == "beam":
                ex = [[next(n for n in m.node_tree.nodes if n.type == "EMISSION").inputs[1].default_value, 0, 0, 0] for m in o.data.materials]
            rows.append(tri_dump(o.data, o.matrix_world, "UVMap" if kind == "steam" else None, np.array(ex, np.float32)))
        save_mesh(name, np.concatenate(rows))
        man[name] = len(objs)
    man["lights"] = []
    for o in col().objects:
        if o.type == "LIGHT":
            l = o.data
            man["lights"].append({
                "name": o.name, "type": l.type, "e": l.energy, "c": list(l.color), "m": np.array(o.matrix_world, float).T.ravel().tolist(),
                "sx": getattr(l, "size", 0), "sy": getattr(l, "size_y", 0), "angle": getattr(l, "angle", 0)})
    bg = next(n for n in SC.world.node_tree.nodes if n.type == "BACKGROUND")
    man["sky"] = [bg.inputs[0].default_value[i] * bg.inputs[1].default_value for i in range(3)]
    lut()
    json.dump(man, open(out("canh.json"), "w"))


def lut():
    """Phép biến đổi màu AgX của Blender thành LUT 3D: trục vào = log2(x / 0.18) trong [-12.5, 8]."""
    n = LUT
    lin = 0.18 * 2 ** (-12.5 + np.linspace(0, 1, n) * 20.5)
    lin[0] = 0
    b, g, r = np.meshgrid(lin, lin, lin, indexing="ij")
    px = np.ones((n, n * n, 4), np.float32)
    for k in range(n):
        px[:, k * n:(k + 1) * n, :3] = np.stack([r[k], g[k], b[k]], -1)
    im = bpy.data.images.new("lut", n * n, n, float_buffer=True)
    im.pixels.foreach_set(px.ravel())
    s = SC.render.image_settings
    s.file_format, s.color_depth, s.color_mode = "PNG", "16", "RGB"
    fn = os.path.join(WORK, "lut.png")
    im.save_render(fn, scene=SC)
    im2 = bpy.data.images.load(fn)
    im2.colorspace_settings.name = "Non-Color"
    q = np.empty(n * n * n * 4, np.float32)
    im2.pixels.foreach_get(q)
    q = q.reshape(n, n * n, 4)
    np.stack([q[:, k * n:(k + 1) * n] for k in range(n)]).astype("<f4").tofile(out("lut.bin"))


def only(names):
    for o in bpy.data.objects:
        if o.type in ("MESH", "FONT", "CURVE"):
            o.hide_render = o.name not in names


def bake(o, img, typ, samples, **kw):
    for m in o.data.materials:
        nt = m.node_tree
        n = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage")
        n.name, n.image = "BAKE", img
        for q in nt.nodes:
            q.select = False
        n.select = True
        nt.nodes.active = n
    bpy.ops.object.select_all(action="DESELECT")
    o.hide_render = False
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    SC.cycles.samples = samples
    SC.cycles.use_denoising = SC.cycles.use_adaptive_sampling = False
    bpy.ops.object.bake(type=typ, margin=6, margin_type="EXTEND", uv_layer="atlas", use_clear=True, **kw)
    log("nướng", o.name, typ, img.size[:], samples, "mẫu")


def pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def new_image(name, size, space="Non-Color", hdr=False):
    i = bpy.data.images.new(name, *size, float_buffer=hdr, alpha=False)
    i.colorspace_settings.name = space
    return i


def save_png(img, fn):
    img.file_format = "PNG"
    img.filepath_raw = fn
    img.save()


def tex():
    chung.settings()
    ds = ("san", "do", *("dong_" + k for k in dong()))
    only(["TINH_" + g for g in ds])
    for g in ds:
        o = bpy.data.objects["TINH_" + g]
        z = TEX.get(g) or (TEX_DONG_TO if sum(p.area for p in o.data.polygons) > 60 else TEX_DONG)
        nrm, rough, colr = new_image(g + "_n", z), new_image(g + "_r", z), new_image(g + "_c", z, "sRGB")
        bake(o, nrm, "NORMAL", 4, normal_space="TANGENT")
        bake(o, rough, "ROUGHNESS", 4)
        for m in o.data.materials:  # màu gốc = nướng như vật tự phát sáng
            nt, b = m.node_tree, pbsdf(m)
            e, i = nt.nodes.new("ShaderNodeEmission"), b.inputs["Base Color"]
            if i.links:
                nt.links.new(i.links[0].from_socket, e.inputs[0])
            else:
                e.inputs[0].default_value = i.default_value
            nt.links.new(e.outputs[0], next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL").inputs[0])
        bake(o, colr, "EMIT", 4)
        save_png(colr, out(g + "_c.png"))
        a = pixels(nrm)
        a[..., 2] = pixels(rough)[..., 0]  # kênh B của pháp tuyến = độ nhám (Z tính lại được từ X, Y)
        nrm.pixels.foreach_set(a.ravel())
        save_png(nrm, out(g + "_nr.png"))
        for i in (nrm, rough, colr):
            bpy.data.images.remove(i)


def half(a, fn):
    q = np.ones((*a.shape[:2], 4), np.float16)
    q[..., :3] = np.clip(np.nan_to_num(a), 0, 6e4)
    q.astype("<f2").tofile(fn)


def soften(a, s=1.6):
    k = np.exp(-0.5 * (np.arange(-5, 6) / s) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        pad = [(0, 0)] * 3
        pad[ax] = (5, 5)
        p = np.pad(a, pad, "edge")
        a = sum(w * np.take(p, np.arange(i, i + a.shape[ax]), ax) for i, w in enumerate(k))
    return a


def lm():
    """Ánh sáng dội của MỌI đèn + ánh sáng thẳng của các đèn nhỏ (CFG.baked). Đèn lớn và nắng tính lúc render."""
    chung.settings()
    only(("TINH_san", "TINH_do", "TINH_em"))
    lights = [o for o in col().objects if o.type == "LIGHT"]
    for m in bpy.data.objects["TINH_do"].data.materials:
        pbsdf(m).inputs["Metallic"].default_value = 0  # kim loại cũng cần độ rọi (để che bớt phản chiếu chỗ khuất)
    size = {}
    for g in ("san", "do"):
        o = bpy.data.objects["TINH_" + g]
        i = new_image(g + "_l", LM[g], hdr=True)
        for l in lights:
            l.hide_render = False
        bake(o, i, "DIFFUSE", 384, pass_filter={"INDIRECT"})
        a = pixels(i)[..., :3].copy()
        for l in lights:
            l.hide_render = l.name.split(".")[0] not in CFG["baked"]
        bake(o, i, "DIFFUSE", 192, pass_filter={"DIRECT"})
        a += pixels(i)[..., :3]
        half(soften(a) if g == "san" else a, out(g + "_l.bin"))
        size[g] = list(LM[g])
        log(g, "độ rọi trung bình", a.mean((0, 1)))
    json.dump(size, open(out("lm.json"), "w"))


def pano(o, loc, w, samples, name):
    o.location = loc
    r = SC.render
    r.resolution_x, r.resolution_y = w, w // 2
    SC.cycles.samples = samples
    r.filepath = os.path.join(WORK, name + ".exr")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(r.filepath, check_existing=False)
    a = pixels(im)[..., :3].copy()
    bpy.data.images.remove(im)
    return a


def sh9(a):
    """9 hệ số cầu điều hoà của độ rọi / pi, thứ tự khớp shader (toạ độ Blender)."""
    h, w = a.shape[:2]
    ph, th = np.meshgrid(((np.arange(w) + 0.5) / w - 0.5) * 2 * math.pi, (np.arange(h) + 0.5) / h * math.pi - math.pi / 2)
    x, y, z = np.sin(ph) * np.cos(th), np.cos(ph) * np.cos(th), np.sin(th)
    dw = np.cos(th) * (math.pi / h) * (2 * math.pi / w)
    b = [np.full_like(x, 0.282095), 0.488603 * y, 0.488603 * z, 0.488603 * x, 1.092548 * x * y, 1.092548 * y * z,
         0.315392 * (3 * z * z - 1), 1.092548 * x * z, 0.546274 * (x * x - y * y)]
    k = [1.0] + [2 / 3] * 3 + [0.25] * 5
    return np.array([[(a[..., c] * b[i] * dw).sum() * k[i] for c in range(3)] for i in range(9)])


def probe():
    chung.settings()
    only(("TINH_san", "TINH_do", "TINH_em", "TINH_guong"))
    c = bpy.data.cameras.new("p")
    o = bpy.data.objects.new("p", c)
    SC.collection.objects.link(o)
    c.type, c.panorama_type = "PANO", "EQUIRECTANGULAR"
    o.rotation_euler = (math.pi / 2, 0, 0)
    SC.camera = o
    s = SC.render.image_settings
    s.file_format, s.color_mode, s.color_depth = "OPEN_EXR", "RGB", "32"
    half(pano(o, CFG["pano"], 2048, 256, "pano"), out("pano.bin"))
    log("ảnh phản chiếu xong")
    g = CFG["probes"]
    nx, ny, nz = g["n"]
    ax = [np.linspace(g["min"][i], g["max"][i], g["n"][i]) for i in range(3)]
    sh, ok = np.zeros((nz, ny, nx, 9, 3)), np.ones((nz, ny, nx), bool)
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                p = (ax[0][i], ax[1][j], ax[2][k])
                if any(all(b["min"][q] - 0.05 < p[q] < b["max"][q] + 0.05 for q in range(3)) for b in CFG["solids"] if not b.get("dong")):
                    ok[k, j, i] = False  # nằm trong đồ đạc: đo ra đen, lấy theo điểm hợp lệ gần nhất
                    continue
                sh[k, j, i] = sh9(pano(o, p, 128, 192, "p"))
    good = np.argwhere(ok)
    for q in np.argwhere(~ok):
        sh[tuple(q)] = sh[tuple(good[((good - q) ** 2).sum(1).argmin()])]
    a = np.ones((9 * nz, ny, nx, 4), np.float32)  # texture 3D: 9 lớp chồng theo z, mỗi lớp một hệ số
    for m in range(9):
        a[m * nz:(m + 1) * nz, ..., :3] = sh[..., m, :]
    a.astype("<f4").tofile(out("sh.bin"))
    log("điểm đo", ok.sum(), "/", ok.size, "| trung bình", sh[..., 0, :].mean((0, 1, 2)))


def chia_hop(p, o):
    """Điểm rải trên bề mặt một món đồ → các hộp ôm sát (lưới ô vuông cạnh o, ghép ô liền nhau). Trả [[min, max], …]."""
    goc = p.min(0)
    k = np.floor((p - goc) / o).astype(int)
    con = {}
    for i, t in enumerate(map(tuple, k)):
        con.setdefault(t, []).append(i)
    o_ = {t: (p[v].min(0), p[v].max(0)) for t, v in con.items()}
    ra = []
    while o_:
        a = min(o_)
        b = list(a)
        for ax in (0, 1, 2):
            while True:
                lop = [tuple((b[ax] + 1 if j == ax else (x, y, z)[j]) for j in range(3))
                       for x in range(a[0], b[0] + 1) for y in range(a[1], b[1] + 1) for z in range(a[2], b[2] + 1) if (x, y, z)[ax] == b[ax]]
                if not all(t in o_ for t in lop):
                    break
                b[ax] += 1
        g = [o_.pop((x, y, z)) for x in range(a[0], b[0] + 1) for y in range(a[1], b[1] + 1) for z in range(a[2], b[2] + 1)]
        ra.append((np.min([q[0] for q in g], 0), np.max([q[1] for q in g], 0)))
    return ra


def hop():
    def tam_giac(g):
        v = np.fromfile(out(g + ".v.bin"), "<f4").reshape(-1, 12)[:, :3]
        return v[np.fromfile(out(g + ".i.bin"), "<u4").reshape(-1, 3)]
    rng = np.random.default_rng(1)
    luoi = {"": tam_giac("do"), **{k: tam_giac("dong_" + k) for k in dong()}}
    ra = []
    for s in CFG["solids"]:
        t = luoi[s.get("dong", "")]
        a, b = np.array(s["min"]) - .004, np.array(s["max"]) + .004
        t = t[((t >= a) & (t <= b)).all((1, 2))]
        if not len(t):
            ra.append([])
            continue
        dt = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
        n = np.minimum(np.ceil(dt * 4000).astype(int) + 1, 20000)
        i = np.repeat(np.arange(len(t)), n)
        w = rng.dirichlet(np.ones(3), len(i))
        p = np.concatenate([(w[:, :, None] * t[i]).sum(1), t.reshape(-1, 3)])
        for o in (.06, .08, .11, .15, .2, .3):  # đồ to: ô to dần để không quá 60 hộp
            h = chia_hop(p, o)
            if len(h) <= 60:
                break
        ra.append([[np.round(x, 3).tolist(), np.round(y, 3).tolist()] for x, y in h])
    json.dump(ra, open(out("hop.json"), "w"))
    log("hộp:", ", ".join(f"{s['name']} {len(r)}" for s, r in zip(CFG["solids"], ra)))


{"canh": canh, "hop": hop, "hinh": hinh, "tex": tex, "lm": lm, "probe": probe}[STEP]()
log("XONG", STEP)
