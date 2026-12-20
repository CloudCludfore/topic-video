"""Dựng thử cảnh "Tũn + Mẹ trên sofa" (mẫu cine_sample/s02_roblox.tsx) bằng Blender/Cycles để so sánh với three.js.

    python living_room.py <out.png> <vertical|horizontal> [samples] [pose_t]
    (cần gói bpy: pip install bpy; ROBO_BLENDER_GPU=1 dùng card NVIDIA qua OptiX/CUDA thay CPU)

Đo trên máy cloud 4 nhân CPU, không GPU (20/12/2026): 128 mẫu, 720×1280 hoặc 1280×720 ≈ 135 s/khung.

Toạ độ theo quy ước Blender của app (Z lên, camera phía -Y), cùng bố cục CINE_LIVING. Nhân vật R6 kiểu Roblox
dựng bằng hộp bo cạnh; vật liệu nhựa có lớp phủ; nắng sáng xuyên cửa sổ; trời Nishita; DOF; AgX.
"""
import math
import sys
import time

import bpy
from mathutils import Vector

OUT, SHAPE = sys.argv[1], sys.argv[2]
SAMPLES = int(sys.argv[3]) if len(sys.argv) > 3 else 96
POSE_T = float(sys.argv[4]) if len(sys.argv) > 4 else 0.6  # 0..1 trong shot: vẫy tay (đầu) → nói (sau)
R = math.radians

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------- vật liệu ----------------
_mats = {}


def hexcol(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def mat(name, color, rough=0.5, coat=0.0, metal=0.0, kind=None):
    key = (name, color, rough, coat, metal, kind)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.25
    if kind == "wood":  # vân gỗ sàn: sóng + nhiễu trộn hai tông
        tc = nt.nodes.new("ShaderNodeTexCoord")
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Y"
        wave.inputs["Scale"].default_value = 0.9
        wave.inputs["Distortion"].default_value = 1.5
        wave.inputs["Detail"].default_value = 3.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = hexcol("#8a5a2e")
        ramp.color_ramp.elements[1].color = hexcol("#b07a44")
        nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
        nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 0.18
        brick.inputs["Mortar Size"].default_value = 0.01
        brick.offset = 0.5
        brick.squash = 3.0
        brick.inputs["Color1"].default_value = (1, 1, 1, 1)
        brick.inputs["Color2"].default_value = (0.85, 0.85, 0.85, 1)
        brick.inputs["Mortar"].default_value = (0.25, 0.2, 0.15, 1)
        mapn = nt.nodes.new("ShaderNodeMapping")
        mapn.inputs["Scale"].default_value = (0.25, 1.0, 1.0)
        nt.links.new(tc.outputs["Object"], mapn.inputs["Vector"])
        nt.links.new(mapn.outputs["Vector"], brick.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
        nt.links.new(brick.outputs["Color"], mix.inputs["B"])
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    if kind == "fabric":  # vải: nhiễu nhỏ vào độ nhám + bump
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 60
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.15
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Sheen Weight"].default_value = 0.4
    _mats[key] = m
    return m


def link(o, parent=None):
    if o.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


def box(size, loc, m, bevel=0.06, parent=None, rot=(0, 0, 0), name="box"):
    mesh = bpy.data.meshes.new(name)
    sx, sy, sz = (s / 2 for s in size)
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, mesh)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(m)
    if bevel:
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width = min(bevel, min(size) / 2.2)
        bv.segments = 4
        bv.limit_method = "NONE"
    link(o, parent)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def sphere(r, loc, m, scale=(1, 1, 1), parent=None, name="sph"):
    bm = bpy.data.meshes.new(name)
    o = bpy.data.objects.new(name, bm)
    link(o, parent)
    import bmesh
    b = bmesh.new()
    bmesh.ops.create_uvsphere(b, u_segments=32, v_segments=16, radius=r)
    b.to_mesh(bm)
    b.free()
    for p in bm.polygons:
        p.use_smooth = True
    o.location = loc
    o.scale = scale
    o.data.materials.append(m)
    return o


def cyl(r, h, loc, m, parent=None, r2=None, name="cyl", seg=32):
    import bmesh
    me = bpy.data.meshes.new(name)
    b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = loc
    o.data.materials.append(m)
    for p in me.polygons:
        p.use_smooth = len(p.vertices) == 4
    return o


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    link(e, parent)
    e.location = loc
    e.rotation_euler = rot
    return e


# ---------------- phòng (CINE_LIVING: X -8..8, Y -9..8, cao 7.5; cửa sổ tường trái y -3..2, z 1.5..6) ----------------
X0, X1, Y0, Y1, H, T = -8, 8, -9, 8, 7.5, 0.4
plaster = mat("plaster", "#e6d8c0", 0.85)
wall2 = mat("wallBack", "#d9c7a8", 0.85)
floor_m = mat("floor", "#a8743f", 0.45, coat=0.15, kind="wood")
box((X1 - X0 + 2 * T, Y1 - Y0 + 2 * T, T), (0, (Y0 + Y1) / 2, -T / 2), floor_m, bevel=0)
box((X1 - X0, T, H), (0, Y1 + T / 2, H / 2), wall2, bevel=0)  # tường sau
box((T, Y1 - Y0, H), (X1 + T / 2, (Y0 + Y1) / 2, H / 2), plaster, bevel=0)  # tường phải
# tường trái có ô cửa sổ: ghép 4 mảnh quanh lỗ
WIN = dict(y0=-3.0, y1=2.0, z0=1.5, z1=6.0)
box((T, WIN["y0"] - Y0, H), (X0 - T / 2, (Y0 + WIN["y0"]) / 2, H / 2), plaster, bevel=0)
box((T, Y1 - WIN["y1"], H), (X0 - T / 2, (WIN["y1"] + Y1) / 2, H / 2), plaster, bevel=0)
box((T, WIN["y1"] - WIN["y0"], WIN["z0"]), (X0 - T / 2, (WIN["y0"] + WIN["y1"]) / 2, WIN["z0"] / 2), plaster, bevel=0)
box((T, WIN["y1"] - WIN["y0"], H - WIN["z1"]), (X0 - T / 2, (WIN["y0"] + WIN["y1"]) / 2, (WIN["z1"] + H) / 2), plaster, bevel=0)
frame_m = mat("frame", "#f4efe6", 0.4)
yc, zc = (WIN["y0"] + WIN["y1"]) / 2, (WIN["z0"] + WIN["z1"]) / 2
box((0.12, 0.12, WIN["z1"] - WIN["z0"]), (X0, yc, zc), frame_m, bevel=0.02)  # song dọc
box((0.12, WIN["y1"] - WIN["y0"], 0.12), (X0, yc, zc), frame_m, bevel=0.02)  # song ngang
box((0.5, WIN["y1"] - WIN["y0"] + 0.3, 0.12), (X0 + 0.15, yc, WIN["z0"] - 0.06), frame_m, bevel=0.03)  # bậu
box((X1 - X0 + 2 * T, Y1 - Y0 + 2 * T, T), (0, (Y0 + Y1) / 2, H + T / 2), mat("ceil", "#f2ebe0", 0.9), bevel=0)
box((X1 - X0, 0.12, 0.35), (0, Y1 - 0.06, 0.175), mat("skirting", "#f4efe6", 0.4), bevel=0.02)  # len chân tường
# rèm (mở 3/4): tấm vải gợn sóng hai bên cửa
curtain_m = mat("curtain", "#efe4cf", 0.8, kind="fabric")
for side, y in ((-1, WIN["y0"] - 0.6), (1, WIN["y1"] + 0.6)):
    for i in range(5):
        cyl(0.16, WIN["z1"] - 0.4 + 0.8, (X0 + 0.35, y + side * (i * 0.22 - 0.44), (WIN["z1"] + 0.8) / 2 + 0.3), curtain_m, seg=12)
box((0.08, WIN["y1"] - WIN["y0"] + 2.4, 0.08), (X0 + 0.32, yc, WIN["z1"] + 0.42), mat("rod", "#6b4428", 0.3, metal=0.6), bevel=0.02)

# thảm, sofa (SOFA x -0.5, y 6.65, rộng 6.4, sâu 2.4), bàn trà (-0.2, 3.4, mặt 1.2; 3.0 × 1.6)
box((7.5, 4.6, 0.05), (-0.4, 4.2, 0.025), mat("rug", "#c4683f", 0.95, kind="fabric"), bevel=0.02)
teal = mat("sofa", "#4f8c8a", 0.8, kind="fabric")
SX, SY, SW, SD = -0.5, 6.65, 6.4, 2.4
box((SW, SD, 0.9), (SX, SY, 0.75), teal, bevel=0.2)  # đế
box((SW, 0.8, 2.1), (SX, SY + SD / 2 - 0.4, 1.95), teal, bevel=0.3)  # tựa
for sx in (-1, 1):
    box((0.7, SD, 1.6), (SX + sx * (SW / 2 - 0.35), SY, 1.2), teal, bevel=0.28)  # tay vịn
for cx in (-1.9, 1.0):
    box((2.8, 1.75, 0.38), (cx + 0.05, SY - 0.25, 1.28), teal, bevel=0.16)  # đệm ngồi
box((1.1, 0.35, 0.9), (-3.0, SY + 0.55, 2.3), mat("pillow", "#d9a23a", 0.85, kind="fabric"), bevel=0.15, rot=(R(-12), 0, R(8)))
walnut = mat("walnut", "#6b4428", 0.35, coat=0.3)
TX, TY, TZ = -0.2, 3.4, 1.2
box((3.0, 1.6, 0.16), (TX, TY, TZ - 0.08), walnut, bevel=0.06)
box((2.6, 1.3, 0.08), (TX, TY, 0.35), walnut, bevel=0.03)
for lx, ly in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
    cyl(0.08, TZ - 0.16, (TX + lx * 1.3, TY + ly * 0.65, (TZ - 0.16) / 2), walnut, r2=0.055, seg=16)
cer = mat("ceramic", "#efe4cf", 0.15, coat=0.6)
cyl(0.3, 0.03, (TX - 0.5, TY - 0.15, TZ + 0.015), cer)
cyl(0.18, 0.3, (TX - 0.5, TY - 0.15, TZ + 0.18), cer, r2=0.22)
sphere(0.2, (TX - 0.5, TY - 0.15, TZ + 0.3), mat("tea", "#7a3e12", 0.05), scale=(1, 1, 0.08))
# giá sách (-5.3, 7.5; 2.8 × 0.95 × 6) + sách nhiều màu
shelf_m = mat("shelf", "#a8743f", 0.5)
box((2.8, 0.95, 0.12), (-5.3, 7.5 - 0.1, 6.0), shelf_m, bevel=0.02)
for zz in (0.25, 1.65, 3.0, 4.35):
    box((2.8, 0.95, 0.1), (-5.3, 7.5 - 0.1, zz), shelf_m, bevel=0.02)
for sx in (-1, 1):
    box((0.1, 0.95, 6.0), (-5.3 + sx * 1.4, 7.5 - 0.1, 3.0), shelf_m, bevel=0.02)
book_cols = ["#8e3b52", "#2f3e5c", "#d9a23a", "#4f8c8a", "#c4683f", "#efe4cf", "#6b4428"]
import random
rnd = random.Random(7)
for zz in (0.3, 1.7, 3.05):
    x = -6.55
    while x < -4.2:
        w = rnd.uniform(0.12, 0.24)
        h = rnd.uniform(0.75, 1.15)
        box((w, 0.7, h), (x + w / 2, 7.4, zz + h / 2 + 0.05), mat(f"book{rnd.randint(0, 99)}", rnd.choice(book_cols), 0.6), bevel=0.015)
        x += w + 0.02
# chậu cây (-6.7, 4.4)
cyl(0.55, 1.1, (-6.7, 4.4, 0.55), mat("pot", "#c4683f", 0.6), r2=0.7)
leaf = mat("leaf", "#4f7d3a", 0.55)
for i in range(14):
    a = i * 2.4
    h = 1.3 + (i % 5) * 0.45
    sphere(0.45, (-6.7 + math.cos(a) * 0.45, 4.4 + math.sin(a) * 0.45, h + 0.6), leaf, scale=(1.3, 0.5, 0.2))
cyl(0.05, 2.6, (-6.7, 4.4, 2.2), mat("stem", "#5a4a2a", 0.7))
# tranh trên tường sau
box((2.6, 0.08, 1.8), (SX, Y1 - 0.06, 4.9), mat("frameArt", "#24222a", 0.4), bevel=0.03)
box((2.3, 0.1, 1.5), (SX, Y1 - 0.07, 4.9), mat("art", "#8fa98a", 0.8), bevel=0.0)

# ---------------- nhân vật R6 kiểu Roblox ----------------
HEIGHT = 0.92
SEAT = 2 - 0.49 + 0.06


def actor(name, look, at, rotz, scale, sit=None, arm_r=(0, 0, 0), arm_l=(0, 0, 0), head=(0, 0, 0)):
    s = scale * HEIGHT
    z = 0 if sit is None else sit - SEAT * s
    root = empty(name, (at[0], at[1], z), (0, 0, R(rotz)))
    root.scale = (s, s, s)
    skin = mat(f"skin{look['skin']}", look["skin"], 0.38, coat=0.25)
    shirt = mat(f"shirt{look['shirt']}", look["shirt"], 0.55, coat=0.1, kind="fabric")
    pants = mat(f"pants{look['pants']}", look["pants"], 0.6, coat=0.05, kind="fabric")
    shoes = mat(f"shoes{look['shoes']}", look["shoes"], 0.4, coat=0.2)
    box((2.0, 1.0, 2.0), (0, 0, 3.0), shirt, bevel=0.14, parent=root, name=f"{name}_torso")
    # chân: khớp ở hông (z=2), ngồi thì gập 80° ra trước (-Y cục bộ)
    for sx in (-1, 1):
        hip = empty(f"{name}_hip{sx}", (sx * 0.5, 0, 2.0), (R(-80) if sit is not None else 0, 0, 0), parent=root)
        box((0.97, 0.97, 1.55), (0, 0, -0.78), pants, bevel=0.12, parent=hip)
        box((1.0, 1.06, 0.45), (0, 0, -1.78), shoes, bevel=0.14, parent=hip)
    # tay: khớp ở vai (z ≈ 3.75)
    for sx, rot in ((-1, arm_r), (1, arm_l)):  # -X = tay phải nhân vật khi nhìn về -Y
        sh = empty(f"{name}_sh{sx}", (sx * 1.5, 0, 3.75), rot, parent=root)
        box((0.98, 0.98, 0.8), (0, 0, -0.25), shirt, bevel=0.12, parent=sh)
        box((0.9, 0.9, 1.2), (0, 0, -1.3), skin, bevel=0.14, parent=sh)
    # đầu
    hs = look.get("headScale", 1.0)
    neck = empty(f"{name}_neck", (0, 0, 4.0), head, parent=root)
    hd = empty(f"{name}_head", (0, 0, 0), (0, 0, 0), parent=neck)
    hd.scale = (hs, hs, hs)
    box((1.25, 1.2, 1.2), (0, 0, 0.72), skin, bevel=0.32, parent=hd, name=f"{name}_skull")
    ink = mat("ink", "#1c1416", 0.35, coat=0.3)
    for ex in (-0.26, 0.26):  # mắt bầu dục + đốm sáng
        sphere(0.11, (ex, -0.6, 0.82), ink, scale=(0.8, 0.3, 1.15), parent=hd)
        sphere(0.035, (ex + 0.04, -0.64, 0.88), mat("glint", "#ffffff", 0.2), parent=hd)
    # miệng cười: nửa vòng xuyến
    import bmesh
    me = bpy.data.meshes.new(f"{name}_mouth")
    b = bmesh.new()
    bmesh.ops.create_circle(b, cap_ends=False, segments=24, radius=0.22)
    b.to_mesh(me)
    b.free()
    mo = bpy.data.objects.new(f"{name}_mouth", me)
    link(mo, hd)
    mo.data.materials.append(ink)
    mo.location = (0, -0.61, 0.55)
    mo.rotation_euler = (R(90), 0, 0)
    for v in me.vertices:  # chỉ giữ nửa dưới
        if v.co.y > 0:
            v.co.y = 0
    sk = mo.modifiers.new("skin", "SKIN")
    for sv in me.skin_vertices[0].data:
        sv.radius = (0.035, 0.035)
    # tóc
    hair = mat(f"hair{look['hairColor']}", look["hairColor"], 0.35, coat=0.35)
    if look["hair"] == "spiky":
        box((1.35, 1.3, 0.35), (0, 0.05, 1.38), hair, bevel=0.12, parent=hd)
        for i, (hx, hy) in enumerate([(-0.4, -0.3), (0, -0.4), (0.4, -0.3), (-0.45, 0.25), (0.45, 0.25), (0, 0.3)]):
            c = cyl(0.26, 0.7, (hx, hy, 1.75), hair, r2=0.02, parent=hd, seg=8)
            c.rotation_euler = (R(-20 if hy < 0 else 15), R(hx * 30), 0)
    else:
        box((1.38, 1.32, 0.45), (0, 0.06, 1.33), hair, bevel=0.2, parent=hd)
        box((1.38, 0.35, 1.0), (0, 0.55, 0.9), hair, bevel=0.15, parent=hd)
    return root


TUN = dict(skin="#f7d21e", shirt="#1f3a5f", pants="#34509e", shoes="#e84a3c", hair="spiky", hairColor="#e8a91a", headScale=1.28)
ME = dict(skin="#f7d21e", shirt="#ff8fc0", pants="#ff8fc0", shoes="#c2185b", hair="short", hairColor="#7a4a2a")
wave = math.sin(POSE_T * 18) * 18
actor("Tun", TUN, (-1.9, 6.2), 24, 0.8, sit=1.45,
      arm_r=(R(-10), R(-150 + wave) * 0, R(-150 + wave)) if POSE_T < 0.35 else (R(-35), 0, R(-8)),
      head=(0, R(-6), R(9)) if POSE_T >= 0.35 else (0, 0, R(-5)))
actor("Me", ME, (1.0, 6.2), -28, 1.0, sit=1.45, head=(0, R(18), 0) if POSE_T >= 0.35 else (0, 0, 0),
      arm_l=(R(-25), 0, R(10)))

# ---------------- ánh sáng: trời + nắng sáng xuyên cửa sổ + đèn phụ ấm trong phòng ----------------
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
wn = world.node_tree
sky = wn.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = "NISHITA"
except TypeError:
    pass
sky.sun_elevation = R(28)
sky.sun_rotation = R(115)
bg = wn.nodes["Background"]
bg.inputs["Strength"].default_value = 0.6
wn.links.new(sky.outputs["Color"], bg.inputs["Color"])
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 7.0
sun.angle = R(1.2)
sun.color = (1.0, 0.92, 0.8)
so = bpy.data.objects.new("sun", sun)
link(so)
# nắng từ ngoài cửa sổ trái (-X) chiếu chéo xuống sàn và sofa
d = Vector((1.0, 0.55, -0.55)).normalized()
so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
fill = bpy.data.lights.new("fill", "AREA")
fill.energy = 1400
fill.size = 6
fill.color = (1.0, 0.86, 0.7)
fo = bpy.data.objects.new("fill", fill)
link(fo)
fo.location = (5.5, -4, 6.5)
fo.rotation_euler = (Vector((-6, 10, -4.5))).to_track_quat("-Z", "Y").to_euler()
# ô cửa phát sáng nhẹ (trời ngoài) để có ánh sáng tán xạ vào phòng
portal = bpy.data.lights.new("window", "AREA")
portal.shape = "RECTANGLE"
portal.size, portal.size_y = WIN["y1"] - WIN["y0"], WIN["z1"] - WIN["z0"]
portal.energy = 2200
portal.color = (0.78, 0.86, 1.0)
po = bpy.data.objects.new("window", portal)
link(po)
po.location = (X0 - 0.3, yc, zc)
po.rotation_euler = (0, R(90), 0)
# đèn trần ấm (nảy sáng trần/tường sau, như ánh sáng phản xạ trong phòng thật)
ceil = bpy.data.lights.new("ceil", "AREA")
ceil.size = 5
ceil.energy = 900
ceil.color = (1.0, 0.85, 0.68)
ceo = bpy.data.objects.new("ceil", ceil)
link(ceo)
ceo.location = (0, 3, H - 0.2)

# ---------------- camera (s02: p [5.5, -1, 3.8] → g [-0.9, 6, 2.6], lens 30; khung ngang lùi ra, lens 32) ----------------
cam_d = bpy.data.cameras.new("cam")
cam_d.sensor_width = 36
cam_d.sensor_fit = "AUTO"
co = bpy.data.objects.new("cam", cam_d)
link(co)
scene.camera = co
if SHAPE == "vertical":
    scene.render.resolution_x, scene.render.resolution_y = 720, 1280
    p, g, lens = Vector((5.8, -2.6, 3.4)), Vector((-0.6, 6.0, 2.2)), 30
else:
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    p, g, lens = Vector((4.6, -5.2, 4.2)), Vector((-0.6, 6.0, 2.6)), 30
co.location = p
co.rotation_euler = (g - p).to_track_quat("-Z", "Y").to_euler()
cam_d.lens = lens
cam_d.dof.use_dof = True
cam_d.dof.focus_distance = (Vector((-1.9, 6.0, 3.6)) - p).length  # đầu Tũn
cam_d.dof.aperture_fstop = 1.2

# ---------------- render ----------------
scene.render.engine = "CYCLES"
import os
scene.cycles.device = "CPU"
if os.getenv("ROBO_BLENDER_GPU"):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                scene.cycles.device = "GPU"
                break
        except TypeError:
            continue
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    scene.view_settings.view_transform = "Filmic"
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = OUT
scene.render.threads_mode = "AUTO"
t0 = time.time()
bpy.ops.render.render(write_still=True)
print(f"RENDER_DONE {OUT} {SHAPE} samples={SAMPLES} {time.time() - t0:.1f}s")
