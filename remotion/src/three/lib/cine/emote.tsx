// Ký hiệu cảm xúc kiểu hoạt hình quanh đầu nhân vật (KHÔNG chữ/câu): "?", "!", "!!", "!?", giọt mồ hôi bay, dấu gân
// giận, lấp lánh, tim, vòng xoáy chóng mặt, vạch u ám, nốt nhạc, "zzz" (chỉ là ký hiệu ngủ).
// Hình: khối nhựa bóng tròn (ống + cầu + hình đùn vát cạnh), viền tối bằng vỏ lộn ngược (inverted hull), quầng sáng
// cộng mềm phía sau. Bật ra có nén/giãn + vượt đích, nhấp nhô, lắc, thu nhỏ khi tắt — mọi thứ là hàm THUẦN của t.
// Đặt theo trục camera (billboard): luôn quay về camera, lệch lên trên / sang hai bên đầu, đẩy về phía camera → không
// che mặt, không bị đầu che. Toạ độ "at" theo Blender (x phải, y sâu, z lên) như các file cine khác. Code tự viết.
import { useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three/webgpu";
import { clamp, color, float, length, mrt, uv, vec4 } from "three/tsl";
import { mergeGeometries, mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, R as deg, type V3 } from "../kit";
import { HEIGHT } from "../actor";
import { perform, type Act } from "../motion";
import type { Look, Pose } from "../Roblox";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;
type G = THREE.BufferGeometry;
type P2 = [number, number];

// =====================================================================================================================
// 1. HÌNH KÝ HIỆU (đơn vị ký hiệu: cao ~1, tâm ở gốc, mặt nhìn +z)
// =====================================================================================================================
const ball = (x: number, y: number, r: number, sx = 1, sy = 1, rot = 0): G => {
  const g = new THREE.SphereGeometry(r, 22, 14);
  g.scale(sx, sy, 1);
  g.rotateZ(rot);
  g.translate(x, y, 0);
  return g;
};
/** Ống tròn qua các điểm (đường cong mượt) + đầu tròn hai đầu. */
const tube = (pts: P2[], r: number): G[] => {
  const c = new THREE.CatmullRomCurve3(pts.map(([x, y]) => new THREE.Vector3(x, y, 0)), false, "centripetal");
  const n = pts.length;
  return [new THREE.TubeGeometry(c, Math.max(12, n * 8), r, 14, false), ball(...pts[0], r), ball(...pts[n - 1], r)];
};
/** Hình phẳng đùn dày, vát tròn cạnh (bóng như kẹo). */
const slab = (s: THREE.Shape, depth = 0.07, bevel = 0.05): G => {
  const g = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel * 0.75, bevelSegments: 4, curveSegments: 16 });
  g.translate(0, 0, -depth / 2);
  return g;
};

const qMark = (): G[] => {
  const arc: P2[] = [];
  for (let i = 0; i <= 10; i++) {
    const a = deg(160 - i * 21);
    arc.push([0.2 * Math.cos(a), 0.2 + 0.2 * Math.sin(a)]);
  }
  arc.push([0.03, -0.035], [0, -0.15]);
  return [...tube(arc, 0.085), ball(0, -0.385, 0.095)];
};
const bang = (): G[] => {
  // cọc thuôn (to trên, nhỏ dưới) tiện tròn + chấm
  const pr: THREE.Vector2[] = [];
  for (let i = 0; i <= 6; i++) {
    const a = deg(-90 + i * 15);
    pr.push(new THREE.Vector2(Math.max(1e-4, 0.062 * Math.cos(a)), -0.12 + 0.062 * Math.sin(a)));
  }
  for (let i = 0; i <= 8; i++) {
    const a = deg(i * 11.25);
    pr.push(new THREE.Vector2(Math.max(1e-4, 0.115 * Math.cos(a)), 0.37 + 0.115 * Math.sin(a)));
  }
  return [new THREE.LatheGeometry(pr, 22), ball(0, -0.38, 0.1)];
};
const anger = (): G[] => {
  // 4 cung cong quay vào tâm (dấu gân nổi)
  const out: G[] = [];
  for (const [sx, sy] of [[1, 1], [-1, 1], [-1, -1], [1, -1]] as P2[]) {
    const cx = sx * 0.36, cy = sy * 0.36, base = Math.atan2(-sy, -sx);
    const pts: P2[] = [];
    for (let k = 0; k <= 6; k++) {
      const a = base - 0.95 + (k * 1.9) / 6;
      pts.push([cx + 0.26 * Math.cos(a), cy + 0.26 * Math.sin(a)]);
    }
    out.push(...tube(pts, 0.072));
  }
  return out;
};
const sparkle = (): G[] => {
  const T: P2[] = [[0, 0.5], [0.5, 0], [0, -0.5], [-0.5, 0]];
  const s = new THREE.Shape();
  s.moveTo(...T[0]);
  for (let i = 0; i < 4; i++) {
    const a = T[i], b = T[(i + 1) % 4];
    s.quadraticCurveTo((a[0] + b[0]) * 0.1, (a[1] + b[1]) * 0.1, b[0], b[1]);
  }
  return [slab(s, 0.06, 0.05)];
};
const heart = (): G[] => {
  const s = new THREE.Shape();
  s.moveTo(0, -0.42);
  s.bezierCurveTo(-0.15, -0.27, -0.48, -0.08, -0.46, 0.16);
  s.bezierCurveTo(-0.44, 0.4, -0.15, 0.47, 0, 0.27);
  s.bezierCurveTo(0.15, 0.47, 0.44, 0.4, 0.46, 0.16);
  s.bezierCurveTo(0.48, -0.08, 0.15, -0.27, 0, -0.42);
  return [slab(s, 0.08, 0.06)];
};
const drop = (): G[] => {
  // giọt nước: nhọn ở +y, bầu tròn dưới
  const pts: THREE.Vector2[] = [];
  for (let i = 0; i < 48; i++) {
    const th = (i / 48) * Math.PI * 2;
    pts.push(new THREE.Vector2(0.36 * Math.sin(th) * Math.pow(Math.abs(Math.sin(th / 2)), 1.4), 0.48 * Math.cos(th) - 0.04));
  }
  return [slab(new THREE.Shape(pts), 0.1, 0.07)];
};
const spiral = (): G[] => {
  const pts: P2[] = [];
  for (let th = 0.7; th <= Math.PI * 3.4; th += 0.22) {
    const r = 0.02 + 0.036 * th;
    pts.push([r * Math.cos(th), r * Math.sin(th)]);
  }
  return tube(pts, 0.05);
};
const gloomLine = (): G[] => {
  const pts: P2[] = [];
  for (let y = 0.5; y >= -0.5 - 1e-6; y -= 0.1) pts.push([0.06 * Math.sin(y * 9), y]);
  return tube(pts, 0.05);
};
const note = (): G[] => [
  ball(-0.12, -0.35, 0.15, 1.3, 0.92, -0.45),
  ...tube([[0.065, -0.33], [0.065, 0.45]], 0.05),
  ...tube([[0.065, 0.45], [0.17, 0.34], [0.25, 0.2], [0.22, 0.03]], 0.05),
];
const zee = (): G[] => [
  ...tube([[-0.27, 0.3], [0.27, 0.3]], 0.075),
  ...tube([[0.27, 0.3], [-0.27, -0.3]], 0.075),
  ...tube([[-0.27, -0.3], [0.27, -0.3]], 0.075),
];

const BUILD = { q: qMark, bang, anger, sparkle, heart, drop, spiral, gloom: gloomLine, note, z: zee } as const;
type GlyphKey = keyof typeof BUILD;

/** Chuẩn hoá để gộp: không chỉ mục, chỉ position/normal/uv. */
const prep = (g: G) => {
  const n = g.index ? g.toNonIndexed() : g;
  for (const k of Object.keys(n.attributes)) if (k !== "position" && k !== "normal" && k !== "uv") n.deleteAttribute(k);
  return n;
};
/** Vỏ viền: gộp đỉnh trùng → pháp tuyến mượt → đẩy ra o (vẽ mặt sau = viền đều mọi hướng nhìn). */
const hullOf = (g: G, o: number) => {
  const h = g.clone();
  h.deleteAttribute("normal");
  h.deleteAttribute("uv");
  const m = mergeVertices(h, 1e-4);
  m.computeVertexNormals();
  const p = m.attributes.position, n = m.attributes.normal;
  for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) + n.getX(i) * o, p.getY(i) + n.getY(i) * o, p.getZ(i) + n.getZ(i) * o);
  m.computeVertexNormals();
  return m;
};
const glyphCache = new Map<GlyphKey, { body: G; hull: G }>();
const glyph = (k: GlyphKey) => {
  let e = glyphCache.get(k);
  if (!e) {
    const body = mergeGeometries(BUILD[k]().map(prep), false)!;
    e = { body, hull: hullOf(body, 0.04) };
    glyphCache.set(k, e);
  }
  return e;
};

// =====================================================================================================================
// 2. VẬT LIỆU
// =====================================================================================================================
const bodyMats = new Map<string, THREE.Material>();
/** Nhựa bóng có lớp phủ trong + tự phát sáng nhẹ (giữ sáng cả khi đứng trong bóng). */
const bodyMat = (c: string) => {
  let m = bodyMats.get(c);
  if (!m) {
    const pm = new THREE.MeshPhysicalNodeMaterial({ color: c, roughness: 0.3, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.12, emissive: c, emissiveIntensity: 0.32 });
    m = pm;
    bodyMats.set(c, m);
  }
  return m;
};
const hullMats = new Map<string, THREE.Material>();
const hullMat = (c: string) => {
  let m = hullMats.get(c);
  if (!m) {
    m = new THREE.MeshBasicNodeMaterial({ color: c, side: THREE.BackSide });
    hullMats.set(c, m);
  }
  return m;
};
// Quầng sáng cộng: không ghi đè MRT "normal" của pass cine (SSAO đọc normal → tấm trong suốt sẽ in vệt AO). Cùng
// cách với hiệu ứng ánh sáng trong fx.tsx: chế độ blend của kênh normal theo vật liệu, vật liệu này ghi alpha 0.
const HALO_MRT = mrt({ normal: vec4(0) });
const keepNormals = (m: THREE.NodeMaterial) => {
  const base = m.setup.bind(m);
  (m as unknown as { setup: (b: N) => unknown }).setup = (b: N) => {
    const pm = b.renderer.getMRT();
    const has = !!pm && pm.has("normal");
    if (has && pm.getBlendMode("normal").blending !== THREE.MaterialBlending) pm.setBlendMode("normal", new THREE.BlendMode(THREE.MaterialBlending));
    m.mrtNode = has ? HALO_MRT : null;
    return base(b);
  };
};
const haloMats = new Map<string, THREE.Material>();
const haloMat = (c: string) => {
  let m = haloMats.get(c);
  if (!m) {
    const hm = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const a = clamp(float(1).sub(length(uv().sub(0.5)).mul(2)), 0, 1);
    hm.colorNode = color(new THREE.Color(c).lerp(new THREE.Color("#ffffff"), 0.45));
    hm.opacityNode = a.mul(a).mul(0.5);
    keepNormals(hm);
    m = hm;
    haloMats.set(c, m);
  }
  return m;
};
const PLANE = new THREE.PlaneGeometry(1, 1);
const noRaycast = () => {};

// =====================================================================================================================
// 3. DIỄN HOẠT (thuần theo t) — đơn vị theo bán kính đầu R, trục: x = phải màn hình, y = lên màn hình, d = về camera
// =====================================================================================================================
/** Các loại ký hiệu cảm xúc. */
export type EmoteKind = "?" | "!" | "!!" | "!?" | "sweat" | "anger" | "sparkle" | "heart" | "dizzy" | "gloom" | "note" | "zzz";
/** Danh sách mọi loại ký hiệu (để thử / chọn ngẫu nhiên). */
export const EMOTE_KINDS: EmoteKind[] = ["?", "!", "!!", "!?", "sweat", "anger", "sparkle", "heart", "dizzy", "gloom", "note", "zzz"];

type Inst = { g: GlyphKey; c: string; x: number; y: number; d: number; rot: number; s: number; q: number; halo: number };
const COL = { q: "#5fe3ff", bang: "#ffd21f", sweat: "#7fd8ff", anger: "#ff3b30", spark: ["#fff07a", "#ffffff", "#9ff6ff"], heart: "#ff4f8b", dizzy: "#ffe14a", gloom: "#6c5cc4", note: ["#ff9f1a", "#a77bff", "#4fd2ff"], z: "#a8e2ff" };
const fract = (x: number) => x - Math.floor(x);
const hs = (n: number) => fract(Math.sin(n * 127.1 + 311.7) * 43758.5453);

/** Bật vào (nén/giãn, vượt đích) và thu nhỏ khi tắt; s = 0 ngoài [a, b]. */
const env = (t: number, a: number, b: number) => {
  const u = t - a;
  if (u < 0 || t > b) return { s: 0, q: 0 };
  let s = 1 - Math.exp(-7 * u) * Math.cos(13 * u);
  const q = 0.28 * Math.exp(-6 * u) * Math.sin(15 * u);
  const v = b - t;
  if (v < 0.28) {
    const k = v / 0.28;
    s *= k * (1 + 0.8 * (1 - k));
  }
  return { s: Math.max(0, s), q };
};
/** Vòng đời một hạt lặp (w ∈ [0,1)): nảy vào nhanh, giữ, thu nhỏ. */
const life = (w: number) => (w < 0.16 ? Math.sin((w / 0.16) * deg(115)) / Math.sin(deg(115)) * (w / 0.16 < 0.8 ? 1 : 1) : w > 0.72 ? Math.max(0, 1 - (w - 0.72) / 0.28) : 1);
/** Tắt dần cho nhóm hạt lặp gần lúc to. */
const outK = (t: number, b: number) => Math.max(0, Math.min(1, (b - t) / 0.28));

/** Bán kính đầu quy đổi tối thiểu, theo phần nửa chiều cao khung (cảnh rộng vẫn đọc được ở cỡ Shorts). */
const MIN_FRAC = 0.1;
/** Chỗ đặt ký hiệu nổi (?, !) theo side: 0 = trên đỉnh, ±1 = chéo trên trái/phải. */
const SPOT = (side: number): P2 => (side === 0 ? [0, 1.8] : [side * 1.6, 1.1]);
const EXTRA: [number, number, number][] = [[0, 0, 1], [-0.62, -0.25, 0.68], [0.62, -0.15, 0.64], [0.22, 0.6, 0.55], [-0.4, 0.55, 0.5]];

const layout = (kind: EmoteKind, t: number, from: number, to: number, count: number | undefined, side: number, off: P2, seed: number): Inst[] => {
  const out: Inst[] = [];
  const ph = seed * 1.913;
  const u = t - from;
  if (u < 0 || t > to) return out;
  const push = (i: Inst) => out.push({ ...i, x: i.x + off[0], y: i.y + off[1] });

  if (kind === "?" || kind === "!" || kind === "!!" || kind === "!?") {
    const [bx, by] = SPOT(side);
    const n = Math.min(EXTRA.length, count ?? 1);
    for (let i = 0; i < n; i++) {
      const [ex, ey, es] = EXTRA[i];
      const e = env(t, from + i * 0.11, to);
      if (e.s <= 0) continue;
      const sz = 1.5 * es;
      const x0 = bx + ex * (side === 0 ? 1 : 1) * 1.1, y0 = by + ey;
      const pi = ph + i * 2.3;
      const bob = 0.07 * Math.sin(2.3 * t + pi);
      const ui = Math.max(0, u - i * 0.11);
      // "!" giật mạnh lúc xuất hiện; "?" lắc lư nghiêng
      const shake = kind === "?" ? 0 : 0.06 * Math.sin(70 * ui) * Math.exp(-5 * ui);
      const jump = kind === "?" ? 0 : 0.18 * Math.exp(-6 * ui) * Math.sin(Math.min(Math.PI, ui * 9));
      const wob = (kind === "?" ? 0.2 : 0.08) * Math.sin(1.8 * t + pi);
      const tilt = (side === 0 ? 0 : -side * 0.12) + (i % 2 ? 0.14 : -0.06);
      const parts: { g: GlyphKey; dx: number; dy: number; r: number }[] =
        kind === "?" ? [{ g: "q", dx: 0, dy: 0, r: 0 }]
          : kind === "!" ? [{ g: "bang", dx: 0, dy: 0, r: 0 }]
            : kind === "!!" ? [{ g: "bang", dx: -0.19, dy: 0, r: 0.12 }, { g: "bang", dx: 0.19, dy: 0.04, r: -0.1 }]
              : [{ g: "bang", dx: -0.2, dy: 0.02, r: 0.1 }, { g: "q", dx: 0.2, dy: 0, r: -0.1 }];
      for (const p of parts) {
        push({
          g: p.g, c: p.g === "q" ? COL.q : COL.bang,
          x: x0 + (p.dx + shake) * sz, y: y0 + (p.dy * sz) + bob + jump, d: 0.7,
          rot: tilt + wob + p.r, s: e.s * sz, q: e.q, halo: 1,
        });
      }
    }
    return out;
  }
  if (kind === "sweat") {
    const n = count ?? 3, P = 0.85, ko = outK(t, to);
    for (let i = 0; i < n; i++) {
      const dl = (i * P) / n;
      if (u < dl) continue;
      const w = fract((u - dl) / P);
      const sg = side !== 0 ? side : i % 2 ? -1 : 1;
      const k = 0.8 + 0.4 * hs(i + ph);
      const x = sg * (0.85 + 0.95 * k * w), y = 0.55 + 1.4 * w - 1.9 * w * w;
      const vx = sg * 0.95 * k, vy = 1.4 - 3.8 * w;
      push({ g: "drop", c: COL.sweat, x, y, d: 0.75, rot: Math.atan2(vx, -vy), s: 0.36 * life(w) * ko, q: 0, halo: 0.6 });
    }
    // giọt to trượt bên thái dương
    const sgT = side !== 0 ? -side : 1;
    const e = env(t, from, to);
    const wT = fract(u / 1.5);
    push({ g: "drop", c: COL.sweat, x: sgT * 0.98, y: 0.42 - 0.22 * wT, d: 1.05, rot: sgT * 0.15, s: 0.3 * e.s * life(wT), q: e.q, halo: 0.4 });
    return out;
  }
  if (kind === "anger") {
    const sg = side || 1;
    const e = env(t, from, to);
    const beat = Math.max(0, Math.sin(2 * Math.PI * 2.4 * u));
    push({ g: "anger", c: COL.anger, x: sg * 0.98, y: 1.0, d: 0.95, rot: sg * 0.2, s: 0.58 * e.s * (1 + 0.16 * beat * beat), q: e.q - 0.05 * beat, halo: 0.8 });
    return out;
  }
  if (kind === "sparkle") {
    const n = count ?? 4;
    const c0 = side === 0 ? 90 : 90 - side * 40, spread = side === 0 ? 130 : 110;
    for (let i = 0; i < n; i++) {
      const a = deg(c0 + (n === 1 ? 0 : -spread / 2 + (spread * i) / (n - 1)));
      const e = env(t, from + i * 0.09, to);
      if (e.s <= 0) continue;
      const tw = 0.5 + 0.5 * Math.sin(6.2 * t + i * 2.1 + ph);
      const big = i % 2 === 0;
      push({
        g: "sparkle", c: COL.spark[i % 3], x: 1.75 * Math.cos(a), y: 0.35 + 1.35 * Math.sin(a), d: 0.8,
        rot: 0.35 * Math.sin(1.3 * t + i) + (big ? 0 : Math.PI / 4), s: e.s * (big ? 0.5 : 0.34) * (0.45 + 0.55 * tw * tw), q: e.q, halo: 1.3,
      });
    }
    return out;
  }
  if (kind === "heart" || kind === "note" || kind === "zzz") {
    const n = count ?? 3;
    const P = kind === "heart" ? 1.7 : kind === "note" ? 2.0 : 2.4;
    const ko = outK(t, to);
    for (let i = 0; i < n; i++) {
      const dl = (i * P) / n;
      if (u < dl) continue;
      const w = fract((u - dl) / P);
      const sg = side !== 0 ? side : kind === "zzz" ? 1 : i % 2 ? -1 : 1;
      const l = life(w) * ko;
      if (kind === "heart") {
        push({ g: "heart", c: COL.heart, x: sg * (0.95 + 0.25 * w) + 0.2 * Math.sin(w * 9 + i), y: 0.8 + 1.4 * w, d: 0.8, rot: 0.25 * Math.sin(w * 7 + i), s: (i % 2 ? 0.34 : 0.42) * l, q: 0.08 * Math.sin(w * 20), halo: 1 });
      } else if (kind === "note") {
        push({ g: "note", c: COL.note[i % 3], x: sg * (0.95 + 0.7 * w) + 0.15 * Math.sin(w * 8 + i), y: 0.75 + 1.3 * w, d: 0.8, rot: -sg * 0.2 + 0.25 * Math.sin(w * 6 + i), s: 0.48 * l, q: 0, halo: 0.9 });
      } else {
        push({ g: "z", c: COL.z, x: sg * (0.75 + 0.95 * w), y: 1.05 + 1.25 * w, d: 0.8, rot: -0.25 + 0.12 * Math.sin(w * 6), s: (0.24 + 0.26 * w) * l, q: 0, halo: 0.8 });
      }
    }
    return out;
  }
  if (kind === "dizzy") {
    const e = env(t, from, to);
    push({ g: "spiral", c: COL.dizzy, x: 0, y: 1.75, d: 0.6, rot: -u * 5, s: 0.6 * e.s, q: e.q, halo: 0.8 });
    const n = count ?? 3;
    for (let i = 0; i < n; i++) {
      const a = u * 3.4 + (i * Math.PI * 2) / n;
      push({ g: "sparkle", c: COL.spark[i % 3], x: 1.25 * Math.cos(a), y: 1.15 + 0.25 * Math.sin(a), d: 1.15 * Math.sin(a), rot: a, s: 0.3 * e.s, q: 0, halo: 0.7 });
    }
    return out;
  }
  // gloom: vạch dợn sóng rủ trên đầu, trượt xuống chầm chậm
  const n = count ?? 4;
  for (let i = 0; i < n; i++) {
    const e = env(t, from + i * 0.08, to);
    if (e.s <= 0) continue;
    const x = (n === 1 ? 0 : -0.75 + (1.5 * i) / (n - 1)) + side * 0.6;
    push({ g: "gloom", c: COL.gloom, x, y: 1.75 - 0.08 * Math.sin(1.4 * t + i * 1.7) - (i % 2) * 0.15, d: 0.6, rot: 0.08 * Math.sin(1.1 * t + i), s: 0.8 * e.s, q: e.q * 0.5, halo: 0.35 });
  }
  return out;
};

// =====================================================================================================================
// 4. ĐẦU NHÂN VẬT
// =====================================================================================================================
/** Nguồn để tìm đầu: các prop của CineActor (roblox) — at, sit, scale, look, act, rotz, pose. */
export type EmoteActor = {
  at: readonly [number, number, number?] | [number, number] | [number, number, number];
  sit?: number; scale?: number; look?: Pick<Look, "headScale">; act?: unknown[]; rotz?: number; pose?: Pose; idle?: boolean; t?: number;
};
const SEAT = 2 - 0.49 + 0.06; // = character_roblox.tsx
/** Tâm đầu (Blender) và bán kính đầu của một CineActor kiểu "roblox" ở thời điểm t (theo đi/nhảy/cúi người). */
export const actorHead = (a: EmoteActor, t?: number): { p: V3; r: number } => {
  const sc = (a.scale ?? 1) * HEIGHT;
  const hsc = (a.look?.headScale ?? 1) * 1.06;
  const z = a.at[2] ?? 0;
  let x = a.at[0], y = a.at[1], rotz = a.rotz ?? 0, lift = 0;
  let pose: Pose = a.pose ?? {};
  const tt = t ?? a.t;
  if (tt !== undefined) {
    const pf = perform(tt, { at: [x, y, z], rotz, pose, acts: (a.act ?? []) as Act[], idle: a.idle !== false, seed: 0, sitting: a.sit !== undefined, scale: sc });
    [x, y] = pf.at;
    rotz = pf.rotz;
    lift = pf.lift;
    pose = pf.pose;
  }
  // khung xương như RobloxBody: hông (0,2) → thân xoay → cổ (0,4) → đầu xoay → tâm đầu 0.66·hs phía trên
  const v = new THREE.Vector3(0, 0.66 * hsc, 0).applyEuler(new THREE.Euler(...(pose.head ?? [0, 0, 0])));
  v.y += 2;
  v.applyEuler(new THREE.Euler(...(pose.torso ?? [0, 0, 0])));
  v.y += 2 + lift;
  v.applyAxisAngle(new THREE.Vector3(0, 1, 0), deg(rotz)).multiplyScalar(sc);
  const base = a.sit !== undefined ? a.sit - SEAT * sc + z : z;
  // three (x, y, z) → Blender (x, −z, y)
  return { p: [x + v.x, y - v.z, base + v.y], r: 0.61 * hsc * sc };
};

// =====================================================================================================================
// 5. COMPONENT
// =====================================================================================================================
type EmoteProps = {
  t: number;
  /** tâm đầu (Blender) hoặc prop của CineActor */
  at: V3 | readonly [number, number, number] | EmoteActor;
  kind: EmoteKind;
  from?: number; to?: number; count?: number;
  /** cỡ (1 = theo đầu) */
  scale?: number;
  /** −1 trái, 0 trên, 1 phải (theo màn hình) */
  side?: -1 | 0 | 1;
  /** bán kính đầu khi at là điểm (mặc định 0.6) */
  r?: number;
  /** dịch thêm (đơn vị bán kính đầu, theo màn hình) */
  offset?: [number, number];
  outline?: string;
  glow?: number;
  seed?: number;
};
const isPoint = (a: EmoteProps["at"]): a is V3 => Array.isArray(a) && typeof a[0] === "number" && a.length === 3;

const Rig = ({ head, R, items, outline, glow }: { head: V3; R: number; items: Inst[]; outline: string; glow: number }) => {
  const camera = useThree((s) => s.camera);
  const refs = useRef<(THREE.Group | null)[]>([]);
  const live = useRef({ head, R, items });
  live.current = { head, R, items };
  const tmp = useMemo(() => ({ r: new THREE.Vector3(), u: new THREE.Vector3(), b: new THREE.Vector3(), v: new THREE.Vector3(), q: new THREE.Quaternion(), z: new THREE.Vector3(0, 0, 1) }), []);
  useFrame(() => {
    const { head: h, items: it } = live.current;
    let rr = live.current.R;
    camera.updateMatrixWorld();
    const e = camera.matrixWorld.elements;
    tmp.r.set(e[0], e[1], e[2]).normalize();
    tmp.u.set(e[4], e[5], e[6]).normalize();
    tmp.b.set(e[8], e[9], e[10]).normalize();
    const p0 = B(h[0], h[1], h[2]);
    // cỡ tối thiểu theo màn hình: bán kính quy đổi ≥ MIN_FRAC nửa chiều cao khung (đọc được ở cỡ Shorts khi cảnh rộng)
    const pc = camera as THREE.PerspectiveCamera;
    if (pc.isPerspectiveCamera) {
      const dist = -(tmp.v.set(p0[0], p0[1], p0[2]).sub(pc.position).dot(tmp.b));
      if (dist > 0) rr = Math.max(rr, MIN_FRAC * dist * Math.tan(deg(pc.fov) / 2));
    }
    for (let i = 0; i < it.length; i++) {
      const g = refs.current[i];
      if (!g) continue;
      const k = it[i];
      g.visible = k.s > 1e-3;
      g.position.set(p0[0], p0[1], p0[2]).addScaledVector(tmp.r, k.x * rr).addScaledVector(tmp.u, k.y * rr).addScaledVector(tmp.b, k.d * rr);
      g.quaternion.copy(camera.quaternion).multiply(tmp.q.setFromAxisAngle(tmp.z, k.rot));
      const s = Math.max(1e-4, k.s * rr);
      g.scale.set(s * (1 + k.q), s * (1 - k.q), s);
    }
  });
  return (
    <>
      {items.map((k, i) => {
        const gl = glyph(k.g);
        return (
          <group key={i} ref={(el) => { refs.current[i] = el; }} visible={false}>
            <mesh geometry={gl.body} material={bodyMat(k.c)} raycast={noRaycast} />
            <mesh geometry={gl.hull} material={hullMat(outline)} raycast={noRaycast} />
            {glow * k.halo > 0 && <mesh geometry={PLANE} material={haloMat(k.c)} position={[0, 0, -0.2]} scale={1.5 + 0.5 * glow * k.halo} raycast={noRaycast} />}
          </group>
        );
      })}
    </>
  );
};

/** Một ký hiệu cảm xúc (không chữ) bật ra quanh đầu từ from tới to; at = tâm đầu Blender hoặc prop của CineActor. */
export const Emote = ({ t, at, kind, from = -1e9, to = 1e9, count, scale = 1, side = 0, r, offset = [0, 0], outline = "#1c1f3d", glow = 1, seed = 0 }: EmoteProps) => {
  const h = isPoint(at) ? { p: [at[0], at[1], at[2]] as V3, r: r ?? 0.6 } : actorHead(at as EmoteActor, t);
  const items = layout(kind, t, from, to, count, side, offset, seed);
  if (!items.length) return null;
  return <Rig head={h.p} R={(r ?? h.r) * scale} items={items} outline={outline} glow={glow} />;
};

/** Chùm ký hiệu như ảnh mẫu: các dấu ?/! xếp trái–phải–trên quanh đầu, các loại khác theo chỗ mặc định, bật so le. */
export const EmoteBurst = ({ t, at, kinds, from = -1e9, to = 1e9, scale = 1, stagger = 0.14, seed = 0, r }: {
  t: number; at: EmoteProps["at"]; kinds: EmoteKind[]; from?: number; to?: number; scale?: number; stagger?: number; seed?: number; r?: number;
}) => {
  const SLOTS: (-1 | 0 | 1)[] = [-1, 1, 0];
  let gi = 0;
  return (
    <>
      {kinds.map((k, i) => {
        const glyphy = k === "?" || k === "!" || k === "!!" || k === "!?";
        const side = glyphy ? SLOTS[gi++ % 3] : 0;
        return <Emote key={i} t={t} at={at} kind={k} from={from + i * stagger} to={to} side={side} scale={scale} seed={seed + i} r={r} />;
      })}
    </>
  );
};
