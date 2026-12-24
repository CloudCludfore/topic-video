// Đồ mặc mô phỏng vải bằng Blender (remotion/film/tools/khan.py → remotion/film/mac/<món>). Chỉ renderer "film" nạp dữ liệu này
// (EngineFilm gọi loadWear trước khung đầu tiên). Shot không dùng thẳng file này: mặc qua acc của Actor, vd. acc={{ barberCape: { on } }}.
import * as THREE from "three";
import type { Pose } from "./Roblox";

type Size = { ti_le: number; vong: number; cot: number; khung: number[]; v: Int16Array };
type PoseDeg = Record<"armL" | "armR" | "legL" | "legR", [number, number, number]>;
type Cape = { pose: PoseDeg; sizes: Size[] };
const store = () => window as unknown as { __roboCape?: Cape };

/** Nạp khăn choàng từ cổng dữ liệu của renderer film (đuôi file đổi thành "~" như mọi dữ liệu nướng). */
export const loadWear = async (url: string) => {
  if (store().__roboCape) return;
  const get = async (f: string) => {
    const r = await fetch(`${url}/raw/khan_cat_toc/${f.replaceAll(".", "~")}`);
    if (!r.ok) throw new Error(`thiếu dữ liệu khăn choàng ${f} (${r.status})`);
    return r;
  };
  const sizes = await Promise.all(["tre_em", "nguoi_lon"].map(async (n) => {
    const [j, b] = await Promise.all([get(`${n}.json`), get(`${n}.bin`)]);
    return { ...(await j.json()), v: new Int16Array(await b.arrayBuffer()) } as Size;
  }));
  store().__roboCape = { pose: (await (await get("tu_the.json")).json()) as PoseDeg, sizes };
};

const R = Math.PI / 180;
const clamp = (x: number) => Math.min(1, Math.max(0, x));
/** Tư thế khi mặc khăn: tay đặt trên tay ghế, thân thẳng (khăn đã mô phỏng đúng theo tư thế này nên không chỗ nào lòi ra); đầu vẫn tự do. */
export const capePose = (pose: Pose, on: number): Pose => {
  const c = store().__roboCape;
  if (!c || on <= 0) return pose;
  const k = clamp(on / 0.2);
  const mix = (a: [number, number, number] | undefined, b: [number, number, number]) => [0, 1, 2].map((i) => (a?.[i] ?? 0) * (1 - k) + b[i] * R * k) as [number, number, number];
  return { ...pose, torso: mix(pose.torso, [0, 0, 0]), armL: mix(pose.armL, c.pose.armL), armR: mix(pose.armR, c.pose.armR), legL: mix(pose.legL, c.pose.legL), legR: mix(pose.legR, c.pose.legR) };
};

const TILE = 0.62; // một ô vân vải (đơn vị nhân vật)
let weave: THREE.CanvasTexture | null = null;
/** Vân vải dệt: sợi ngang dọc mịn + một sọc chìm mỗi ô. Màu trắng, nhân với màu khăn. */
const weaveMap = () => {
  if (weave) return weave;
  const n = 512, cv = document.createElement("canvas");
  cv.width = cv.height = n;
  const c = cv.getContext("2d")!, im = c.createImageData(n, n);
  let h = 7;
  const rnd = () => ((h = (h * 48271) % 2147483647) / 2147483647);
  const warp = Array.from({ length: n / 4 }, rnd), weft = Array.from({ length: n / 4 }, rnd);
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const i = x >> 2, j = y >> 2, up = (i + j) % 2;
      const fx = Math.sin(((x % 4) + 0.5) * Math.PI / 4), fy = Math.sin(((y % 4) + 0.5) * Math.PI / 4);
      const d = Math.min(Math.abs(x - n / 2), n - Math.abs(x - n / 2));
      let v = 0.8 + 0.1 * (up ? fx : fy) + 0.07 * (up ? warp[i] : weft[j]);
      if (d < 9) v *= 1.22;
      else if (d < 15) v *= 0.86;
      im.data.set([v, v, v, 1].map((q) => Math.min(255, Math.round(q * 255))), (y * n + x) * 4);
    }
  c.putImageData(im, 0, 0);
  weave = new THREE.CanvasTexture(cv);
  weave.wrapS = weave.wrapT = THREE.RepeatWrapping;
  weave.colorSpace = THREE.SRGBColorSpace;
  return weave;
};

const index = new Map<Size, { ix: Uint32Array; cloth: number }>();
const geos = new Map<string, THREE.BufferGeometry>();
/** Lưới khăn tại q: 0 = tấm khăn còn phẳng trên không, 1 = đã phủ yên. */
const capeGeo = (z: Size, q: number) => {
  const step = Math.round(clamp(q) * 400);
  const key = `${z.ti_le}/${step}`;
  const hit = geos.get(key);
  if (hit) return hit;
  const n = (z.vong + 1) * (z.cot + 1), m = z.khung.length;
  let t = index.get(z);
  if (!t) {
    // vải trước, viền trắng (vòng ngoài cùng + hai mép khe sau) sau: hai nhóm vật liệu trên một lưới
    const a: number[] = [], b: number[] = [];
    for (let i = 0; i < z.vong; i++)
      for (let j = 0; j < z.cot; j++) {
        const p = i * (z.cot + 1) + j;
        (i === z.vong - 1 || j === 0 || j === z.cot - 1 ? b : a).push(p, p + z.cot + 1, p + 1, p + 1, p + z.cot + 1, p + z.cot + 2);
      }
    t = { ix: new Uint32Array([...a, ...b]), cloth: a.length };
    index.set(z, t);
  }
  const f = (step / 400) * (m - 1), k = Math.min(m - 2, Math.floor(f)), w = f - k;
  const P = new Float32Array(n * 3), U = new Float32Array(n * 2);
  const A = (k + 1) * n * 3, B = (k + 2) * n * 3; // khung 0 trong file = tấm vải trải phẳng, dùng làm toạ độ vân
  for (let i = 0; i < n * 3; i++) P[i] = (z.v[A + i] * (1 - w) + z.v[B + i] * w) / 4000;
  for (let i = 0; i < n; i++) U[2 * i] = z.v[3 * i] / 4000 / TILE, U[2 * i + 1] = z.v[3 * i + 2] / 4000 / TILE;
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(P, 3));
  g.setAttribute("uv", new THREE.BufferAttribute(U, 2));
  g.setIndex(new THREE.BufferAttribute(t.ix, 1));
  g.addGroup(0, t.cloth, 0);
  g.addGroup(t.cloth, t.ix.length - t.cloth, 1);
  g.computeVertexNormals();
  geos.set(key, g);
  if (geos.size > 40) geos.delete([...geos.keys()].find((x) => !x.endsWith("/400"))!);
  return g;
};

let collar: THREE.BufferGeometry | null = null;
/** Dải khăn cổ trắng cuộn quanh cổ, hơi nhăn. */
const collarGeo = () => {
  if (collar) return collar;
  const pts = Array.from({ length: 48 }, (_, i) => {
    const a = Math.PI + (i / 48) * Math.PI * 2, c = Math.cos(a), s = Math.sin(a);
    const r = 0.82 / (Math.abs(c) ** 3.4 + Math.abs(s) ** 3.4) ** (1 / 3.4);
    return new THREE.Vector3(r * s, 4.2 + 0.02 * Math.sin(a * 5 + 1), r * c * 0.98);
  });
  collar = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, true), 192, 0.1, 14, true);
  const p = collar.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i++) {
    // dải giấy/vải cuộn: dẹt theo chiều ngang, cao lên; nếp nhăn xiên rất nhẹ theo góc quanh cổ
    const a = Math.atan2(p.getX(i), p.getZ(i)), dy = p.getY(i) - 4.2;
    p.setY(i, 4.2 + dy * (1.35 + 0.05 * Math.sin(a * 23 + dy * 14)));
  }
  collar.computeVertexNormals();
  return collar;
};

const RING = 192 * 14 * 6; // số chỉ số của dải cổ; bắt đầu và kết thúc ở gáy
const collars = new Map<number, THREE.BufferGeometry>();
/** Dải cổ quấn được w phần vòng tính từ trước ngực (0.5 = nửa trước, 1 = khép kín sau gáy). */
const collarArc = (w: number) => {
  const seg = Math.round((192 * (1 - w)) / 2);
  if (seg <= 0) return collarGeo();
  let g = collars.get(seg);
  if (!g) {
    const c = collarGeo();
    g = new THREE.BufferGeometry();
    for (const k of ["position", "normal", "uv"]) g.setAttribute(k, c.attributes[k]);
    g.setIndex(new THREE.BufferAttribute((c.index!.array as Uint32Array).slice(seg * 84, RING - seg * 84), 1));
    collars.set(seg, g);
  }
  return g;
};

/** Khăn choàng cắt tóc, vẽ trong hệ của nhân vật. on: 0 = chưa có, 0…0.3 = tung từ phía trước vào cổ, tới 1 = rơi và phủ yên. */
export const CapeMesh = ({ on, color, trim, scale }: { on: number; color: string; trim: string; scale: number }) => {
  const c = store().__roboCape;
  if (!c || on <= 0) return null;
  const z = [...c.sizes].sort((a, b) => Math.abs(a.ti_le - scale) - Math.abs(b.ti_le - scale))[0];
  const e = (1 - clamp(on / 0.3)) ** 2;
  // khe sau gáy lùa ngang vào cổ: đi ngang tầm cổ, không cắt qua mặt; dải cổ khép lại sau gáy khi khăn đã vào chỗ
  return (
    <group position={[0, -0.25 * e, 4.2 * e]}>
      <mesh geometry={capeGeo(z, (on - 0.3) / 0.7)} castShadow receiveShadow>
        <meshPhysicalMaterial attach="material-0" color={color} map={weaveMap()} roughness={0.64} clearcoat={0} side={THREE.DoubleSide} />
        <meshPhysicalMaterial attach="material-1" color={trim} roughness={0.8} clearcoat={0} side={THREE.DoubleSide} />
      </mesh>
      <mesh geometry={collarArc(0.5 + 0.5 * clamp((on - 0.28) / 0.14))} castShadow receiveShadow>
        <meshPhysicalMaterial color={trim} roughness={0.9} clearcoat={0} />
      </mesh>
    </group>
  );
};
