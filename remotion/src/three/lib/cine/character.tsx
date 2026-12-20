// CineActor — the cast re-imagined as soft, rounded animated-feature toys (WebGPU only: node materials in TSL).
// Same props and the same rig as <Actor> (lib/actor.tsx): it runs motion.tsx perform() and maps the pose angles onto a
// smooth body (capsules joined by equal-radius spheres → no visible joints), 3D eyes with lids that blink, moving brows,
// a modelled mouth that opens for talk, sculpted hair clumps. Frame: character faces +Z, up +Y, hips (0,2,0),
// shoulders ≈ (±1.3,3.85,0), neck (0,4,0) — like RobloxChar, so handR/handL/head/body/hip attachments still fit.
// Geometry is built once per look (module cache); per frame only transforms change. Deterministic: only t drives it.
import { useMemo, type ReactNode } from "react";
import * as THREE from "three/webgpu";
import { color, float, materialColor, mix, mx_noise_float, normalView, positionLocal, positionViewDirection, select, smoothstep, uv, vec2, vec3, vertexColor } from "three/tsl";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, R, clamp01, lerp, type V3 } from "../kit";
import { type Act, perform } from "../motion";
import type { Face, Look, Pose } from "../Roblox";
import { type Acc, type ActorProps, Cape, HEIGHT, LongHair } from "../actor";
import { CineRobloxActor } from "./character_roblox";
export { robloxTriangles } from "./character_roblox";

// =====================================================================================================================
// PALETTE / NOISE HELPERS — self-contained for now; swap for imports from lib/cine/style.ts when it lands.
// =====================================================================================================================
/** Cine palette: Roblox-yellow skin becomes a warm stylised skin tone; ink/mouth colours for the face. */
export const CINE_PAL = {
  skin: "#f2c29a", // replaces the Roblox yellow #f7d21e
  blush: "#ff8a8a",
  ink: "#3a1d18", // lashes, closed-mouth line
  mouth: "#5a1a24",
  tongue: "#e66f7e",
  teeth: "#fbf6ec",
  iris: "#5a3418",
  sole: "#f3efe6",
  gold: "#f2b630",
};
const ROBLOX_YELLOW = "#f7d21e";
const skinOf = (s: string) => (s.toLowerCase() === ROBLOX_YELLOW ? CINE_PAL.skin : s);
const shade = (hex: string, k: number) => "#" + new THREE.Color(hex).multiplyScalar(k).getHexString();
const hash1 = (n: number) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
// =====================================================================================================================

// ---------------- materials: one node graph per kind (colour comes from the material → shared shader) ----------------
const rim = float(1).sub(normalView.dot(positionViewDirection).clamp(0, 1));
// skin: warm "subsurface" glow at grazing angles (light bleeding through the edges) + tiny base warmth
const SKIN_EMISSIVE = materialColor.mul(vec3(1.0, 0.42, 0.3)).mul(rim.pow(2.2).mul(0.32).add(0.035));
// face skin: the same + soft blush on the cheeks (head-local coordinates of the head mesh)
const cheek = (x: number) => float(1).sub(smoothstep(0.0, 0.2, positionLocal.sub(vec3(x, -0.2, 0.55)).mul(vec3(1, 1.45, 1)).length()));
const FACE_COLOR = mix(materialColor, color(CINE_PAL.blush), cheek(0.4).add(cheek(-0.4)).clamp(0, 1).mul(0.6));
// fabric: fine weave + slow mottling + side seams (z≈0 on lathes and limb capsules) + soft sheen at grazing angles
const weave = mx_noise_float(positionLocal.mul(95)).mul(0.045);
const mottle = mx_noise_float(positionLocal.mul(2.6)).mul(0.05);
const seam = float(1).sub(smoothstep(0.008, 0.022, positionLocal.z.abs())).mul(smoothstep(0.12, 0.2, positionLocal.x.abs()));
const CLOTH_COLOR = materialColor.mul(weave.add(mottle).add(1)).mul(float(1).sub(seam.mul(0.28))).mul(rim.pow(3).mul(0.3).add(1));
// hair: baked vertex colours (root → tip), strand streaks along uv.v, a view-space highlight band (anisotropic-ish sheen)
const streak = mx_noise_float(vec3(uv().x.mul(48), uv().y.mul(2.5), float(0.5))).mul(0.13).add(1);
const ny = normalView.y;
const band = smoothstep(0.2, 0.45, ny).mul(float(1).sub(smoothstep(0.5, 0.78, ny)));
const HAIR_COLOR = vertexColor().mul(streak).mul(band.mul(streak.sub(0.85).mul(3.2)).mul(0.55).add(1));
// eye: sclera / iris (radial gradient + fibres) / pupil / two catch-lights, all on one sphere (looks down local +Z)
const ep = positionLocal.normalize();
const ed = select(ep.z.greaterThan(0), ep.xy.length(), float(1.5));
const irisK = float(1).sub(smoothstep(0.52, 0.56, ed));
const pupilK = float(1).sub(smoothstep(0.24, 0.275, ed));
const irisCol = mix(color(CINE_PAL.iris).mul(1.9), color(CINE_PAL.iris).mul(0.55), smoothstep(0.28, 0.55, ed)).mul(mx_noise_float(ep.mul(vec3(40, 40, 6))).mul(0.18).add(1));
const sclera = mix(color("#fbf9f4"), color("#e9d6d2"), smoothstep(0.75, 1.1, ed));
const EYE_COLOR = mix(mix(sclera, irisCol, irisK), color("#0b0706"), pupilK);
const spot = (x: number, y: number, r: number) => float(1).sub(smoothstep(r * 0.7, r, ep.xy.sub(vec2(x, y)).length())).mul(ep.z.greaterThan(0).select(float(1), float(0)));
const EYE_EMISSIVE = vec3(spot(-0.2, 0.26, 0.13).add(spot(0.17, -0.16, 0.06).mul(0.7))).mul(2.4);

type Kind = "skin" | "face" | "cloth" | "shoe" | "plain" | "metal";
const matCache = new Map<string, THREE.Material>();
const mat = (kind: Kind, c: string, rough = 0.6): THREE.Material => {
  const key = `${kind}|${c}|${rough}`;
  let m = matCache.get(key);
  if (!m) {
    const s = new THREE.MeshStandardNodeMaterial({ color: c, roughness: rough, metalness: kind === "metal" ? 0.75 : 0 });
    if (kind === "skin" || kind === "face") s.emissiveNode = SKIN_EMISSIVE;
    if (kind === "face") s.colorNode = FACE_COLOR;
    if (kind === "cloth") {
      s.colorNode = CLOTH_COLOR;
      s.side = THREE.DoubleSide;
    }
    if (kind === "skin") s.side = THREE.DoubleSide; // eyelid shells are open
    m = s;
    matCache.set(key, m);
  }
  return m;
};
let hairMatInst: THREE.Material | null = null;
const hairMat = () => {
  if (!hairMatInst) {
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.48, side: THREE.DoubleSide });
    m.colorNode = HAIR_COLOR;
    hairMatInst = m;
  }
  return hairMatInst;
};
let eyeMatInst: THREE.Material | null = null;
const eyeMat = () => {
  if (!eyeMatInst) {
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.12 });
    m.colorNode = EYE_COLOR;
    m.emissiveNode = EYE_EMISSIVE;
    eyeMatInst = m;
  }
  return eyeMatInst;
};

// ---------------- geometry helpers ----------------
const geoCache = new Map<string, THREE.BufferGeometry>();
const cached = (key: string, make: () => THREE.BufferGeometry) => {
  let g = geoCache.get(key);
  if (!g) {
    g = make();
    geoCache.set(key, g);
  }
  return g;
};
const paint = (g: THREE.BufferGeometry, c: string | ((i: number, p: THREE.Vector3) => THREE.Color)) => {
  const p = g.attributes.position;
  const col = new Float32Array(p.count * 3);
  const fixed = typeof c === "string" ? new THREE.Color(c) : null;
  const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    const k = fixed ?? (c as (i: number, p: THREE.Vector3) => THREE.Color)(i, v.fromBufferAttribute(p, i));
    col.set([k.r, k.g, k.b], i * 3);
  }
  g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  return g;
};
const capsule = (r: number, len: number) => cached(`cap|${r}|${len}`, () => new THREE.CapsuleGeometry(r, len, 6, 16));
const ball = (r: number, w = 24, h = 16) => cached(`ball|${r}|${w}|${h}`, () => new THREE.SphereGeometry(r, w, h));
const ring = (r: number, tube: number) => cached(`ring|${r}|${tube}`, () => new THREE.TorusGeometry(r, tube, 8, 32).rotateX(Math.PI / 2));

/** Smooth lathe from an [r, y] profile; depth squashes Z (elliptic section); fold adds gentle cloth folds; seam at back. */
const lathe = (prof: [number, number][], depth: number, fold = 0) => {
  const pts = new THREE.SplineCurve(prof.map(([r, y]) => new THREE.Vector2(r, y))).getPoints(prof.length * 8);
  const g = new THREE.LatheGeometry(pts, 48, Math.PI);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const phi = Math.atan2(x, z);
    const f = 1 + fold * (Math.sin(phi * 7 + y * 2.3) * 0.6 + Math.sin(phi * 13 - y * 5.1) * 0.4);
    p.setXYZ(i, x * f, y, z * f * depth);
  }
  g.computeVertexNormals();
  return { g, pts };
};
/** Radius of a sampled lathe profile at height y (linear between samples). */
const profR = (pts: THREE.Vector2[], y: number) => {
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i];
    if ((y - a.y) * (y - b.y) <= 0 && a.y !== b.y) return lerp(a.x, b.x, (y - a.y) / (b.y - a.y));
  }
  return pts[pts.length - 1].x;
};
/** Tapered tube along points (hair clumps, brows, trim): r(s) per ring, flat squashes one axis of the section. */
const tube = (path: THREE.Vector3[], r: (s: number) => number, radial = 8, flat = 1) => {
  const n = path.length;
  const pos: number[] = [], uvs: number[] = [], idx: number[] = [];
  let a = new THREE.Vector3();
  for (let i = 0; i < n; i++) {
    const T = path[Math.min(n - 1, i + 1)].clone().sub(path[Math.max(0, i - 1)]).normalize();
    if (i === 0) a = new THREE.Vector3(Math.abs(T.y) < 0.9 ? 0 : 1, Math.abs(T.y) < 0.9 ? 1 : 0, 0).cross(T).normalize();
    else a.sub(T.clone().multiplyScalar(a.dot(T))).normalize(); // parallel transport: no twisting
    const b = T.clone().cross(a);
    const s = i / (n - 1);
    const rr = r(s);
    for (let j = 0; j <= radial; j++) {
      const th = (j / radial) * Math.PI * 2;
      const q = path[i].clone().addScaledVector(a, Math.cos(th) * rr).addScaledVector(b, Math.sin(th) * rr * flat);
      pos.push(q.x, q.y, q.z);
      uvs.push(j / radial, s);
    }
  }
  for (let i = 0; i < n - 1; i++)
    for (let j = 0; j < radial; j++) {
      const k = i * (radial + 1) + j;
      idx.push(k, k + radial + 1, k + 1, k + 1, k + radial + 1, k + radial + 2);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
};

// ---------------- head: a chubby ellipsoid (cheeks puff out low) — the face is laid onto this same surface ----------------
const HEAD = { rx: 0.7, ry: 0.66, rz: 0.68, cy: 0.74 }; // radii + centre height above the neck pivot (before headScale)
const puff = (y: number) => 1 + 0.075 * Math.exp(-(((y + 0.24) / 0.26) ** 2));
/** Z of the head surface at head-local (x, y) (front half). */
const headZ = (x: number, y: number) => {
  const w = puff(y);
  const q = 1 - (x / (HEAD.rx * w)) ** 2 - (y / HEAD.ry) ** 2;
  return q > 0 ? HEAD.rz * w * Math.sqrt(q) : 0;
};
const onFace = (x: number, y: number, off: number) => new THREE.Vector3(x, y, headZ(x, y) + off);
const headGeo = () =>
  cached("head", () => {
    const g = new THREE.SphereGeometry(1, 56, 40).rotateY(-Math.PI / 2); // uv seam to the back
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const y = p.getY(i) * HEAD.ry;
      const w = puff(y);
      p.setXYZ(i, p.getX(i) * HEAD.rx * w, y, p.getZ(i) * HEAD.rz * w);
    }
    g.computeVertexNormals();
    return g;
  });
const EYE = { x: 0.275, y: 0.0, r: 0.19 };
const eyeZ = () => headZ(EYE.x, EYE.y) - EYE.r * 0.42;

// ---------------- mouth shapes, projected onto the face (cached per shape) ----------------
type MouthSpec = { kind: "D"; open: number; smile: number } | { kind: "O"; open: number } | { kind: "line"; curve: number; w: number };
const MOUTH_Y = -0.33;
const projectFlat = (pts2: [number, number][], off: number) => {
  const g = new THREE.ShapeGeometry(new THREE.Shape(pts2.map(([x, y]) => new THREE.Vector2(x, y))), 1);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const v = onFace(p.getX(i), p.getY(i) + MOUTH_Y, off);
    p.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  return g;
};
const mouthGeos = (m: MouthSpec): { inner?: THREE.BufferGeometry; tongue?: THREE.BufferGeometry; teeth?: THREE.BufferGeometry; line?: THREE.BufferGeometry } => {
  const key = JSON.stringify(m);
  const hit = mouthCache.get(key);
  if (hit) return hit;
  let out: ReturnType<typeof mouthGeos> = {};
  const N = 24;
  if (m.kind === "line") {
    const path = Array.from({ length: 12 }, (_, i) => {
      const x = (i / 11 - 0.5) * 2 * m.w;
      return onFace(x, MOUTH_Y + m.curve * (x / m.w) ** 2, 0.006);
    });
    out = { line: tube(path, (s) => 0.017 * (0.55 + 0.45 * Math.sin(Math.PI * s)), 6) };
  } else if (m.kind === "O") {
    const w = 0.06 + m.open * 0.35, h = 0.07 + m.open;
    const ell = (k: number, dy = 0): [number, number][] => Array.from({ length: N }, (_, i) => [Math.cos((i / N) * Math.PI * 2) * w * k, Math.sin((i / N) * Math.PI * 2) * h * k + dy]);
    out = { inner: projectFlat(ell(1), 0.004), tongue: projectFlat(ell(0.55, -h * 0.4), 0.0065) };
  } else {
    // "D": corners (±w, c); top edge bezier through k1, bottom through k2 (x is linear in the bezier parameter)
    const w = 0.15 + m.open * 0.55;
    const c = 0.035 * m.smile;
    const k1 = -0.02 * m.smile;
    const k2 = c - 2 * m.open;
    const bez = (x: number, k: number) => {
      const s = (x / w + 1) / 2;
      return (1 - s) * (1 - s) * c + 2 * s * (1 - s) * k + s * s * c;
    };
    const xs = (k: number) => Array.from({ length: N + 1 }, (_, i) => (i / N - 0.5) * 2 * w * k);
    const inner: [number, number][] = [...xs(1).map((x): [number, number] => [x, bez(x, k1)]), ...xs(1).reverse().slice(1, -1).map((x): [number, number] => [x, bez(x, k2)])];
    out = { inner: projectFlat(inner, 0.004) };
    if (m.open > 0.025) {
      const th = Math.min(0.032, m.open * 0.35);
      const tx = xs(0.78);
      out.teeth = projectFlat([...tx.map((x): [number, number] => [x, bez(x, k1) - 0.004]), ...tx.reverse().map((x): [number, number] => [x, Math.max(bez(x, k1) - th, bez(x, k2) + 0.004)])], 0.007);
      const gx = xs(0.6);
      out.tongue = projectFlat([...gx.map((x): [number, number] => [x, bez(x, k2) + 0.006]), ...gx.reverse().map((x): [number, number] => [x, Math.min(bez(x, k2) + m.open * 0.75 * Math.sqrt(Math.max(0, 1 - (x / (0.62 * w)) ** 2)), bez(x, k1) - th)])], 0.0058);
    }
  }
  mouthCache.set(key, out);
  return out;
};
const mouthCache = new Map<string, ReturnType<typeof mouthGeos>>();

// ---------------- expressions ----------------
type Expr = { lid: number; low: number; browY: number; browA: number; mouth: (talk: number) => MouthSpec };
const TALK = [0, 0.03, 0.058, 0.085];
const EXPR: Record<Face, Expr> = {
  happy: { lid: 1.02, low: 0.3, browY: 0.04, browA: 0.1, mouth: (k) => ({ kind: "D", open: k ? 0.04 + k : 0.085, smile: 1.35 }) },
  laugh: { lid: 0.5, low: 0.6, browY: 0.05, browA: 0.12, mouth: (k) => ({ kind: "D", open: k ? 0.06 + k * 0.7 : 0.1, smile: 1.2 }) },
  smile: { lid: 1.05, low: 0.15, browY: 0.02, browA: 0.06, mouth: (k) => (k ? { kind: "D", open: k + 0.01, smile: 1 } : { kind: "line", curve: 0.06, w: 0.16 }) },
  surprised: { lid: 1.12, low: 0, browY: 0.09, browA: 0.1, mouth: (k) => ({ kind: "O", open: k ? 0.02 + k * 0.6 : 0.05 }) },
  shock: { lid: 1.2, low: 0, browY: 0.13, browA: 0.18, mouth: (k) => ({ kind: "O", open: k ? 0.04 + k * 0.6 : 0.09 }) },
  sleep: { lid: 0, low: 0.1, browY: -0.02, browA: 0, mouth: () => ({ kind: "line", curve: 0.008, w: 0.06 }) },
  stern: { lid: 0.72, low: 0.2, browY: -0.04, browA: -0.38, mouth: (k) => (k ? { kind: "D", open: k * 0.8, smile: -0.4 } : { kind: "line", curve: -0.01, w: 0.11 }) },
};

// ---------------- hair: a scalp shell + sculpted clumps, merged into one vertex-coloured mesh per (style, colours) ----------------
type Clump = { th: number; ph: number; len: number; r: number; dir: V3; bend?: V3; flat?: number };
const scalp = (th: number, ph: number) => {
  const t = R(th), p = R(ph);
  return new THREE.Vector3(HEAD.rx * Math.sin(t) * Math.sin(p), HEAD.ry * Math.cos(t), HEAD.rz * Math.sin(t) * Math.cos(p));
};
const clumpGeo = (c: Clump, base: string, tip: string) => {
  const p0 = scalp(c.th, c.ph);
  const n = new THREE.Vector3(p0.x / HEAD.rx ** 2, p0.y / HEAD.ry ** 2, p0.z / HEAD.rz ** 2).normalize();
  const start = p0.clone().multiplyScalar(0.93);
  const dir = n.clone().add(new THREE.Vector3(...c.dir)).normalize();
  const bend = new THREE.Vector3(...(c.bend ?? [0, 0, 0]));
  const path = Array.from({ length: 9 }, (_, i) => {
    const s = i / 8;
    return start.clone().addScaledVector(dir, c.len * s).addScaledVector(bend, c.len * s * s);
  });
  const g = tube(path, (s) => c.r * (1 - s) ** 0.8 * (1 + 0.2 * Math.sin(Math.PI * s)), 7, c.flat ?? 0.7);
  const cb = new THREE.Color(base), ct = new THREE.Color(tip);
  const uvA = g.attributes.uv;
  return paint(g, (i) => cb.clone().lerp(ct, uvA.getY(i) ** 1.6));
};
const shellGeo = (theta: number, tilt: number, hex: string, grow = 1.05) =>
  paint(new THREE.SphereGeometry(1, 40, 18, 0, Math.PI * 2, 0, theta).rotateY(-Math.PI / 2).scale(HEAD.rx * grow, HEAD.ry * grow, HEAD.rz * grow).rotateX(tilt), hex);
const blobGeo = (r: V3, at: V3, hex: string) => paint(new THREE.SphereGeometry(1, 16, 12).scale(...r).translate(...at), hex);

const SPIKY: Clump[] = [
  // crown: tall clumps sweeping up and back
  ...[0, 72, 144, 216, 288].map((ph): Clump => ({ th: 22, ph, len: 0.62, r: 0.2, dir: [0, 0.7, -0.35], bend: [0, -0.1, -0.25] })),
  { th: 0, ph: 0, len: 0.7, r: 0.22, dir: [0, 0.4, -0.2], bend: [0, 0, -0.3] },
  // front fringe: short spikes flicking up over the forehead
  ...[-44, -22, 0, 22, 44].map((ph, i): Clump => ({ th: 50, ph, len: 0.42 + (i % 2) * 0.08, r: 0.15, dir: [ph * 0.004, 1.1, 0.25], bend: [0, -0.05, 0.12] })),
  // sides and back: spikes pointing out and down-back
  ...[-75, 75, -110, 110].map((ph): Clump => ({ th: 62, ph, len: 0.4, r: 0.16, dir: [0, 0.35, -0.3], bend: [0, -0.15, -0.1] })),
  ...[150, 180, 210].map((ph): Clump => ({ th: 70, ph, len: 0.42, r: 0.18, dir: [0, -0.2, -0.2], bend: [0, -0.2, 0] })),
  ...[120, 240].map((ph): Clump => ({ th: 40, ph, len: 0.5, r: 0.19, dir: [0, 0.45, -0.4], bend: [0, -0.1, -0.2] })),
];
const FRINGE_SOFT = [-50, -25, 0, 25, 50].map((ph): Clump => ({ th: 48, ph, len: 0.3, r: 0.17, dir: [-0.25, -0.6, 0.35], bend: [0, -0.08, 0.05], flat: 0.55 }));

const hairGeo = (look: Look) =>
  cached(`hair|${look.hair}|${look.hairColor}|${look.hairLight ?? ""}`, () => {
    const base = look.hairColor;
    const tip = look.hairLight ?? shade(base, 1.18);
    const dark = shade(base, 0.85);
    const parts: THREE.BufferGeometry[] = [];
    switch (look.hair) {
      case "spiky":
        parts.push(shellGeo(Math.PI * 0.53, -0.5, dark), ...SPIKY.map((c) => clumpGeo(c, base, tip)));
        break;
      case "short":
      case "gray":
        parts.push(shellGeo(Math.PI * 0.55, -0.45, base), ...FRINGE_SOFT.map((c) => clumpGeo(c, base, tip)));
        if (look.hair === "gray") parts.push(clumpGeo({ th: 30, ph: -30, len: 0.45, r: 0.24, dir: [0.9, -0.1, 0.4], bend: [0, -0.2, 0], flat: 0.5 }, base, tip));
        parts.push(...[150, 180, 210].map((ph) => clumpGeo({ th: 80, ph, len: 0.25, r: 0.2, dir: [0, -0.9, -0.1], flat: 0.6 }, base, base)));
        break;
      case "bob":
        parts.push(shellGeo(Math.PI * 0.62, -0.35, base, 1.07), ...FRINGE_SOFT.map((c) => clumpGeo({ ...c, len: 0.36 }, base, tip)));
        parts.push(...[-95, -120, -150, 180, 150, 120, 95].map((ph) => clumpGeo({ th: 72, ph, len: 0.55, r: 0.24, dir: [0, -1.6, 0], bend: [0, 0, 0.05], flat: 0.6 }, base, tip)));
        break;
      case "pigtails":
        parts.push(shellGeo(Math.PI * 0.55, -0.45, base), ...FRINGE_SOFT.map((c) => clumpGeo(c, base, tip)));
        for (const s of [-1, 1]) {
          parts.push(clumpGeo({ th: 78, ph: s * 100, len: 0.95, r: 0.24, dir: [s * 0.5, -1.0, -0.2], bend: [s * -0.15, -0.1, 0.1] }, base, tip));
          parts.push(blobGeo([0.11, 0.11, 0.11], scalp(78, s * 100).multiplyScalar(1.06).toArray() as V3, "#ff4d8b"));
        }
        break;
      case "cap":
        parts.push(shellGeo(Math.PI * 0.5, -0.12, base, 1.08), blobGeo([0.5, 0.04, 0.42], [0, 0.18, 0.72], shade(base, 0.9)), blobGeo([0.06, 0.04, 0.06], [0, HEAD.ry * 1.08, 0], shade(base, 1.2)));
        break;
      default:
        return new THREE.BufferGeometry();
    }
    for (const g of parts) if (g.index === null) g.setIndex([...Array(g.attributes.position.count).keys()]);
    const merged = mergeGeometries(parts.map((g) => (g.attributes.normal ? g : (g.computeVertexNormals(), g))), false);
    for (const g of parts) g.dispose();
    return merged ?? new THREE.BufferGeometry();
  });

const browGeo = (hex: string) =>
  cached(`brow|${hex}`, () => {
    const path = Array.from({ length: 10 }, (_, i) => {
      const x = (i / 9 - 0.5) * 0.26;
      return new THREE.Vector3(x, 0.035 * (1 - (x / 0.13) ** 2), 0);
    });
    return paint(tube(path, (s) => 0.03 * (0.6 + 0.4 * Math.sin(Math.PI * Math.min(1, s * 1.3))), 6, 0.6), hex);
  });

// ---------------- body: lathe torso/hips, capsule limbs, mitten hands, rounded shoes ----------------
type BodyGeo = { shirt: THREE.BufferGeometry; pants: THREE.BufferGeometry; pts: THREE.Vector2[]; depth: number; hem: number; hemR: number; collar?: THREE.BufferGeometry; vneck?: THREE.BufferGeometry; belt?: THREE.BufferGeometry };
const DEPTH = 0.74;
const bodyGeo = (look: Look) =>
  bodyCache.get(`${!!look.belt}|${!!look.trim}`) ??
  (() => {
    const hem = look.belt ? 2.3 : 2.05;
    // bean/pear: soft flared hem, waist pinched above the belt, small belly, shoulders sloping into the neck
    const { g: shirt, pts } = lathe([[1.0, hem], [0.96, hem + 0.1], [0.9, 2.62], [0.97, 2.97], [0.95, 3.3], [0.85, 3.6], [0.6, 3.9], [0.36, 4.07], [0.28, 4.13]], DEPTH, 0.011);
    const { g: pants } = lathe([[0.0, 1.6], [0.5, 1.63], [0.84, 1.78], [0.95, 2.02], [0.93, 2.4]], DEPTH, 0.006);
    const out: BodyGeo = { shirt, pants, pts, depth: DEPTH, hem, hemR: profR(pts, hem) };
    if (look.belt) out.belt = lathe([[0.955, 2.08], [0.975, 2.19], [0.96, 2.3]], DEPTH).g;
    if (look.trim) {
      out.collar = new THREE.TorusGeometry(0.4, 0.075, 10, 36).rotateX(Math.PI / 2).scale(1, 1, 0.82).translate(0, 4.1, 0);
      const vpath = (s: number) =>
        Array.from({ length: 10 }, (_, i) => {
          const k = i / 9;
          const x = s * lerp(0.34, 0.0, k), y = lerp(4.04, 3.58, k);
          const r = profR(pts, y);
          return new THREE.Vector3(x, y, DEPTH * Math.sqrt(Math.max(0, r * r - x * x)) + 0.012);
        });
      out.vneck = mergeGeometries([tube(vpath(1), () => 0.04, 6, 0.5), tube(vpath(-1), () => 0.04, 6, 0.5)]) ?? undefined;
    }
    bodyCache.set(`${!!look.belt}|${!!look.trim}`, out);
    return out;
  })();
const bodyCache = new Map<string, BodyGeo>();
// chunky rounded shoes; FOOT = knee → floor (legs are shorter than RobloxChar's: the whole body sits DROP lower)
const DROP = 0.3;
const LEG = { thigh: 0.72, shin: 0.6, r: 0.4 };
const FOOT = 2 - DROP - LEG.thigh;
const shoeGeo = () => cached("shoe", () => new THREE.SphereGeometry(1, 24, 14).scale(0.48, 0.31, 0.7).translate(0, -FOOT + 0.33, 0.15));
const soleGeo = () => cached("sole", () => new THREE.SphereGeometry(1, 24, 8).scale(0.51, 0.1, 0.74).translate(0, -FOOT + 0.1, 0.15));
// tapered open tube (limbs, sleeves): top radius a at y=0, bottom b at y=-len
const taper = (a: number, b: number, len: number, rad = 16) => cached(`tp|${a}|${b}|${len}|${rad}`, () => new THREE.CylinderGeometry(a, b, len, rad, 2, true).translate(0, -len / 2, 0));
const finger = (r: number, len: number) => cached(`fg|${r}|${len}`, () => new THREE.CapsuleGeometry(r, len, 3, 8));
const starGeo = () =>
  cached("star", () => {
    const s = new THREE.Shape();
    for (let i = 0; i < 10; i++) {
      const r = i % 2 ? 0.07 : 0.16, a = Math.PI / 2 + (i * Math.PI) / 5;
      if (i) s.lineTo(Math.cos(a) * r, Math.sin(a) * r);
      else s.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    return new THREE.ExtrudeGeometry(s, { depth: 0.03, bevelEnabled: true, bevelThickness: 0.015, bevelSize: 0.015, bevelSegments: 2 });
  });

// ---------------- the posed character ----------------
const ARM = { x: 0.98, y: 3.62, upper: 0.72, fore: 0.6, r: 0.27, rE: 0.235, rW: 0.2 };
const HEADK = 1.22; // head enlarged against the body for appeal (on top of look.headScale)

type BodyProps = {
  look: Look; pose: Pose; pos: V3; rotY: number; scale: number; face: Face; blink: boolean; mouth: number; t: number; seed: number;
  name?: string; sitting: boolean; talking?: boolean; lift: number; squash: number; acc: Acc;
  head?: ReactNode; body?: ReactNode; hip?: ReactNode; handR?: ReactNode; handL?: ReactNode;
};

const CineBody = (p: BodyProps) => {
  const { look, pose, acc } = p;
  const skinC = skinOf(look.skin);
  const skin = mat("skin", skinC, 0.55);
  const faceM = mat("face", skinC, 0.5);
  const shirt = mat("cloth", look.shirt, 0.85);
  const sleeve = mat("cloth", look.sleeve ?? look.shirt, 0.85);
  const pants = mat("cloth", look.pants, 0.88);
  const shoes = mat("shoe", look.shoes, 0.38);
  const trim = mat("cloth", look.trim ?? shade(look.shirt, 0.8), 0.8);
  const ink = mat("plain", CINE_PAL.ink, 0.6);
  const bg = useMemo(() => bodyGeo(look), [look]);
  const hair = useMemo(() => hairGeo(look), [look]);
  const brow = browGeo(shade(look.hair === "none" ? "#4a2e1e" : look.hairColor, 0.62));
  const hs = (look.headScale ?? 1) * 1.12; // cine proportions: head ~1.25x the RobloxChar ratio

  // ---- face state ----
  const ex = EXPR[p.face] ?? EXPR.smile;
  const lid = p.blink ? 0 : ex.lid;
  const upperA = lerp(1.42, -0.62, lid) - Math.max(0, lid - 1) * 1.0;
  const lowerA = 0.72 - ex.low * 0.62 - (p.blink ? 0.12 : 0);
  const talkK = TALK[Math.max(0, Math.min(3, p.mouth))];
  const ms = mouthGeos(ex.mouth(talkK));
  const browLift = ex.browY + talkK * 0.25 + (p.blink ? -0.01 : 0);
  // gaze: small deterministic saccades (hold ~0.7 s, jump), scaled down while blinking
  const gk = Math.floor(p.t * 1.4 + p.seed);
  const gx = (hash1(gk + p.seed * 3) - 0.5) * 0.16;
  const gy = (hash1(gk * 1.7 + 5) - 0.5) * 0.08;

  // ---- limbs ----
  const arm = (side: 1 | -1, rot: V3 = [0, 0, 0], hand?: ReactNode) => {
    const raise = clamp01(-rot[0] / 1.6) * 0.45 + clamp01(Math.abs(rot[2]) / 2.6) * 0.35;
    const elbow = -(0.22 + raise); // forearm bends forward: soft, never locked straight
    const open = Math.max(clamp01((Math.abs(rot[2]) - 1.6) / 0.6), clamp01((-rot[0] - 1.3) / 0.4)); // raised arm → open, palm-out hand
    const curl = lerp(0.8, 0.06, open);
    return (
      <group position={[side * ARM.x, ARM.y, 0]} rotation={rot}>
        <mesh geometry={ball(0.3, 24, 14)} material={sleeve} position={[0, -0.04, 0]} castShadow />
        <mesh geometry={taper(0.3, 0.3, 0.46, 24)} material={sleeve} castShadow />
        <mesh geometry={ring(0.3, 0.04)} material={trim} position={[0, -0.46, 0]} />
        <mesh geometry={taper(ARM.r, ARM.rE, ARM.upper)} material={skin} castShadow />
        <group position={[0, -ARM.upper, 0]} rotation={[elbow, 0, 0]}>
          <mesh geometry={ball(ARM.rE, 16, 12)} material={skin} castShadow />
          <mesh geometry={taper(ARM.rE, ARM.rW, ARM.fore)} material={skin} castShadow />
          <group position={[0, -ARM.fore, 0]} rotation={[0, side * open * 1.45, 0]}>
            <mesh geometry={ball(ARM.rW, 16, 10)} material={skin} />
            {/* cartoon hand: flat palm (faces the body), three fingers + thumb on the front edge */}
            <mesh geometry={ball(1, 16, 12)} material={skin} scale={[0.13, 0.19, 0.2]} position={[0, -0.2, 0]} castShadow />
            {[-1, 0, 1].map((i) => (
              <group key={i} position={[0, -0.31, i * 0.1]} rotation={[-i * 0.2 * (0.3 + open), 0, -side * curl * (1 - 0.15 * i)]}>
                <mesh geometry={finger(0.062, i === 0 ? 0.13 : 0.1)} material={skin} position={[0, -0.09, 0]} castShadow />
              </group>
            ))}
            <group position={[0, -0.15, 0.15]} rotation={[-lerp(0.55, 1.0, open), 0, -side * 0.35 * (1 - open)]}>
              <mesh geometry={finger(0.068, 0.08)} material={skin} position={[0, -0.08, 0]} castShadow />
            </group>
            <group position={[0, -0.2, 0]}>{hand}</group>
          </group>
        </group>
      </group>
    );
  };
  const leg = (side: 1 | -1, rot: V3 = [0, 0, 0]) => {
    const kick = rot[0];
    const knee = p.sitting ? Math.min(1.5, Math.max(0, -kick)) : 0.08 + 0.55 * Math.max(0, kick) + 0.35 * Math.max(0, -kick);
    return (
      <group position={[side * 0.5, 2, 0]} rotation={rot}>
        <mesh geometry={capsule(LEG.r, LEG.thigh)} material={pants} position={[0, -LEG.thigh / 2, 0]} castShadow />
        <group position={[0, -LEG.thigh, 0]} rotation={[knee, 0, 0]}>
          <mesh geometry={capsule(LEG.r * 0.93, LEG.shin)} material={pants} position={[0, -LEG.shin / 2, 0]} castShadow />
          <mesh geometry={ring(LEG.r * 0.95, 0.05)} material={pants} position={[0, -0.4, 0]} />
          <group rotation={[-knee * (p.sitting ? 0 : 0.6), 0, 0]} position={[0, 0, 0]}>
            <mesh geometry={shoeGeo()} material={shoes} castShadow />
            <mesh geometry={soleGeo()} material={mat("plain", CINE_PAL.sole, 0.7)} castShadow />
            <mesh geometry={ball(1, 16, 8)} material={mat("plain", CINE_PAL.sole, 0.5)} scale={[0.22, 0.035, 0.06]} position={[0, -FOOT + 0.27, 0.8]} rotation={[R(-55), 0, 0]} />
          </group>
        </group>
      </group>
    );
  };

  // ---- head ----
  const eyeAt = (s: 1 | -1) => (
    <group position={[s * EYE.x, EYE.y, eyeZ()]}>
      <mesh geometry={ball(EYE.r, 28, 20)} material={eyeMat()} rotation={[-gy, gx, 0]} />
      <group rotation={[upperA, 0, 0]}>
        <mesh geometry={cached("lidU", () => new THREE.SphereGeometry(EYE.r * 1.07, 28, 10, 0, Math.PI * 2, 0, Math.PI / 2))} material={skin} />
        <mesh geometry={cached("lash", () => new THREE.TorusGeometry(EYE.r * 1.08, 0.016, 6, 24, Math.PI).rotateX(Math.PI / 2))} material={ink} />
      </group>
      <group rotation={[lowerA, 0, 0]}>
        <mesh geometry={cached("lidL", () => new THREE.SphereGeometry(EYE.r * 1.055, 28, 8, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2))} material={skin} />
      </group>
      <group position={[s * -0.01, EYE.r + 0.07 + browLift, 0.13]} rotation={[0, s * 0.18, s * -ex.browA + s * -0.06]}>
        <mesh geometry={brow} material={hairMat()} />
      </group>
    </group>
  );
  const nose = onFace(0, -0.14, -0.02);
  const headParts = (
    <group position={[0, HEAD.cy, 0]}>
      <mesh geometry={headGeo()} material={faceM} castShadow />
      {[1, -1].map((s) => (
        <mesh key={s} geometry={ball(1, 16, 12)} material={faceM} scale={[0.08, 0.16, 0.12]} position={[s * HEAD.rx * 1.0, -0.1, -0.02]} rotation={[0, s * R(15), 0]} castShadow />
      ))}
      {eyeAt(1)}
      {eyeAt(-1)}
      <mesh geometry={ball(0.09, 16, 12)} material={faceM} position={nose.toArray()} scale={[1, 0.82, 0.9]} />
      {ms.inner && <mesh geometry={ms.inner} material={mat("plain", CINE_PAL.mouth, 0.5)} />}
      {ms.tongue && <mesh geometry={ms.tongue} material={mat("plain", CINE_PAL.tongue, 0.4)} />}
      {ms.teeth && <mesh geometry={ms.teeth} material={mat("plain", CINE_PAL.teeth, 0.3)} />}
      {ms.line && <mesh geometry={ms.line} material={ink} />}
      <mesh geometry={hair} material={hairMat()} castShadow />
      {look.bags && [1, -1].map((s) => <mesh key={s} geometry={ball(1, 12, 8)} material={mat("plain", "#8a6a8a", 0.7)} scale={[0.12, 0.035, 0.03]} position={onFace(s * EYE.x, -0.19, -0.012).toArray()} />)}
      <CineHeadAcc acc={acc} sitting={p.sitting} />
      {p.head}
    </group>
  );

  // ---- badge placement on the shirt surface ----
  const bx = 0.5, by = 3.35;
  const br = profR(bg.pts, by);
  const bz = DEPTH * Math.sqrt(Math.max(0, br * br - bx * bx));
  const bAng = Math.atan2(bx / (br * br), bz / (DEPTH * DEPTH * br * br));

  return (
    <group position={p.pos} rotation={[0, p.rotY, 0]} scale={p.scale} userData={{ robo: { kind: "actor", name: p.name ?? `vai áo ${look.shirt}`, sit: p.sitting, lift: p.lift, talk: !!p.talking } }}>
      <group position={[0, p.lift, 0]} scale={[1 / Math.sqrt(p.squash), p.squash, 1 / Math.sqrt(p.squash)]}>
       <group position={[0, -DROP, 0]}>
        {leg(1, pose.legL)}
        {leg(-1, pose.legR)}
        <mesh geometry={bg.pants} material={pants} castShadow />
        {bg.belt && (
          <>
            <mesh geometry={bg.belt} material={mat("plain", look.belt!, 0.5)} castShadow />
            <mesh geometry={cached("buckle", () => new THREE.TorusGeometry(0.1, 0.03, 8, 4).rotateZ(Math.PI / 4).scale(1.3, 1, 1))} material={mat("metal", CINE_PAL.gold, 0.3)} position={[0, 2.2, DEPTH * 0.995 + 0.025]} />
          </>
        )}
        {acc.skirt && !p.sitting && <mesh geometry={cached("skirt", () => lathe([[0.97, 2.35], [1.12, 1.9], [1.32, 1.4], [1.3, 1.36]], 0.82, 0.03).g)} material={mat("cloth", acc.skirt, 0.8)} castShadow />}
        {p.hip}
        <group position={[0, 2, 0]} rotation={pose.torso ?? [0, 0, 0]}>
          <group position={[0, -2, 0]}>
            <mesh geometry={bg.shirt} material={shirt} castShadow />
            <mesh geometry={cached(`hem|${bg.hem}`, () => new THREE.TorusGeometry(bg.hemR, 0.035, 6, 48).rotateX(Math.PI / 2).scale(1, 1, DEPTH).translate(0, bg.hem + 0.02, 0))} material={trim} />
            {bg.collar && <mesh geometry={bg.collar} material={trim} castShadow />}
            {bg.vneck && <mesh geometry={bg.vneck} material={trim} />}
            {look.badge && <mesh geometry={starGeo()} material={mat("metal", CINE_PAL.gold, 0.28)} position={[bx, by, bz]} rotation={[0, bAng, 0]} />}
            <CineBodyAcc acc={acc} />
            {p.body}
            {arm(1, pose.armL, p.handL)}
            {arm(-1, pose.armR, p.handR)}
            <group position={[0, 4, 0]} rotation={pose.head ?? [0, 0, 0]}>
              <mesh geometry={capsule(0.25, 0.3)} material={skin} position={[0, 0.12, 0]} />
              <group scale={hs * HEADK}>{headParts}</group>
            </group>
          </group>
        </group>
       </group>
      </group>
    </group>
  );
};

// ---------------- accessories (soft versions; cape / long hair reuse the Actor ones) ----------------
const CineHeadAcc = ({ acc, sitting }: { acc: Acc; sitting: boolean }) => {
  const frame = (c: string) => mat("metal", c, 0.35);
  return (
    <>
      {acc.longHair && (
        <group position={[0, -0.12, -0.05]}>
          <LongHair {...acc.longHair} trail={acc.longHair.trail ?? !sitting} len={acc.longHair.len ?? (sitting ? 3.4 : 5)} />
        </group>
      )}
      {acc.bow && (
        <group position={[0, HEAD.ry + 0.12, -0.05]} rotation={[0, acc.bow.wobble ?? 0, 0]}>
          {[-1, 1].map((s) => <mesh key={s} geometry={ball(1, 20, 14)} material={mat("cloth", acc.bow!.color ?? "#ff3d8b", 0.7)} scale={[0.32, 0.22, 0.1]} position={[s * 0.3, 0.04, 0]} rotation={[0, 0, s * R(-18)]} castShadow />)}
          <mesh geometry={ball(0.12)} material={mat("cloth", shade(acc.bow.color ?? "#ff3d8b", 0.85), 0.7)} />
        </group>
      )}
      {acc.braid &&
        Array.from({ length: acc.braid.n ?? 8 }, (_, i) => (
          <mesh key={i} geometry={ball(0.17, 16, 12)} material={mat("cloth", acc.braid!.color ?? "#7a4a2a", 0.6)} scale={[1, 1.15, 1]} position={[0, -0.25 - i * 0.27, -HEAD.rz - 0.08 - i * 0.02]} castShadow />
        ))}
      {(acc.glasses || acc.sunglasses) &&
        [1, -1].map((s) => (
          <group key={s} position={[s * EYE.x, EYE.y, headZ(EYE.x, EYE.y) + 0.07]}>
            <mesh geometry={cached("rim", () => new THREE.TorusGeometry(0.2, 0.025, 8, 28))} material={frame(acc.glasses ?? "#111114")} />
            {acc.sunglasses && <mesh geometry={cached("lens", () => new THREE.CircleGeometry(0.2, 28))} material={mat("plain", "#16161c", 0.15)} />}
          </group>
        ))}
      {(acc.glasses || acc.sunglasses) && <mesh geometry={capsule(0.02, 0.1)} material={frame(acc.glasses ?? "#111114")} rotation={[0, 0, Math.PI / 2]} position={[0, EYE.y + 0.03, headZ(0, 0) + 0.07]} />}
      {acc.hat && (
        <group position={[0, HEAD.ry * 0.78, 0]}>
          <mesh geometry={cached("hat", () => lathe([[0.0, 0.62], [0.55, 0.6], [0.66, 0.35], [0.7, 0.05], [0.72, 0.0]], 1).g)} material={mat("cloth", acc.hat.color, 0.7)} castShadow />
          {acc.hat.brim !== false && <mesh geometry={cached("brim", () => lathe([[0.7, 0.03], [1.05, 0.0], [1.08, -0.03], [0.7, -0.01]], 1).g)} material={mat("cloth", acc.hat.color, 0.7)} castShadow />}
        </group>
      )}
    </>
  );
};

const CineBodyAcc = ({ acc }: { acc: Acc }) => (
  <>
    {acc.cape && (
      <group position={[0, 0, -0.2]}>
        <Cape {...acc.cape} />
      </group>
    )}
    {acc.ruler && <CineRuler />}
    {acc.backpack && <mesh geometry={ball(1, 24, 16)} material={mat("cloth", acc.backpack, 0.8)} scale={[0.75, 0.8, 0.32]} position={[0, 3.0, -0.88]} castShadow />}
    {acc.tie && <mesh geometry={cached("tie", () => lathe([[0.0, 2.7], [0.13, 2.85], [0.1, 3.6], [0.07, 3.95], [0.0, 3.98]], 0.25).g)} material={mat("cloth", acc.tie, 0.6)} position={[0, 0, 0.74]} castShadow />}
  </>
);

/** Wooden ruler slung diagonally across the back (rounded slab, red/black ticks). */
const CineRuler = () => (
  <group position={[0, 3.0, -0.84]} rotation={[0, Math.PI, R(35)]}>
    <mesh geometry={cached("rulerSlab", () => new THREE.CapsuleGeometry(0.2, 2.1, 4, 12).scale(1, 1, 0.22))} material={mat("plain", "#e6bf78", 0.55)} castShadow />
    {Array.from({ length: 21 }, (_, i) => (
      <mesh key={i} geometry={capsule(0.012, i % 5 === 0 ? 0.16 : 0.07)} material={mat("plain", i % 5 === 0 ? "#d8463a" : "#2a2420", 0.6)} rotation={[0, 0, Math.PI / 2]} position={[-0.2 + (i % 5 === 0 ? 0.1 : 0.055), -1.0 + i * 0.1, 0.05]} />
    ))}
  </group>
);

// ---------------- public component (same props as Actor) ----------------
const seedOf = (s: string) => [...s].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 997, 7) / 97;

/** Props of CineActor: ActorProps (look, at, rotz, t, act, pose, face, acc, scale, sit, name, idle, seed, attachments)
 *  + style: "roblox" (default, classic blocky Roblox figure as a premium bevelled cine toy) | "toon" (soft rounded toy). */
export type CineActorProps = ActorProps & { style?: "toon" | "roblox" };

/** Cinematic toy-style actor, drop-in for <Actor> (WebGPU projects only): same props, same perform() acts/poses. */
export const CineActor = ({ style = "roblox", ...a }: CineActorProps) => (style === "toon" ? <CineToonActor {...a} /> : <CineRobloxActor {...a} />);

const CineToonActor = (a: ActorProps) => {
  const scale = (a.scale ?? 1) * HEIGHT;
  const z = a.at[2] ?? 0;
  let at: [number, number, number] = [a.at[0], a.at[1], z];
  let rotz = a.rotz ?? 0;
  let pose: Pose = a.pose ?? {};
  const seed = a.seed ?? seedOf(a.look.shirt + a.look.hairColor);
  let live = { blink: false, mouth: 0, lift: 0, squash: 1, talking: false, seated: a.sit !== undefined };
  if (a.t !== undefined) {
    const pf = perform(a.t, { at, rotz, pose, acts: (a.act ?? []) as Act[], idle: a.idle !== false, seed, sitting: a.sit !== undefined, scale, sit: a.sit, seatDrop: 2 - DROP - LEG.r });
    at = pf.at;
    rotz = pf.rotz;
    pose = pf.pose;
    live = { blink: pf.blink, mouth: pf.mouth, lift: pf.lift, squash: pf.squash, talking: pf.talking, seated: pf.seated };
  }
  pose = { ...pose };
  let pos: V3 = B(at[0], at[1], z);
  if (a.sit !== undefined) {
    pose.legL = pose.legL ?? [R(-80), 0, R(4)];
    pose.legR = pose.legR ?? [R(-80), 0, R(-4)];
    pos = B(at[0], at[1], a.sit - (2 - DROP - LEG.r) * scale + z); // thighs rest on the seat
  }
  return (
    <CineBody
      look={a.look} pose={pose} pos={pos} rotY={R(rotz)} scale={scale} face={a.face ?? a.look.face} blink={live.blink} mouth={live.mouth}
      t={a.t ?? 0} seed={seed} name={a.name} sitting={live.seated} talking={live.talking} lift={live.lift} squash={live.squash} acc={a.acc ?? {}}
      head={a.head} body={a.body} hip={a.hip} handR={a.handR} handL={a.handL}
    />
  );
};

/** Triangle count of one CineActor look (geometry only, for budgets). */
export const cineTriangles = (look: Look) => {
  const tri = (g?: THREE.BufferGeometry) => (g ? (g.index ? g.index.count : g.attributes.position.count) / 3 : 0);
  const b = bodyGeo(look);
  const hand = tri(ball(ARM.rW, 16, 10)) + tri(ball(1, 16, 12)) + tri(finger(0.062, 0.13)) + 2 * tri(finger(0.062, 0.1)) + tri(finger(0.068, 0.08));
  const limb = 2 * (tri(ball(0.3, 24, 14)) + tri(taper(0.3, 0.3, 0.46, 24)) + tri(ring(0.3, 0.04)) + tri(taper(ARM.r, ARM.rE, ARM.upper)) + tri(ball(ARM.rE, 16, 12)) + tri(taper(ARM.rE, ARM.rW, ARM.fore)) + hand)
    + 2 * (tri(capsule(LEG.r, LEG.thigh)) + tri(capsule(LEG.r * 0.93, LEG.shin)) + tri(ring(LEG.r * 0.95, 0.05)) + tri(shoeGeo()) + tri(soleGeo()));
  const face = tri(headGeo()) + 2 * (tri(ball(EYE.r, 28, 20)) + 2 * 28 * 10 * 2 + 300 + tri(browGeo("#000000"))) + 600;
  return Math.round(tri(b.shirt) + tri(b.pants) + tri(b.belt) + tri(b.collar) + tri(b.vneck) + limb + face + tri(hairGeo(look)));
};
