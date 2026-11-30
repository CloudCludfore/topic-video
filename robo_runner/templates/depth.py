# Chiều sâu + sương xa (mức "E" đã chọn qua A/B 2026-11-30). Scaffold chép file này vào project
# và chèn depth.pre() sau render_setup(RES), depth.post(SHOTS) sau SHOTS.sort(...) trong build2.py.
# Không đổi màu, đèn, ống kính. Chỉ thêm:
#  - sương xa (mist pass trộn về màu chân trời trong compositor; ban đêm tối và nhẹ hơn)
#  - DOF nhẹ f/5.6 lấy nét vào <shot>_tgt (shot nào đã tự bật DOF thì giữ nguyên)
# Bỏ hiệu ứng: chạy build2 với env NODEPTH=1.
# Chú ý Blender 5.1: KHÔNG dùng world volume để làm sương (EEVEE đen toàn bộ trừ vật phát sáng).
import os
import bpy
from lib import SC

HAZE_DAY = (0.80, 0.91, 1.0, 1)
HAZE_NIGHT = (0.05, 0.07, 0.13, 1)
AMT_DAY, AMT_NIGHT = 0.75, 0.45
MIST_START, MIST_DEPTH = 6, 60
FSTOP = 5.6
OFF = bool(os.getenv('NODEPTH'))


def _fcurves(act):
    try: return list(act.fcurves)
    except Exception: pass
    out = []
    for L in act.layers:
        for s in L.strips:
            for cb in s.channelbags: out += list(cb.fcurves)
    return out


def _nights():
    try:
        from shots.kit_n import NIGHTS
        return NIGHTS
    except Exception: return []


def pre():
    if OFF: return
    SC.view_layers[0].use_pass_mist = True
    ms = SC.world.mist_settings; ms.start = MIST_START; ms.depth = MIST_DEPTH; ms.falloff = 'QUADRATIC'


def _comp():
    ng = bpy.data.node_groups.new('depth_comp', 'CompositorNodeTree')
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    N = ng.nodes; L = ng.links
    rl = N.new('CompositorNodeRLayers'); go = N.new('NodeGroupOutput')
    hm = N.new('ShaderNodeMath'); hm.operation = 'MULTIPLY'
    hz = N.new('ShaderNodeMix'); hz.data_type = 'RGBA'; hz.blend_type = 'MIX'
    L.new(rl.outputs['Mist'], hm.inputs[0]); L.new(hm.outputs[0], hz.inputs[0])
    L.new(rl.outputs['Image'], hz.inputs[6]); L.new(hz.outputs[2], go.inputs[0])
    NI = _nights()
    for f in sorted({1} | {a for a, b in NI} | {b + 1 for a, b in NI}):
        n = any(a <= f <= b for a, b in NI)
        hm.inputs[1].default_value = AMT_NIGHT if n else AMT_DAY
        hz.inputs[7].default_value = HAZE_NIGHT if n else HAZE_DAY
        hm.inputs[1].keyframe_insert('default_value', frame=f)
        hz.inputs[7].keyframe_insert('default_value', frame=f)
    if ng.animation_data and ng.animation_data.action:
        for fc in _fcurves(ng.animation_data.action):
            for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
    SC.compositing_node_group = ng


def post(shots):
    if OFF: return
    try: _comp()
    except Exception as e: print('depth skip comp', e, flush=True)
    for name, f0, f1, co in shots:
        d = co.data.dof
        if d.use_dof: continue
        tg = bpy.data.objects.get(name + '_tgt')
        if tg: d.use_dof = True; d.aperture_fstop = FSTOP; d.focus_object = tg
