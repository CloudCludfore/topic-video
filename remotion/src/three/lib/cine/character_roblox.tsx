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
import { type Act, perform } from "../motion";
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
const SKIN_EM = materialColor.mul(vec3(1.0, 0.5, 0.22)).mul(rim.pow(2.4).mul(0.3).add(0.045));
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

type Kind = "skin" | "cotton" | "stitch" | "denim" | "leather" | "sole" | "plain" | "gloss" | "metal" | "satin";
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

// ---------------- face: vector decal drawn once per state, baked into the head material ----------------
// Canvas space 256×256 covers FACE_W head units, centred FACE_Y below the head centre (like RobloxChar's FaceDecal).
const FACE_W = 1.05, FACE_Y = -0.04;
const HEAD_S: V3 = [1.22, 1.18, 1.18];
const HEAD_R = 0.22;
type Brow = { y: number; tilt: number; arch: number; w?: number };
type EyeKind = "oval" | "arc" | "down";
type MouthKind = "smile" | "open" | "O" | "line" | "flat" | "frown";
type Talk = { kind: MouthKind; open: number };
type Expr = { eye: EyeKind; ry: number; brow: Brow; mouth: MouthKind; open: number; talk: (l: number) => Talk };
/** Four talk levels (mouth 0 = rest, 1 = "m/e" small slit, 2 = "a" mid, 3 = "o/a" wide) scaled per expression. */
const talk4 = (k: number, round = false) => (l: number): Talk =>
  l === 1 ? { kind: "open", open: 5 * k } : l === 2 ? { kind: round ? "O" : "open", open: (round ? 14 : 15) * k } : { kind: "open", open: 25 * k };
/** Faces: the Roblox.tsx set + "sad" and "angry" (brow acting; pass face={"sad" as Face}). Auto-picked during sad/angry acts. */
export type RbxFace = Face | "sad" | "angry";
const EXPR: Record<RbxFace, Expr> = {
  happy: { eye: "arc", ry: 20, brow: { y: 70, tilt: 0.12, arch: 4 }, mouth: "open", open: 28, talk: talk4(1.15) },
  laugh: { eye: "arc", ry: 20, brow: { y: 64, tilt: 0.16, arch: 5 }, mouth: "open", open: 40, talk: (l) => ({ kind: "open", open: 18 + l * 8 }) },
  smile: { eye: "oval", ry: 19, brow: { y: 72, tilt: 0.06, arch: 3 }, mouth: "smile", open: 0, talk: talk4(1) },
  surprised: { eye: "oval", ry: 22, brow: { y: 56, tilt: 0.14, arch: 9 }, mouth: "O", open: 24, talk: (l) => ({ kind: "O", open: 10 + l * 6 }) },
  shock: { eye: "oval", ry: 25, brow: { y: 50, tilt: 0.24, arch: 10 }, mouth: "O", open: 32, talk: (l) => ({ kind: "O", open: 18 + l * 6 }) },
  sleep: { eye: "down", ry: 18, brow: { y: 82, tilt: -0.08, arch: 0 }, mouth: "line", open: 0, talk: (l) => (l >= 2 ? { kind: "O", open: 6 + l * 2 } : { kind: "line", open: 0 }) },
  stern: { eye: "oval", ry: 16, brow: { y: 78, tilt: -0.42, arch: -1, w: 9 }, mouth: "flat", open: 0, talk: talk4(0.8) },
  sad: { eye: "oval", ry: 17, brow: { y: 70, tilt: 0.55, arch: -2 }, mouth: "frown", open: 0, talk: talk4(0.7, true) },
  angry: { eye: "oval", ry: 15, brow: { y: 82, tilt: -0.62, arch: -3, w: 10 }, mouth: "frown", open: 0, talk: (l) => ({ kind: "open", open: [0, 8, 15, 22][l] ?? 15 }) },
};
const faceTexCache = new Map<string, THREE.CanvasTexture>();
const faceTexture = (skin: string, face: RbxFace, blink: boolean, mouth: number, bags: boolean, brow: string) => {
  const key = `${skin}|${face}|${blink}|${mouth}|${bags}|${brow}`;
  const hit = faceTexCache.get(key);
  if (hit) return hit;
  const ex = EXPR[face] ?? EXPR.smile;
  const cv = document.createElement("canvas");
  cv.width = cv.height = 1024;
  const c = cv.getContext("2d")!;
  c.scale(4, 4);
  c.fillStyle = skin;
  c.fillRect(0, 0, 256, 256);
  c.lineCap = "round";
  c.lineJoin = "round";
  const EX = [86, 170], EY = 106;
  // blush (soft radial)
  for (const x of [56, 200]) {
    c.save();
    c.translate(x, 146);
    c.scale(1, 0.58);
    const g = c.createRadialGradient(0, 0, 0, 0, 0, 24);
    g.addColorStop(0, "rgba(255,105,120,0.55)");
    g.addColorStop(1, "rgba(255,105,120,0)");
    c.fillStyle = g;
    c.beginPath();
    c.arc(0, 0, 24, 0, Math.PI * 2);
    c.fill();
    c.restore();
  }
  if (bags)
    for (const x of EX) {
      c.fillStyle = "rgba(92,54,104,0.55)";
      c.beginPath();
      c.ellipse(x, EY + 30, 20, 6, 0, 0, Math.PI * 2);
      c.fill();
    }
  // eyes
  const stroke = (w: number) => {
    c.strokeStyle = RBX.ink;
    c.lineWidth = w;
  };
  const eyeKind: EyeKind = blink && ex.eye === "oval" ? "down" : ex.eye;
  for (const [i, x] of EX.entries()) {
    if (eyeKind === "oval") {
      const rx = 14.5, ry = ex.ry;
      const g = c.createLinearGradient(0, EY - ry, 0, EY + ry);
      g.addColorStop(0, "#0e0908");
      g.addColorStop(0.7, "#22160f");
      g.addColorStop(1, "#4a3122");
      c.fillStyle = g;
      c.beginPath();
      c.ellipse(x, EY, rx, ry, 0, 0, Math.PI * 2);
      c.fill();
      c.fillStyle = "#ffffff";
      c.beginPath();
      c.ellipse(x - rx * 0.32, EY - ry * 0.42, rx * 0.36, rx * 0.4, -0.3, 0, Math.PI * 2);
      c.fill();
      c.beginPath();
      c.arc(x + rx * 0.36, EY + ry * 0.4, rx * 0.15, 0, Math.PI * 2);
      c.fill();
    } else if (eyeKind === "arc") {
      // happy ^ ^ (blink just flattens them a touch)
      stroke(9);
      c.beginPath();
      if (blink) {
        c.moveTo(x - 18, EY + 4);
        c.quadraticCurveTo(x, EY - 6, x + 18, EY + 4);
      } else c.arc(x, EY + 12, 19, Math.PI * 1.14, Math.PI * 1.86);
      c.stroke();
    } else {
      stroke(8);
      c.beginPath();
      c.moveTo(x - 17, EY);
      c.quadraticCurveTo(x, EY + 11, x + 17, EY);
      c.stroke();
      // lashes on closed lids
      stroke(4);
      const side = i === 0 ? -1 : 1;
      c.beginPath();
      c.moveTo(x + side * 16, EY + 1);
      c.lineTo(x + side * 21, EY - 3);
      c.stroke();
    }
  }
  // brows: tapered arcs, tilt > 0 lifts the inner end (worried/happy), < 0 frowns
  const b = ex.brow;
  for (const [i, x] of EX.entries()) {
    const side = i === 0 ? -1 : 1;
    const inner = x - side * 15, outer = x + side * 15;
    const yIn = b.y - b.tilt * 30, yOut = b.y + b.tilt * 4;
    c.fillStyle = brow;
    c.beginPath();
    const w = b.w ?? 7;
    c.moveTo(outer, yOut + w * 0.25);
    c.quadraticCurveTo(x, (yIn + yOut) / 2 - b.arch - w * 0.6, inner, yIn - w * 0.5);
    c.quadraticCurveTo(inner - side * 2, yIn + w * 0.5, inner - side * 0.5, yIn + w * 0.55);
    c.quadraticCurveTo(x, (yIn + yOut) / 2 - b.arch + w * 0.45, outer, yOut + w * 0.25);
    c.fill();
  }
  // mouth
  const m = mouth > 0 ? ex.talk(mouth) : { kind: ex.mouth, open: ex.open };
  const MY = 156;
  if (m.kind === "smile") {
    stroke(9);
    c.beginPath();
    c.arc(128, MY - 12, 34, Math.PI * 0.2, Math.PI * 0.8);
    c.stroke();
  } else if (m.kind === "line") {
    stroke(7);
    c.beginPath();
    c.moveTo(112, MY + 16);
    c.quadraticCurveTo(128, MY + 11, 144, MY + 16);
    c.stroke();
  } else if (m.kind === "frown") {
    stroke(8);
    c.beginPath();
    c.moveTo(106, MY + 22);
    c.quadraticCurveTo(128, MY + 6, 150, MY + 22);
    c.stroke();
  } else if (m.kind === "flat") {
    stroke(9);
    c.beginPath();
    c.moveTo(102, MY + 16);
    c.quadraticCurveTo(128, MY + 12, 154, MY + 14);
    c.stroke();
  } else if (m.kind === "open") {
    const w = 40 + Math.min(8, m.open * 0.15), o = m.open;
    const path = () => {
      c.beginPath();
      c.moveTo(128 - w, MY);
      c.quadraticCurveTo(128, MY + 6, 128 + w, MY);
      c.quadraticCurveTo(128 + w * 0.9, MY + o * 1.25, 128, MY + o * 1.15);
      c.quadraticCurveTo(128 - w * 0.9, MY + o * 1.25, 128 - w, MY);
      c.closePath();
    };
    path();
    c.fillStyle = RBX.mouth;
    c.fill();
    c.save();
    path();
    c.clip();
    c.fillStyle = RBX.teeth;
    c.beginPath();
    c.roundRect(128 - w * 0.78, MY - 2, w * 1.56, Math.min(8, 2 + o * 0.28), 3);
    c.fill();
    c.fillStyle = RBX.tongue;
    c.beginPath();
    c.ellipse(128, MY + o * 1.12, w * 0.5, o * 0.5, 0, 0, Math.PI * 2);
    c.fill();
    c.restore();
    path();
    stroke(3.2);
    c.stroke();
  } else {
    const rx = 12 + m.open * 0.25, ry = m.open;
    const cy = MY + 18;
    c.fillStyle = RBX.mouth;
    c.beginPath();
    c.ellipse(128, cy, rx, ry, 0, 0, Math.PI * 2);
    c.fill();
    c.save();
    c.beginPath();
    c.ellipse(128, cy, rx, ry, 0, 0, Math.PI * 2);
    c.clip();
    c.fillStyle = RBX.tongue;
    c.beginPath();
    c.ellipse(128, cy + ry * 0.75, rx * 0.75, ry * 0.5, 0, 0, Math.PI * 2);
    c.fill();
    c.restore();
    stroke(3.2);
    c.beginPath();
    c.ellipse(128, cy, rx, ry, 0, 0, Math.PI * 2);
    c.stroke();
  }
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
  const s = new THREE.MeshPhysicalNodeMaterial({ color: skin, roughness: 0.36 });
  s.clearcoat = 0.35;
  s.clearcoatRoughness = 0.28;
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
  const fkey = `${skinC}|${p.face}|${p.blink}|${p.mouth}|${!!look.bags}|${browC}`;
  const headM = headMat(skinC, faceTexture(skinC, p.face, p.blink, Math.max(0, Math.min(3, p.mouth)), !!look.bags, browC), fkey);
  const hs = (look.headScale ?? 1) * HSK;

  const arm = (side: 1 | -1, rot: V3 = [0, 0, 0], hand?: ReactNode) => {
    const { elbow, mode } = armRig(rot);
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
export const CineRobloxActor = (a: ActorProps) => {
  const scale = (a.scale ?? 1) * HEIGHT;
  const z = a.at[2] ?? 0;
  let at: [number, number, number] = [a.at[0], a.at[1], z];
  let rotz = a.rotz ?? 0;
  let pose: Pose = a.pose ?? {};
  const seed = a.seed ?? seedOf(a.look.shirt + a.look.hairColor);
  let live = { blink: false, mouth: 0, lift: 0, squash: 1, talking: false, seated: a.sit !== undefined };
  if (a.t !== undefined) {
    const pf = perform(a.t, { at, rotz, pose, acts: (a.act ?? []) as Act[], idle: a.idle !== false, seed, sitting: a.sit !== undefined, scale, sit: a.sit, seatDrop: SEAT });
    at = pf.at;
    rotz = pf.rotz;
    pose = pf.pose;
    live = { blink: pf.blink, mouth: pf.mouth, lift: pf.lift, squash: pf.squash, talking: pf.talking, seated: pf.seated };
  }
  pose = { ...pose };
  // brow acting: emotional gestures pick a matching face while active (explicit a.face always wins)
  let face: RbxFace = (a.face ?? a.look.face ?? "smile") as RbxFace;
  if (a.face === undefined && a.t !== undefined) {
    const AUTO: Record<string, RbxFace> = { sad: "sad", cry: "sad", stomp: "angry", crossArms: "stern", jolt: "shock", scared: "surprised", laugh: "laugh", facepalm: "sleep" };
    for (const ac of (a.act ?? []) as Act[]) {
      const f = AUTO[ac.do];
      if (f && a.t >= ac.from + 0.08 && a.t <= (("to" in ac && ac.to) || ac.from + 0.75) - 0.05) face = f;
    }
  }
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
