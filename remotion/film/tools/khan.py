"""Mô phỏng vải khăn choàng cắt tóc trên nhân vật khối đang ngồi ghế, xuất chuỗi hình khăn rơi xuống → phủ yên.

    blender -b --factory-startup -P khan.py -- <tên cỡ> <tỉ lệ nhân vật (đã nhân 0.92)> <thư mục ra> [ảnh xem thử.png]

Khăn mở sau gáy (khe chừa lưng ghế) như khăn thật ở tiệm. Kết quả ghi theo hệ của nhân vật R6 (chân y=0, hông y=2, vai y≈4, nhìn về
+z, chưa nhân tỉ lệ) nên gắn thẳng vào Actor. File: <tên>.bin = int16 vị trí mọi khung (đơn vị 1/4000), <tên>.json = số vòng, số cột, số khung.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix

TEN, K, RA, *XEM = sys.argv[sys.argv.index("--") + 1:]
T0 = time.time()
K = float(K) / 3  # mét cho mỗi đơn vị nhân vật
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "kho")]
bpy.ops.wm.read_factory_settings(use_empty=True)
import bo_do as b  # noqa: E402

b.bat_dau("KHAN")
from ghe_cat_toc import ghe_cat_toc  # noqa: E402
from ha_noi import vat_lieu  # noqa: E402

vat_lieu()

SC = bpy.context.scene
NGOI, HONG = .555, 1.92  # mặt ghế (m); hông nhân vật so với mặt ghế (đơn vị nhân vật) như place() trong actor.tsx
Z0 = NGOI - HONG * K
TAY = json.load(open(os.path.join(RA, "tu_the.json"), encoding="utf-8"))  # tư thế tay/chân, actor.tsx đọc cùng file này


def W(x, y, z):
    """Nhân vật (x sang trái nó, y lên, z trước mặt) → Blender (mặt nhìn về -Y)."""
    return Matrix(((K, 0, 0, 0), (0, 0, -K, 0), (0, K, 0, Z0), (0, 0, 0, 1))) @ Matrix.Translation((x, y, z))


def hop(ten, kich, tam, khop=(0, 0, 0), xoay=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object
    o.name = ten
    R = Matrix.Rotation(xoay[0], 4, "X") @ Matrix.Rotation(xoay[1], 4, "Y") @ Matrix.Rotation(xoay[2], 4, "Z")
    o.matrix_world = W(*khop) @ R @ Matrix.Translation(tam) @ Matrix.Diagonal((*kich, 1))
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    m = o.modifiers.new("bo", "BEVEL")
    m.width, m.segments = .012, 2
    return o


r = math.radians
nguoi = [hop("than", (2, 2, 1), (0, 3, 0))]
for s, t in ((1, "L"), (-1, "R")):
    nguoi.append(hop("tay" + t, (1, 2, 1), (0, -1, 0), (s * 1.5, 3.95, 0), [r(q) for q in TAY["arm" + t]]))
    nguoi.append(hop("chan" + t, (1, 2, 1.1), (0, -1, .03), (s * .5, 2, 0), [r(q) for q in TAY["leg" + t]]))
ghe_cat_toc((0, 0, 0), 0)
ghe = [o for o in b.COL.objects if o.type in ("MESH", "CURVE")]
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
bpy.ops.object.select_all(action="DESELECT")
gop = []
for o in ghe:
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    n = bpy.data.objects.new("G", me)
    n.matrix_world = o.matrix_world
    SC.collection.objects.link(n)
    n.select_set(True)
    gop.append(n)
    o.hide_render = o.hide_viewport = True
bpy.context.view_layer.objects.active = gop[0]
bpy.ops.object.join()
GHE = gop[0]
for o in [*nguoi, GHE]:
    m = o.modifiers.new("va", "COLLISION")
    o.collision.thickness_outer, o.collision.cloth_friction = .012, 12

# tấm khăn phẳng: lưới vòng × cột quanh cổ, chừa khe thẳng sau gáy rộng bằng lưng ghế
VONG, COT = 44, 236
R0, R1 = .60 * K, TAY["dai"] * K
SAU, NUA = .62 * K, .30  # khe bắt đầu sau lưng áo; nửa bề rộng khe (m)
vs = []
for i in range(VONG + 1):
    q = i / VONG
    rr = R0 + (R1 - R0) * q
    hep = max(math.acos(min(1, SAU / rr)) if rr > SAU else 0, 0)
    rong = math.asin(min(1, NUA / rr))
    f = math.pi - (min(hep, rong) if rr > SAU else 0) - .02
    for j in range(COT + 1):
        a = -f + 2 * f * j / COT
        x, y = rr * math.sin(a), -rr * math.cos(a)
        # ra khỏi cổ là nâng lên ngay cho cao hơn bắp tay đang đưa về trước (không thì vai lòi qua khăn lúc mới tung)
        z = Z0 + (4.10 + .46 * min(1, (rr / K - .6) / .4)) * K + .012 + .05 * q * (1 + .6 * math.sin(3 * a + 1) + .5 * math.sin(5 * a))
        vs.append((x, y, z))
fs = [(i * (COT + 1) + j, i * (COT + 1) + j + 1, (i + 1) * (COT + 1) + j + 1, (i + 1) * (COT + 1) + j) for i in range(VONG) for j in range(COT)]
me = bpy.data.meshes.new("KHAN")
me.from_pydata(vs, [], fs)
o = bpy.data.objects.new("KHAN_VAI", me)
SC.collection.objects.link(o)
g = o.vertex_groups.new(name="ghim")
g.add(list(range(2 * (COT + 1))), 1, "REPLACE")
c = o.modifiers.new("vai", "CLOTH")
s = c.settings
s.quality, s.mass, s.air_damping = 6, .16, .35
s.tension_stiffness = s.compression_stiffness = 18
s.shear_stiffness, s.bending_stiffness = 6, .22
s.tension_damping = s.compression_damping = 8
s.shear_damping, s.bending_damping = 5, .5
s.vertex_group_mass, s.pin_stiffness = "ghim", 1
q = c.collision_settings
q.collision_quality, q.distance_min, q.use_self_collision, q.self_distance_min = 3, .010, True, .005
KHUNG = [1, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31, 35, 40, 46, 54, 64, 80, 110]
SC.frame_start, SC.frame_end = 1, KHUNG[-1]
c.point_cache.frame_start, c.point_cache.frame_end = 1, KHUNG[-1]
inv = W(0, 0, 0).inverted()
ra = []
for f in range(1, KHUNG[-1] + 1):
    SC.frame_set(f)
    if f % 5 == 1:
        print("## khung", f, round(time.time() - T0), "s", flush=True)
    if f in KHUNG:
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        p = np.empty(len(e.data.vertices) * 3, np.float32)
        e.data.vertices.foreach_get("co", p)
        p = p.reshape(-1, 3)
        M = np.array(inv @ o.matrix_world)
        ra.append(p @ M[:3, :3].T + M[:3, 3])
M = np.array(inv)
phang = np.array(vs, np.float32) @ M[:3, :3].T + M[:3, 3]  # khung 0 = tấm vải phẳng, dùng làm toạ độ vân vải
A = np.stack([phang, *ra])
# làm mượt nhẹ dọc và ngang tấm vải: bỏ răng cưa cỡ một ô lưới ở nếp gấp gắt, giữ nguyên hai vòng ghim ở cổ
G = A.reshape(len(A), VONG + 1, COT + 1, 3)
for _ in range(3):
    M2 = G.copy()
    M2[1:, 2:-1, :] = G[1:, 2:-1, :] * .5 + (G[1:, 1:-2, :] + G[1:, 3:, :]) * .25
    G = M2.copy()
    G[1:, 2:, 1:-1] = M2[1:, 2:, 1:-1] * .5 + (M2[1:, 2:, :-2] + M2[1:, 2:, 2:]) * .25
A = G.reshape(A.shape)
print("## cao thấp nhất", A[-1][:, 1].min().round(2), "xa trước", A[-1][:, 2].max().round(2), "ngang", np.abs(A[-1][:, 0]).max().round(2),
      "còn động", np.abs(A[-1] - A[-2]).max().round(3), "sàn ở", round(-Z0 / K, 2))
np.clip(np.round(A * 4000), -32767, 32767).astype("<i2").tofile(os.path.join(RA, TEN + ".bin"))
json.dump({"vong": VONG, "cot": COT, "khung": KHUNG, "ti_le": K * 3}, open(os.path.join(RA, TEN + ".json"), "w"))
if XEM:
    bpy.ops.object.select_all(action="DESELECT")
    for f in me.polygons:
        f.use_smooth = True
    for ten, mau, ds in (("v", (.02, .30, .27), [o]), ("n", (.7, .5, .05), nguoi), ("g", (.3, .02, .02), [GHE])):
        m = bpy.data.materials.new(ten)
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*mau, 1)
        p.inputs["Roughness"].default_value = .6
        for x in ds:
            x.data.materials.clear()
            x.data.materials.append(m)
    w = bpy.data.worlds.new("w")
    SC.world = w
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.35, .35, .38, 1)
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
    l.data.energy, l.data.size = 90, 1.2
    l.matrix_world = Matrix.Translation((-1.6, -1.6, 2.6)) @ Matrix.Rotation(-.75, 4, "Z") @ Matrix.Rotation(.75, 4, "X")
    SC.collection.objects.link(l)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    SC.collection.objects.link(cam)
    SC.camera = cam
    cam.data.lens = 40
    import chung
    chung.settings(32)
    SC.render.resolution_x = SC.render.resolution_y = 520
    from mathutils import Vector
    for i, (f, e) in enumerate(((70, (-1.2, -2.6, 1.7)), (70, (1.9, 2.2, 1.7)), (9, (-1.2, -2.6, 1.7)), (17, (-1.2, -2.6, 1.7)))):
        SC.frame_set(f)
        cam.location = e
        cam.rotation_euler = (Vector((0, -.1, .7)) - Vector(e)).to_track_quat("-Z", "Y").to_euler()
        SC.render.filepath = XEM[0].replace(".png", f"_{i}.png")
        bpy.ops.render.render(write_still=True)
print("## XONG khăn", TEN, A.shape)
