// CineActor style="roblox": the classic blocky Roblox figure (same silhouette, proportions and joints as RobloxChar in
// lib/Roblox.tsx) rebuilt as a premium collectible toy for the "cine" look (WebGPU only: node materials in TSL).
// Every block is a bevelled rounded box with smooth normals; sculpted details are separate bevelled pieces (collar, V trim,
// sleeve cuffs, hem/belt + buckle, pockets, pant cuffs, shoe soles and toe caps). Materials: cotton shirt with weave and
// stitched trim, denim pants (twill), rubber soles, glossy toy-plastic skin with warm grazing glow, block-clump hair with
// sheen. The face is a crisp vector decal (canvas) baked into the head's shader by front projection — no transparency.
// Frame like RobloxChar: faces +Z, up +Y, hips (0,2,0), shoulders (±1.5,3.95,0), neck (0,4,0); a hidden R15-style knee
// (only bends when sitting) lets the shins hang off a seat. Geometry/materials/textures are cached; per frame only
// transforms change and the head material is swapped between cached face states.
import type { ReactNode } from "react";
import * as THREE from "three/webgpu";
import { abs, float, fract, materialColor, min, mix, mx_noise_float, normalView, positionLocal, positionViewDirection, sin, smoothstep, step, texture, uv, vec2, vec3, vertexColor } from "three/tsl";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, R, type V3 } from "../kit";
import { type Act, type ArmOv, type GestureV2, perform } from "../motion";
import type { Face, Look, Pose } from "../Roblox";
import { type Acc, type ActorProps, Cape, HEIGHT, LongHair } from "../actor";
import { bumpNormal } from "./materials";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;

// ---------------- palette ----------------
const RBX = {
  skin: "#f3c63f", // Roblox yellow #f7d21e, warmed/softened for the cine grade
  ink: "#1f1614",
  mouth: "#3b1217",
  tongue: "#e2566c",
  teeth: "#fbf7ef",
  sole: "#f1ede4",
  gold: "#f0b52e",
};
const ROBLOX_YELLOW = "#f7d21e";
const skinOf = (s: string) => (s.toLowerCase() === ROBLOX_YELLOW ? RBX.skin : s);
const shade = (hex: string, k: number) => "#" + new THREE.Color(hex).multiplyScalar(k).getHexString();
const lighten = (hex: string, k: number) => "#" + new THREE.Color(hex).lerp(new THREE.Color("#ffffff"), k).getHexString();

// ---------------- material node graphs (one per kind; colour from material.color) ----------------
const pl = positionLocal;
const rim = float(1).sub(normalView.dot(positionViewDirection).clamp(0, 1));
const nz = (p: N, f: number) => mx_noise_float(vec3(p).mul(f));
// toy plastic skin: warm light bleeding at grazing angles (fake wrap/subsurface) + a little base warmth
// shared toy-plastic gloss (one TSL node for every glossy part): a soft view-space key highlight from upper-left-front
// (broad lobe + tight hot spot, like a softbox reflection on a vinyl figure) and a thin cool rim. Added as emission so it
// stays in the standard lighting path (no extra material type).
const KEY_DIR = vec3(-0.38, 0.62, 0.68).normalize();
const keyDot = normalView.dot(KEY_DIR).clamp(0, 1);
const GLOSS_EM = vec3(1.0, 0.97, 0.92).mul(keyDot.pow(18).mul(0.1).add(keyDot.pow(90).mul(0.22))).add(vec3(0.75, 0.85, 1.0).mul(rim.pow(4).mul(0.08)));
const SKIN_EM = materialColor.mul(vec3(1.0, 0.5, 0.22)).mul(rim.pow(2.4).mul(0.3).add(0.045)).add(GLOSS_EM);
// cotton: soft weave noise + slow mottling, sheen at grazing angles, tiny bump
const cottonH = nz(pl, 46).mul(0.6).add(nz(pl, 9).mul(0.4));
const COTTON_COLOR = materialColor.mul(nz(pl, 46).mul(0.03).add(nz(pl, 2.2).mul(0.045)).add(1)).mul(rim.pow(3).mul(0.22).add(1));
const COTTON_N = bumpNormal(cottonH.mul(0.0016));
// denim: diagonal twill ridges + vertical slub streaks + slow fading
const twill = sin(pl.x.add(pl.z).add(pl.y).mul(52));
const slub = nz(vec3(pl.x.mul(3), pl.y.mul(18), pl.z.mul(3)), 1);
const DENIM_COLOR = materialColor.mul(twill.mul(0.035).add(slub.mul(0.05)).add(nz(pl, 1.1).mul(0.07)).add(1)).mul(rim.pow(3).mul(0.18).add(1));
const DENIM_N = bumpNormal(twill.mul(0.0012).add(slub.mul(0.0008)));
// stitched band (cuffs, hem, collar trim, pockets): two dashed thread lines along the band (uv.v = across the band)
const vv = uv().y;
const lineK = float(1).sub(smoothstep(0.03, 0.065, abs(vv.sub(0.22)))).add(float(1).sub(smoothstep(0.03, 0.065, abs(vv.sub(0.78)))));
const dashU = fract(pl.x.add(pl.z).mul(10));
const dash = smoothstep(0.2, 0.3, dashU).mul(float(1).sub(smoothstep(0.7, 0.8, dashU)));
const stitchK = lineK.mul(dash).clamp(0, 1);
// seam groove right next to each band edge (a sunken fold line, so the seam reads in the lighting, not only in colour)
const edgeK = float(1).sub(smoothstep(0.0, 0.09, min(vv, float(1).sub(vv))));
const STITCH_COLOR = mix(COTTON_COLOR, materialColor.mul(1.3).add(0.06), stitchK.mul(0.55)).mul(float(1).sub(edgeK.mul(0.18)));
const STITCH_N = bumpNormal(cottonH.mul(0.0012).add(stitchK.mul(0.009)).sub(edgeK.mul(0.012)));
// rubber sole: matte with fine grain; side tread lines along the sole height
const SOLE_COLOR = materialColor.mul(nz(pl, 60).mul(0.04).add(1));
const SOLE_N = bumpNormal(nz(pl, 60).mul(0.0012).add(smoothstep(0.6, 0.95, sin(pl.y.mul(160))).mul(0.002)));
// hair: baked vertex colours (root → tip), strand streaks, soft highlight band
const streak = nz(vec3(pl.x.mul(30), pl.y.mul(4), pl.z.mul(30)), 1).mul(0.1).add(1);
const ny = normalView.y;
const hband = smoothstep(0.25, 0.5, ny).mul(float(1).sub(smoothstep(0.55, 0.85, ny)));
const HAIR_COLOR = vertexColor().mul(streak).mul(hband.mul(streak.sub(0.9).mul(2.5)).mul(0.5).add(1));
const HAIR_N = bumpNormal(nz(vec3(pl.x.mul(40), pl.y.mul(6), pl.z.mul(40)), 1).mul(0.002));

type Kind = "skin" | "cotton" | "stitch" | "denim" | "leather" | "sole" | "plain" | "gloss" | "metal" | "satin" | "drop";
const matCache = new Map<string, THREE.Material>();
const mat = (kind: Kind, c: string): THREE.Material => {
  const key = `${kind}|${c}`;
  let m = matCache.get(key);
  if (m) return m;
  const phys = new THREE.MeshPhysicalNodeMaterial({ color: c });
  phys.metalness = 0;
  switch (kind) {
    case "skin":
      phys.roughness = 0.36;
      phys.clearcoat = 0.35;
      phys.clearcoatRoughness = 0.28;
      phys.emissiveNode = SKIN_EM;
      break;
    case "cotton":
    case "satin":
      phys.roughness = kind === "satin" ? 0.5 : 0.82;
      phys.colorNode = COTTON_COLOR;
      phys.normalNode = COTTON_N;
      phys.sheen = 1;
      phys.sheenColor = new THREE.Color(c).lerp(new THREE.Color("#ffffff"), kind === "satin" ? 0.6 : 0.4);
      phys.sheenRoughness = kind === "satin" ? 0.3 : 0.5;
      break;
    case "stitch":
      phys.roughness = 0.8;
      phys.colorNode = STITCH_COLOR;
      phys.normalNode = STITCH_N;
      phys.sheen = 0.8;
      phys.sheenColor = new THREE.Color(c).lerp(new THREE.Color("#ffffff"), 0.4);
      phys.sheenRoughness = 0.5;
      break;
    case "denim":
      phys.roughness = 0.86;
      phys.colorNode = DENIM_COLOR;
      phys.normalNode = DENIM_N;
      phys.sheen = 0.6;
      phys.sheenColor = new THREE.Color(c).lerp(new THREE.Color("#ffffff"), 0.35);
      phys.sheenRoughness = 0.6;
      break;
    case "leather":
      phys.roughness = 0.42;
      phys.clearcoat = 0.45;
      phys.clearcoatRoughness = 0.3;
      break;
    case "sole":
      phys.roughness = 0.9;
      phys.colorNode = SOLE_COLOR;
      phys.normalNode = SOLE_N;
      break;
    case "gloss":
      phys.roughness = 0.12;
      phys.clearcoat = 1;
      phys.clearcoatRoughness = 0.05;
      break;
    case "metal":
      phys.metalness = 0.85;
      phys.roughness = 0.28;
      break;
    case "drop":
      // water drop / tear: bright cyan body, glassy highlight, glows a little so it reads on yellow skin
      phys.roughness = 0.08;
      phys.clearcoat = 1;
      phys.clearcoatRoughness = 0.04;
      phys.emissiveNode = materialColor.mul(0.35).add(GLOSS_EM.mul(2.2)).add(vec3(0.6, 0.85, 1).mul(rim.pow(2).mul(0.35)));
      break;
    default:
      phys.roughness = 0.55;
  }
  m = phys;
  matCache.set(key, m);
  return m;
};
let hairInst: THREE.Material | null = null;
const hairMat = () => {
  if (!hairInst) {
    const m = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.4 });
    m.colorNode = HAIR_COLOR;
    m.normalNode = HAIR_N;
    m.sheen = 0.7;
    m.sheenColor = new THREE.Color("#fff3d6");
    m.sheenRoughness = 0.35;
    m.clearcoat = 0.25;
    m.clearcoatRoughness = 0.35;
    hairInst = m;
  }
  return hairInst;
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
/** Rounded (bevelled) box with smooth normals, size [x, y, z], bevel radius r. */
const rbox = (s: V3, r: number, seg = 3) => cached(`rb|${s.join()}|${r}|${seg}`, () => new RoundedBoxGeometry(s[0], s[1], s[2], seg, Math.min(r, Math.min(...s) / 2 - 1e-4)));
/** Rounded cylinder (lathe): radii top/bottom, height h, bevel b, centred on y=0. */
const rcyl = (rt: number, rb: number, h: number, b: number, seg = 32) =>
  cached(`rc|${rt}|${rb}|${h}|${b}|${seg}`, () => {
    const pts: THREE.Vector2[] = [new THREE.Vector2(0, -h / 2)];
    for (let i = 0; i <= 4; i++) {
      const a = -Math.PI / 2 + (i / 4) * (Math.PI / 2);
      pts.push(new THREE.Vector2(rb - b + Math.cos(a) * b, -h / 2 + b + Math.sin(a) * b));
    }
    for (let i = 0; i <= 4; i++) {
      const a = (i / 4) * (Math.PI / 2);
      pts.push(new THREE.Vector2(rt - b + Math.cos(a) * b, h / 2 - b + Math.sin(a) * b));
    }
    pts.push(new THREE.Vector2(0, h / 2));
    return new THREE.LatheGeometry(pts, seg);
  });
const ring = (r: number, tube: number) => cached(`ring|${r}|${tube}`, () => new THREE.TorusGeometry(r, tube, 10, 32));
const ball = (r: number) => cached(`ball|${r}`, () => new THREE.SphereGeometry(r, 20, 14));
const starGeo = () =>
  cached("star", () => {
    const s = new THREE.Shape();
    for (let i = 0; i < 10; i++) {
      const r = i % 2 ? 0.075 : 0.17, a = Math.PI / 2 + (i * Math.PI) / 5;
      if (i) s.lineTo(Math.cos(a) * r, Math.sin(a) * r);
      else s.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    return new THREE.ExtrudeGeometry(s, { depth: 0.03, bevelEnabled: true, bevelThickness: 0.018, bevelSize: 0.016, bevelSegments: 2 });
  });

type MP = { g: THREE.BufferGeometry; m: THREE.Material; p?: V3; r?: V3; s?: V3 | number; cast?: boolean };
const M = ({ g, m, p, r, s, cast = true }: MP) => <mesh geometry={g} material={m} position={p} rotation={r} scale={s} castShadow={cast} receiveShadow />;

// ---------------- face v2: expressive vector decal (canvas), baked into the head material by front projection ----------------
// Canvas 256×256 covers FACE_W head units, centred FACE_Y below the head centre (like RobloxChar's FaceDecal). Eyes: white
// sclera, gradient iris, pupil, two highlights, skin-coloured lids (smooth blink = quantised lid levels; angry/sad slants),
// lower-lid squint, lash flick; thick capsule brows; filled mouths with teeth + tongue. Sweat drops, tear streams and dizzy
// stars are small glossy geometry on the head (FaceFx).
const FACE_W = 1.05, FACE_Y = -0.04;
const HEAD_S: V3 = [1.22, 1.18, 1.18];
const HEAD_R = 0.3;
type EyeKind = "open" | "happy" | "closed" | "squeeze" | "spiral";
type Eye = { kind: EyeKind; rx: number; ry: number; iris: number; top: number; slant: number; bot: number; wet?: boolean };
type Brow = { y: number; tilt: number; arch: number; w: number };
type MouthKind = "smile" | "grin" | "open" | "scream" | "wail" | "O" | "wobble" | "frown" | "flat" | "line" | "grit" | "side";
type Mouth = { kind: MouthKind; open: number; w: number };
type Expr = {
  eye: Eye; brow: Brow; browR?: Partial<Brow>; mouth: Mouth; talk?: (l: number) => Mouth;
  blush: number; sweat?: number; tears?: boolean; gloom?: boolean; shy?: boolean; stars?: boolean; gaze?: [number, number];
};
const eye = (o: Partial<Eye> = {}): Eye => ({ kind: "open", rx: 21, ry: 25, iris: 0.6, top: 0, slant: 0, bot: 0, ...o });
const brow = (y: number, tilt: number, arch = 3, w = 9): Brow => ({ y, tilt, arch, w });
const mo = (kind: MouthKind, open = 0, w = 26): Mouth => ({ kind, open, w });
const OPEN_KINDS: MouthKind[] = ["grin", "open", "scream", "wail"];
/** Talk levels (1 = slit, 2 = mid, 3 = wide): open mouths keep their shape and pulse; closed ones open into a talk mouth. */
const talkOf = (ex: Expr, l: number): Mouth => {
  if (ex.talk) return ex.talk(l);
  const m = ex.mouth;
  if (OPEN_KINDS.includes(m.kind)) return { ...m, open: Math.max(6, m.open) * (0.55 + 0.22 * l) };
  if (m.kind === "O") return { ...m, open: m.open * (0.6 + 0.2 * l) };
  return { kind: "open", open: [0, 5, 12, 19][l] ?? 12, w: Math.max(20, m.w * 0.9) };
};
/** Faces: the Roblox.tsx set (old names keep working, drawn with the v2 art) + expressive v2 names. Pass face={"panic"}. */
export type RbxFace =
  | Face | "sad" | "angry" | "laughing" | "shocked" | "panic" | "scared" | "worried" | "crying" | "cry"
  | "embarrassed" | "dizzy" | "determined" | "thinking";
export const RBX_FACES: RbxFace[] = [
  "happy", "laughing", "smile", "surprised", "shocked", "panic", "scared", "worried", "crying", "sad",
  "angry", "embarrassed", "dizzy", "determined", "thinking", "stern", "sleep",
];
const LAUGH: Expr = { eye: eye({ kind: "happy" }), brow: brow(52, 0.22, 6), mouth: mo("grin", 26, 36), blush: 0.9, talk: (l) => mo("grin", 18 + l * 5, 36) };
const SHOCK: Expr = { eye: eye({ rx: 25, ry: 31, iris: 0.3 }), brow: brow(40, 0.28, 7, 10), mouth: mo("scream", 32, 28), blush: 0.15, gloom: true, sweat: 1 };
const CRY: Expr = { eye: eye({ kind: "squeeze" }), brow: brow(54, 0.62, 0, 10), mouth: mo("wail", 22, 30), blush: 0.7, tears: true };
const EXPR: Record<RbxFace, Expr> = {
  happy: { eye: eye({ bot: 0.3 }), brow: brow(56, 0.12, 5), mouth: mo("grin", 16, 30), blush: 0.75 },
  smile: { eye: eye({ bot: 0.14 }), brow: brow(60, 0.06, 4), mouth: mo("smile", 0, 26), blush: 0.55 },
  laugh: LAUGH,
  laughing: LAUGH,
  surprised: { eye: eye({ rx: 22, ry: 28, iris: 0.48 }), brow: brow(44, 0.12, 9), mouth: mo("O", 14), blush: 0.35 },
  shock: SHOCK,
  shocked: SHOCK,
  sleep: { eye: eye({ kind: "closed" }), brow: brow(66, -0.05, 1), mouth: mo("line", 0, 14), blush: 0.4, talk: (l) => (l >= 2 ? mo("O", 6 + l * 2) : mo("line", 0, 14)) },
  stern: { eye: eye({ top: 0.3, slant: 0.18, iris: 0.62 }), brow: brow(64, -0.42, 1, 10), mouth: mo("flat", 0, 24), blush: 0 },
  sad: { eye: eye({ top: 0.22, slant: -0.4, iris: 0.62, wet: true }), brow: brow(60, 0.55, -1), mouth: mo("frown", 0, 22), blush: 0.3, gaze: [0, 0.6] },
  angry: { eye: eye({ top: 0.4, slant: 0.6, iris: 0.5 }), brow: brow(70, -0.8, -2, 11), mouth: mo("grit", 14, 24), blush: 0 },
  panic: { eye: eye({ rx: 25, ry: 31, iris: 0.34 }), brow: brow(42, 0.66, 2, 10), mouth: mo("scream", 40, 28), blush: 0.2, gloom: true, sweat: 3 },
  scared: { eye: eye({ rx: 22, ry: 27, iris: 0.4, wet: true }), brow: brow(48, 0.58, 1, 10), mouth: mo("wobble", 0, 24), blush: 0.15, gloom: true, sweat: 2 },
  worried: { eye: eye({ top: 0.1, slant: -0.25, iris: 0.56 }), brow: brow(54, 0.52, 1), mouth: mo("wobble", 0, 18), blush: 0.3, sweat: 1 },
  crying: CRY,
  cry: CRY,
  embarrassed: { eye: eye({ bot: 0.26, iris: 0.56, top: 0.08 }), brow: brow(56, 0.38, 2), mouth: mo("wobble", 0, 15), blush: 1, shy: true, sweat: 1, gaze: [0.9, 0.5] },
  dizzy: { eye: eye({ kind: "spiral" }), brow: brow(54, 0.3, 4), mouth: mo("wobble", 0, 22), blush: 0.4, stars: true },
  determined: { eye: eye({ top: 0.3, slant: 0.42, bot: 0.12, iris: 0.6 }), brow: brow(64, -0.55, 0, 11), mouth: mo("grin", 9, 24), blush: 0.2 },
  thinking: { eye: eye({ iris: 0.55 }), brow: brow(60, -0.2, 2), browR: { y: 46, tilt: 0.15, arch: 6 }, mouth: mo("side", 0, 14), blush: 0.3, gaze: [0.6, -0.8] },
};
const exprOf = (f: RbxFace) => EXPR[f] ?? EXPR.smile;

/** v2 face scale (round 2): target-style BIG eyes / brows / mouths. */
const EYE_K = 1.56, BROW_K = 1.5, MOUTH_K = 1.75, BROW_DY = -18;
const drawEye = (c: CanvasRenderingContext2D, cx: number, cy: number, side: number, e: Eye, lid: number, gx: number, gy: number, skin: string) => {
  const rx = e.rx * EYE_K, ry = e.ry * EYE_K;
  c.strokeStyle = RBX.ink;
  const top = 1 - (1 - e.top) * lid;
  const flick = (fy: number) => {
    c.lineWidth = 4.5;
    c.beginPath();
    c.moveTo(cx + side * rx * 0.86, fy + 1);
    c.lineTo(cx + side * (rx + 6), fy - 5);
    c.stroke();
  };
  if (e.kind === "closed" || (e.kind === "open" && top > 0.86)) {
    c.lineWidth = 6.5;
    c.beginPath();
    c.moveTo(cx - rx, cy + 2);
    c.quadraticCurveTo(cx, cy + 13, cx + rx, cy + 2);
    c.stroke();
    flick(cy + 4);
    return;
  }
  if (e.kind === "happy") {
    c.lineWidth = 8;
    c.beginPath();
    c.moveTo(cx - rx, cy + 7);
    c.quadraticCurveTo(cx, cy - 18, cx + rx, cy + 7);
    c.stroke();
    return;
  }
  if (e.kind === "squeeze") {
    const d = -side; // tip points toward the nose: > <
    c.lineWidth = 7.5;
    c.beginPath();
    c.moveTo(cx - d * rx * 0.75, cy - ry * 0.5);
    c.lineTo(cx + d * rx * 0.7, cy + 1);
    c.lineTo(cx - d * rx * 0.75, cy + ry * 0.5);
    c.stroke();
    return;
  }
  if (e.kind === "spiral") {
    c.lineWidth = 4.2;
    c.beginPath();
    for (let k = 0; k <= 64; k++) {
      const a = (k / 64) * Math.PI * 5 * side, r = (k / 64) * rx;
      const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r * (ry / rx);
      if (k) c.lineTo(x, y);
      else c.moveTo(x, y);
    }
    c.stroke();
    return;
  }
  const sclera = (grow = 0) => {
    c.beginPath();
    c.ellipse(cx, cy, rx + grow, ry + grow, 0, 0, Math.PI * 2);
  };
  sclera();
  const sg = c.createLinearGradient(0, cy - ry, 0, cy + ry);
  sg.addColorStop(0, "#d6d2e2");
  sg.addColorStop(0.34, "#ffffff");
  sg.addColorStop(1, "#f4f2f8");
  c.fillStyle = sg;
  c.fill();
  c.save();
  sclera();
  c.clip();
  const ir = rx * e.iris;
  const ix = cx + gx * (rx - ir) * 0.85, iy = cy + ry * 0.06 + gy * (ry - ir) * 0.6;
  const ig = c.createLinearGradient(0, iy - ir, 0, iy + ir);
  ig.addColorStop(0, "#0c0705");
  ig.addColorStop(0.6, "#22140c");
  ig.addColorStop(1, "#4a301c");
  c.fillStyle = ig;
  c.beginPath();
  c.arc(ix, iy, ir, 0, Math.PI * 2);
  c.fill();
  c.fillStyle = "#070404";
  c.beginPath();
  c.arc(ix, iy - ir * 0.05, ir * 0.52, 0, Math.PI * 2);
  c.fill();
  c.fillStyle = "#ffffff";
  c.beginPath();
  c.ellipse(ix - ir * 0.34, iy - ir * 0.38, Math.max(2.2, ir * 0.36), Math.max(1.9, ir * 0.3), -0.5, 0, Math.PI * 2);
  c.fill();
  c.beginPath();
  c.arc(ix + ir * 0.38, iy + ir * 0.4, Math.max(1.2, ir * 0.14), 0, Math.PI * 2);
  c.fill();
  if (e.wet) {
    c.fillStyle = "rgba(140,200,255,0.78)";
    c.beginPath();
    c.ellipse(cx, cy + ry * 0.98, rx * 0.95, ry * 0.3, 0, 0, Math.PI * 2);
    c.fill();
    c.fillStyle = "#ffffff";
    c.beginPath();
    c.arc(ix + ir * 0.05, iy - ir * 0.72, Math.max(1, ir * 0.1), 0, Math.PI * 2);
    c.fill();
  }
  c.restore();
  c.lineWidth = 5.2;
  sclera();
  c.stroke();
  // lids (skin colour), clipped to the eye
  const x0 = cx - rx - 4, x1 = cx + rx + 4;
  const base = cy - ry + 2 * ry * top;
  const yl = (x: number) => base + e.slant * (x - cx) * -side;
  c.save();
  sclera(3);
  c.clip();
  if (top > 0.02) {
    c.fillStyle = skin;
    c.beginPath();
    c.moveTo(x0, cy - ry - 8);
    c.lineTo(x1, cy - ry - 8);
    c.lineTo(x1, yl(x1));
    c.lineTo(x0, yl(x0));
    c.closePath();
    c.fill();
    c.lineWidth = 6;
    c.beginPath();
    c.moveTo(x0, yl(x0));
    c.lineTo(x1, yl(x1));
    c.stroke();
  }
  if (e.bot > 0) {
    const yb = cy + ry - 2 * ry * e.bot;
    c.fillStyle = skin;
    c.beginPath();
    c.moveTo(x0, cy + ry + 8);
    c.lineTo(x0, yb + 6);
    c.quadraticCurveTo(cx, yb - 8, x1, yb + 6);
    c.lineTo(x1, cy + ry + 8);
    c.closePath();
    c.fill();
    c.lineWidth = 4;
    c.beginPath();
    c.moveTo(x0, yb + 6);
    c.quadraticCurveTo(cx, yb - 8, x1, yb + 6);
    c.stroke();
  }
  c.restore();
  if (top <= 0.02) {
    c.lineWidth = 6.5;
    c.beginPath();
    c.ellipse(cx, cy, rx, ry, 0, Math.PI * 1.1, Math.PI * 1.9);
    c.stroke();
  }
  flick(top > 0.02 ? Math.min(yl(cx + side * rx * 0.86), cy) : cy - ry * 0.55);
};

const drawMouth = (c: CanvasRenderingContext2D, m: Mouth, MY: number) => {
  const w = m.w;
  c.strokeStyle = RBX.ink;
  const line = (lw: number, f: () => void) => {
    c.lineWidth = lw;
    c.beginPath();
    f();
    c.stroke();
  };
  switch (m.kind) {
    case "smile":
      return line(7.5, () => {
        c.moveTo(128 - w, MY - 3);
        c.quadraticCurveTo(128, MY + 17, 128 + w, MY - 3);
      });
    case "frown":
      return line(7, () => {
        c.moveTo(128 - w, MY + 15);
        c.quadraticCurveTo(128, MY - 4, 128 + w, MY + 15);
      });
    case "flat":
      return line(8, () => {
        c.moveTo(128 - w, MY + 7);
        c.quadraticCurveTo(128, MY + 4, 128 + w, MY + 6);
      });
    case "line":
      return line(6, () => {
        c.moveTo(128 - w, MY + 8);
        c.quadraticCurveTo(128, MY + 5, 128 + w, MY + 8);
      });
    case "side":
      return line(6, () => {
        c.moveTo(124 - w * 0.3, MY + 8);
        c.quadraticCurveTo(128 + w * 0.5, MY + 10, 128 + w * 1.4, MY + 1);
      });
    case "wobble":
      return line(6.5, () => {
        for (let k = 0; k <= 28; k++) {
          const x = 128 - w + (2 * w * k) / 28, y = MY + 7 + 3.4 * Math.sin((k / 28) * Math.PI * 4);
          if (k) c.lineTo(x, y);
          else c.moveTo(x, y);
        }
      });
    case "O": {
      const rx = 8 + m.open * 0.4, ry = Math.max(4, m.open * 0.85), cy = MY + 10;
      const path = () => {
        c.beginPath();
        c.ellipse(128, cy, rx, ry, 0, 0, Math.PI * 2);
      };
      path();
      c.fillStyle = RBX.mouth;
      c.fill();
      c.save();
      path();
      c.clip();
      c.fillStyle = RBX.tongue;
      c.beginPath();
      c.ellipse(128, cy + ry * 0.78, rx * 0.75, ry * 0.5, 0, 0, Math.PI * 2);
      c.fill();
      c.restore();
      c.lineWidth = 4;
      path();
      c.stroke();
      return;
    }
    case "grit": {
      const h = Math.max(8, m.open), y0 = MY + 2;
      const path = () => {
        c.beginPath();
        c.roundRect(128 - w, y0, 2 * w, h, h * 0.42);
      };
      path();
      c.fillStyle = RBX.teeth;
      c.fill();
      c.save();
      path();
      c.clip();
      c.strokeStyle = "#8c7f78";
      c.lineWidth = 2.4;
      c.beginPath();
      c.moveTo(128 - w, y0 + h / 2);
      c.lineTo(128 + w, y0 + h / 2);
      for (const x of [-0.5, -0.17, 0.17, 0.5]) {
        c.moveTo(128 + x * w, y0);
        c.lineTo(128 + x * w, y0 + h);
      }
      c.stroke();
      c.restore();
      c.strokeStyle = RBX.ink;
      c.lineWidth = 4;
      path();
      c.stroke();
      return;
    }
    default: {
      // filled open mouths: corner height, top-edge control, bottom depth factor
      const P: Record<string, [number, number, number]> = { grin: [-5, 2, 1.4], open: [0, 3, 1.3], scream: [-2, -10, 1.75], wail: [8, -10, 1.3] };
      const [ck, tk, bk] = P[m.kind] ?? P.open;
      const cy = MY + ck, ty = MY + tk, by = MY + m.open * bk;
      const low = 0.25 * cy + 0.75 * by; // lowest point of the bottom curve
      const path = () => {
        c.beginPath();
        c.moveTo(128 - w, cy);
        c.quadraticCurveTo(128, ty, 128 + w, cy);
        c.bezierCurveTo(128 + w * 0.92, by, 128 - w * 0.92, by, 128 - w, cy);
        c.closePath();
      };
      path();
      const g = c.createRadialGradient(128, (ty + low) / 2, 2, 128, (ty + low) / 2, w);
      g.addColorStop(0, "#5c1822");
      g.addColorStop(1, "#2a0a10");
      c.fillStyle = g;
      c.fill();
      c.save();
      path();
      c.clip();
      const teeth = Math.min(m.kind === "scream" ? 7 : 9, 3 + m.open * 0.2) * (m.kind === "grin" ? 1.15 : 1);
      c.strokeStyle = RBX.teeth;
      c.lineWidth = teeth * 2;
      c.beginPath();
      c.moveTo(128 - w, cy);
      c.quadraticCurveTo(128, ty, 128 + w, cy);
      c.stroke();
      if (m.open > 7) {
        const tr = Math.max(5, m.open * (m.kind === "scream" || m.kind === "wail" ? 0.5 : 0.42));
        c.fillStyle = RBX.tongue;
        c.beginPath();
        c.ellipse(128, low + 2, w * (m.kind === "scream" ? 0.62 : 0.55), tr, 0, 0, Math.PI * 2);
        c.fill();
        c.fillStyle = "rgba(255,170,180,0.6)";
        c.beginPath();
        c.ellipse(128 - w * 0.15, low - tr * 0.45, w * 0.18, tr * 0.22, 0, 0, Math.PI * 2);
        c.fill();
        c.strokeStyle = "rgba(150,40,60,0.7)";
        c.lineWidth = 2;
        c.beginPath();
        c.moveTo(128, low - tr * 0.7);
        c.lineTo(128, low + 1);
        c.stroke();
      }
      c.restore();
      c.strokeStyle = RBX.ink;
      c.lineWidth = 4.2;
      path();
      c.stroke();
    }
  }
};

/** Lid openness levels (1 open … 0 shut): smooth blinks step through these; textures are cached per level. */
const LIDS = [1, 0.62, 0.3, 0];
const quantLid = (v: number) => LIDS.reduce((a, b) => (Math.abs(b - v) < Math.abs(a - v) ? b : a), 1);
const faceTexCache = new Map<string, THREE.CanvasTexture>();
const faceTexture = (skin: string, face: RbxFace, lid: number, mouth: number, bags: boolean, browC: string, gx: number, gy: number) => {
  const key = `${skin}|${face}|${lid}|${mouth}|${bags}|${browC}|${gx}|${gy}`;
  const hit = faceTexCache.get(key);
  if (hit) return hit;
  const ex = exprOf(face);
  const cv = document.createElement("canvas");
  cv.width = cv.height = 1024;
  const c = cv.getContext("2d")!;
  c.scale(4, 4);
  c.fillStyle = skin;
  c.fillRect(0, 0, 256, 256);
  c.lineCap = "round";
  c.lineJoin = "round";
  const EX = [78, 178], EY = 102, MY = 164;
  // pallor + gloom lines (panic / fear)
  if (ex.gloom) {
    const g = c.createLinearGradient(0, 0, 0, 60);
    g.addColorStop(0, "rgba(96,110,235,0.5)");
    g.addColorStop(1, "rgba(96,110,235,0)");
    c.fillStyle = g;
    c.fillRect(0, 0, 256, 60);
    c.strokeStyle = "rgba(66,82,205,0.7)";
    c.lineWidth = 4.5;
    [76, 104, 132, 160, 188].forEach((x, i) => {
      c.beginPath();
      c.moveTo(x, 2);
      c.lineTo(x, 16 + (i % 2) * 7);
      c.stroke();
    });
  }
  // blush (soft radial) + embarrassed hatching
  if (ex.blush > 0)
    for (const x of [46, 210]) {
      c.save();
      c.translate(x, 150);
      c.scale(1, 0.55);
      const g = c.createRadialGradient(0, 0, 0, 0, 0, 25);
      g.addColorStop(0, `rgba(255,92,118,${0.62 * ex.blush})`);
      g.addColorStop(1, "rgba(255,92,118,0)");
      c.fillStyle = g;
      c.beginPath();
      c.arc(0, 0, 25, 0, Math.PI * 2);
      c.fill();
      c.restore();
      if (ex.shy) {
        c.strokeStyle = "rgba(214,48,78,0.85)";
        c.lineWidth = 3;
        for (const j of [-1, 0, 1]) {
          c.beginPath();
          c.moveTo(x + j * 10 - 3, 157);
          c.lineTo(x + j * 10 + 4, 143);
          c.stroke();
        }
      }
    }
  if (bags)
    for (const x of EX) {
      c.fillStyle = "rgba(92,54,104,0.5)";
      c.beginPath();
      c.ellipse(x, EY + 44, 26, 6, 0, 0, Math.PI * 2);
      c.fill();
    }
  const [dgx, dgy] = ex.gaze ?? [0, 0];
  EX.forEach((x, i) => drawEye(c, x, EY, i === 0 ? -1 : 1, ex.eye, lid, gx === 0 && dgx ? dgx : gx, gy === 0 && dgy ? dgy : gy, skin));
  // brows: thick capsule strokes; tilt > 0 lifts the inner end (worried / scared), < 0 frowns
  c.strokeStyle = browC;
  c.fillStyle = browC;
  EX.forEach((x, i) => {
    const side = i === 0 ? -1 : 1;
    const b = { ...ex.brow, ...(side > 0 ? ex.browR : {}) };
    const inner = x - side * 27, outer = x + side * 27;
    const by = b.y + BROW_DY;
    const yIn = by - b.tilt * 26, yOut = by + b.tilt * 8;
    c.lineWidth = b.w * BROW_K;
    c.beginPath();
    c.moveTo(outer, yOut);
    c.quadraticCurveTo(x, (yIn + yOut) / 2 - b.arch * 1.3, inner, yIn);
    c.stroke();
    c.beginPath();
    c.arc(inner, yIn, b.w * BROW_K * 0.6, 0, Math.PI * 2);
    c.fill();
  });
  const mm = mouth > 0 ? talkOf(ex, mouth) : ex.mouth;
  // big open mouths (scream / wail) ride higher so the jaw stays on the face card
  const lift = mm.kind === "scream" || mm.kind === "wail" ? Math.min(14, mm.open * 0.4) : 0;
  c.save();
  c.translate(128, MY - lift);
  c.scale(MOUTH_K, MOUTH_K);
  c.translate(-128, -MY);
  drawMouth(c, mm, MY);
  c.restore();
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  faceTexCache.set(key, t);
  return t;
};
const headMatCache = new Map<string, THREE.Material>();
const headMat = (skin: string, tex: THREE.Texture, key: string) => {
  let m = headMatCache.get(key);
  if (m) return m;
  const s = new THREE.MeshPhysicalNodeMaterial({ color: skin, roughness: 0.32 });
  s.clearcoat = 0.4;
  s.clearcoatRoughness = 0.22;
  const fu = pl.x.div(FACE_W).add(0.5);
  const fv = pl.y.sub(FACE_Y).div(FACE_W).add(0.5);
  const inside = step(0.001, fu).mul(step(fu, 0.999)).mul(step(0.001, fv)).mul(step(fv, 0.999)).mul(smoothstep(0.3, 0.42, pl.z));
  const d = texture(tex, vec2(fu, fv).clamp(0.001, 0.999));
  s.colorNode = mix(materialColor, d.rgb, inside);
  s.emissiveNode = SKIN_EM;
  m = s;
  headMatCache.set(key, m);
  return m;
};

// ---------------- face fx: sweat drops, tear streams, dizzy stars (small glossy geometry on the head) ----------------
const dropGeo = () =>
  cached("teardrop", () => {
    const g = new THREE.SphereGeometry(1, 20, 14);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const y = p.getY(i);
      if (y <= 0) continue;
      const k = 1 - 0.82 * y ** 0.8;
      p.setXYZ(i, p.getX(i) * k, y * 1.55, p.getZ(i) * k);
    }
    g.computeVertexNormals();
    return g;
  });
const SWEAT_AT: [number, number, number, number][] = [[0.5, 0.26, 0.56, -0.25], [-0.52, 0.1, 0.55, 0.2], [0.04, 0.4, 0.6, -0.1]];
const FaceFx = ({ face, t }: { face: RbxFace; t: number }) => {
  const ex = exprOf(face);
  const dm = mat("drop", "#8fd6ff");
  const out: ReactNode[] = [];
  for (let i = 0; i < (ex.sweat ?? 0); i++) {
    const [x, y, z, rz] = SWEAT_AT[i % SWEAT_AT.length];
    const ph = (t * 0.45 + i * 0.37) % 1;
    const s = 0.095 * (0.45 + 0.65 * Math.min(1, ph / 0.12) * Math.min(1, (1 - ph) / 0.2));
    out.push(<M key={`s${i}`} g={dropGeo()} m={dm} p={[x, y - ph * 0.16, z]} r={[0, 0, rz]} s={[s, s, s * 0.6]} cast={false} />);
  }
  if (ex.tears)
    for (const x of [-0.19, 0.19]) {
      out.push(<M key={`t${x}`} g={rbox([0.085, 0.3, 0.04], 0.02, 2)} m={dm} p={[x, -0.2, 0.585]} cast={false} />);
      const ph = (t * 1.1 + (x > 0 ? 0.5 : 0)) % 1;
      const s = 0.05 * (0.4 + 0.6 * Math.min(1, ph / 0.15));
      out.push(<M key={`d${x}`} g={dropGeo()} m={dm} p={[x, -0.36 - ph * 0.3, 0.6 + ph * 0.08]} s={[s, s, s * 0.7]} cast={false} />);
    }
  if (ex.stars)
    for (let i = 0; i < 3; i++) {
      const a = t * 2.4 + (i * 2 * Math.PI) / 3;
      out.push(<M key={`st${i}`} g={starGeo()} m={mat("gloss", RBX.gold)} p={[Math.cos(a) * 0.72, 1.0 + 0.06 * Math.sin(a * 2), Math.sin(a) * 0.72]} r={[0, -a, 0]} s={0.9} cast={false} />);
    }
  return <>{out}</>;
};

// ---------------- hair: bevelled block clumps merged into one vertex-coloured mesh per (style, colours) ----------------
type Part = { g: THREE.BufferGeometry; p: V3; r?: V3; c0: string; c1?: string; from?: number };
const tapered = (s: V3, r: number, taper: number) =>
  cached(`tap|${s.join()}|${r}|${taper}`, () => {
    const g = new RoundedBoxGeometry(s[0], s[1], s[2], 3, Math.min(r, Math.min(...s) / 2 - 1e-4)).translate(0, s[1] / 2, 0);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const k = 1 - taper * Math.min(1, Math.max(0, p.getY(i) / s[1]));
      p.setX(i, p.getX(i) * k);
      p.setZ(i, p.getZ(i) * k);
    }
    g.computeVertexNormals(); // RoundedBox is indexed per face; normals stay smooth inside each face patch
    return g;
  });
const bake = ({ g, p, r = [0, 0, 0], c0, c1, from = 0.45 }: Part) => {
  const out = g.clone();
  out.computeBoundingBox();
  const y0 = out.boundingBox!.min.y, y1 = out.boundingBox!.max.y;
  const a = new THREE.Color(c0), b = new THREE.Color(c1 ?? c0);
  const pos = out.attributes.position;
  const col = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    const s = (pos.getY(i) - y0) / Math.max(1e-6, y1 - y0);
    const k = Math.min(1, Math.max(0, (s - from) / (1 - from))) ** 1.3;
    const cc = a.clone().lerp(b, k);
    col.set([cc.r, cc.g, cc.b], i * 3);
  }
  out.setAttribute("color", new THREE.BufferAttribute(col, 3));
  out.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(...p), new THREE.Quaternion().setFromEuler(new THREE.Euler(...r)), new THREE.Vector3(1, 1, 1)));
  return out;
};
const hairGeo = (look: Look) =>
  cached(`rhair|${look.hair}|${look.hairColor}|${look.hairLight ?? ""}`, () => {
    const base = look.hairColor;
    const light = look.hairLight ?? lighten(base, 0.28);
    const dark = shade(base, 0.86);
    const P: Part[] = [];
    const blk = (s: V3, p: V3, r = 0.08, rot: V3 = [0, 0, 0], c0 = base, c1?: string) => P.push({ g: rbox(s, r), p, r: rot, c0, c1 });
    // classic Roblox cap of hair (RobloxChar CapHair) + a front fringe of bevelled clumps
    const capHair = (back: number, sides = true, fringe = true) => {
      blk([1.34, 0.3, 1.34], [0, 0.6, -0.01], 0.12, [0, 0, 0], dark, base);
      blk([1.34, back + 0.3, 0.26], [0, 0.5 - back / 2, -0.58], 0.09);
      if (sides) for (const s of [-1, 1]) blk([0.16, 0.5, 1.1], [s * 0.64, 0.38, -0.08], 0.06);
      if (fringe)
        [-0.42, -0.14, 0.14, 0.42].forEach((x, i) =>
          blk([0.3, 0.26, 0.2], [x, 0.53 - (i % 2) * 0.03, 0.58], 0.08, [R(-12), 0, R(x * -14)], base, light),
        );
    };
    switch (look.hair) {
      case "spiky": {
        blk([1.32, 0.24, 1.32], [0, 0.6, 0], 0.08, [0, 0, 0], dark, base);
        blk([1.32, 0.7, 0.32], [0, 0.3, -0.52], 0.08);
        for (const s of [-1, 1]) blk([0.14, 0.4, 0.9], [s * 0.64, 0.42, -0.12], 0.05);
        // [base pos, rx, rz, radius, height] — the RobloxChar spike layout, as tapered bevelled clumps
        const spikes: [V3, number, number, number, number][] = [
          [[-0.3, 0.62, 0.22], R(28), R(24), 0.2, 0.55],
          [[0.0, 0.66, 0.26], R(32), 0, 0.22, 0.62],
          [[0.3, 0.62, 0.22], R(28), R(-24), 0.2, 0.55],
          [[-0.28, 0.68, -0.05], R(-6), R(30), 0.23, 0.8],
          [[0.0, 0.72, -0.02], R(-4), 0, 0.25, 0.95],
          [[0.28, 0.68, -0.05], R(-6), R(-30), 0.23, 0.8],
          [[-0.2, 0.62, -0.32], R(-48), R(16), 0.22, 0.7],
          [[0.2, 0.62, -0.32], R(-48), R(-16), 0.22, 0.7],
          [[-0.5, 0.5, 0.0], R(0), R(70), 0.17, 0.5],
          [[0.5, 0.5, 0.0], R(0), R(-70), 0.17, 0.5],
        ];
        for (const [p, rx, rz, r, h] of spikes) {
          const w = r * 1.5;
          const g = cached(`spk|${w}|${h}`, () => tapered([w, h, w], 0.06, 0.82).clone().rotateY(Math.PI / 4));
          P.push({ g, p, r: [rx, 0, rz], c0: base, c1: light, from: 0.35 });
        }
        break;
      }
      case "short":
        capHair(0.6);
        // side-swept crown: layered clumps fanning from a left part, sideburns, nape tufts
        [[-0.36, 0.08], [-0.08, 0.02], [0.2, -0.04], [0.44, -0.1]].forEach(([x, rz], i) =>
          blk([0.36, 0.2, 0.62], [x, 0.76 - i * 0.012, 0.12 - i * 0.04], 0.09, [R(-10), R(8), rz * 3], base, light),
        );
        blk([0.06, 0.05, 0.9], [-0.22, 0.79, 0.05], 0.02, [0, 0, 0], dark); // part line groove (dark ridge)
        for (const s of [-1, 1]) blk([0.12, 0.3, 0.2], [s * 0.66, 0.16, 0.28], 0.05, [0, 0, 0], dark, base);
        [-0.4, 0, 0.4].forEach((x) => blk([0.34, 0.24, 0.16], [x, 0.0, -0.66], 0.07, [R(14), 0, 0], dark, base));
        break;
      case "gray":
        capHair(0.9, true, false);
        blk([1.1, 0.2, 0.3], [0, 0.66, 0.5], 0.08, [R(-14), 0, 0], base, light);
        [-0.3, 0.05, 0.36].forEach((x, i) => blk([0.34, 0.16, 0.28], [x, 0.74, 0.3 - i * 0.02], 0.07, [R(-8), R(10), R(-6)], base, light));
        // combed-back ridges over the crown and fuller temple tufts (older, neat look)
        [-0.42, -0.14, 0.14, 0.42].forEach((x) => blk([0.2, 0.1, 0.95], [x, 0.78, -0.12], 0.045, [R(-6), 0, 0], base, light));
        for (const s of [-1, 1]) blk([0.2, 0.36, 0.42], [s * 0.66, 0.3, 0.18], 0.08, [0, 0, s * R(-8)], dark, light);
        [-0.36, 0, 0.36].forEach((x) => blk([0.34, 0.16, 0.14], [x, -0.02, -0.66], 0.06, [R(10), 0, 0], dark, base));
        break;
      case "bob":
        blk([1.4, 0.36, 1.4], [0, 0.58, -0.02], 0.16, [0, 0, 0], dark, base);
        for (const s of [-1, 1]) blk([0.22, 1.05, 1.3], [s * 0.66, 0.08, -0.04], 0.09, [0, 0, 0], dark, base);
        blk([1.4, 1.1, 0.26], [0, 0.08, -0.62], 0.1, [0, 0, 0], dark, base);
        blk([1.2, 0.24, 0.2], [0, 0.42, 0.6], 0.08, [0, 0, R(-6)], base, light);
        P.push({ g: ball(0.36), p: [0, 0.72, -0.55], c0: base, c1: light, from: 0.5 });
        // bob: inward-curled ends at the jaw and split fringe clumps
        for (const s of [-1, 1]) blk([0.3, 0.2, 1.2], [s * 0.6, -0.42, -0.02], 0.09, [0, 0, s * R(18)], dark, base);
        [-0.36, -0.12, 0.12, 0.36].forEach((x, i) => blk([0.26, 0.3, 0.16], [x, 0.36 - (i % 2) * 0.04, 0.66], 0.07, [R(-8), 0, R(x * -18)], base, light));
        break;
      case "pigtails":
        capHair(0.5);
        for (const s of [-1, 1]) {
          const rot: V3 = [0, 0, s * R(-28)];
          const o = new THREE.Vector3(s * 0.78, 0.25, -0.15);
          const at = (y: number) => o.clone().add(new THREE.Vector3(0, y, 0).applyEuler(new THREE.Euler(...rot))).toArray() as V3;
          P.push({ g: cached("tail", () => tapered([0.4, 0.92, 0.4], 0.12, 0.45).clone().rotateZ(Math.PI)), p: at(0), r: rot, c0: light, c1: base, from: 0 });
          P.push({ g: rcyl(0.17, 0.17, 0.14, 0.05, 20), p: at(0.06), r: rot, c0: "#ff4d8b" });
          // a second, flicked clump at the tail tip so each pigtail reads as sculpted bunches
          P.push({ g: cached("tailTip", () => tapered([0.26, 0.42, 0.26], 0.08, 0.7).clone().rotateZ(Math.PI)), p: at(-0.82), r: [0, 0, s * R(-48)], c0: base, c1: dark, from: 0 });
        }
        break;
      case "cap":
        P.push({ g: cached("capDome", () => new THREE.SphereGeometry(0.72, 32, 14, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.92, 1)), p: [0, 0.4, 0], c0: dark, c1: base, from: 0 });
        blk([1.46, 0.16, 1.46], [0, 0.42, 0], 0.07, [0, 0, 0], shade(base, 0.8));
        blk([1.0, 0.07, 0.62], [0, 0.44, 0.86], 0.03, [R(4), 0, 0], shade(base, 0.92));
        P.push({ g: ball(0.07), p: [0, 1.06, 0], c0: lighten(base, 0.25) });
        break;
      default:
        return new THREE.BufferGeometry();
    }
    const parts = P.map((q) => {
      const g = q.g.index ? q.g : q.g.clone().setIndex([...Array(q.g.attributes.position.count).keys()]);
      return bake({ ...q, g });
    });
    for (const g of parts) for (const k of Object.keys(g.attributes)) if (!["position", "normal", "uv", "color"].includes(k)) g.deleteAttribute(k);
    const merged = mergeGeometries(parts, false);
    for (const g of parts) g.dispose();
    return merged ?? new THREE.BufferGeometry();
  });

// ---------------- arm rig: elbow bend + hand shape inferred from the shoulder rotation ----------------
type HandMode = "relax" | "open" | "point" | "fist";
const sstep = (a: number, b: number, x: number) => {
  const k = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return k * k * (3 - 2 * k);
};
/** Elbow angle (rad, forearm folds forward) and hand shape for a shoulder rotation [x, y, z] (Pose convention). */
const armRig = (rot: V3): { elbow: number; mode: HandMode } => {
  const fwd = Math.max(0, -rot[0]); // forward raise
  const side = Math.abs(rot[2]); // sideways raise
  // natural slight bend; swinging/gesturing forward bends more; a fully extended reach (point, overhead) straightens
  const reach = Math.max(sstep(R(62), R(88), fwd), sstep(R(100), R(140), side));
  const elbow = R(8) + Math.min(fwd, R(55)) * 0.5 * (1 - reach) + (rot[0] > 0 ? rot[0] * 0.15 : 0);
  let mode: HandMode = "relax";
  if (side > R(110) || fwd > R(140)) mode = "open"; // wave, cheer, raise hand, arms up
  else if (fwd > R(82) && fwd < R(100) && side < R(12)) mode = "point"; // point straight ahead
  else if (fwd > R(100) && side > R(25)) mode = "fist"; // think / facepalm / hands on head: hand at the face
  else if (fwd > R(55) || side > R(60)) mode = "open"; // present, clap, shrug, arms out
  return { elbow, mode };
};
/** Blocky toy hand under the forearm (forearm bottom at y = -0.62 in elbow space). inner = ±1 toward the body (local x). */
const RbxHand = ({ mode, inner, skin }: { mode: HandMode; inner: number; skin: THREE.Material }) => {
  const y = -0.78;
  switch (mode) {
    case "point":
      return (
        <>
          <M g={rbox([0.84, 0.34, 0.78], 0.13, 2)} m={skin} p={[0, y, -0.04]} />
          <M g={rbox([0.24, 0.42, 0.24], 0.1, 2)} m={skin} p={[inner * 0.18, y - 0.3, 0.2]} />
          <M g={rbox([0.2, 0.26, 0.24], 0.09, 2)} m={skin} p={[inner * 0.4, y - 0.02, 0.24]} r={[0, 0, inner * R(25)]} />
        </>
      );
    case "open":
      return (
        <>
          <M g={rbox([0.86, 0.3, 0.6], 0.12, 2)} m={skin} p={[0, y, 0]} />
          {[-0.28, -0.09, 0.1, 0.29].map((x, i) => (
            <M key={i} g={rbox([0.17, 0.3, 0.42], 0.08, 2)} m={skin} p={[x * 1.05 - inner * 0.02, y - 0.24, 0]} r={[0, 0, (x - 0.01) * -0.55]} />
          ))}
          <M g={rbox([0.2, 0.32, 0.26], 0.09, 2)} m={skin} p={[inner * 0.47, y - 0.04, 0.08]} r={[0, 0, inner * R(-38)]} />
        </>
      );
    case "fist":
      return <M g={rbox([0.86, 0.4, 0.84], 0.17, 2)} m={skin} p={[0, y - 0.03, 0]} />;
    default:
      return (
        <>
          <M g={rbox([0.84, 0.36, 0.76], 0.15, 2)} m={skin} p={[0, y, 0]} />
          <M g={rbox([0.22, 0.26, 0.26], 0.09, 2)} m={skin} p={[inner * 0.38, y - 0.04, 0.26]} />
        </>
      );
  }
};

// ---------------- the posed figure ----------------
type BodyProps = {
  look: Look; pose: Pose; pos: V3; rotY: number; scale: number; face: RbxFace; blink: boolean; mouth: number;
  name?: string; sitting: boolean; talking?: boolean; lift: number; squash: number; acc: Acc;
  head?: ReactNode; body?: ReactNode; hip?: ReactNode; handR?: ReactNode; handL?: ReactNode;
  /** v2: lid openness 0..1, gaze x/y (−1..1), time (face fx), arm overrides from v2 gestures */
  lid: number; gx: number; gy: number; t: number; ovL?: ArmOv; ovR?: ArmOv;
};
const KNEE = 0.95; // hip → knee; knee → floor 1.05
const HSK = 1.06; // cine: head a touch bigger than RobloxChar (on top of look.headScale)

const RobloxBody = (p: BodyProps) => {
  const { look, pose, acc } = p;
  const skinC = skinOf(look.skin);
  const skin = mat("skin", skinC);
  const shirt = mat("cotton", look.shirt);
  const sleeveC = look.sleeve ?? look.shirt;
  const sleeve = mat("cotton", sleeveC);
  const pants = mat("denim", look.pants);
  const pantsSt = mat("stitch", look.pants);
  const shoe = mat("leather", look.shoes);
  const sole = mat("sole", RBX.sole);
  const trimC = look.trim ?? shade(look.shirt, 0.8);
  const browC = shade(look.hair === "none" ? "#4a2e1e" : look.hairColor, look.hair === "gray" ? 0.7 : 0.5);
  const lid = quantLid(p.blink ? Math.min(p.lid, 0) : p.lid);
  const gx = Math.round(Math.max(-1, Math.min(1, p.gx)) * 2) / 2, gy = Math.round(Math.max(-1, Math.min(1, p.gy)) * 2) / 2;
  const mth = Math.max(0, Math.min(3, p.mouth));
  const fkey = `${skinC}|${p.face}|${lid}|${mth}|${!!look.bags}|${browC}|${gx}|${gy}`;
  const headM = headMat(skinC, faceTexture(skinC, p.face, lid, mth, !!look.bags, browC, gx, gy), fkey);
  const hs = (look.headScale ?? 1) * HSK;

  const arm = (side: 1 | -1, rot: V3 = [0, 0, 0], hand?: ReactNode) => {
    const rig = armRig(rot);
    const ov = side === 1 ? p.ovL : p.ovR;
    const elbow = ov ? rig.elbow + (ov.elbow - rig.elbow) * ov.w : rig.elbow;
    const mode: HandMode = ov?.hand && ov.w > 0.5 ? ov.hand : rig.mode;
    const inner = -side; // toward the body midline (local x)
    return (
      <group position={[side * 1.5, 3.95, 0]} rotation={rot}>
        <M g={rbox([0.98, 0.74, 0.98], 0.11)} m={sleeve} p={[0, -0.37, 0]} />
        <M g={rbox([1.01, 0.13, 1.01], 0.05, 2)} m={mat("stitch", shade(sleeveC, 0.88))} p={[0, -0.7, 0]} />
        <M g={rbox([0.92, 0.42, 0.92], 0.12)} m={skin} p={[0, -0.92, 0]} />
        {/* elbow: rounded hinge so the bend never opens a gap */}
        <M g={rcyl(0.455, 0.455, 0.9, 0.12, 24)} m={skin} p={[0, -1.08, 0]} r={[0, 0, Math.PI / 2]} cast={false} />
        <group position={[0, -1.08, 0]} rotation={[-elbow, 0, 0]}>
          <M g={rbox([0.9, 0.62, 0.9], 0.13)} m={skin} p={[0, -0.31, 0]} />
          <RbxHand mode={mode} inner={inner} skin={skin} />
          {hand && <group position={[0, -0.92, 0]}>{hand}</group>}
        </group>
      </group>
    );
  };
  const leg = (side: 1 | -1, rot: V3 = [0, 0, 0]) => {
    // knee: seat bend when sitting; when walking/running/jumping the knee folds with the thigh swing
    // (trailing leg folds most, like toe-off; leading leg stays almost straight)
    const knee = p.sitting ? Math.min(R(85), Math.max(0, -rot[0])) : Math.min(R(60), Math.max(0, rot[0]) * 0.75 + Math.max(0, -rot[0]) * 0.22);
    return (
      <group position={[side * 0.5, 2, 0]} rotation={rot}>
        <M g={rbox([0.97, 1.0, 0.97], 0.1)} m={pants} p={[0, -0.48, 0]} />
        <M g={rbox([0.3, 0.3, 0.03], 0.012, 2)} m={pantsSt} p={[side * 0.22, -0.26, 0.488]} r={[0, 0, side * R(-8)]} />
        <M g={rbox([0.34, 0.34, 0.03], 0.012, 2)} m={pantsSt} p={[side * 0.1, -0.3, -0.488]} />
        <group position={[0, -KNEE, 0]} rotation={[knee, 0, 0]}>
          <M g={rcyl(0.47, 0.47, 0.93, 0.08, 24)} m={pants} r={[0, 0, Math.PI / 2]} cast={false} />
          <M g={rbox([0.95, 0.62, 0.95], 0.1)} m={pants} p={[0, -0.27, 0]} />
          <M g={rbox([0.99, 0.11, 0.99], 0.045, 2)} m={pantsSt} p={[0, -0.55, 0]} />
          {/* sneaker: leather upper, contrasting toe cap, strap, rubber sole */}
          <M g={rbox([1.0, 0.34, 1.06], 0.12)} m={shoe} p={[0, -0.74, 0.05]} />
          <M g={rbox([0.9, 0.22, 0.3], 0.1)} m={mat("leather", lighten(look.shoes, 0.12))} p={[0, -0.81, 0.47]} />
          <M g={rbox([0.74, 0.06, 0.04], 0.02, 2)} m={mat("plain", "#ffffff")} p={[0, -0.7, 0.585]} cast={false} />
          <M g={rbox([1.02, 0.07, 0.5], 0.03, 2)} m={mat("leather", shade(look.shoes, 0.82))} p={[0, -0.6, 0.1]} cast={false} />
          <M g={rbox([1.05, 0.15, 1.14], 0.06)} m={sole} p={[0, -0.975, 0.06]} />
        </group>
      </group>
    );
  };

  const pocketM = mat("stitch", shade(look.shirt, 0.94));
  const headParts = (
    <group position={[0, 0.66, 0]}>
      <M g={rbox(HEAD_S, HEAD_R, 5)} m={headM} />
      <mesh geometry={hairGeo(look)} material={hairMat()} castShadow receiveShadow />
      <RbxHeadAcc acc={acc} sitting={p.sitting} />
      <FaceFx face={p.face} t={p.t} />
      {p.head}
    </group>
  );

  return (
    <group position={p.pos} rotation={[0, p.rotY, 0]} scale={p.scale} userData={{ robo: { kind: "actor", name: p.name ?? `vai áo ${look.shirt}`, sit: p.sitting, lift: p.lift, talk: !!p.talking } }}>
      <group position={[0, p.lift, 0]} scale={[1 / Math.sqrt(p.squash), p.squash, 1 / Math.sqrt(p.squash)]}>
        {leg(1, pose.legL)}
        {leg(-1, pose.legR)}
        {acc.skirt && !p.sitting && <M g={rcyl(1.1, 1.24, 0.9, 0.06, 40)} m={mat("cotton", acc.skirt)} p={[0, 1.6, 0]} />}
        {p.hip}
        <group position={[0, 2, 0]} rotation={pose.torso ?? [0, 0, 0]}>
          <group position={[0, -2, 0]}>
            {/* torso: shirt block + pants hip block, joined by a belt or a stitched hem */}
            <M g={rbox([2, 1.8, 1], 0.12, 4)} m={shirt} p={[0, 3.1, 0]} />
            <M g={rbox([1.97, 0.36, 0.97], 0.09)} m={pants} p={[0, 2.18, 0]} />
            {look.belt ? (
              <>
                <M g={rbox([2.04, 0.22, 1.04], 0.06)} m={mat("leather", look.belt)} p={[0, 2.26, 0]} />
                <M g={rbox([0.34, 0.28, 0.06], 0.035, 2)} m={mat("metal", RBX.gold)} p={[0, 2.26, 0.53]} />
                <M g={rbox([0.2, 0.13, 0.06], 0.02, 2)} m={mat("leather", shade(look.belt, 0.8))} p={[0, 2.26, 0.548]} cast={false} />
                <M g={rbox([0.035, 0.16, 0.03], 0.012, 2)} m={mat("metal", RBX.gold)} p={[0.02, 2.26, 0.585]} cast={false} />
              </>
            ) : (
              <M g={rbox([2.04, 0.16, 1.04], 0.06, 2)} m={mat("stitch", shade(look.shirt, 0.9))} p={[0, 2.25, 0]} />
            )}
            {/* collar ring + V trim + chest pocket */}
            <M g={ring(0.32, 0.075)} m={mat("cotton", trimC)} p={[0, 3.99, 0.02]} r={[Math.PI / 2, 0, 0]} s={[1, 0.88, 1]} />
            {look.trim &&
              [-1, 1].map((s) => <M key={s} g={rbox([0.52, 0.12, 0.06], 0.03, 2)} m={mat("stitch", look.trim!)} p={[s * 0.2, 3.8, 0.5]} r={[0, 0, s * R(35)]} cast={false} />)}
            <M g={rbox([0.4, 0.44, 0.04], 0.03, 2)} m={pocketM} p={[-0.5, 3.28, 0.505]} cast={false} />
            <M g={rbox([0.44, 0.12, 0.06], 0.03, 2)} m={pocketM} p={[-0.5, 3.5, 0.515]} cast={false} />
            {look.badge && <M g={starGeo()} m={mat("metal", RBX.gold)} p={[0.5, 3.4, 0.5]} />}
            <RbxBodyAcc acc={acc} />
            {p.body}
            {arm(1, pose.armL, p.handL)}
            {arm(-1, pose.armR, p.handR)}
            <group position={[0, 4, 0]} rotation={pose.head ?? [0, 0, 0]}>
              <group scale={hs}>
                <M g={rcyl(0.27, 0.29, 0.24, 0.05, 24)} m={skin} p={[0, 0.08, 0]} />
                {headParts}
              </group>
            </group>
          </group>
        </group>
      </group>
    </group>
  );
};

// ---------------- accessories (head-centred / torso coordinates as in actor.tsx) ----------------
const RbxHeadAcc = ({ acc, sitting }: { acc: Acc; sitting: boolean }) => (
  <>
    {acc.longHair && <LongHair {...acc.longHair} trail={acc.longHair.trail ?? !sitting} len={acc.longHair.len ?? (sitting ? 3.4 : 5)} />}
    {acc.bow && (
      <group position={[0, 0.88, 0]} rotation={[0, acc.bow.wobble ?? 0, 0]}>
        {[-1, 1].map((s) => <M key={s} g={rbox([0.62, 0.42, 0.16], 0.08)} m={mat("satin", acc.bow!.color ?? "#ff3d8b")} p={[s * 0.36, 0.06, 0]} r={[0, 0, s * R(-20)]} />)}
        <M g={rbox([0.24, 0.24, 0.2], 0.07)} m={mat("satin", shade(acc.bow.color ?? "#ff3d8b", 0.85))} p={[0, 0.02, 0]} />
      </group>
    )}
    {acc.braid && (
      <>
        {Array.from({ length: acc.braid.n ?? 8 }, (_, i) => (
          <M key={i} g={rbox([0.26, 0.3, 0.26], 0.1)} m={mat("satin", acc.braid!.color ?? "#7a4a2a")} p={[0, -0.2 - i * 0.28, -0.72 - i * 0.02]} r={[0, R(45), 0]} />
        ))}
        <M g={rbox([0.3, 0.14, 0.3], 0.05)} m={mat("satin", acc.braid.tie ?? "#ff3d8b")} p={[0, -0.2 - (acc.braid.n ?? 8) * 0.28 + 0.06, -0.72 - (acc.braid.n ?? 8) * 0.02]} />
      </>
    )}
    {acc.sunglasses && (
      <group position={[0, 0.02, 0.62]}>
        {[-1, 1].map((s) => <M key={s} g={rbox([0.42, 0.24, 0.05], 0.07)} m={mat("gloss", "#111114")} p={[s * 0.25, 0, 0]} cast={false} />)}
        <M g={rbox([0.2, 0.05, 0.05], 0.02, 2)} m={mat("metal", "#2a2a30")} p={[0, 0.06, 0]} cast={false} />
      </group>
    )}
    {acc.glasses && (
      <group position={[0, 0.03, 0.63]}>
        {[-1, 1].map((s) => <M key={s} g={ring(0.17, 0.028)} m={mat("gloss", acc.glasses!)} p={[s * 0.25, 0, 0]} cast={false} />)}
        <M g={rbox([0.16, 0.04, 0.04], 0.015, 2)} m={mat("gloss", acc.glasses)} p={[0, 0.02, 0]} cast={false} />
      </group>
    )}
    {acc.hat && (
      <group position={[0, 0.72, 0]}>
        <M g={rcyl(0.6, 0.66, 0.5, 0.08, 32)} m={mat("cotton", acc.hat.color)} />
        <M g={rcyl(0.665, 0.665, 0.1, 0.03, 32)} m={mat("satin", shade(acc.hat.color, 0.6))} p={[0, -0.16, 0]} cast={false} />
        {acc.hat.brim !== false && <M g={rcyl(1.0, 1.0, 0.06, 0.025, 40)} m={mat("cotton", acc.hat.color)} p={[0, -0.22, 0]} />}
      </group>
    )}
  </>
);

const RbxBodyAcc = ({ acc }: { acc: Acc }) => (
  <>
    {acc.cape && <Cape {...acc.cape} />}
    {acc.ruler && (
      <group position={[0, 3.0, -0.58]} rotation={[0, Math.PI, R(35)]}>
        <M g={rbox([0.4, 2.4, 0.07], 0.025, 2)} m={mat("leather", "#e3b873")} />
        {Array.from({ length: 23 }, (_, i) => (
          <M key={i} g={rbox([i % 5 === 0 ? 0.18 : 0.09, 0.025, 0.02], 0.006, 1)} m={mat("plain", i % 5 === 0 ? "#d8463a" : "#2a2420")} p={[-0.2 + (i % 5 === 0 ? 0.09 : 0.045), -1.1 + i * 0.1, 0.04]} cast={false} />
        ))}
      </group>
    )}
    {acc.backpack && (
      <>
        <M g={rbox([1.5, 1.6, 0.6], 0.18, 4)} m={mat("cotton", acc.backpack)} p={[0, 3.0, -0.8]} />
        <M g={rbox([1.0, 0.6, 0.16], 0.07)} m={mat("stitch", shade(acc.backpack, 0.88))} p={[0, 2.68, -1.1]} />
        {[-1, 1].map((s) => <M key={s} g={rbox([0.22, 0.12, 1.08], 0.05, 2)} m={mat("stitch", shade(acc.backpack!, 0.75))} p={[s * 0.55, 3.98, -0.02]} />)}
      </>
    )}
    {acc.tie && (
      <>
        <M g={rbox([0.24, 0.18, 0.08], 0.05, 2)} m={mat("satin", shade(acc.tie, 0.9))} p={[0, 3.86, 0.53]} />
        <M g={tapered([0.26, 1.0, 0.05], 0.02, -0.35)} m={mat("satin", acc.tie)} p={[0, 3.78, 0.53]} r={[0, 0, Math.PI]} />
      </>
    )}
  </>
);

// ---------------- public component ----------------
const seedOf = (s: string) => [...s].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 997, 7) / 97;
/** Thigh underside below the hip pivot when sitting (thigh half-depth) minus cushion sink. */
const SEAT = 2 - 0.49 + 0.06;

/** CineActor style="roblox": same props/acts as Actor; the classic Roblox figure as a premium cine toy. */
/** Extra CineActor props (roblox style): gaze = eye direction, x −1 (character's right / screen left when facing camera)
 *  … 1, optional y −1 (down) … 1 (up). Without it, v2 gestures drive the gaze (fidget glances, think looks up). */
export type RbxActorExtra = { gaze?: number | [number, number] };
export const CineRobloxActor = (a: ActorProps & RbxActorExtra) => {
  const scale = (a.scale ?? 1) * HEIGHT;
  const z = a.at[2] ?? 0;
  let at: [number, number, number] = [a.at[0], a.at[1], z];
  let rotz = a.rotz ?? 0;
  let pose: Pose = a.pose ?? {};
  const seed = a.seed ?? seedOf(a.look.shirt + a.look.hairColor);
  let live = { blink: false, mouth: 0, lift: 0, squash: 1, talking: false, seated: a.sit !== undefined };
  let v2: { lid: number; gaze?: number; ovL?: ArmOv; ovR?: ArmOv; cue?: GestureV2 } = { lid: 1 };
  if (a.t !== undefined) {
    const pf = perform(a.t, { at, rotz, pose, acts: (a.act ?? []) as Act[], idle: a.idle !== false, seed, sitting: a.sit !== undefined, scale, sit: a.sit, seatDrop: SEAT });
    at = pf.at;
    rotz = pf.rotz;
    pose = pf.pose;
    live = { blink: pf.blink, mouth: pf.mouth, lift: pf.lift, squash: pf.squash, talking: pf.talking, seated: pf.seated };
    v2 = { lid: pf.lid ?? (pf.blink ? 0 : 1), gaze: pf.gaze, ovL: pf.elbowL, ovR: pf.elbowR, cue: pf.cue };
  }
  pose = { ...pose };
  // brow acting: emotional gestures pick a matching face while active (explicit a.face always wins)
  let face: RbxFace = (a.face ?? a.look.face ?? "smile") as RbxFace;
  if (a.face === undefined && a.t !== undefined) {
    const AUTO: Record<string, RbxFace> = {
      sad: "sad", cry: "crying", stomp: "angry", crossArms: "stern", jolt: "shocked", scared: "scared", laugh: "laughing", facepalm: "embarrassed",
      handsOnHead: "panic", cheer: "happy", think: "determined",
      panic: "panic", palmFace: "embarrassed", shiver: "scared", jumpScare: "shocked", slumpOnDesk: "worried", hooray: "laughing", thinkChin: "determined", nervousFidget: "worried",
    };
    for (const ac of (a.act ?? []) as Act[]) {
      const f = AUTO[ac.do];
      if (f && a.t >= ac.from + 0.08 && a.t <= (("to" in ac && ac.to) || ac.from + 0.75) - 0.05) face = f;
    }
  }
  const gz = a.gaze === undefined ? [v2.gaze ?? 0, v2.cue === "thinkChin" ? 0.6 : 0] : typeof a.gaze === "number" ? [a.gaze, 0] : a.gaze;
  // gaze is quantised (5 × 3 steps) so face textures stay cached
  const gx = Math.round(Math.max(-1, Math.min(1, gz[0])) * 2) / 2, gy = Math.round(Math.max(-1, Math.min(1, gz[1])));
  let pos: V3 = B(at[0], at[1], z);
  if (a.sit !== undefined) {
    pose.legL = pose.legL ?? [R(-80), 0, R(4)];
    pose.legR = pose.legR ?? [R(-80), 0, R(-4)];
    pos = B(at[0], at[1], a.sit - SEAT * scale + z);
  }
  return (
    <RobloxBody
      look={a.look} pose={pose} pos={pos} rotY={R(rotz)} scale={scale} face={face} blink={live.blink} mouth={live.mouth}
      name={a.name} sitting={live.seated} talking={live.talking} lift={live.lift} squash={live.squash} acc={a.acc ?? {}}
      head={a.head} body={a.body} hip={a.hip} handR={a.handR} handL={a.handL}
      lid={v2.lid} gx={gx} gy={gy} t={a.t ?? 0} ovL={v2.ovL} ovR={v2.ovR}
    />
  );
};

/** Triangle count of one roblox-style CineActor (geometry only, without accessories). */
export const robloxTriangles = (look: Look) => {
  const tri = (g?: THREE.BufferGeometry) => (g ? (g.index ? g.index.count : g.attributes.position.count) / 3 : 0);
  // arm with the largest hand ("open": palm + 4 fingers + thumb)
  const arm = tri(rbox([0.98, 0.74, 0.98], 0.11)) + tri(rbox([1.01, 0.13, 1.01], 0.05, 2)) + tri(rbox([0.92, 0.42, 0.92], 0.12))
    + tri(rcyl(0.455, 0.455, 0.9, 0.12, 24)) + tri(rbox([0.9, 0.62, 0.9], 0.13))
    + tri(rbox([0.86, 0.3, 0.6], 0.12, 2)) + 4 * tri(rbox([0.17, 0.3, 0.42], 0.08, 2)) + tri(rbox([0.2, 0.32, 0.26], 0.09, 2));
  const leg = tri(rbox([0.97, 1.0, 0.97], 0.1)) + tri(rbox([0.3, 0.3, 0.03], 0.012, 2)) + tri(rbox([0.34, 0.34, 0.03], 0.012, 2)) + tri(rcyl(0.47, 0.47, 0.93, 0.08, 24))
    + tri(rbox([0.95, 0.62, 0.95], 0.1)) + tri(rbox([0.99, 0.11, 0.99], 0.045, 2)) + tri(rbox([1.0, 0.34, 1.06], 0.12)) + tri(rbox([0.9, 0.22, 0.3], 0.1))
    + tri(rbox([0.74, 0.06, 0.04], 0.02, 2)) + tri(rbox([1.02, 0.07, 0.5], 0.03, 2)) + tri(rbox([1.05, 0.15, 1.14], 0.06));
  const torso = tri(rbox([2, 1.8, 1], 0.12, 4)) + tri(rbox([1.97, 0.36, 0.97], 0.09)) + (look.belt ? tri(rbox([2.04, 0.22, 1.04], 0.06)) + 3 * tri(rbox([0.34, 0.28, 0.06], 0.035, 2)) : tri(rbox([2.04, 0.16, 1.04], 0.06, 2)))
    + tri(ring(0.32, 0.075)) + (look.trim ? 2 * tri(rbox([0.52, 0.12, 0.06], 0.03, 2)) : 0) + 2 * tri(rbox([0.4, 0.44, 0.04], 0.03, 2)) + (look.badge ? tri(starGeo()) : 0);
  const head = tri(rbox(HEAD_S, HEAD_R, 5)) + tri(rcyl(0.27, 0.29, 0.24, 0.05, 24)) + tri(hairGeo(look));
  return Math.round(2 * arm + 2 * leg + torso + head);
};
