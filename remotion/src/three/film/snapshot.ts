// Chụp cảnh React (R3F) tại một thời điểm thành dữ liệu phẳng cho renderer "film": mọi mesh gộp vào MỘT lưới, ma trận +
// vật liệu từng mảnh nằm trong một texture thông số. Nhờ vậy mỗi khung vẽ vài trăm lượt mà chỉ tốn vài lệnh vẽ mỗi lượt.
import * as THREE from "three";
import { diu } from "../lib/nguoi";
import { FLAG, PART_ROW, PART_W } from "./shaders";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Flat = { ver: number; n: number; data: Float32Array; index: Uint32Array; center: THREE.Vector3; radius: number; sk?: { i: THREE.BufferAttribute; w: THREE.BufferAttribute } };
export type Batch = { key: string; geo: THREE.BufferGeometry };
export type AreaSrc = { p: THREE.Vector3; to: THREE.Vector3; size: [number, number]; power: number; color: THREE.Color };
export type SunSrc = { dir: THREE.Vector3; color: THREE.Color; e: number; shadow: boolean };
export type Snapshot = {
  batch: Batch | null;
  parts: Float32Array; // rỗng khi không có vật động
  rows: number;
  set: string | null;
  move: Record<string, THREE.Matrix4>; // đồ cử động của bối cảnh: ma trận dời/xoay (mét) so với chỗ đã nướng
  key: [number, number, number] | null; // FilmSet key: điểm đèn chính rọi vào (mét)
  areas: AreaSrc[];
  points: { p: THREE.Vector3; c: THREE.Vector3 }[];
  suns: SunSrc[];
  hemi: { sky: THREE.Vector3; gnd: THREE.Vector3 };
  bg: THREE.Color | null;
  actors: { p: THREE.Vector3; r: number }[];
  bounds: THREE.Box3; // vật động không tính tường/sàn
  all: THREE.Box3;
  cam: THREE.Matrix4;
  fov: number;
  focus: { p: THREE.Vector3; aperture: number } | null;
  look: THREE.Vector3 | null;
};

/** Đổi toạ độ three (Y lên, đơn vị robo) → mét kiểu Blender (Z lên). */
export const toMetres = (unit: number) => new THREE.Matrix4().set(1 / unit, 0, 0, 0, 0, 0, -1 / unit, 0, 0, 1 / unit, 0, 0, 0, 0, 0, 1);

const SURF: Record<string, number> = { plaster: 1, ceiling: 2, wood: 3, tile: 4, fabric: 5, rug: 6, woodgrain: 7, metal: 8, vai: 9, da: 10, cheo: 11, giay: 12, tron: 13, toc: 14 };
const STRIDE = 11; // vị trí 3, pháp tuyến 3, uv 2, màu đỉnh 3
const flats = new WeakMap<THREE.BufferGeometry, Flat>();
const flatten = (g: THREE.BufferGeometry): Flat | null => {
  const pos = g.attributes.position as THREE.BufferAttribute | undefined;
  if (!pos || !pos.count) return null;
  const ver = (pos as any).version ?? 0;
  const old = flats.get(g);
  if (old && old.ver === ver && old.n === pos.count) return old;
  if (!g.attributes.normal) g.computeVertexNormals();
  const nor = g.attributes.normal, uv = g.attributes.uv, col = g.attributes.color, n = pos.count;
  const d = new Float32Array(n * STRIDE);
  const box = new THREE.Box3();
  const v = new THREE.Vector3();
  for (let i = 0, k = 0; i < n; i++, k += STRIDE) {
    v.set(pos.getX(i), pos.getY(i), pos.getZ(i));
    box.expandByPoint(v);
    d[k] = v.x, d[k + 1] = v.y, d[k + 2] = v.z;
    d[k + 3] = nor.getX(i), d[k + 4] = nor.getY(i), d[k + 5] = nor.getZ(i);
    if (uv) d[k + 6] = uv.getX(i), d[k + 7] = uv.getY(i);
    d[k + 8] = col ? col.getX(i) : 1, d[k + 9] = col ? col.getY(i) : 1, d[k + 10] = col ? col.getZ(i) : 1;
  }
  const src = g.index;
  const index = new Uint32Array(src ? src.count : n);
  for (let i = 0; i < index.length; i++) index[i] = src ? src.getX(i) : i;
  const center = box.getCenter(new THREE.Vector3());
  const f = { ver, n, data: d, index, center, radius: box.getSize(new THREE.Vector3()).length() / 2,
    ...(g.attributes.skinIndex ? { sk: { i: g.attributes.skinIndex as THREE.BufferAttribute, w: g.attributes.skinWeight as THREE.BufferAttribute } } : {}) };
  flats.set(g, f);
  return f;
};

/** Mọi ảnh dán (canvas, texture) của vật động: mỗi ảnh một lớp 1024×1024 trong một texture mảng. */
export class MapArray {
  static SIZE = 1024;
  static LAYERS = 48;
  tex: THREE.DataArrayTexture;
  private slot = new Map<string, { i: number; ver: number; used: number }>();
  private cv: HTMLCanvasElement | OffscreenCanvas;
  private tick = 0;
  constructor() {
    const s = MapArray.SIZE;
    this.tex = new THREE.DataArrayTexture(new Uint8Array(s * s * 4 * MapArray.LAYERS), s, s, MapArray.LAYERS);
    this.tex.format = THREE.RGBAFormat;
    this.tex.colorSpace = THREE.SRGBColorSpace;
    this.tex.wrapS = this.tex.wrapT = THREE.RepeatWrapping;
    this.tex.magFilter = THREE.LinearFilter;
    this.tex.minFilter = THREE.LinearMipmapLinearFilter;
    this.tex.generateMipmaps = true;
    this.tex.anisotropy = 8;
    this.tex.needsUpdate = true;
    this.cv = document.createElement("canvas");
    this.cv.width = this.cv.height = s;
  }
  begin() {
    this.tick++;
  }
  /** Chỉ số lớp của texture; -1 nếu ảnh chưa sẵn sàng hoặc hết chỗ trong khung này. */
  layer(t: THREE.Texture): number {
    const img = t.image as any;
    const w = img?.naturalWidth ?? img?.width, h = img?.naturalHeight ?? img?.height;
    if (!w || !h) return -1;
    const hit = this.slot.get(t.uuid);
    if (hit && hit.ver === t.version) {
      hit.used = this.tick;
      return hit.i;
    }
    let i = hit?.i ?? (this.slot.size < MapArray.LAYERS ? this.slot.size : -1);
    if (i < 0) {
      const old = [...this.slot].filter(([, v]) => v.used < this.tick).sort((a, b) => a[1].used - b[1].used)[0];
      if (!old) return -1;
      i = old[1].i;
      this.slot.delete(old[0]);
    }
    const s = MapArray.SIZE;
    const c = this.cv.getContext("2d", { willReadFrequently: true }) as CanvasRenderingContext2D;
    c.clearRect(0, 0, s, s);
    if (img.data) {
      const tmp = document.createElement("canvas");
      tmp.width = w, tmp.height = h;
      tmp.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(img.data), w, h), 0, 0);
      c.drawImage(tmp, 0, 0, s, s);
    } else c.drawImage(img, 0, 0, s, s);
    (this.tex.image.data as Uint8Array).set(c.getImageData(0, 0, s, s).data, i * s * s * 4);
    if (this.tex.version > 0) this.tex.addLayerUpdate(i);
    this.tex.needsUpdate = true;
    this.slot.set(t.uuid, { i, ver: t.version, used: this.tick });
    return i;
  }
}

type Part = { f: Flat; m: THREE.Matrix4; mat: any; start: number; count: number; cast: boolean; key: string; sk?: THREE.Skeleton; b0?: number; mac?: string };
const bits = (v: THREE.Texture | null | undefined) => (v ? `${v.uuid}${v.repeat.x},${v.repeat.y},${v.offset.x},${v.offset.y},${v.rotation}` : "");

let cache: Batch[] = [];
const buildBatch = (key: string, parts: Part[]): Batch => {
  const hit = cache.find((b) => b.key === key);
  if (hit) {
    cache = [hit, ...cache.filter((b) => b !== hit)];
    return hit;
  }
  let nv = 0, ni = 0;
  for (const p of parts) nv += p.f.n, ni += p.count;
  const S = STRIDE + 1;
  const v = new Float32Array(nv * S);
  const ix = new Uint32Array(ni);
  let o = 0, q = 0;
  const uv = new THREE.Vector2();
  // nhân vật có xương: mỗi đỉnh nhớ tối đa 4 xương (số thứ tự hàng trong bảng thông số) + trọng số; đỉnh thường để 0
  const skin = parts.some((p) => p.sk);
  const si = skin ? new Uint16Array(nv * 4) : null, sw = skin ? new Uint8Array(nv * 4) : null;
  parts.forEach((p, id) => {
    const map = p.mat.map as THREE.Texture | null;
    if (map?.matrixAutoUpdate) map.updateMatrix();
    for (let i = 0; i < p.f.n; i++) {
      const a = i * STRIDE, b = (o + i) * S;
      for (let k = 0; k < STRIDE; k++) v[b + k] = p.f.data[a + k];
      if (map) {
        uv.set(p.f.data[a + 6], p.f.data[a + 7]).applyMatrix3(map.matrix);
        v[b + 6] = uv.x;
        v[b + 7] = map.flipY ? 1 - uv.y : uv.y; // lớp ảnh giữ hàng đầu ở trên
      }
      if (!p.mat.vertexColors) v[b + 8] = v[b + 9] = v[b + 10] = 1;
      v[b + STRIDE] = id;
    }
    if (p.sk && p.f.sk && si && sw) {
      const a = p.f.sk.i.array;
      for (let i = 0; i < a.length; i++) si[o * 4 + i] = a[i] + p.b0!;
      sw.set(p.f.sk.w.array as Uint8Array, o * 4);
    }
    for (let i = 0; i < p.count; i++) ix[q++] = p.f.index[p.start + i] + o;
    o += p.f.n;
  });
  const geo = new THREE.BufferGeometry();
  const ib = new THREE.InterleavedBuffer(v, S);
  geo.setAttribute("position", new THREE.InterleavedBufferAttribute(ib, 3, 0));
  geo.setAttribute("normal", new THREE.InterleavedBufferAttribute(ib, 3, 3));
  geo.setAttribute("uv2", new THREE.InterleavedBufferAttribute(ib, 2, 6));
  geo.setAttribute("tint", new THREE.InterleavedBufferAttribute(ib, 3, 8));
  geo.setAttribute("pid", new THREE.InterleavedBufferAttribute(ib, 1, 11));
  if (si && sw) geo.setAttribute("skI", new THREE.BufferAttribute(si, 4)), geo.setAttribute("skW", new THREE.BufferAttribute(sw, 4, true));
  geo.setIndex(new THREE.BufferAttribute(ix, 1));
  const b = { key, geo };
  cache = [b, ...cache];
  // các thời điểm trong một khung dùng tối đa vài lưới; có nhân vật nhiều đỉnh thì giữ ít lại (mỗi lưới ~70 MB VRAM)
  let sum = 0;
  const keep = cache.findIndex((x, i) => (sum += x.geo.attributes.position.count) > 8e6 && i >= 3);
  for (const old of cache.splice(Math.min(24, keep < 0 ? 24 : keep))) old.geo.dispose();
  return b;
};

const lin = (c: THREE.Color, k = 1) => new THREE.Vector3(c.r, c.g, c.b).multiplyScalar(k);

export const snapshot = (scene: THREE.Scene, camera: THREE.PerspectiveCamera, maps: MapArray, unit: number): Snapshot => {
  scene.updateMatrixWorld(true);
  camera.updateMatrixWorld();
  const C = toMetres(unit);
  const at = (o: THREE.Object3D) => new THREE.Vector3().setFromMatrixPosition(o.matrixWorld).applyMatrix4(C);
  const s: Snapshot = {
    batch: null, parts: new Float32Array(0), rows: 0, set: null, move: {}, key: null, areas: [], points: [], suns: [],
    hemi: { sky: new THREE.Vector3(), gnd: new THREE.Vector3() }, bg: (scene.background as THREE.Color | null)?.isColor ? (scene.background as THREE.Color).clone() : null,
    actors: [], bounds: new THREE.Box3(), all: new THREE.Box3(), cam: C.clone().multiply(camera.matrixWorld), fov: camera.fov, focus: null, look: null,
  };
  const dof = camera.userData.roboDof as { p: [number, number, number]; aperture: number } | null | undefined;
  if (dof) s.focus = { p: new THREE.Vector3(...dof.p).applyMatrix4(C), aperture: dof.aperture };
  const g = camera.userData.roboLook as [number, number, number] | undefined;
  if (g) s.look = new THREE.Vector3(...g).applyMatrix4(C);

  const parts: Part[] = [];
  const add = (o: THREE.Mesh, world: THREE.Matrix4, tag: string, mac?: string) => {
    const f = flatten(o.geometry);
    if (!f) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    const runs = Array.isArray(o.material) && o.geometry.groups.length ? o.geometry.groups : [{ start: 0, count: f.index.length, materialIndex: 0 }];
    for (const r of runs) {
      const mat = mats[r.materialIndex ?? 0] as any;
      if (!mat || mat.visible === false || (mat.transparent && mat.opacity <= 0.003)) continue;
      const count = Math.min(r.count, f.index.length - r.start);
      parts.push({ f, m: world, mat, mac, start: r.start, count, cast: o.castShadow, sk: f.sk ? (o as THREE.SkinnedMesh).skeleton : undefined, key: `${o.geometry.uuid}/${f.ver}/${r.start}/${mat.vertexColors ? 1 : 0}/${bits(mat.map)}${tag}` });
    }
  };
  const walk = (o: THREE.Object3D, mac?: string) => {
    if (!o.visible) return;
    const u = o.userData;
    if (u.nguoiMac) mac = u.nguoiMac; // đồ mặc thêm (nơ, tạp dề, mũ…) trên người kiểu mới: xem lib/nguoi.tsx
    if (u.filmSet) {
      s.set = u.filmSet;
      if (u.filmKey) s.key = u.filmKey;
      if (u.filmMove) s.move = u.filmMove;
    }
    if (u.filmProxy) return; // hộp vô hình của đồ đạc trong bối cảnh nướng sẵn (chỉ để bước kiểm chồng hình đọc)
    if (u.robo?.kind === "actor") {
      const sc = new THREE.Vector3().setFromMatrixScale(o.matrixWorld).y / unit;
      s.actors.push({ p: at(o).add(new THREE.Vector3(0, 0, 4.3 * sc)), r: 1.1 * sc });
    }
    if (u.filmArea) {
      const a = u.filmArea as { to: [number, number, number]; size: [number, number]; power: number; color: string };
      s.areas.push({ p: at(o), to: new THREE.Vector3(...a.to).applyMatrix4(C), size: [a.size[0] / unit, a.size[1] / unit], power: a.power, color: new THREE.Color(a.color) });
    }
    const l = o as any;
    if (l.isLight && l.intensity > 0) {
      if (l.isDirectionalLight) {
        l.target.updateMatrixWorld();
        s.suns.push({ dir: at(o).sub(at(l.target)).normalize(), color: l.color, e: l.intensity, shadow: l.castShadow });
      } else if (l.isPointLight || l.isSpotLight) s.points.push({ p: at(o), c: lin(l.color, l.intensity / unit / unit / Math.PI) });
      else if (l.isHemisphereLight) s.hemi.sky.add(lin(l.color, l.intensity / Math.PI)), s.hemi.gnd.add(lin(l.groundColor, l.intensity / Math.PI));
      else if (l.isAmbientLight) s.hemi.sky.add(lin(l.color, l.intensity / Math.PI)), s.hemi.gnd.add(lin(l.color, l.intensity / Math.PI));
    }
    if (l.isInstancedMesh) {
      const im = new THREE.Matrix4();
      for (let i = 0; i < l.count; i++) l.getMatrixAt(i, im), add(l, C.clone().multiply(o.matrixWorld).multiply(im), "i", mac);
    } else if (l.isMesh && o.layers.mask & 1) add(l, C.clone().multiply(o.matrixWorld), "", mac);
    for (const c of o.children) walk(c, mac);
  };
  walk(scene);
  if (!parts.length) return s;

  // khối bao: vật to (tường, sàn, nền) không đổ bóng lên ánh sáng dội và không kéo vùng bóng của nhân vật ra
  const cen = parts.map((p) => p.f.center.clone().applyMatrix4(p.m));
  const rad = parts.map((p) => p.f.radius * p.m.getMaxScaleOnAxis());
  const big = rad.map((r) => r > 1.6);
  parts.forEach((_, i) => {
    const b = new THREE.Box3().setFromCenterAndSize(cen[i], new THREE.Vector3().setScalar(2 * rad[i]));
    s.all.union(b);
    if (!big[i]) s.bounds.union(b);
  });
  const bones: THREE.Matrix4[] = [];
  const at0 = new Map<THREE.Skeleton, number>();
  for (const p of parts) {
    if (!p.sk) continue;
    if (!at0.has(p.sk)) {
      at0.set(p.sk, parts.length + bones.length);
      p.sk.bones.forEach((b, i) => bones.push(C.clone().multiply(b.matrixWorld).multiply(p.sk!.boneInverses[i])));
    }
    p.b0 = at0.get(p.sk);
  }
  s.batch = buildBatch(parts.map((p) => p.key + (p.sk ? `@${p.b0}` : "")).join("|"), parts);
  s.rows = Math.ceil((parts.length + bones.length) / PART_ROW);
  const W = PART_ROW * PART_W * 4;
  const d = (s.parts = new Float32Array(W * s.rows));
  parts.forEach((p, id) => {
    let k = Math.floor(id / PART_ROW) * W + (id % PART_ROW) * PART_W * 4;
    const e = p.m.elements, m = p.mat;
    for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) d[k++] = e[c * 4 + r];
    const basic = !!m.isMeshBasicMaterial;
    const alpha = m.transparent || m.alphaTest > 0;
    let fl = 0;
    if (!p.cast || alpha || basic) fl |= FLAG.noShadow;
    if (m.toneMapped === false) fl |= FLAG.untoned;
    else if (basic) fl |= FLAG.basic;
    if (m.side === THREE.FrontSide) fl |= FLAG.front;
    if (m.side === THREE.BackSide) fl |= FLAG.back;
    if (alpha) fl |= FLAG.alpha;
    if (big[id]) fl |= FLAG.big;
    if (m.flatShading) fl |= FLAG.flat;
    if (p.m.determinant() < 0) fl |= FLAG.mirrored;
    const nv = m.userData?.nhanVat as { fur?: boolean; mau?: number; nr?: number; van?: number } | undefined; // vật liệu của lib/nhanvat.tsx
    if (nv?.fur) fl |= FLAG.fur;
    if (nv?.mau !== undefined) fl |= FLAG.atlas;
    const nhua = p.mac && !m.userData?.surface && !nv && !m.isMeshBasicMaterial && !m.map && !m.transparent && !(m.metalness > 0.3);
    let c = (m.color as THREE.Color | undefined) ?? new THREE.Color(1, 1, 1);
    if (nhua) c = diu(c);
    d[k++] = c.r, d[k++] = c.g, d[k++] = c.b, d[k++] = m.opacity ?? 1;
    d[k++] = m.roughness ?? 0.6, d[k++] = m.metalness ?? 0, d[k++] = m.map ? maps.layer(m.map) : -1, d[k++] = fl;
    const em = m.emissive as THREE.Color | undefined, ei = (m.emissiveIntensity ?? 1) * 1.6; // AgX tối hơn ACES: bù độ sáng vật phát quang
    const surf = nhua ? (SURF[p.mac!] ?? SURF.tron) : SURF[m.userData?.surface as string] ?? 0;
    d[k++] = em ? em.r * ei : 0, d[k++] = em ? em.g * ei : 0, d[k++] = em ? em.b * ei : 0, d[k++] = surf;
    // nhựa đồ chơi: thêm lớp phủ bóng mỏng như bản dựng mẫu
    const toy = !surf && !(m.metalness > 0.3) && (m.roughness ?? 0.6) <= 0.62;
    d[k++] = m.clearcoat ?? (toy ? 0.3 : 0), d[k++] = m.clearcoat ? m.clearcoatRoughness : 0.18, d[k++] = 0, d[k++] = m.emissiveMap && m.emissiveMap === m.map ? 1 : 0;
    d[k++] = nv?.mau ?? -1, d[k++] = nv?.nr ?? -1, d[k++] = nv?.van ?? 0;
  });
  bones.forEach((b, i) => {
    const id = parts.length + i, e = b.elements;
    let k = Math.floor(id / PART_ROW) * W + (id % PART_ROW) * PART_W * 4;
    for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) d[k++] = e[c * 4 + r];
  });
  return s;
};
