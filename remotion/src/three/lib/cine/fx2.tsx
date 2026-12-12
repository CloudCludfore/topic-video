// Hiệu ứng cine bổ sung: mưa, tuyết, lá/cánh hoa rơi, nến, lửa, phép thuật lấp lánh, đom đóm, màn hình phát sáng,
// bóng mây, khói, mưa trên kính, pháo giấy. Cùng quy ước với fx.tsx: mọi chuyển động là hàm THUẦN của t (uniform thời
// gian đặt mỗi khung), ngẫu nhiên = băm có seed theo instanceIndex (không trạng thái, không TAA/ping-pong) → khung nào
// render riêng cũng giống hệt. Gió / nhiễu / bảng màu / mức phát quang lấy từ style.ts để mọi hiệu ứng chung một gió,
// một art style. Mỗi hiệu ứng 1–2 draw call (instancing). Toạ độ props theo Blender (x phải, y sâu, z lên).
// Ý tưởng theo các skill vfx / procedural-vfx / shaders; code tự viết.
import { useMemo } from "react";
import * as THREE from "three/webgpu";
import {
  abs, attribute, cameraPosition, clamp, cos, cross, exp, faceDirection, float, floor, fract, hash, instanceIndex, length, max,
  mix, normalize, positionGeometry, positionWorld, pow, screenUV, sin, smoothstep, step, transformNormalToView, uniform,
  uniformArray, uv, varying, vec2, vec3, vec4, viewportSharedTexture,
} from "three/tsl";
import { B, R } from "../kit";
import { RoundedBox } from "./shapes";
import { leafGeo } from "./shapes";
import { CINE_PALETTE as P, GLOW, WIND, fbm3, fbmNode, hash1, noiseNode, pick, shade, windGustNode, windNode } from "./style";
import { CINE_LIVING } from "./rooms";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;
type P3 = readonly [number, number, number];
type Win = { x: number; y0: number; y1: number; z0: number; z1: number };

// ---------------------------------------------------------------- chung
const useTime = (t: number) => {
  const u = useMemo(() => uniform(0), []);
  u.value = t;
  return u;
};
const noRaycast = () => {};
/** Hướng gió chung trong toạ độ three (Blender (x, y) → three (x, −z)). */
const WIND3 = vec3(WIND.dir[0], 0, -WIND.dir[1]);
const TAU = Math.PI * 2;
const c3 = (hex: string, k = 1) => {
  const c = new THREE.Color(hex);
  return vec3(c.r * k, c.g * k, c.b * k);
};
/** Băm theo hạt: h(k) → 0…1, khác nhau cho từng (hạt, seed, k). */
const hasher = (id: N, seed: number) => (k: number) => hash(id.add(seed * 1013.7 + k * 97.13));
const finish = <T extends THREE.Object3D>(o: T, order: number) => {
  o.frustumCulled = false;
  // bỏ hẳn mảnh gần như trong suốt: tấm sprite/billboard không ghi normal/độ sâu cả quad vào MRT của post cine
  // (AO vẽ viền vuông quanh hạt). Ngưỡng thấp để mép mềm vẫn giữ.
  const mm = (o as N).material;
  if (mm && mm.transparent && !mm.alphaTest) mm.alphaTest = 0.015;
  o.renderOrder = order;
  o.raycast = noRaycast;
  return o;
};
const instanced = (g: THREE.BufferGeometry, m: THREE.Material, count: number, order: number) => {
  const me = new THREE.Mesh(g, m);
  (me as N).count = count; // Mesh.count → instanceCount của draw call (vị trí từng bản tính trong shader theo instanceIndex)
  return finish(me, order);
};
const sprites = (m: THREE.SpriteNodeMaterial, count: number, order: number) => {
  const s = new THREE.Sprite(m);
  s.count = count;
  return finish(s, order);
};
const quadGeo = (() => {
  const c = new Map<string, THREE.BufferGeometry>();
  return (oy = 0) => {
    const k = String(oy);
    if (!c.has(k)) c.set(k, new THREE.PlaneGeometry(1, 1).translate(0, oy, 0));
    return c.get(k)!;
  };
})();
/** Chọn 1 trong 4 màu theo h (0…1) trong shader. */
const pick4 = (h: N, cs: readonly string[]) =>
  mix(mix(c3(cs[0]), c3(cs[1 % cs.length]), step(0.25, h)), mix(c3(cs[2 % cs.length]), c3(cs[3 % cs.length]), step(0.75, h)), step(0.5, h));
// quay vec3 TSL quanh trục x / y / z
const rx = (v: N, a: N) => vec3(v.x, v.y.mul(cos(a)).sub(v.z.mul(sin(a))), v.y.mul(sin(a)).add(v.z.mul(cos(a))));
const ry = (v: N, a: N) => vec3(v.x.mul(cos(a)).add(v.z.mul(sin(a))), v.y, v.z.mul(cos(a)).sub(v.x.mul(sin(a))));
const rz = (v: N, a: N) => vec3(v.x.mul(cos(a)).sub(v.y.mul(sin(a))), v.x.mul(sin(a)).add(v.y.mul(cos(a))), v.z);

/** Khối hạt theo Blender: tâm đáy at (x, y, z mặt đất), area = [rộng x, sâu y], top = cao. Trả lo/size theo three. */
const boxOf = (at: P3, area: readonly [number, number], top: number) => ({
  lo: new THREE.Vector3(at[0] - area[0] / 2, at[2], -(at[1] + area[1] / 2)),
  size: new THREE.Vector3(area[0], top, area[1]),
});
type Box = ReturnType<typeof boxOf>;
/** Quấn toạ độ chuẩn hoá q (đơn vị = cả khối) vào khối; fade = mờ ở mép ngang để hạt quấn vòng không "bật" ra. */
const wrapBox = (b: Box, q: N, e = 0.04) => {
  const f: N = fract(q);
  const fade = smoothstep(0, e, f.x).mul(smoothstep(0, e, float(1).sub(f.x))).mul(smoothstep(0, e, f.z)).mul(smoothstep(0, e, float(1).sub(f.z)));
  return { p: vec3(b.lo.x, b.lo.y, b.lo.z).add(f.mul(vec3(b.size.x, b.size.y, b.size.z))), f, fade };
};
const toQ = (b: Box, d: N) => d.div(vec3(b.size.x, b.size.y, b.size.z));
/** Nhấp nháy lửa (JS, tất định): ~0.6…1.1 quanh 0.85, hai tầng nhiễu nhanh/chậm. */
const flicker = (t: number, seed: number) =>
  0.85 + 0.32 * (fbm3(t * 4.2, seed * 3.7, 0.5, 3) - 0.5) * 2 + 0.08 * Math.sin(t * 23 + seed * 5);

// =====================================================================================================================
// MƯA
// =====================================================================================================================
/** Mưa: vệt mưa instanced (xiên theo gió chung, rộng theo khoảng cách → không răng cưa) + gợn tròn/giọt bắn trên mặt
 *  đất; wet > 0 thêm lớp đất ướt bóng có vũng (draw call thứ 3). at = tâm đáy (Blender), area = [x, y], top = cao. */
export const Rain = ({ t, at = [0, 0, 0], area = [24, 24], top = 12, count = 3500, speed = 26, wind = 1, ripples = 700, wet = 0,
  color = P.sky, opacity = 0.32, seed = 1 }: {
  t: number; at?: P3; area?: readonly [number, number]; top?: number; count?: number; speed?: number; wind?: number; ripples?: number;
  wet?: number; color?: string; opacity?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const box = useMemo(() => boxOf(at, area, top), [at[0], at[1], at[2], area[0], area[1], top]); // eslint-disable-line react-hooks/exhaustive-deps
  const objs = useMemo(() => {
    // ---- vệt mưa
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const id = float(instanceIndex);
    const h = hasher(id, seed);
    const sp = float(speed).mul(h(1).mul(0.3).add(0.85));
    const ph = tU.mul(sp).div(top).add(h(2));
    const cyc = floor(ph);
    const a = fract(ph); // 0 đỉnh … 1 chạm đất
    const life = float(top).div(sp);
    const gust = windGustNode(tU, vec3(box.lo.x + box.size.x / 2, 0, box.lo.z + box.size.z / 2));
    const vw = WIND3.mul(gust.mul(0.5).add(0.6).mul(3.2 * wind));
    const hx = hash(id.add(cyc.mul(7.31)).add(seed * 11.1));
    const hz = hash(id.add(cyc.mul(3.77)).add(seed * 17.3 + 0.5));
    const drift = vw.mul(a.mul(life));
    const w = wrapBox(box, vec3(hx, float(1).sub(a), hz).add(toQ(box, vec3(drift.x, 0, drift.z))), 0.03);
    const c = w.p;
    const d = normalize(vec3(vw.x, sp.negate(), vw.z));
    const L = sp.mul(0.034); // màn trập ~1/30 s
    const dist = length(cameraPosition.sub(c));
    const wid = max(float(0.012), dist.mul(0.0011));
    const side = normalize(cross(d, cameraPosition.sub(c)));
    m.positionNode = c.sub(d.mul(positionGeometry.y.mul(L))).add(side.mul(positionGeometry.x.mul(wid)));
    const fade = varying(w.fade.mul(float(0.012).div(wid)).mul(h(3).mul(0.5).add(0.5)));
    const across = uv().x.sub(0.5).mul(2);
    const prof = float(1).sub(across.mul(across));
    m.colorNode = mix(c3(color, 1.15), vec3(1), 0.35);
    m.opacityNode = prof.mul(pow(float(1).sub(uv().y), 0.6)).mul(fade).mul(opacity);
    const streaks = instanced(quadGeo(), m, count, 13);

    // ---- gợn nước + giọt bắn
    const mr = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
    const rid = float(instanceIndex).add(50000);
    const g = hasher(rid, seed);
    const per = g(1).mul(0.5).add(0.55);
    const rph = tU.div(per).add(g(2));
    const rc = floor(rph);
    const age = fract(rph);
    const px = hash(rid.add(rc.mul(5.13)).add(seed));
    const pz = hash(rid.add(rc.mul(9.71)).add(seed + 0.3));
    const rad = g(3).mul(0.18).add(0.2);
    const ctr = vec3(box.lo.x, box.lo.y + 0.015, box.lo.z).add(vec3(px.mul(box.size.x), 0, pz.mul(box.size.z)));
    mr.positionNode = ctr.add(vec3(positionGeometry.x, 0, positionGeometry.y.negate()).mul(rad.mul(2)));
    const vAge = varying(age);
    const r = uv().sub(0.5).length().mul(2);
    const rr = pow(vAge, 0.6).mul(0.95);
    const band = (x: N, wdt: number) => exp(x.mul(x).div(-wdt * wdt));
    const ring = band(r.sub(rr), 0.07).add(band(r.sub(rr.mul(0.55)), 0.06).mul(0.5)).mul(pow(float(1).sub(vAge), 2));
    const splash = float(1).sub(smoothstep(0, 0.16, vAge)).mul(exp(r.mul(r).mul(-70)));
    mr.colorNode = mix(c3(color, 1.2), vec3(1), 0.5);
    mr.opacityNode = ring.mul(0.5).add(splash.mul(0.9)).mul(float(1).sub(smoothstep(0.9, 1, r)));
    const rip = instanced(quadGeo(), mr, ripples, 12);

    // ---- đất ướt (tuỳ chọn): bóng, tối, vũng theo fbm
    let wetMesh: THREE.Mesh | null = null;
    if (wet > 0) {
      const mw = new THREE.MeshPhysicalNodeMaterial({ transparent: true, depthWrite: false, roughness: 0.12, metalness: 0, clearcoat: 1 });
      const puddle = smoothstep(0.05, 0.35, fbmNode(positionWorld, 0.5, 3));
      mw.colorNode = mix(c3("#2b2f38"), c3("#1d2129"), puddle);
      mw.roughnessNode = mix(float(0.3), float(0.04), puddle);
      mw.opacityNode = puddle.mul(0.5).add(0.32).mul(wet);
      const gw = new THREE.PlaneGeometry(box.size.x, box.size.z).rotateX(-Math.PI / 2);
      wetMesh = finish(new THREE.Mesh(gw, mw), 11);
      wetMesh.position.set(box.lo.x + box.size.x / 2, box.lo.y + 0.008, box.lo.z + box.size.z / 2);
      wetMesh.receiveShadow = true;
    }
    return { streaks, rip, wetMesh };
  }, [tU, box, count, speed, wind, ripples, wet, color, opacity, seed, top]);
  return (
    <>
      <primitive object={objs.streaks} />
      {ripples > 0 && <primitive object={objs.rip} />}
      {objs.wetMesh && <primitive object={objs.wetMesh} />}
    </>
  );
};

// =====================================================================================================================
// TUYẾT
// =====================================================================================================================
/** Tuyết rơi: bông tuyết sprite instanced, rơi chậm, chao lượn + trôi theo gió chung; cover > 0 thêm lớp tuyết phủ mặt đất
 *  loang dần theo fbm, dày lên tới cover sau ramp giây (draw call thứ 2). brightness hạ thấp khi cảnh đêm. */
export const Snow = ({ t, at = [0, 0, 0], area = [24, 24], top = 10, count = 2600, speed = 1.3, size = 0.075, wind = 1, cover = 0, ramp = 6,
  brightness = 1, seed = 3 }: {
  t: number; at?: P3; area?: readonly [number, number]; top?: number; count?: number; speed?: number; size?: number; wind?: number;
  cover?: number; ramp?: number; brightness?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const amt = useMemo(() => uniform(0), []);
  amt.value = cover * Math.min(1, Math.max(0, t / Math.max(0.01, ramp)));
  const box = useMemo(() => boxOf(at, area, top), [at[0], at[1], at[2], area[0], area[1], top]); // eslint-disable-line react-hooks/exhaustive-deps
  const objs = useMemo(() => {
    const m = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false });
    const id = float(instanceIndex);
    const h = hasher(id, seed);
    const sp = float(speed).mul(h(1).mul(0.6).add(0.7));
    const yf = fract(h(2).sub(tU.mul(sp).div(top)));
    const gust = windGustNode(tU, vec3(0));
    const f1 = h(3).mul(0.8).add(0.6), f2 = h(4).mul(0.8).add(0.5);
    const flut = vec3(sin(tU.mul(f1).add(h(5).mul(TAU))).mul(0.35), 0, cos(tU.mul(f2).add(h(6).mul(TAU))).mul(0.35));
    const drift = WIND3.mul(tU.mul(0.7).add(gust.mul(0.9)).mul(wind)).add(flut);
    const w = wrapBox(box, vec3(h(7), yf, h(8)).add(toQ(box, vec3(drift.x, 0, drift.z))));
    m.positionNode = w.p;
    m.scaleNode = vec2(h(9).mul(0.9).add(0.5).mul(size));
    const vis = varying(w.fade.mul(smoothstep(0, 0.015, yf)).mul(smoothstep(1, 0.93, yf)));
    const r = uv().sub(0.5).length().mul(2);
    m.colorNode = c3("#f3f6ff", brightness);
    m.opacityNode = pow(float(1).sub(smoothstep(0.15, 1, r)), 1.5).mul(vis).mul(0.92);
    const flakes = sprites(m, count, 13);

    let coverMesh: THREE.Mesh | null = null;
    if (cover > 0) {
      const mc = new THREE.MeshStandardNodeMaterial({ transparent: true, depthWrite: false, roughness: 0.8 });
      const n = fbmNode(positionWorld, 0.9, 4).mul(0.5).add(0.5).mul(0.75).add(noiseNode(positionWorld, 9).mul(0.5).add(0.5).mul(0.25));
      const thr = float(1).sub(amt);
      const mask = smoothstep(thr.sub(0.06), thr.add(0.06), n).mul(smoothstep(0, 0.15, amt));
      mc.colorNode = mix(c3("#dde4f2"), c3("#f7f9ff"), n);
      mc.opacityNode = mask.mul(0.96);
      const gc = new THREE.PlaneGeometry(box.size.x, box.size.z).rotateX(-Math.PI / 2);
      coverMesh = finish(new THREE.Mesh(gc, mc), 11);
      coverMesh.position.set(box.lo.x + box.size.x / 2, box.lo.y + 0.02, box.lo.z + box.size.z / 2);
      coverMesh.receiveShadow = true;
    }
    return { flakes, coverMesh };
  }, [tU, amt, box, count, speed, size, wind, cover, brightness, seed, top]);
  return (
    <>
      <primitive object={objs.flakes} />
      {objs.coverMesh && <primitive object={objs.coverMesh} />}
    </>
  );
};

// =====================================================================================================================
// LÁ / CÁNH HOA RƠI
// =====================================================================================================================
const LEAF_COLORS = [P.mustard, P.terracotta, P.oak, shade(P.leaf, 1.15)] as const;
const PETAL_COLORS = ["#f7c9d3", "#f1a6b9", P.cream, "#fbe0e6"] as const;
const centredLeaf = (() => {
  const c = new Map<string, THREE.BufferGeometry>();
  return (kind: "leaves" | "petals") => {
    if (!c.has(kind)) {
      const [len, wid, curl] = kind === "petals" ? [0.2, 0.17, 0.12] : [0.36, 0.2, 0.16];
      c.set(kind, leafGeo(len, wid, curl).clone().translate(0, -len / 2, 0));
    }
    return c.get(kind)!;
  };
})();

/** Lá thu / cánh hoa rơi: lá cong thật (instanced, có sáng/bóng), rơi chậm kiểu lá — lắc lư zig-zag, lật vòng, trôi theo
 *  gió chung; kind "leaves" (màu thu) | "petals" (hồng nhạt). colors = 4 màu tuỳ chọn. Một draw call (+ bóng đổ). */
export const FallingLeaves = ({ t, at = [0, 0, 0], area = [14, 14], top = 8, count = 160, kind = "leaves", size = 1, wind = 1, colors, seed = 5 }: {
  t: number; at?: P3; area?: readonly [number, number]; top?: number; count?: number; kind?: "leaves" | "petals"; size?: number; wind?: number;
  colors?: readonly string[]; seed?: number;
}) => {
  const tU = useTime(t);
  const box = useMemo(() => boxOf(at, area, top), [at[0], at[1], at[2], area[0], area[1], top]); // eslint-disable-line react-hooks/exhaustive-deps
  const cols = (colors ?? (kind === "petals" ? PETAL_COLORS : LEAF_COLORS)).join();
  const mesh = useMemo(() => {
    const m = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 0.65 });
    const id = float(instanceIndex);
    const h = hasher(id, seed);
    const petal = kind === "petals";
    const sp = h(1).mul(0.4).add(petal ? 0.45 : 0.6);
    const yf = fract(h(2).sub(tU.mul(sp).div(top)));
    const gust = windGustNode(tU, vec3(0));
    const zf = h(3).mul(0.6).add(0.9);
    const zig = sin(tU.mul(zf).add(h(4).mul(TAU)));
    const zigDir = vec3(WIND.dir[1], 0, WIND.dir[0]); // vuông góc gió (three)
    const drift = WIND3.mul(tU.mul(0.9).add(gust.mul(1.4)).mul(wind)).add(zigDir.mul(zig.mul(0.7)));
    const w = wrapBox(box, vec3(h(5), yf, h(6)).add(toQ(box, vec3(drift.x, 0, drift.z))), 0.05);
    const vfade = smoothstep(0, 0.04, yf).mul(smoothstep(1, 0.92, yf));
    const s = w.fade.mul(vfade).mul(h(7).mul(0.6).add(0.7)).mul(size);
    // lật: lắc theo nhịp zig-zag (lá bập bênh) + lật vòng chậm; cánh hoa xoay nhanh hơn
    const ax = tU.mul(h(8).mul(1.6).add(petal ? 1.4 : 0.8)).add(h(9).mul(TAU));
    const ay = tU.mul(h(10).sub(0.5).mul(2.4)).add(h(11).mul(TAU));
    const az = zig.mul(0.9);
    const rot = (v: N) => rz(rx(ry(v, ay), ax), az);
    m.positionNode = w.p.add(rot(positionGeometry.mul(s)));
    const n: N = varying(rot(attribute("normal", "vec3")));
    m.normalNode = transformNormalToView(n).mul(faceDirection);
    const cs = cols.split(",");
    const col = varying(pick4(h(12), cs).mul(h(13).mul(0.25).add(0.85)));
    m.colorNode = col;
    m.emissiveNode = col.mul(0.06); // lá mỏng xuyên sáng nhẹ
    const me = instanced(centredLeaf(kind), m, count, 0);
    me.castShadow = true;
    return me;
  }, [tU, box, count, kind, size, wind, cols, seed, top]);
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// LỬA: NẾN + LỬA TRẠI/LÒ SƯỞI
// =====================================================================================================================
/** Vật liệu ngọn lửa (dùng chung nến / lửa trại): mỗi bản là một tấm quay về camera quanh trục đứng, hình giọt lửa méo
 *  theo nhiễu chạy lên, lõi vàng trắng → rìa cam đỏ, cộng sáng (GLOW.hot). inst = uniformArray vec4 (x, y, z, cỡ) three. */
const flameMaterial = (tU: N, inst: N, o: { w: number; h: number; turb: number; blue: number; brightness: number; wind: number }) => {
  const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
  const id = float(instanceIndex);
  const e = inst.element(instanceIndex);
  const base: N = vec3(e.x, e.y, e.z);
  const s: N = e.w;
  const toCam = cameraPosition.sub(base);
  const right: N = normalize(vec3(toCam.z, 0, toCam.x.negate()));
  const hs = noiseNode(vec3(tU.mul(6), id.mul(3.1), 0), 1.2).mul(0.16).add(1);
  const y = positionGeometry.y; // 0 … 1
  const lean: N = WIND3.mul(windNode(tU, base, 0.12 * o.wind)).add(vec3(sin(tU.mul(3.3).add(id)).mul(0.04), 0, cos(tU.mul(2.7).add(id.mul(2))).mul(0.04)));
  m.positionNode = base.add(right.mul(positionGeometry.x.mul(o.w).mul(s))).add(vec3(0, y.mul(o.h).mul(s).mul(hs) as N, 0)).add(lean.mul(y.mul(y)).mul(o.h).mul(s));
  const vid = varying(id);
  const u = uv().x, v = uv().y;
  const x = u.sub(0.5).mul(2);
  const off = noiseNode(vec3(u.mul(1.6), v.mul(2.4).sub(tU.mul(3.4)), vid.mul(7.3)), 2).mul(o.turb).mul(v);
  const sway = sin(tU.mul(5.1).add(vid.mul(2.3)).add(v.mul(3))).mul(0.07).mul(v.mul(v));
  const xs = abs(x.add(off).add(sway));
  const wv = max(sin(pow(v, 0.55).mul(Math.PI)).mul(float(1).sub(v.mul(0.35))).mul(0.9), 0.001);
  const mask = smoothstep(wv, wv.mul(0.3), xs);
  const core = smoothstep(wv.mul(0.6), float(0), xs).mul(smoothstep(0.8, 0.1, v));
  let col: N = mix(c3("#ff4a10"), c3("#ff9a2e"), mask);
  col = mix(col, c3("#fff0c0"), core);
  if (o.blue > 0) col = col.add(c3("#3f62ff").mul(smoothstep(0.22, 0.02, v).mul(core).mul(o.blue)));
  m.colorNode = col.mul(GLOW.hot * o.brightness).mul(smoothstep(1, 0.6, v).mul(0.6).add(0.4));
  m.opacityNode = mask;
  return m;
};
const vec4Array = (xs: [number, number, number, number][]) => uniformArray(xs.map((a) => new THREE.Vector4(...a)), "vec4");

/** Nến: thân sáp instanced (đỉnh sáp hơi xuyên sáng) + ngọn lửa billboard instanced (2 draw call cho mọi cây nến) + một
 *  đèn điểm ấm chập chờn ở giữa nhóm. at = danh sách chân nến (Blender), height = cao thân, flame = cỡ lửa. */
export const Candles = ({ t, at, height = 0.5, radius = 0.09, color = P.cream, flame = 1, light = 1, seed = 1 }: {
  t: number; at: readonly P3[]; height?: number; radius?: number; color?: string; flame?: number; light?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const key = at.map((p) => p.join(",")).join(";");
  const objs = useMemo(() => {
    const hs = at.map((_, i) => height * (0.75 + 0.5 * hash1(seed * 31 + i)));
    const inst = vec4Array(at.map((p, i) => {
      const q = B(p[0], p[1], p[2] + hs[i] + 0.02);
      return [q[0], q[1], q[2], flame * (0.9 + 0.2 * hash1(seed * 7 + i))];
    }));
    const fm = flameMaterial(tU, inst, { w: 0.13, h: 0.36, turb: 0.12, blue: 0.6, brightness: 1, wind: 0.3 });
    const flames = instanced(quadGeo(0.5), fm, at.length, 14);
    const gw = new THREE.CylinderGeometry(radius, radius * 1.04, 1, 20).translate(0, 0.5, 0);
    const mw = new THREE.MeshStandardNodeMaterial({ roughness: 0.55 });
    mw.colorNode = c3(color);
    mw.emissiveNode = c3(P.lamp).mul(smoothstep(0.75, 1, positionGeometry.y).mul(0.9)); // sáp đỉnh xuyên sáng
    const body = new THREE.InstancedMesh(gw, mw, at.length);
    at.forEach((p, i) => body.setMatrixAt(i, new THREE.Matrix4().compose(new THREE.Vector3(...B(...p)), new THREE.Quaternion(), new THREE.Vector3(1, hs[i], 1))));
    body.castShadow = true;
    body.receiveShadow = true;
    body.raycast = noRaycast;
    const c = at.reduce((s, p) => [s[0] + p[0] / at.length, s[1] + p[1] / at.length, s[2] + p[2] / at.length], [0, 0, 0]);
    return { flames, body, lp: B(c[0], c[1], c[2] + height * 1.3 + 0.3) };
  }, [tU, key, height, radius, color, flame, seed]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <>
      <primitive object={objs.body} />
      <primitive object={objs.flames} />
      {light > 0 && <pointLight position={objs.lp} color="#ffb060" intensity={light * 3.2 * Math.sqrt(at.length) * flicker(t, seed)} distance={0} decay={2} />}
    </>
  );
};

/** Lửa trại / lò sưởi: cụm ngọn lửa billboard instanced (1 draw) + tàn lửa bay lên theo gió (1 draw) + đèn điểm cam chập
 *  chờn; logs = thêm củi + than hồng (2 draw nữa). at = tâm đáy lửa (Blender), size ~1 = lửa lò sưởi cao ~1.4. */
export const Fire = ({ t, at, size = 1, light = 1, logs = true, embers = 50, shadow = false, wind = 1, seed = 1 }: {
  t: number; at: P3; size?: number; light?: number; logs?: boolean; embers?: number; shadow?: boolean; wind?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const objs = useMemo(() => {
    const c = new THREE.Vector3(...B(at[0], at[1], at[2] + 0.12 * size));
    const NF = 7;
    const inst = vec4Array(Array.from({ length: NF }, (_, i) => {
      const a = (i / NF) * TAU + hash1(seed + i) * 0.8;
      const r = i === 0 ? 0 : (0.18 + 0.2 * hash1(seed * 3 + i)) * size;
      const s = i === 0 ? 1.15 : 0.55 + 0.4 * hash1(seed * 5 + i);
      return [c.x + Math.cos(a) * r, c.y, c.z + Math.sin(a) * r, s * size];
    }));
    const fm = flameMaterial(tU, inst, { w: 0.75, h: 1.35, turb: 0.38, blue: 0, brightness: 0.85, wind });
    const flames = instanced(quadGeo(0.5), fm, NF, 14);
    // tàn lửa
    const me = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const id = float(instanceIndex);
    const h = hasher(id, seed + 40);
    const life = h(1).mul(1.1).add(1.1);
    const age = fract(tU.div(life).add(h(2)));
    const up = age.mul(h(3).mul(1.5).add(2.0)).mul(size);
    const wig = vec3(sin(tU.mul(h(4).mul(4).add(3)).add(h(5).mul(TAU))), 0, cos(tU.mul(h(6).mul(4).add(3)).add(h(7).mul(TAU)))).mul(0.12 * size).mul(age);
    const start = vec3(h(8).sub(0.5), 0, h(9).sub(0.5)).mul(0.6 * size);
    me.positionNode = vec3(c.x, c.y + 0.3 * size, c.z).add(start).add(vec3(0, up, 0)).add(WIND3.mul(age.mul(age).mul(1.1 * size * wind))).add(wig);
    me.scaleNode = vec2(h(10).mul(0.025).add(0.025).mul(size));
    const vis = varying(smoothstep(0, 0.08, age).mul(pow(float(1).sub(age), 1.4)).mul(sin(tU.mul(h(11).mul(20).add(10))).mul(0.3).add(0.7)));
    const r = uv().sub(0.5).length().mul(2);
    me.colorNode = mix(c3("#ff6a1c"), c3("#ffd080"), h(12)).mul(GLOW.spark);
    me.opacityNode = exp(r.mul(r).mul(-6)).mul(vis);
    const sparks = sprites(me, embers, 15);
    // củi + than
    let wood: THREE.InstancedMesh | null = null, coals: THREE.Mesh | null = null;
    if (logs) {
      const gl = new THREE.CylinderGeometry(0.11 * size, 0.12 * size, 1.15 * size, 9).rotateZ(Math.PI / 2);
      const mw = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
      mw.colorNode = c3(shade(P.walnut, 0.7)).mul(noiseNode(positionWorld, 14).mul(0.15).add(0.9));
      // gỗ cháy: mặt dưới / gần lửa đỏ rực theo vân nhiễu, chập chờn
      const ember = smoothstep(0.1, 0.6, noiseNode(positionWorld.add(vec3(0, tU.mul(0.3), 0)), 7)).mul(smoothstep(c.y + 0.3 * size, c.y, positionWorld.y));
      mw.emissiveNode = c3("#ff5a14").mul(ember.mul(GLOW.lamp));
      wood = new THREE.InstancedMesh(gl, mw, 4);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI + 0.3;
        wood.setMatrixAt(i, new THREE.Matrix4().compose(new THREE.Vector3(c.x, c.y - 0.02 * size + (i % 2) * 0.13 * size, c.z),
          new THREE.Quaternion().setFromEuler(new THREE.Euler(0, a, (i % 2 ? 0.18 : -0.1))), new THREE.Vector3(1, 1, 1)));
      }
      wood.castShadow = true;
      wood.raycast = noRaycast;
      const mc = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
      const rr = uv().sub(0.5).length().mul(2);
      const glow = noiseNode(positionWorld.add(vec3(tU.mul(0.4), 0, 0)), 10).mul(0.5).add(0.5);
      mc.colorNode = c3("#ff4a10").mul(GLOW.lamp).mul(glow.mul(0.8).add(0.4));
      mc.opacityNode = smoothstep(1, 0.3, rr).mul(0.8);
      coals = finish(new THREE.Mesh(new THREE.CircleGeometry(0.55 * size, 24).rotateX(-Math.PI / 2), mc), 13);
      coals.position.set(c.x, c.y - 0.1 * size, c.z);
    }
    return { flames, sparks, wood, coals, lp: [c.x, c.y + 1.0 * size, c.z] as [number, number, number] };
  }, [tU, at[0], at[1], at[2], size, logs, embers, wind, seed]); // eslint-disable-line react-hooks/exhaustive-deps
  const f = flicker(t, seed);
  return (
    <>
      <primitive object={objs.flames} />
      {embers > 0 && <primitive object={objs.sparks} />}
      {objs.wood && <primitive object={objs.wood} />}
      {objs.coals && <primitive object={objs.coals} />}
      {light > 0 && (
        <pointLight position={[objs.lp[0] + 0.15 * Math.sin(t * 7.1), objs.lp[1] + 0.1 * Math.sin(t * 5.3), objs.lp[2]]} color="#ff9440"
          intensity={light * 38 * size * size * f} distance={0} decay={1.7} castShadow={shadow} shadow-mapSize={[1024, 1024]} shadow-bias={-0.002} />
      )}
    </>
  );
};

// =====================================================================================================================
// PHÉP THUẬT / ĐOM ĐÓM
// =====================================================================================================================
/** Hào quang phép thuật: sao 4 cánh + bụi sao xoắn ốc bay lên quanh một trục đứng (1 draw, cộng sáng GLOW.spark, lấp lánh),
 *  kèm đèn điểm cùng màu. at = tâm đáy (Blender x, y[, z]), radius/height = vùng xoáy, color/color2 = hai màu phép. */
export const MagicSwirl = ({ t, at, radius = 1.5, height = 5, count = 220, color = P.mustard, color2 = "#b9a4ff", swirl = 1, light = 1, size = 1, seed = 7 }: {
  t: number; at: readonly [number, number] | P3; radius?: number; height?: number; count?: number; color?: string; color2?: string;
  swirl?: number; light?: number; size?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const c = B(at[0], at[1], at[2] ?? 0);
  const mesh = useMemo(() => {
    const m = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const id = float(instanceIndex);
    const h = hasher(id, seed);
    const star = step(h(0), 0.28); // 28% sao lớn, còn lại bụi sao
    const age = fract(tU.mul(h(1).mul(0.16).add(0.16)).add(h(2)));
    const ang = h(3).mul(TAU).add(tU.mul(swirl).mul(h(4).mul(0.7).add(0.8))).add(age.mul(2.6 * swirl));
    const rr = float(radius).mul(h(5).mul(0.5).add(0.55)).mul(float(1).sub(age.mul(0.35))).add(sin(tU.mul(1.7).add(h(6).mul(TAU))).mul(0.12));
    m.positionNode = vec3(c[0], c[1], c[2]).add(vec3(cos(ang).mul(rr), age.mul(height).add(h(7).mul(0.3)), sin(ang).mul(rr)));
    m.scaleNode = vec2(mix(float(0.11), float(0.55), star).mul(h(8).mul(0.6).add(0.7)).mul(size));
    m.rotationNode = tU.mul(h(9).sub(0.5).mul(2)).add(h(10).mul(TAU));
    const tw = pow(sin(tU.mul(h(11).mul(6).add(3)).add(h(12).mul(TAU))).mul(0.5).add(0.5), 2.5).mul(0.85).add(0.15);
    const fade = smoothstep(0, 0.12, age).mul(smoothstep(1, 0.7, age));
    const vStar = varying(star), vAmt = varying(tw.mul(fade)), vH = varying(h(13));
    const p = uv().sub(0.5).mul(2);
    const r2 = p.dot(p);
    const arms = exp(abs(p.x).mul(-26)).mul(exp(abs(p.y).mul(-2.6))).add(exp(abs(p.y).mul(-26)).mul(exp(abs(p.x).mul(-2.6))));
    const starS = exp(r2.mul(-30)).add(arms.mul(0.75)).add(exp(r2.mul(-5)).mul(0.15));
    const dustS = exp(r2.mul(-9));
    const shape = mix(dustS, starS, vStar).mul(float(1).sub(smoothstep(0.85, 1, length(p))));
    const col = mix(c3(color), c3(color2), vH);
    m.colorNode = mix(col, vec3(1), exp(r2.mul(-40)).mul(0.6)).mul(GLOW.spark * 0.5);
    m.opacityNode = shape.mul(vAmt);
    return sprites(m, count, 15);
  }, [tU, c[0], c[1], c[2], radius, height, count, color, color2, swirl, size, seed]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <>
      <primitive object={mesh} />
      {light > 0 && <pointLight position={[c[0], c[1] + height * 0.45, c[2]]} color={color} intensity={light * 7 * (0.85 + 0.15 * Math.sin(t * 5.3))} distance={0} decay={2} />}
    </>
  );
};

/** Đom đóm: chấm sáng lượn chậm (tổng sin có seed) trong một vùng, nhấp nháy nhịp riêng từng con; 1 draw cộng sáng.
 *  at = tâm đáy (Blender), area = [x, y], height = [thấp, cao] bay. */
export const Fireflies = ({ t, at = [0, 0, 0], area = [10, 10], height = [0.4, 3], count = 60, color = "#dcff70", size = 0.18, seed = 9 }: {
  t: number; at?: P3; area?: readonly [number, number]; height?: readonly [number, number]; count?: number; color?: string; size?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const mesh = useMemo(() => {
    const m = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const id = float(instanceIndex);
    const h = hasher(id, seed);
    const lo = B(at[0] - area[0] / 2, at[1] + area[1] / 2, at[2] + height[0]);
    const base = vec3(lo[0], lo[1], lo[2]).add(vec3(h(1).mul(area[0]), h(2).mul(height[1] - height[0]), h(3).mul(area[1])));
    const f = (k: number) => h(k).mul(0.4).add(0.25);
    const ph = (k: number) => h(k).mul(TAU);
    const wander = vec3(
      sin(tU.mul(f(4)).add(ph(5))).mul(0.9).add(sin(tU.mul(f(6).mul(2.3)).add(ph(7))).mul(0.3)),
      sin(tU.mul(f(8)).add(ph(9))).mul(0.35),
      cos(tU.mul(f(10)).add(ph(11))).mul(0.9).add(sin(tU.mul(f(12).mul(2.1)).add(ph(13))).mul(0.3)),
    );
    m.positionNode = base.add(wander).add(WIND3.mul(windNode(tU, base, 0.15)));
    m.scaleNode = vec2(float(size).mul(h(14).mul(0.5).add(0.75)));
    const blink = pow(max(sin(tU.mul(h(15).mul(1.6).add(1.2)).add(ph(16))), 0), 3).mul(0.9).add(0.1);
    const vb = varying(blink);
    const r2 = uv().sub(0.5).mul(2).dot(uv().sub(0.5).mul(2));
    m.colorNode = mix(c3(color), c3("#fff6b0"), exp(r2.mul(-60))).mul(GLOW.hot * 0.7);
    m.opacityNode = exp(r2.mul(-55)).add(exp(r2.mul(-7)).mul(0.3)).mul(vb);
    return sprites(m, count, 15);
  }, [tU, at[0], at[1], at[2], area[0], area[1], height[0], height[1], count, color, size, seed]); // eslint-disable-line react-hooks/exhaustive-deps
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// MÀN HÌNH PHÁT SÁNG
// =====================================================================================================================
const SCREEN_SETS = [
  [P.sky, P.teal, P.mustard], [P.berry, P.navy, P.cream], [P.sage, P.sky, P.terracotta], [P.mustard, P.terracotta, P.cream], [P.navy, P.teal, P.lamp],
] as const;
/** Trạng thái nội dung màn hình lúc t (JS, tất định): bộ 3 màu của "cảnh" hiện tại (đổi mỗi cut giây) + chớp lúc cắt cảnh. */
const screenState = (t: number, seed: number, cut: number) => {
  const off = hash1(seed) * 0.999;
  const k = Math.floor(t / cut + off);
  const since = t - (k - off) * cut;
  const set = pick(seed * 131 + k, SCREEN_SETS);
  return { set, flash: Math.exp(-since * 5) * 0.35 };
};

/** Màn hình TV / điện thoại đang chiếu: nội dung hoạt hình thủ tục (cảnh đổi mỗi cut giây, hình tròn nhảy, cuộn thẻ),
 *  phát sáng GLOW.soft, + đèn spot hắt màu nội dung lên mặt người xem (màu/cường độ đổi theo cảnh). at = tâm màn (Blender),
 *  rotz = độ như actor (0: màn quay về −y), size = [rộng, cao]; bezel = viền máy (thêm 1 draw). */
export const ScreenGlow = ({ t, at, rotz = 0, kind = "tv", size, intensity = 1, light = 1, cut = 2.4, bezel = true, seed = 1 }: {
  t: number; at: P3; rotz?: number; kind?: "tv" | "phone"; size?: readonly [number, number]; intensity?: number; light?: number; cut?: number;
  bezel?: boolean; seed?: number;
}) => {
  const tU = useTime(t);
  const sz = size ?? (kind === "tv" ? [3.2, 1.8] : [0.34, 0.68]);
  const st = screenState(t, seed, cut);
  const U: N = useMemo(() => ({ a: uniform(new THREE.Color()), b: uniform(new THREE.Color()), c: uniform(new THREE.Color()), flash: uniform(0) }), []);
  U.a.value.set(st.set[0]);
  U.b.value.set(st.set[1]);
  U.c.value.set(st.set[2]);
  U.flash.value = st.flash;
  const mat = useMemo(() => {
    const m = new THREE.MeshBasicNodeMaterial();
    const A = sz[0] / sz[1];
    const p = vec2(uv().x.mul(A), uv().y);
    const disc = (cx: N, cy: N, r: number) => smoothstep(r, r * 0.92, length(p.sub(vec2(cx, cy))));
    let col: N;
    if (kind === "tv") {
      const bg = mix(vec3(U.a), vec3(U.b), smoothstep(0, 1, uv().y.add(sin(tU.mul(0.7)).mul(0.15))));
      const ground = smoothstep(0.31, 0.29, uv().y);
      col = mix(bg, vec3(U.b).mul(0.6), ground);
      const hop = abs(sin(tU.mul(3.1)));
      col = mix(col, vec3(U.c), disc(float(A * 0.35).add(sin(tU.mul(0.9)).mul(A * 0.15)), hop.mul(0.18).add(0.42), 0.12));
      col = mix(col, vec3(U.c).mul(0.7).add(0.25), disc(fract(tU.mul(0.13)).mul(A * 1.3).sub(0.15), float(0.38), 0.07));
      col = col.mul(float(1).sub(sin(uv().y.mul(540)).mul(0.03))); // vân quét rất nhẹ
    } else {
      const sc = uv().y.add(tU.mul(0.22));
      const row = floor(sc.mul(3.2));
      const cy = fract(sc.mul(3.2));
      const card = smoothstep(0.08, 0.1, uv().x).mul(smoothstep(0.92, 0.9, uv().x)).mul(smoothstep(0.06, 0.1, cy)).mul(smoothstep(0.94, 0.9, cy));
      const img = step(0.42, cy).mul(card);
      const cc = mix(vec3(U.b), vec3(U.c), step(0.5, hash(row.add(seed * 3.1))));
      col = mix(vec3(U.a).mul(0.25), c3(P.cream), card);
      col = mix(col, cc, img);
      col = mix(col, vec3(0.08), smoothstep(0.955, 0.96, uv().y)); // thanh trạng thái
    }
    const edge = smoothstep(0, 0.03, uv().x).mul(smoothstep(1, 0.97, uv().x)).mul(smoothstep(0, 0.04, uv().y)).mul(smoothstep(1, 0.96, uv().y));
    m.colorNode = col.mul(edge.mul(0.15).add(0.85)).mul(U.flash.add(1)).mul(GLOW.soft * 1.6 * intensity);
    return m;
  }, [tU, U, kind, sz[0], sz[1], intensity, seed]); // eslint-disable-line react-hooks/exhaustive-deps
  const spot = useMemo(() => {
    const s = new THREE.SpotLight("#ffffff", 0, 0, 0.9, 1, 1);
    s.position.set(0, 0, 0.12);
    s.target.position.set(0, -0.2, 3);
    return s;
  }, []);
  const mean = new THREE.Color(st.set[0]).multiplyScalar(0.45).add(new THREE.Color(st.set[1]).multiplyScalar(0.35)).add(new THREE.Color(st.set[2]).multiplyScalar(0.2));
  spot.color.copy(mean).lerp(new THREE.Color("#ffffff"), 0.25);
  spot.intensity = light * intensity * (kind === "tv" ? 45 : 3) * (1 + st.flash);
  const geo = useMemo(() => new THREE.PlaneGeometry(sz[0], sz[1]), [sz[0], sz[1]]); // eslint-disable-line react-hooks/exhaustive-deps
  const bz = kind === "tv" ? 0.12 : 0.04;
  return (
    <group position={B(...at)} rotation={[0, R(rotz), 0]}>
      <mesh geometry={geo} material={mat} position={[0, 0, 0.002]} raycast={noRaycast} />
      {bezel && <RoundedBox size={[sz[0] + bz, sz[1] + bz * (kind === "tv" ? 1 : 1.6), kind === "tv" ? 0.14 : 0.05]} pos={[0, 0, kind === "tv" ? -0.07 : -0.025]} bevel={kind === "tv" ? 0.04 : 0.02} kind="varnish" color={P.ink} />}
      {light > 0 && <primitive object={spot} />}
      {light > 0 && <primitive object={spot.target} />}
    </group>
  );
};

// =====================================================================================================================
// BÓNG MÂY
// =====================================================================================================================
/** Bóng mây trôi trên mặt đất ngoài trời: một tấm vô hình trên cao chỉ ghi vào shadow map của nắng (maskShadowNode theo
 *  fbm trôi theo gió chung; mép mềm bằng dither để PCF làm mịn) → bóng phủ đúng lên đất, cỏ, nhân vật. Cần đèn mặt trời
 *  castShadow có vùng bóng bao khu vực. coverage 0…1 = tỉ lệ mây, scale = cỡ đám mây, strength = độ đậm. 1 draw (pass bóng). */
export const CloudShadows = ({ t, at = [0, 0], area = [60, 60], height = 9, coverage = 0.45, scale = 1, speed = 1, strength = 0.85, softness = 0.12 }: {
  t: number; at?: readonly [number, number]; area?: readonly [number, number]; height?: number; coverage?: number; scale?: number; speed?: number;
  strength?: number; softness?: number;
}) => {
  const tU = useTime(t);
  const mesh = useMemo(() => {
    const m = new THREE.MeshBasicNodeMaterial({ colorWrite: false, depthWrite: false, side: THREE.FrontSide });
    m.shadowSide = THREE.FrontSide;
    const pw = positionWorld.sub(WIND3.mul(tU.mul(1.8 * speed)));
    const n = fbmNode(vec3(pw.x, tU.mul(0.05), pw.z), 0.16 / scale, 4).mul(0.5).add(0.5);
    const thr = 1 - coverage * 0.6 - 0.2;
    const s = smoothstep(thr - softness, thr + softness, n).mul(strength);
    const cell = floor(positionWorld.xz.mul(60));
    const dither = hash(cell.x.add(cell.y.mul(1931.7)));
    m.maskShadowNode = s.greaterThan(dither);
    const g = new THREE.PlaneGeometry(area[0], area[1]).rotateX(-Math.PI / 2);
    const me = finish(new THREE.Mesh(g, m), 0);
    me.castShadow = true;
    me.position.set(...B(at[0], at[1], height));
    return me;
  }, [tU, at[0], at[1], area[0], area[1], height, coverage, scale, speed, strength, softness]); // eslint-disable-line react-hooks/exhaustive-deps
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// KHÓI
// =====================================================================================================================
/** Khói (ống khói, bếp): các cụm khói sprite instanced bốc lên, nở to, uốn theo gió chung (bậc 2 theo độ cao), vân nhiễu
 *  trong từng cụm, tan dần; 1 draw. at = miệng khói (Blender), height/width = cỡ cột khói, color/opacity tuỳ chỉnh. */
export const Smoke = ({ t, at, height = 5, width = 1, count = 28, color = "#bdb7ae", opacity = 0.5, wind = 1, rise = 1, seed = 11 }: {
  t: number; at: P3; height?: number; width?: number; count?: number; color?: string; opacity?: number; wind?: number; rise?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const mesh = useMemo(() => {
    const m = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false });
    const id = float(instanceIndex);
    const h = hasher(id, seed);
    const base = vec3(...B(...at));
    const life = height / (1.15 * rise);
    const age = fract(tU.div(life).mul(h(1).mul(0.2).add(0.9)).add(h(2)));
    const gust = windGustNode(tU, base);
    const bend = WIND3.mul(age.mul(age).mul(height * 0.75 * wind).mul(gust.add(0.5)));
    const wob = vec3(sin(tU.mul(0.9).add(h(3).mul(TAU)).add(age.mul(4))), 0, cos(tU.mul(0.7).add(h(4).mul(TAU)).add(age.mul(3)))).mul(0.25 * width).mul(age);
    const jit = vec3(h(5).sub(0.5), 0, h(6).sub(0.5)).mul(0.15 * width);
    m.positionNode = base.add(jit).add(vec3(0, age.mul(height), 0)).add(bend).add(wob);
    m.scaleNode = vec2(age.mul(1.5).add(0.35).mul(h(7).mul(0.4).add(0.8)).mul(width));
    m.rotationNode = h(8).mul(TAU).add(tU.mul(h(9).sub(0.5).mul(0.6)));
    const vAge = varying(age), vA = varying(smoothstep(0, 0.08, age).mul(pow(float(1).sub(age), 1.6))), vH = varying(h(10));
    const r = uv().sub(0.5).length().mul(2);
    const n = noiseNode(vec3(uv().x.mul(2.2).add(vH.mul(10)), uv().y.mul(2.2), tU.mul(0.15).add(vAge.mul(1.5))), 1.6);
    const puff = smoothstep(1, 0.15, r.add(n.mul(0.35)));
    m.colorNode = mix(c3(color, 0.78), c3(color, 1.06), uv().y).mul(mix(float(1), float(1.1), vAge));
    m.opacityNode = puff.mul(vA).mul(opacity);
    return sprites(m, count, 13);
  }, [tU, at[0], at[1], at[2], height, width, count, color, opacity, wind, rise, seed]); // eslint-disable-line react-hooks/exhaustive-deps
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// MƯA TRÊN KÍNH
// =====================================================================================================================
/** Một lớp giọt chảy: mỗi cột một giọt trượt xuống kiểu "dừng – trượt", lắc ngang, để lại vệt + hạt đọng phía trên. */
const runLayer = (p: N, tU: N, cols: number, sp: number, seed: number) => {
  const cx = floor(p.x.mul(cols));
  const hc = (k: number) => hash(cx.add(seed * 17.1 + k * 31.7));
  const lx = fract(p.x.mul(cols)).sub(0.5);
  const g = fract(tU.mul(hc(1).mul(sp).add(sp * 0.5)).add(hc(2)));
  const k = TAU * 3;
  const yh = float(1.15).sub(g.sub(sin(g.mul(k)).div(k)).mul(1.4)); // đạo hàm ≥ 0 → không bao giờ chảy ngược
  const wx = sin(p.y.mul(23).add(hc(3).mul(TAU))).mul(0.07).add(sin(p.y.mul(7).add(hc(4).mul(9))).mul(0.06)).add(hc(5).sub(0.5).mul(0.4));
  const dx = lx.sub(wx);
  const dy = p.y.sub(yh).mul(cols);
  const live = step(0.25, hc(6));
  const head = smoothstep(0.24, 0.17, length(vec2(dx, dy.mul(0.78)))).mul(live);
  const above = step(0, dy).mul(smoothstep(3.2, 0, dy)).mul(live);
  const beads = smoothstep(0.1, 0.05, length(vec2(dx, fract(dy.mul(1.6)).sub(0.5).mul(0.55)))).mul(above).mul(step(0.5, hash(floor(dy.mul(1.6)).add(cx.mul(7.7)))));
  const trail = smoothstep(0.05, 0.0, abs(dx)).mul(above).mul(0.35);
  const nrm = vec2(dx, dy.mul(0.78)).div(0.24).mul(head);
  return { m: max(max(head, beads), trail), clear: smoothstep(0.3, 0.1, abs(dx)).mul(above.add(head).min(1)), n: nrm };
};

/** Mưa trên kính cửa sổ (rẻ, chỉ fragment): giọt đọng lớn nhỏ hiện/tan chậm + giọt chảy dừng-trượt có vệt, khúc xạ ảnh
 *  phía sau kính (viewportSharedTexture), viền tối + chấm loá; mist = lớp hơi mờ trên kính. window mặc định = cửa
 *  phòng khách cine; inset = bề rộng khung. 1 draw. */
export const WindowRain = ({ t, window: win = CINE_LIVING.window, inset = 0.16, density = 1, speed = 1, mist = 0.06, seed = 13 }: {
  t: number; window?: Win; inset?: number; density?: number; speed?: number; mist?: number; seed?: number;
}) => {
  const tU = useTime(t);
  const w = win.y1 - win.y0 - inset * 2, hgt = win.z1 - win.z0 - inset * 2;
  const mesh = useMemo(() => {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
    const A = w / hgt;
    const p = vec2(uv().x.mul(A), uv().y);
    // giọt đọng
    const G = 15 * density;
    const cell = floor(p.mul(G));
    const f = fract(p.mul(G)).sub(0.5);
    const hc = (k: number) => hash(cell.x.add(cell.y.mul(157.3)).add(seed * 7.7 + k * 13.1));
    const off = vec2(hc(1), hc(2)).sub(0.5).mul(0.5);
    const life = fract(tU.mul(0.1).add(hc(3)));
    const rr = hc(4).mul(0.16).add(0.1).mul(smoothstep(0, 0.25, life)).mul(smoothstep(1, 0.8, life));
    const dv = f.sub(off);
    const stat = smoothstep(rr, rr.mul(0.55), length(dv)).mul(step(0.4, hc(5)));
    const nS = dv.div(max(rr, 0.001)).mul(stat);
    const L1 = runLayer(p, tU, 5, 0.16 * speed, seed);
    const L2 = runLayer(p.add(vec2(0.37, 0)), tU, 3.3, 0.11 * speed, seed + 5);
    const keep = float(1).sub(max(L1.clear, L2.clear));
    const mask = max(max(stat.mul(keep), L1.m), L2.m);
    const n = nS.mul(keep).add(L1.n).add(L2.n);
    // giọt = thấu kính nhỏ: ảnh phía sau lệch + lật nhẹ, sáng hơn một chút; viền tối, chấm loá trên-trái
    const bg = viewportSharedTexture(screenUV.sub(n.mul(0.035))).rgb;
    const rim = smoothstep(0.55, 1.0, length(n));
    const hl = smoothstep(0.35, 0.05, length(n.sub(vec2(-0.35, 0.4))));
    const col = bg.mul(1.08).mul(float(1).sub(rim.mul(0.45))).add(hl.mul(0.5));
    m.colorNode = mix(c3("#c9d6e4", 0.9), col, step(0.02, mask));
    m.opacityNode = max(mask, float(mist));
    const me = finish(new THREE.Mesh(new THREE.PlaneGeometry(w, hgt), m), 9);
    return me;
  }, [tU, w, hgt, density, speed, mist, seed]);
  return <primitive object={mesh} position={B(win.x - 0.17, (win.y0 + win.y1) / 2, (win.z0 + win.z1) / 2)} rotation={[0, Math.PI / 2, 0]} />;
};

// =====================================================================================================================
// PHÁO GIẤY
// =====================================================================================================================
const CONFETTI_COLORS = [shade(P.terracotta, 1.1, 1.3), shade(P.mustard, 1.1, 1.3), shade(P.teal, 1.2, 1.3), shade(P.berry, 1.3, 1.3)] as const;

/** Pháo giấy: mảnh giấy instanced lật nhanh, lấp loá (kim loại nhẹ). Mặc định rơi đều từ trên vùng area; burst = giây bắn
 *  — mảnh phụt lên từ at (cản không khí tuyến tính, nghiệm đóng), lượn rơi, nằm phẳng khi chạm đất. 1 draw (+ bóng). */
export const CineConfetti = ({ t, at = [0, 0, 0], area = [8, 8], top = 7, count = 400, burst, power = 1, size = 1, wind = 1, colors, seed = 17 }: {
  t: number; at?: P3; area?: readonly [number, number]; top?: number; count?: number; burst?: number; power?: number; size?: number; wind?: number;
  colors?: readonly string[]; seed?: number;
}) => {
  const tU = useTime(t);
  const box = useMemo(() => boxOf(at, area, top), [at[0], at[1], at[2], area[0], area[1], top]); // eslint-disable-line react-hooks/exhaustive-deps
  const cols = (colors ?? CONFETTI_COLORS).join();
  const mesh = useMemo(() => {
    const m = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 0.4, metalness: 0.2 });
    const id = float(instanceIndex);
    const h = hasher(id, seed);
    const pg = positionGeometry.mul(vec3(0.1, 0.16, 1).mul(size * (1 + 0)));
    const ax = tU.mul(h(1).mul(6).add(4)).add(h(2).mul(TAU));
    const ay = tU.mul(h(3).sub(0.5).mul(6)).add(h(4).mul(TAU));
    const tumble = (v: N) => rx(ry(v, ay), ax);
    const nA = attribute("normal", "vec3");
    let pos: N, nrm: N, s: N = float(1);
    if (burst === undefined) {
      const sp = h(5).mul(0.5).add(0.9);
      const yf = fract(h(6).sub(tU.mul(sp).div(top)));
      const flut = vec3(sin(tU.mul(h(7).add(1.5)).add(h(8).mul(TAU))), 0, cos(tU.mul(h(9).add(1.3)).add(h(10).mul(TAU)))).mul(0.35);
      const drift = WIND3.mul(tU.mul(0.5 * wind)).add(flut);
      const w = wrapBox(box, vec3(h(11), yf, h(12)).add(toQ(box, vec3(drift.x, 0, drift.z))));
      s = w.fade.mul(smoothstep(0, 0.03, yf)).mul(smoothstep(1, 0.95, yf));
      pos = w.p.add(tumble(pg.mul(s)));
      nrm = tumble(nA);
    } else {
      const tau = max(tU.sub(burst), 0);
      s = step(burst, tU);
      const dir = normalize(vec3(h(5).sub(0.5).mul(1.3), 1, h(6).sub(0.5).mul(1.3)));
      const v0 = dir.mul(h(7).mul(5).add(7).mul(power));
      const k = 1.8, vt = 1.4;
      const E = float(1).sub(exp(tau.mul(-k))).div(k);
      const flut = vec3(sin(tU.mul(h(8).add(1.5)).add(h(9).mul(TAU))), 0, cos(tU.mul(h(10).add(1.3)).add(h(11).mul(TAU)))).mul(0.4).mul(smoothstep(0.6, 1.6, tau));
      const o = vec3(...B(...at));
      const raw = o.add(v0.mul(E)).add(vec3(0, tau.sub(E).mul(-vt), 0)).add(WIND3.mul(tau.sub(E).mul(0.5 * wind))).add(flut);
      const gy = at[2] + 0.012;
      const landed = step(raw.y, gy);
      const ctr = vec3(raw.x, max(raw.y, gy), raw.z);
      const yaw = h(12).mul(TAU);
      const flat = ry(vec3(pg.x, 0, pg.y.negate()), yaw);
      pos = ctr.add(mix(tumble(pg), flat, landed).mul(s));
      nrm = mix(tumble(nA), vec3(0, 1, 0), landed);
    }
    m.positionNode = pos;
    m.normalNode = transformNormalToView(varying(nrm)).mul(faceDirection);
    const col = varying(pick4(h(13), cols.split(",")));
    m.colorNode = col;
    m.emissiveNode = col.mul(0.12);
    const me = instanced(quadGeo(), m, count, 0);
    me.castShadow = true;
    return me;
  }, [tU, box, count, burst, power, size, wind, cols, seed, top, at[0], at[1], at[2]]); // eslint-disable-line react-hooks/exhaustive-deps
  return <primitive object={mesh} />;
};

/** Chi phí ước tính của từng hiệu ứng fx2 (draw call màn chính; hạt = instance; ghi chú overdraw). */
export const FX2_COST = {
  Rain: "2 draw (+1 nếu wet): count vệt (mặc định 3500 × 2 tam giác) + ripples gợn (700 quad)",
  Snow: "1 draw (+1 nếu cover): count sprite (2600)",
  FallingLeaves: "1 draw + 1 shadow: count lá × 64 tam giác (160 → 10k tam giác)",
  Candles: "2 draw (thân + lửa, mọi cây nến) + 1 pointLight",
  Fire: "2 draw (lửa 7 tấm + tàn lửa) + 2 nếu logs, 1 pointLight (bóng tuỳ chọn)",
  MagicSwirl: "1 draw: count sprite cộng sáng + 1 pointLight",
  Fireflies: "1 draw: count sprite",
  ScreenGlow: "1 draw (+1 viền) + 1 spotLight",
  CloudShadows: "0 draw màn chính, 1 draw trong pass bóng",
  Smoke: "1 draw: count sprite lớn (overdraw cao nhất — giữ count ≤ 40)",
  WindowRain: "1 draw full-quad trên kính + 1 bản sao viewport (viewportSharedTexture)",
  CineConfetti: "1 draw + 1 shadow: count quad",
} as const;
