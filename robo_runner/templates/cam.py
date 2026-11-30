"""Cinematic camera kit (`import cam` inside a shot's build()). Use 2-4 special shots per video, on the hook (shot 1)
and the climax, never on every shot. Camera moves return the camera object like lib.shot(); add-ons work on any
shot camera; time effects warp everything except cameras, so the shot length never changes. Env NOCAM=1 disables
time effects. Keep the subject's face out of the caption zone (60-72% height) as usual."""
import math, os
import bpy
from mathutils import Vector
import lib
from lib import SC, shot, keyloc

OFF = bool(os.getenv('NOCAM'))
_WARPS = []


def _ease(u):  # smoothstep in/out
    u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def _keylens(co, f, lens):
    co.data.lens = lens; co.data.keyframe_insert('lens', frame=f)


def orbit(name, f0, f1, center, radius, a0, a1, z, lens=30, tz=None):
    """Circle the camera around `center` from angle a0 to a1 (degrees, 0 = in front on -Y), height z, eased; reveals a subject/background. Replaces lib.shot()."""
    c = Vector(center); tz = c.z if tz is None else tz
    pos = lambda a: (c.x + radius * math.sin(math.radians(a)), c.y - radius * math.cos(math.radians(a)), z)
    co = shot(name, f0, f1, pos(a0), pos(a1), (c.x, c.y, tz), (c.x, c.y, tz), lens)
    for f in range(f0, f1 + 1):
        keyloc(co, f, pos(a0 + (a1 - a0) * _ease((f - f0) / max(1, f1 - f0))))
    return co


def dolly_zoom(name, f0, f1, subject, d0, d1, lens0, dz=0.0, heading=0.0):
    """Vertigo shot: camera moves from distance d0 to d1 from `subject` (heading in degrees, 0 = from -Y) while the lens changes (lens0*d/d0) so the subject keeps its size and the background stretches. Replaces lib.shot()."""
    s = Vector(subject); h = math.radians(heading)
    pos = lambda d: (s.x + d * math.sin(h), s.y - d * math.cos(h), s.z + dz)
    co = shot(name, f0, f1, pos(d0), pos(d1), tuple(s), tuple(s), lens0)
    for f in range(f0, f1 + 1):
        d = d0 + (d1 - d0) * _ease((f - f0) / max(1, f1 - f0))
        keyloc(co, f, pos(d)); _keylens(co, f, lens0 * d / d0)
    return co


def crane(name, f0, f1, xy, z0, z1, target, tz0, tz1, lens=28):
    """Camera at fixed xy rises/falls z0->z1 while the look point moves tz0->tz1 (eased). Replaces lib.shot()."""
    co = shot(name, f0, f1, (xy[0], xy[1], z0), (xy[0], xy[1], z1), (target[0], target[1], tz0),
              (target[0], target[1], tz1), lens)
    tg = bpy.data.objects[name + '_tgt']
    for f in range(f0, f1 + 1):
        u = _ease((f - f0) / max(1, f1 - f0))
        keyloc(co, f, (xy[0], xy[1], z0 + (z1 - z0) * u)); keyloc(tg, f, (target[0], target[1], tz0 + (tz1 - tz0) * u))
    return co


def punch_in(co, f, k=1.35, dur=3, release=None):
    """Quick zoom-in at frame f (lens x k over dur frames); release = frame to zoom back out. Good on a punchline."""
    base = co.data.lens
    _keylens(co, f - 1, base); _keylens(co, f + dur, base * k)
    if release: _keylens(co, release, base * k); _keylens(co, release + 4, base)


def rack_focus(co, f0, f1, a, b, fstop=1.8):
    """Shallow focus pulling from point a to point b between f0 and f1 (shifts attention between two things)."""
    fe = lib.empty(co.name + '_focus', a)
    keyloc(fe, f0, a); keyloc(fe, f1, b)
    d = co.data.dof; d.use_dof = True; d.aperture_fstop = fstop; d.focus_object = fe


def whip(name, f, side=1, dur=5, dist=8.0):
    """Whip pan out at the end of shot `name`: from frame f the look point flicks sideways (side=+1/-1) over dur frames."""
    tg = bpy.data.objects[name + '_tgt']
    tg.delta_location = (0, 0, 0); tg.keyframe_insert('delta_location', frame=f)
    for i in range(1, dur + 1):
        u = (i / dur) ** 2
        tg.delta_location = (side * dist * u, 0, 0); tg.keyframe_insert('delta_location', frame=f + i)


# ---------- time effects (deferred: run after every shot is built, via lib.POST) ----------
def slowmo(f0, f1, a, b, speed=0.35):
    """Slow motion inside shot f0..f1: source frames a..b play at `speed` (0.4 = 2.5x slower), the rest catches up. Needs a+(b-a)/speed <= f1-3. Call before lib.shake()."""
    """Source frames a..b play from a to a+(b-a)/speed; frames b..f1 are squeezed into what is left."""
    b2 = a + (b - a) / speed
    if b2 > f1 - 3: raise ValueError('slowmo: slowed part does not fit before f1')
    _add(f0, f1, [(f0, f0), (a, a), (b, b2), (f1, f1)], None)


def freeze(f0, f1, f, n=12):
    """Freeze-frame inside shot f0..f1: hold frame f for n frames, the rest catches up. Needs f+n <= f1-3. Pair with punch_in for a comic beat."""
    if f + n > f1 - 3: raise ValueError('freeze: hold does not fit before f1')
    _add(f0, f1, [(f0, f0), (f, f + n), (f1, f1)], f)


def _add(f0, f1, pts, hold):
    if OFF: return
    _WARPS.append((f0, f1, pts, hold))
    if _run not in lib.POST: lib.POST.append(_run)


def _map(pts, s):
    for (sa, da), (sb, db) in zip(pts, pts[1:]):
        if sa <= s <= sb: return da + (db - da) * (s - sa) / max(1e-6, sb - sa)
    return s


def _fcurves(act):
    try: return list(act.fcurves)
    except Exception: pass
    out = []
    for L in act.layers:
        for st in L.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out


def _actions():
    """Actions to warp: every object (except cameras and camera rigs) and its data/materials/shape keys."""
    skip = set(); acts = {}
    def add(idb, bucket):
        ad = getattr(idb, 'animation_data', None)
        if ad and ad.action: bucket[ad.action.name] = ad.action
    for o in bpy.data.objects:
        rig = o.type == 'CAMERA' or o.name.endswith(('_tgt', '_focus'))
        b = {}
        add(o, b)
        if o.data is not None: add(o.data, b)
        if o.type == 'MESH' and o.data.shape_keys: add(o.data.shape_keys, b)
        for ms in getattr(o, 'material_slots', []):
            if ms.material: add(ms.material, b); add(ms.material.node_tree, b) if ms.material.node_tree else None
        (skip if rig else acts).update(b)
    return [a for n, a in acts.items() if n not in skip]


def _run():
    acts = _actions()
    for f0, f1, pts, hold in _WARPS:
        for act in acts:
            for fc in _fcurves(act):
                kp = fc.keyframe_points
                xs = [k.co.x for k in kp]
                if not xs or max(xs) <= f0 or min(xs) >= f1: continue
                lo, hi = min(xs), max(xs)
                # pin the curve at the warp's inner source points so curves keyed only at the edges warp too
                inner = [hold] if hold is not None else [s for s, _ in pts[1:-1]]
                pins = {s: fc.evaluate(s) for s in inner if lo < s < hi}
                if not pins and not any(f0 < x < f1 for x in xs): continue
                for s, v in pins.items(): kp.insert(s, v)
                for k in kp:
                    x = k.co.x
                    if not (f0 < x < f1) or (hold is not None and x <= hold): continue
                    nx = _map(pts, x); dx = nx - x
                    k.co.x = nx; k.handle_left.x += dx; k.handle_right.x += dx
                if hold is not None and hold in pins:
                    for k in kp:
                        if k.co.x == hold: k.interpolation = 'CONSTANT'
                    kp.insert(pts[1][1], pins[hold])
                fc.update()
    print('cam: warped', len(_WARPS), 'window(s)', flush=True)
