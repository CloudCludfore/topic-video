// Nhân vật dựng riêng của kho (remotion/film/nhan_vat/<tên>): lưới có xương, ảnh màu nướng sẵn, lông từng sợi. CHỈ renderer "film".
// Dùng: <NhanVat id="meo_vo_si" t={t} at={[0, 0]} rotz={0} act={[…]} />; cùng at / rotz / sit / act / pose như Actor nên mọi động tác
// có sẵn (walk, talk, sitDown, wave…) chạy được ngay. Danh sách nhân vật: mục "Custom characters" trong API3D.md.
import { createPortal } from "@react-three/fiber";
import { type ReactNode, useMemo } from "react";
import * as THREE from "three";
import { B, R, type V3 } from "./kit";
import { type Act, perform } from "./motion";
import type { Face, Pose } from "./Roblox";

type Khung = {
  xuong: [string, number, V3][]; nac: number; lech_y: number;
  luoi: { ten: string; n: number; t: number; nm: boolean }[];
  long: { n: number; nac: number[]; rad: number };
  ria: { n: number; k: number; p: V3[] };
  mieng: { v: V3[]; c: V3[]; w: number[]; t: V3[] };
  mat: { tam: V3; r: number; huong: V3; mi: { r: number; mo: number; e: [number, number]; F: V3; S: V3; U: V3 } };
};
type Goi = { khung: Khung; id: Record<string, number>; phan: { geo: THREE.BufferGeometry; mat: THREE.Material; cast: boolean }[]; mat: { geo: THREE.BufferGeometry; mat: THREE.Material } };
type Kho = { xong: boolean; goi: Record<string, Goi>; layers: Uint8ClampedArray[] };
const SIZE = 2048;
const kho = (): Kho => ((window as unknown as { __roboNhanVat?: Kho }).__roboNhanVat ??= { xong: false, goi: {}, layers: [] });
/** Ảnh màu / pháp tuyến của mọi nhân vật đã nạp, mỗi ảnh một lớp 2048² (renderer.ts đưa lên GPU). */
export const atlasLayers = () => ({ size: SIZE, layers: kho().layers });

const van: Record<string, [number, number]> = { dau: [0.8, 0], da: [0.8, 0], khan: [0.74, 0.0005], vay: [0.78, 0.0005], ao: [0.78, 0.0005], da_thuoc: [0.5, 0.0004] }; // độ nhám, độ sâu vân sợi (m)

/** Nạp các nhân vật mà video này dùng (EngineFilm gọi trước khung đầu tiên). */
export const loadNhanVat = async (url: string, ids: string[]) => {
  const k = kho();
  if (k.xong) return;
  for (const ten of ids) {
    const get = async (f: string) => {
      const r = await fetch(`${url}/raw/${ten}/${f.replaceAll(".", "~")}`);
      if (!r.ok) throw new Error(`thiếu dữ liệu nhân vật ${ten}/${f} (${r.status})`);
      return r;
    };
    const gz = async (f: string) => new Response((await get(f)).body!.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
    const J = (await (await get("khung.json")).json()) as Khung;
    const anh = async (f: string) => {
      const bm = await createImageBitmap(await (await get(f)).blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
      const cv = new OffscreenCanvas(SIZE, SIZE), c = cv.getContext("2d", { willReadFrequently: true })!;
      c.drawImage(bm, 0, 0, SIZE, SIZE);
      bm.close();
      return k.layers.push(c.getImageData(0, 0, SIZE, SIZE).data) - 1;
    };
    const vo = (v: Int16Array) => Float32Array.from(v, (x, i) => x * J.nac + (i % 3 === 1 ? J.lech_y : 0));
    const id = Object.fromEntries(J.xuong.map(([n], i) => [n, i]));
    const phan: Goi["phan"] = [];
    for (const l of J.luoi) {
      const b = await gz(`${l.ten}.gz`);
      let o = 0;
      const lay = (n: number) => (o += n) - n;
      const ix = new Uint32Array(new Int32Array(b, lay(l.t * 12), l.t * 3));
      for (let i = 1; i < ix.length; i++) ix[i] += ix[i - 1];
      const g = new THREE.BufferGeometry();
      g.setIndex(new THREE.BufferAttribute(ix, 1));
      g.setAttribute("position", new THREE.BufferAttribute(vo(new Int16Array(b, lay(l.n * 6), l.n * 3)), 3));
      g.setAttribute("uv", new THREE.BufferAttribute(Float32Array.from(new Uint16Array(b, lay(l.n * 4), l.n * 2), (x) => x / 65535), 2));
      g.setAttribute("normal", new THREE.BufferAttribute(new Int8Array(b, lay(l.n * 3), l.n * 3), 3, true));
      g.setAttribute("skinIndex", new THREE.BufferAttribute(new Uint8Array(b, lay(l.n * 4), l.n * 4), 4));
      g.setAttribute("skinWeight", new THREE.BufferAttribute(new Uint8Array(b, lay(l.n * 4), l.n * 4), 4, true));
      const m = new THREE.MeshPhysicalMaterial({ roughness: van[l.ten][0], clearcoat: 0, side: THREE.DoubleSide });
      m.userData.nhanVat = { mau: await anh(`${l.ten}_c.avif`), nr: l.nm ? await anh(`${l.ten}_n.avif`) : -1, van: van[l.ten][1] };
      phan.push({ geo: g, mat: m, cast: true });
    }
    const fur = new THREE.MeshPhysicalMaterial({ roughness: 0.72, clearcoat: 0, side: THREE.DoubleSide, vertexColors: true });
    fur.userData.nhanVat = { fur: true };
    phan.push({ geo: longGeo(J, await gz("long.gz")), mat: fur, cast: true }, { geo: riaGeo(J, id.dau), mat: fur, cast: false }, { geo: miGeo(J, id.miL, id.miR), mat: new THREE.MeshPhysicalMaterial({ color: "#8a6446", roughness: 0.85, clearcoat: 0, side: THREE.DoubleSide }), cast: false },
      { geo: miengGeo(J, id.ham, id.dau), mat: new THREE.MeshPhysicalMaterial({ roughness: 0.42, clearcoat: 0, side: THREE.DoubleSide, vertexColors: true }), cast: false });
    const bm = await createImageBitmap(await (await get("mat.png")).blob());
    const tx = new THREE.Texture(bm as unknown as HTMLImageElement);
    tx.flipY = false;
    tx.needsUpdate = true;
    k.goi[ten] = { khung: J, id, phan, mat: { geo: matGeo(J), mat: new THREE.MeshPhysicalMaterial({ map: tx, color: "#c4c6bd", roughness: 0.6, clearcoat: 1, clearcoatRoughness: 0.03 }) } };
  }
  k.xong = true;
};

const rnd = (i: number) => {
  const x = Math.sin(i * 127.1 + 11.7) * 43758.5453;
  return x - Math.floor(x);
};
const lin = (x: number) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
/** Mỗi sợi = dải nhọn đầu 3 đoạn (7 đỉnh), xoay ngẫu nhiên quanh trục sợi để nhìn từ phía nào cũng xù. */
const longGeo = (J: Khung, b: ArrayBuffer) => {
  const { n, nac, rad } = J.long;
  let o = 0;
  const lay = (k: number) => (o += k * n) - k * n;
  const goc = new Int16Array(b, lay(6), n * 3), lech = new Int8Array(b, lay(9), n * 9), mau = new Uint8Array(b, lay(3), n * 3), nn = new Int8Array(b, lay(3), n * 3);
  const day = new Uint8Array(b, lay(1), n), bi = new Uint8Array(b, lay(2), n * 2), bw = new Uint8Array(b, lay(1), n);
  const V = n * 7, pos = new Float32Array(V * 3), nor = new Int8Array(V * 3), col = new Float32Array(V * 3), si = new Uint8Array(V * 4), sw = new Uint8Array(V * 4), ix = new Uint32Array(n * 15);
  const L = Float32Array.from({ length: 256 }, (_, i) => lin(i / 255));
  const DAM = [0.5, 0.8, 1.02, 1.16], TO = [1, 0.95, 0.68, 0]; // gốc sợi tối hơn ngọn; bề rộng dọc sợi
  const p = new Float32Array(12);
  for (let i = 0, v = 0, q = 0; i < n; i++) {
    for (let a = 0; a < 3; a++) p[a] = goc[i * 3 + a] * J.nac + (a === 1 ? J.lech_y : 0);
    for (let k = 0; k < 3; k++) for (let a = 0; a < 3; a++) p[3 + k * 3 + a] = p[a] + lech[i * 9 + k * 3 + a] * nac[k];
    const tx = p[9] - p[0], ty = p[10] - p[1], tz = p[11] - p[2], tl = Math.hypot(tx, ty, tz) || 1;
    const nx = nn[i * 3] / 127, ny = nn[i * 3 + 1] / 127, nz = nn[i * 3 + 2] / 127;
    let sx = ty * nz - tz * ny, sy = tz * nx - tx * nz, sz = tx * ny - ty * nx, sl = Math.hypot(sx, sy, sz) || 1;
    sx /= sl, sy /= sl, sz /= sl;
    let ux = (sy * tz - sz * ty) / tl, uy = (sz * tx - sx * tz) / tl, uz = (sx * ty - sy * tx) / tl;
    const g = (rnd(i) - 0.5) * 2.1, cg = Math.cos(g), sg = Math.sin(g), w = (day[i] / 255) * rad;
    ux = sx * cg + ux * sg, uy = sy * cg + uy * sg, uz = sz * cg + uz * sg;
    const ng = (rnd(i + 0.37) - 0.5) * 0.7, sang = 0.86 + 0.28 * rnd(i + 0.71); // mỗi sợi bắt sáng hơi khác
    const Nx = Math.max(-1, Math.min(1, nx + sx * ng)) * 127, Ny = Math.max(-1, Math.min(1, ny + sy * ng)) * 127, Nz = Math.max(-1, Math.min(1, nz + sz * ng)) * 127;
    const v0 = v;
    for (let k = 0; k < 4; k++)
      for (const s of k < 3 ? [-1, 1] : [0]) {
        const d = s * w * TO[k];
        pos[v * 3] = p[k * 3] + ux * d, pos[v * 3 + 1] = p[k * 3 + 1] + uy * d, pos[v * 3 + 2] = p[k * 3 + 2] + uz * d;
        nor[v * 3] = Nx, nor[v * 3 + 1] = Ny, nor[v * 3 + 2] = Nz;
        for (let a = 0; a < 3; a++) col[v * 3 + a] = L[mau[i * 3 + a]] * DAM[k] * sang;
        si[v * 4] = bi[i * 2], si[v * 4 + 1] = bi[i * 2 + 1], sw[v * 4] = bw[i], sw[v * 4 + 1] = 255 - bw[i];
        v++;
      }
    for (const a of [0, 1, 2, 2, 1, 3, 2, 3, 4, 4, 3, 5, 4, 5, 6]) ix[q++] = v0 + a;
  }
  return skin(pos, nor, ix, si, sw, col);
};
const skin = (pos: Float32Array, nor: Int8Array, ix: Uint32Array | number[], si: Uint8Array, sw: Uint8Array, col?: Float32Array) => {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.BufferAttribute(nor, 3, true));
  if (col) g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  g.setAttribute("skinIndex", new THREE.BufferAttribute(si, 4));
  g.setAttribute("skinWeight", new THREE.BufferAttribute(sw, 4, true));
  g.setIndex(new THREE.BufferAttribute(ix instanceof Uint32Array ? ix : new Uint32Array(ix), 1));
  return g;
};
const riaGeo = (J: Khung, dau: number) => {
  const { n, k, p } = J.ria;
  const pos: number[] = [], nor: number[] = [], col: number[] = [], ix: number[] = [];
  for (let i = 0; i < n; i++)
    for (let j = 0; j < k; j++) {
      const a = p[i * k + j], w = 0.00042 * (1 - (0.85 * j) / (k - 1)), v = pos.length / 3;
      for (const [x, y, z] of [[0, 1, 0], [0, -0.5, 0.87], [0, -0.5, -0.87]]) pos.push(a[0] + x * w, a[1] + y * w, a[2] + z * w), nor.push(x * 127, y * 127, z * 127), col.push(0.8, 0.78, 0.74);
      if (j) for (let s = 0; s < 3; s++) ix.push(v - 3 + s, v - 3 + ((s + 1) % 3), v + s, v + s, v - 3 + ((s + 1) % 3), v + ((s + 1) % 3));
    }
  const N = pos.length / 3;
  return skin(new Float32Array(pos), new Int8Array(nor), ix, new Uint8Array(N * 4).map((_, i) => (i % 4 ? 0 : dau)), new Uint8Array(N * 4).map((_, i) => (i % 4 ? 0 : 255)), new Float32Array(col));
};
/** Khoang miệng, lưỡi, răng nanh: chỉ thấy khi hàm dưới hạ xuống. */
const miengGeo = (J: Khung, ham: number, dau: number) => {
  const { v, c, w, t } = J.mieng, g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(v.flat()), 3));
  g.setIndex(t.flat());
  g.computeVertexNormals();
  g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(c.flat()), 3));
  g.setAttribute("skinIndex", new THREE.BufferAttribute(new Uint8Array(w.flatMap((x) => (x < 0.5 ? [dau, ham, 0, 0] : [ham, dau, 0, 0]))), 4));
  g.setAttribute("skinWeight", new THREE.BufferAttribute(new Uint8Array(w.flatMap((x) => [Math.max(x, 1 - x), Math.min(x, 1 - x), 0, 0].map((k) => Math.round(k * 255)))), 4, true));
  return g;
};
/** Mí mắt: mảnh chỏm cầu giấu trong hốc mắt, xoay xuống khi chớp. */
const miGeo = (J: Khung, L: number, R_: number) => {
  const { r, mo, e, F, S, U } = J.mat.mi, pos: number[] = [], nor: number[] = [], ix: number[] = [], bo: number[] = [];
  const A = 20, E = 14;
  for (const s of [1, -1])
    for (let i = 0; i <= E; i++)
      for (let j = 0; j <= A; j++) {
        const a = ((j / A) * 2 - 1) * 1.25, el = e[0] + ((e[1] - e[0]) * i) / E + mo;
        const d = [0, 1, 2].map((k) => Math.cos(el) * (Math.cos(a) * F[k] + Math.sin(a) * S[k]) + Math.sin(el) * U[k]);
        d[0] *= s;
        const c = J.mat.tam, v = pos.length / 3;
        pos.push(c[0] * s + d[0] * r, c[1] + d[1] * r, c[2] + d[2] * r), nor.push(...d.map((x) => x * 127)), bo.push(s > 0 ? L : R_);
        if (i && j) ix.push(v, v - 1, v - A - 1, v - 1, v - A - 2, v - A - 1);
      }
  return skin(new Float32Array(pos), new Int8Array(nor), ix, new Uint8Array(bo.length * 4).map((_, i) => (i % 4 ? 0 : bo[i / 4])), new Uint8Array(bo.length * 4).map((_, i) => (i % 4 ? 0 : 255)));
};
/** Con ngươi: cầu, ảnh dán theo hình chiếu phẳng từ phía trước (+Z). */
const matGeo = (J: Khung) => {
  const g = new THREE.SphereGeometry(J.mat.r, 40, 30), p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, 0.5 + (p.getX(i) / J.mat.r) * 0.5 * (p.getZ(i) > 0 ? 1 : 0.995), 0.5 - (p.getY(i) / J.mat.r) * 0.5);
  return g;
};

// ---------- cử động ----------
const S0 = 0.765; // thân quy về cỡ khối Roblox: đơn vị gốc cao 5,3 → mèo cao 4 đơn vị robo (1,33 m)
const M2U = 3 / S0; // mét của dữ liệu → đơn vị gốc
const NGOI = 2.1; // từ gốc chân tới chỗ chạm ghế (đơn vị gốc)
const TAY = 37; // tay dữ liệu dang chữ A bấy nhiêu độ; tư thế 0 của Actor là buông thẳng
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0);
const quat = (x = 0, y = 0, z = 0) => new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z));
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const MO_MAT: Partial<Record<Face, number>> = { happy: 0.66, laugh: 0.4, smile: 0.82, surprised: 1.02, shock: 1.08, stern: 0.6, sleep: 0 };

export type NhanVatProps = {
  id: string; // tên trong kho, viết thẳng dạng chuỗi: id="meo_vo_si"
  at: [number, number] | [number, number, number]; // Blender (x, y[, z])
  t: number; // thời gian của shot (bắt buộc: thở, chớp mắt, đuôi, vải)
  rotz?: number; // độ, 0 = nhìn về -Y
  scale?: number; // 1 = cỡ thật của nhân vật
  sit?: number; // chiều cao mặt ghế nếu ngồi suốt shot
  act?: Act[]; // y như Actor
  pose?: Pose;
  face?: Face; // happy / laugh / smile / surprised / shock / stern / sleep: độ mở mắt, tai
  look?: [number, number]; // liếc mắt: [ngang, dọc] độ, dương = sang trái nhân vật / lên
  mouth?: number; // ép miệng mở 0..3 (bỏ trống = theo act talk)
  idle?: boolean;
  seed?: number;
  name?: string;
  handR?: ReactNode; // đạo cụ trong tay (gốc = lòng bàn tay, -Y = hướng ngón tay), đơn vị robo
  handL?: ReactNode;
};

/** Nhân vật dựng riêng trong kho. Ví dụ: <NhanVat id="meo_vo_si" t={t} at={[0, 0]} act={[{ do: "walk", from: 1, to: 3, path: [[-3, 0], [0, 0]], face: 0 }]} />. */
export const NhanVat = (q: NhanVatProps) => {
  const K = kho();
  const g = K.goi[q.id];
  if (!g && K.xong) throw new Error(`kho không có nhân vật "${q.id}"; đã nạp: ${Object.keys(K.goi).join(", ") || "(không có)"}. Viết thẳng id="…" trong shot, xem mục Custom characters của API3D.md`);
  if (!g && !(window as unknown as { __roboFilm?: unknown }).__roboFilm) throw new Error('NhanVat chỉ dùng được với renderer "film"');
  const rig = useMemo(() => (g ? dung(g) : null), [g]);
  if (!g || !rig) return null;
  const sc = q.scale ?? 1, s = S0 * sc, seed = q.seed ?? (q.id.length * 1.37) % 7;
  // ngồi suốt shot: chân co ra trước như Actor (act standUp vẫn tự duỗi ra)
  const tuThe: Pose = q.sit === undefined ? q.pose ?? {} : { legL: [R(-80), 0, R(5)], legR: [R(-80), 0, R(-5)], armL: [R(-34), 0, 0], armR: [R(-34), 0, 0], ...(q.pose ?? {}) };
  const dungDay = (q.act ?? []).some((a) => a.do === "standUp");
  const dien = (t: number) => perform(t, {
    at: [q.at[0], q.at[1], q.at[2] ?? 0], rotz: q.rotz ?? 0, pose: dungDay ? q.pose ?? {} : tuThe, acts: q.act ?? [], idle: q.idle !== false, seed, sitting: q.sit !== undefined, scale: s, sit: q.sit, seatDrop: NGOI,
  });
  const p = dien(q.t), sau = dien(q.t + 0.05), truoc = dien(q.t - 0.05), tre = dien(q.t - 0.1);
  const chay = (q.act ?? []).some((a) => a.do === "run" && q.t > a.from && q.t < a.to);
  const buoc = (q.act ?? []).some((a) => (a.do === "walk" || a.do === "run" || a.do === "tiptoe") && q.t > a.from - 0.02 && q.t < a.to + 0.15);
  const y0 = cuDong(rig, g, q, p, truoc, sau, tre, buoc, chay, seed);
  const z = q.sit === undefined ? p.at[2] : q.sit - NGOI * s + p.at[2];
  const lift = (buoc ? 0 : p.lift) + (p.seated ? 0 : y0 * M2U);
  const dau = p.pose.head ?? [0, 0, 0], than = p.pose.torso ?? [0, 0, 0];
  return (
    <group position={B(p.at[0], p.at[1], z)} rotation={[0, R(p.rotz), 0]} scale={s} userData={{ robo: { kind: "actor", name: q.name ?? q.id, sit: p.seated, lift: p.lift, talk: p.talking } }}>
      <group position={[0, lift, 0]} scale={[1 / Math.sqrt(p.squash), p.squash, 1 / Math.sqrt(p.squash)]}>
        <primitive object={rig.goc} scale={M2U} />
        {/* hộp vô hình cho bước kiểm bố cục, chồng hình */}
        <group userData={{ filmProxy: true }}>
          <mesh position={[0, 3, 0]}><boxGeometry args={[1.15, 1.9, 0.8]} /><meshBasicMaterial /></mesh>
          <mesh position={[0, 1.2, 0]}><boxGeometry args={[1.3, 2.4, 0.7]} /><meshBasicMaterial /></mesh>
          <group position={[0, 4, 0]} rotation={[dau[0] + than[0], dau[1] + than[1], 0]}>
            <mesh position={[0, 0.72, 0.05]}><boxGeometry args={[0.96, 1.0, 0.86]} /><meshBasicMaterial /></mesh>
          </group>
        </group>
      </group>
      {q.handR && createPortal(q.handR, rig.tay.R)}
      {q.handL && createPortal(q.handL, rig.tay.L)}
    </group>
  );
};

type Rig = { goc: THREE.Group; x: Record<string, THREE.Bone>; tay: { L: THREE.Group; R: THREE.Group }; mat0: THREE.Quaternion[] };
const dung = (g: Goi): Rig => {
  const J = g.khung, goc = new THREE.Group(), x: Record<string, THREE.Bone> = {};
  const bones = J.xuong.map(([n, cha, p]) => {
    const b = new THREE.Bone();
    b.name = n;
    const c = cha < 0 ? [0, 0, 0] : J.xuong[cha][2];
    b.position.set(p[0] - c[0], p[1] - c[1], p[2] - c[2]);
    b.userData.goc = b.position.clone();
    return (x[n] = b);
  });
  J.xuong.forEach(([, cha], i) => (cha < 0 ? goc : bones[cha]).add(bones[i]));
  const sk = new THREE.Skeleton(bones, J.xuong.map(([, , p]) => new THREE.Matrix4().makeTranslation(-p[0], -p[1], -p[2])));
  const hop = new THREE.Box3(new THREE.Vector3(-0.42, 0, -0.4), new THREE.Vector3(0.42, 1.35, 0.4)), cau = hop.getBoundingSphere(new THREE.Sphere());
  for (const p of g.phan) {
    const m = new THREE.SkinnedMesh(p.geo, p.mat);
    m.skeleton = sk;
    m.bindMode = THREE.DetachedBindMode;
    m.castShadow = p.cast;
    m.frustumCulled = false;
    m.boundingBox = hop.clone(); // không để three tính khối bao qua từng đỉnh (hơn một triệu đỉnh mỗi khung)
    m.boundingSphere = cau.clone();
    m.raycast = () => {}; // bước kiểm bắn tia vào các hộp vô hình
    goc.add(m);
  }
  const mat0: THREE.Quaternion[] = [];
  (["L", "R"] as const).forEach((h, i) => {
    const m = new THREE.Mesh(g.mat.geo, g.mat.mat), f = new THREE.Vector3(...J.mat.huong);
    f.x *= i ? -1 : 1;
    m.quaternion.setFromRotationMatrix(new THREE.Matrix4().lookAt(f, new THREE.Vector3(), Y));
    m.raycast = () => {};
    x[`mat${h}`].add(m);
    mat0.push(m.quaternion.clone());
  });
  const tay = (h: "L" | "R") => {
    const o = new THREE.Group(), k = h === "L" ? 1 : -1;
    o.quaternion.copy(quat(0, 0, R(TAY) * k));
    o.position.set(0.028 * k, -0.062, -0.012);
    o.scale.setScalar(1 / 3);
    x[`tay${h}`].add(o);
    return o;
  };
  return { goc, x, tay: { L: tay("L"), R: tay("R") }, mat0 };
};

const V3z: V3 = [0, 0, 0];
/** Đặt mọi xương theo diễn xuất p. Trả độ nâng (m) để bàn chân thấp nhất chạm đúng mặt sàn. */
const cuDong = (r: Rig, g: Goi, q: NhanVatProps, p: ReturnType<typeof perform>, truoc: ReturnType<typeof perform>, sau: ReturnType<typeof perform>, tre: ReturnType<typeof perform>, buoc: boolean, chay: boolean, seed: number): number => {
  const { x } = r, t = q.t, P = p.pose, than = P.torso ?? V3z, dau = P.head ?? V3z;
  const chan = (o: typeof p, h: "L" | "R") => (h === "L" ? o.pose.legL : o.pose.legR) ?? V3z;
  const xoay = Math.atan2(Math.sin(R(sau.rotz - truoc.rotz)), Math.cos(R(sau.rotz - truoc.rotz))) / 0.1; // rad/s
  const nhanh = Math.hypot(sau.at[0] - truoc.at[0], sau.at[1] - truoc.at[1]) / 0.1; // đơn vị robo mỗi giây
  const di = clamp(nhanh / 3), song = (hz: number, ph = 0) => Math.sin(2 * Math.PI * hz * t + ph + seed);
  const ngoi = p.seated ? 1 : 0;
  // thân, đầu
  x.hong.quaternion.copy(quat(0, buoc ? -0.6 * (than[1] ?? 0) : 0, buoc ? 0.05 * (chan(p, "L")[0] - chan(p, "R")[0]) : 0));
  x.bung.quaternion.copy(quat(than[0] * 0.45, than[1] * 0.4, than[2] * 0.45));
  x.nguc.quaternion.copy(quat(than[0] * 0.55, than[1] * 0.6 + (buoc ? 0.6 * than[1] : 0), than[2] * 0.55));
  const tho = song(0.32);
  x.nguc.scale.set(1 + 0.006 * tho, 1 + 0.004 * tho, 1 + 0.012 * tho);
  x.co.quaternion.copy(quat(dau[0] * 0.35, dau[1] * 0.3, dau[2] * 0.35));
  x.dau.quaternion.copy(quat(dau[0] * 0.65, dau[1] * 0.7, dau[2] * 0.65));
  x.ham.quaternion.copy(quat(R([0, 3.5, 6.5, 9.5][Math.round(q.mouth ?? p.mouth)] ?? 0)));
  // mắt, mí, tai
  const face = q.face ?? "smile", mo = (MO_MAT[face] ?? 1) * (p.lid ?? (p.blink ? 0 : 1)), mi = g.khung.mat.mi;
  const liec = q.look ?? [(p.gaze ?? 0) * 14, 0];
  (["L", "R"] as const).forEach((h, i) => {
    const k = i ? -1 : 1, S = new THREE.Vector3(mi.S[0] * k, mi.S[1], mi.S[2]);
    x[`mi${h}`].quaternion.setFromAxisAngle(S, k * mi.mo * (1 - clamp(mo, 0, 1.1)));
    x[`mat${h}`].quaternion.copy(quat(-R(liec[1]), R(clamp(liec[0], -22, 22)), 0));
    const n = Math.floor(t / 2.7 + rnd(seed + i) * 2), d = t / 2.7 + rnd(seed + i) * 2 - n - 0.5 * rnd(n + i * 7.3 + seed); // tai giật nhẹ, thưa
    const giat = d > 0 && d < 0.12 ? Math.sin((d / 0.12) * Math.PI * 2) * 0.16 * (rnd(n * 3.1 + i) > 0.45 ? 1 : 0) : 0;
    const cup = face === "stern" ? 0.16 : face === "shock" ? 0.3 : 0;
    x[`tai${h}`].quaternion.copy(quat(-cup + giat, k * (cup * 1.2 + giat), -k * (cup * 0.6 + 0.02 * song(0.21, i))));
  });
  // tay
  (["L", "R"] as const).forEach((h, i) => {
    const k = i ? -1 : 1, a = (h === "L" ? P.armL : P.armR) ?? V3z, ov = h === "L" ? p.elbowL : p.elbowR;
    const ha = quat(0, 0, -R(TAY - 9) * k * clamp(1 - Math.abs(a[2]) / 1.2));
    // tay giơ cao quá đầu thì ngả bớt ra ngoài: đầu mèo to, tay thẳng đứng sẽ lẹm vào tai
    const dang = a[2] - Math.sign(a[2]) * R(34) * clamp((Math.abs(a[2]) - R(60)) / R(70));
    x[`bap${h}`].quaternion.copy(quat(a[0] - 0.02, a[1], dang).multiply(ha));
    const tuNhien = R(14) + (buoc ? clamp(-a[0], -0.1, 0.7) * 0.7 + R(chay ? 62 : 10) * di : 0) + (!buoc && a[0] < -0.2 ? clamp(-a[0] * 0.35, 0, 0.6) : 0);
    const gap = ov ? tuNhien * (1 - ov.w) + ov.elbow * ov.w : tuNhien;
    x[`cang_tay${h}`].quaternion.setFromAxisAngle(X.clone().applyQuaternion(quat(0, 0, R(TAY) * k)), -gap);
    x[`tay${h}`].quaternion.setFromAxisAngle(X.clone().applyQuaternion(quat(0, 0, R(TAY) * k)), -0.08 - 0.1 * di * Math.sin(a[0]));
  });
  // chân: gối gập khi chân đang đưa tới trước, bàn chân giữ song song mặt sàn, gót nhấc khi chân ở sau
  const goi: Record<string, number> = {};
  (["L", "R"] as const).forEach((h) => {
    const c = chan(p, h), dc = (chan(sau, h)[0] - chan(truoc, h)[0]) / 0.1, f = buoc ? 0.82 : 1;
    const g_ = p.seated ? clamp(-c[0], 0, 1.5) * 0.98 : clamp((buoc ? -dc * 0.2 : 0) + (buoc ? 0.1 : 0) + (!buoc ? clamp(-c[0] - 0.1, 0, 1.2) : 0), 0, 1.35);
    goi[h] = g_;
    x[`dui${h}`].quaternion.copy(quat(c[0] * f - (buoc && !p.seated ? g_ * 0.42 : 0), c[1], c[2]));
    x[`cang${h}`].quaternion.copy(quat(g_));
    const nghieng = c[0] * f - (buoc && !p.seated ? g_ * 0.42 : 0) + g_;
    x[`chan${h}`].quaternion.copy(quat(-nghieng * (buoc ? clamp(1 - Math.max(0, c[0]) * 0.55 - g_ * 0.35, 0.2, 1) : 1), 0, -c[2]));
  });
  // đuôi: sóng chạy dọc, mạnh hơn khi đi; ngồi thì vểnh sang bên
  for (let i = 0; i < 8; i++) {
    const w = 0.25 + i / 8, lac = 0.085 * w * (Math.sin(t * 1.5 - i * 0.62 + seed) + di * 1.3 * Math.sin(t * 5.2 - i * 0.7)) - 0.05 * clamp(xoay, -4, 4) * w;
    x[`duoi${i}`].quaternion.copy(quat(0.03 * w * Math.sin(t * 1.1 - i * 0.5) + (i < 2 ? 0.18 * ngoi - 0.05 * di : 0), lac + (i < 3 ? 0.24 * ngoi : 0), 0));
  }
  // vạt áo: bị đùi đẩy ra, trễ nhịp một chút, phấp phới khi đi
  const NV = 10;
  for (let i = 0; i < NV; i++) {
    const a = (2 * Math.PI * i) / NV, co = Math.cos(a), si = Math.sin(a), mL = clamp(0.5 + si * 1.4);
    const th = (chan(p, "L")[0] * mL + chan(p, "R")[0] * (1 - mL)) * 0.55 + (chan(tre, "L")[0] * mL + chan(tre, "R")[0] * (1 - mL)) * 0.45;
    const day = p.seated ? Math.max(0, -th * co * 0.86) : Math.max(0, -th * co - 0.06) * 0.72;
    const bay = 0.07 * di * (1 - co) + di * 0.05 * Math.sin(t * 9.4 + i * 1.7) + 0.012 * song(0.37, i);
    const truc = new THREE.Vector3(-co, 0, si);
    x[`vay${i}`].quaternion.setFromAxisAngle(truc, day + bay * 0.6);
    x[`vay${i}b`].quaternion.setFromAxisAngle(truc, p.seated ? -Math.max(0, day - 0.5) * 0.55 : -day * 0.35 + bay + di * 0.05 * Math.sin(t * 9.4 + i * 1.7 - 1.1));
  }
  // khăn sau lưng, dải đỏ, tua thắt lưng
  const gio = clamp(nhanh * 0.045, 0, 0.42);
  for (let i = 0; i < 5; i++) {
    const w = i ? 1 : 0.3;
    x[`khan${i}`].quaternion.copy(quat(w * (gio * (0.55 - i * 0.07) + 0.02 * Math.sin(t * 1.3 - i * 0.8) + di * 0.07 * Math.sin(t * 6.3 - i * 0.9)) - (i ? 0 : than[0] * 0.5), 0, w * (0.018 * Math.sin(t * 0.9 - i * 0.6) + di * 0.035 * Math.sin(t * 5.1 - i) + 0.03 * clamp(xoay, -4, 4))));
  }
  x.do0.quaternion.copy(quat(gio * 0.7 + 0.02 * song(0.4) + 0.95 * ngoi));
  x.do1.quaternion.copy(quat(gio * 0.5 + di * 0.08 * Math.sin(t * 6 - 1)));
  x.tua0.quaternion.copy(quat(-0.03 * song(0.5) - 0.18 * di * Math.sin(t * 8) - 0.95 * ngoi - (buoc ? 0.12 : 0), 0, 0.05 * song(0.43, 1) + di * 0.1 * Math.sin(t * 7.1)));
  x.tua1.quaternion.copy(quat(0.05 * song(0.5, -0.9) + 0.6 * ngoi, 0, 0.05 * song(0.43, 0.2)));
  if (p.seated) return 0;
  // chân nào thấp nhất thì chạm sàn
  r.goc.updateMatrixWorld(true);
  const inv = r.goc.matrixWorld.clone().invert(), v = new THREE.Vector3();
  let thap = Infinity;
  for (const h of ["L", "R"])
    for (const [y, z] of [[-0.108, 0.088], [-0.108, -0.045]]) thap = Math.min(thap, v.set(0, y, z).applyMatrix4(x[`chan${h}`].matrixWorld).applyMatrix4(inv).y);
  return 0.004 - thap;
};
