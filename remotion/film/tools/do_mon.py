"""Đo và chụp từng món đồ để so trùng: blender -b --factory-startup -P do_mon.py -- <việc.json> <thư mục ra>

việc.json: [{"id", "py": file nguồn, "ham": tên hàm, "loai": "do" | "anh", "them": {tham số bắt buộc}}]. Ra: <id>.jpg và do.json
{id: {"kich": [x, y, z] m, "tam_giac", "hinh": dấu hình không đổi khi xoay quanh trục đứng} | {"loi": …}}."""
import importlib.util
import inspect
import json
import math
import os
import sys
import traceback

import bpy
import numpy as np
from mathutils import Vector as V

VIEC, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
import bo_do  # noqa: E402
import chung  # noqa: E402
import ha_noi  # noqa: E402
import ngo_pho  # noqa: E402

bo_do.bat_dau("DO_MON", seed=3)
ha_noi.vat_lieu()
ngo_pho.vat_lieu_pho()
SC, COL = bpy.context.scene, bo_do.COL
chung.settings(24)
SC.render.resolution_x = SC.render.resolution_y = 288
SC.render.image_settings.file_format, SC.render.image_settings.quality = "JPEG", 88


def _phu(ten, data, loc=(0, 0, 0)):
    o = bpy.data.objects.new(ten, data)
    SC.collection.objects.link(o)
    o.location = loc
    return o


w = SC.world or bpy.data.worlds.new("W")
SC.world = w
w.use_nodes = True
next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.5, .5, .52, 1)
sun = bpy.data.lights.new("S", "SUN")
sun.energy, sun.angle = 3.2, .15
_phu("S", sun).rotation_euler = (math.radians(48), 0, math.radians(-35))
cam = _phu("C", bpy.data.cameras.new("C"))
cam.data.lens, cam.data.clip_start = 60, .005
SC.camera = cam


def tai(py, ham):
    if py.endswith("ha_noi.py"):
        return getattr(ha_noi, ham), {}
    if py.endswith("ngo_pho.py"):
        return getattr(ngo_pho, ham), {}
    if py.endswith("bo_do.py"):
        return getattr(bo_do, ham), {}
    sp = importlib.util.spec_from_file_location("mon_" + ham, py)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return getattr(m, ham), getattr(m, "VAT_LIEU_RIENG", {})


def do(cu):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    tam, nt = [], 0
    for o in [o for o in COL.objects if o not in cu and o.type in ("MESH", "FONT", "CURVE")]:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        me.calc_loop_triangles()
        n = len(me.vertices)
        if n and len(me.loop_triangles):
            p = np.empty(n * 3)
            me.vertices.foreach_get("co", p)
            q = np.empty(len(me.loop_triangles) * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", q)
            M = np.array(o.matrix_world)
            p = p.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            tam.append(p[q.reshape(-1, 3)])
            nt += len(q) // 3
        e.to_mesh_clear()
    if not tam:
        raise ValueError("hàm không tạo khối nào")
    t = np.concatenate(tam)
    lo, hi = t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)
    s = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    g = np.random.default_rng(1)
    i = g.choice(len(t), 6000, p=s / s.sum())
    a, b = np.sqrt(g.random(6000)), g.random(6000)
    p = t[i, 0] * (1 - a)[:, None] + t[i, 1] * (a * (1 - b))[:, None] + t[i, 2] * (a * b)[:, None]
    dai = float(np.linalg.norm(hi - lo)) or 1
    d = np.linalg.norm(p[:3000] - p[3000:], axis=1) / dai
    r = np.hypot(*(p[:, :2] - (lo + hi)[:2] / 2).T) / dai
    z = (p[:, 2] - lo[2]) / dai
    h = [np.histogram(v, k, (0, 1))[0] / len(v) for v, k in ((d, 32), (z, 16), (r, 16))]
    return lo, hi, {"kich": [round(float(v), 3) for v in hi - lo], "tam_giac": nt, "hinh": [round(float(v), 4) for v in np.concatenate(h)]}


def chup(lo, hi, fn):
    c, dai = V((lo + hi) / 2), float(np.linalg.norm(hi - lo))
    cam.location = c + V((-.55, -1, .5)).normalized() * dai * 2.05
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    SC.render.filepath = fn
    bpy.ops.render.render(write_still=True)


ra = {}
for v in json.load(open(VIEC, encoding="utf-8")):
    cu = set(COL.objects)
    try:
        bo_do.rnd.seed(3)
        f, rieng = tai(v["py"], v["ham"])
        for n, tao in rieng.items():
            if n not in bo_do.MAT:
                tao()
        fn = os.path.join(OUT, v["id"] + ".jpg")
        if v["loai"] == "anh":
            a = np.asarray(f(**v.get("them", {})), np.float32)[..., :3]
            h, w_ = a.shape[:2]
            im = bpy.data.images.new("A", w_, h, float_buffer=False)
            s = np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 1e-6, 1) ** (1 / 2.4) - .055).clip(0, 1)
            im.pixels.foreach_set(np.concatenate([s, np.ones((h, w_, 1))], 2).astype(np.float32).ravel())
            im.filepath_raw, im.file_format = fn, "JPEG"
            im.save()
            y, x = (np.linspace(0, n - 1, 12).astype(int) for n in (h, w_))
            ra[v["id"]] = {"kich": [w_, h], "tam_giac": 0, "hinh": [round(float(q), 3) for q in s[y][:, x].ravel()]}
        else:
            yaw = {"yaw": 0} if "yaw" in inspect.signature(f).parameters else {}
            f(loc=(0, 0, 0), **{**yaw, **v.get("them", {})})
            lo, hi, so = do(cu)
            if any(lo[i] > .3 or hi[i] < -.3 for i in (0, 1)):
                raise ValueError("dựng theo toạ độ của phòng này, không quanh gốc toạ độ")
            ra[v["id"]] = so
            chup(lo, hi, fn)
        print("## MÓN", v["id"], flush=True)
    except Exception as e:  # món phụ thuộc vào phòng, thiếu vật liệu…: ghi lý do, làm tiếp món khác
        traceback.print_exc()
        ra[v["id"]] = {"loi": f"thiếu vật liệu {e}" if isinstance(e, KeyError) else f"{type(e).__name__}: {e}"}
    for o in [o for o in COL.objects if o not in cu]:
        bpy.data.objects.remove(o)
json.dump(ra, open(os.path.join(OUT, "do.json"), "w", encoding="utf-8"), ensure_ascii=False)
print("## XONG", len(ra), flush=True)
