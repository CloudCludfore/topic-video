// Bộ dựng khối dùng chung cho cảnh three.js (bài thử): hộp bo cạnh, texture vẽ bằng canvas, PRNG cố định.
// Mọi thứ phải tất định: không Math.random, không đồng hồ — Remotion chụp từng khung độc lập.
import { createContext, useContext, useMemo } from "react";
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

export type V3 = [number, number, number];

/** PRNG có seed (mulberry32): cùng seed thì cùng kết quả ở mọi khung. */
export const rng = (seed: number) => () => {
  seed |= 0;
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const geoCache = new Map<string, THREE.BufferGeometry>();
const roundedBox = (w: number, h: number, d: number, r: number) => {
  const key = `${w}|${h}|${d}|${r}`;
  let g = geoCache.get(key);
  if (!g) {
    const rr = Math.min(r, w / 2 - 1e-3, h / 2 - 1e-3, d / 2 - 1e-3);
    g = rr > 0.005 ? new RoundedBoxGeometry(w, h, d, 3, rr) : new THREE.BoxGeometry(w, h, d);
    geoCache.set(key, g);
  }
  return g;
};

/** true khi shot đang render bằng engine WebGPU (EngineGPU bọc cảnh trong Provider). Bộ cảnh dùng để thêm chi tiết
 *  chỉ WebGPU (nắng qua cửa sổ…) mà không đổi hình của project WebGL cũ. */
export const GpuContext = createContext(false);
export const useGpu = () => useContext(GpuContext);
/** true khi shot đang render bằng renderer "film" (host đặt window.__roboFilm trước khi dựng cảnh). */
export const isFilm = () => "__roboFilm" in window;

/** Loại bề mặt: engine WebGPU gắn vật liệu thủ tục theo loại (vân, độ nhám thay đổi); WebGL bỏ qua.
 *  plaster = tường vữa, ceiling = trần, wood = sàn gỗ (có texture ván), tile = gạch men, fabric = vải bọc (sofa, đệm),
 *  rug = thảm, woodgrain = đồ gỗ (bàn, ghế, cửa), metal = kim loại sơn. */
export type Surface = "plaster" | "ceiling" | "wood" | "tile" | "fabric" | "rug" | "woodgrain" | "metal";

const surfCache = new Map<string, THREE.MeshStandardMaterial>();
/** Vật liệu theo loại bề mặt (dùng chung theo màu). Trên WebGL trông như plastic(color, rough). */
export const surface = (kind: Surface, color: string, rough = 0.5, metal = 0) => {
  const key = `${kind}|${color}|${rough}|${metal}`;
  let m = surfCache.get(key);
  if (!m) {
    m = new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal });
    m.userData.surface = kind;
    surfCache.set(key, m);
  }
  return m;
};

const matCache = new Map<string, THREE.MeshStandardMaterial>();
/** Nhựa Roblox: màu phẳng, hơi bóng. Dùng chung vật liệu theo màu để nhẹ. */
export const plastic = (color: string, rough = 0.5, metal = 0) => {
  const key = `${color}|${rough}|${metal}`;
  let m = matCache.get(key);
  if (!m) {
    m = new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal });
    matCache.set(key, m);
  }
  return m;
};

type BoxProps = {
  size: V3;
  pos?: V3;
  rot?: V3;
  color?: string;
  mat?: THREE.Material;
  r?: number;
  shadow?: boolean;
};

/** Hộp bo cạnh (giống bevel trong Blender) — viên gạch cơ bản của phong cách Roblox. */
export const Box = ({ size, pos = [0, 0, 0], rot = [0, 0, 0], color = "#cccccc", mat, r = 0.06, shadow = true }: BoxProps) => (
  <mesh
    geometry={roundedBox(size[0], size[1], size[2], r)}
    material={mat ?? plastic(color)}
    position={pos}
    rotation={rot}
    castShadow={shadow}
    receiveShadow
  />
);

/** Texture vẽ bằng canvas 2D, tạo một lần (useMemo). */
export const useCanvasTexture = (w: number, h: number, draw: (c: CanvasRenderingContext2D) => void, repeat?: [number, number]) =>
  useMemo(() => {
    const cv = document.createElement("canvas");
    cv.width = w;
    cv.height = h;
    draw(cv.getContext("2d")!);
    const t = new THREE.CanvasTexture(cv);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    if (repeat) {
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.repeat.set(repeat[0], repeat[1]);
    }
    return t;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

/** Đổi toạ độ Blender (Z lên, -Y về phía camera) sang three.js (Y lên, +Z về phía camera). */
export const B = (x: number, y: number, z: number): V3 => [x, z, -y];

type TextOpts = {
  w?: number;
  h?: number;
  bg?: string;
  color?: string;
  font?: string;
  size?: number;
  stroke?: string;
  strokeW?: number;
  align?: CanvasTextAlign;
  lineH?: number;
  rotate?: number;
};
const textCache = new Map<string, THREE.CanvasTexture>();
/** Hệ số thu nhỏ (≤ 1) để mọi dòng + viền chữ nằm gọn trong canvas, chừa lề 4% — chữ dài không bị cắt ở mép. */
const fitText = (c: CanvasRenderingContext2D, lines: string[], w: number, h: number, y0: number, lh: number, o: TextOpts) => {
  const edge = o.stroke ? (o.strokeW ?? 14) / 2 : 0;
  // nửa bề rộng / nửa chiều cao lớn nhất tính từ tâm canvas (gốc của chữ)
  let hx = 1;
  let hy = 1;
  lines.forEach((ln, i) => {
    const m = c.measureText(ln);
    const dy = y0 + i * lh - h / 2;
    hx = Math.max(hx, m.actualBoundingBoxLeft + edge, m.actualBoundingBoxRight + edge);
    hy = Math.max(hy, m.actualBoundingBoxAscent - dy + edge, m.actualBoundingBoxDescent + dy + edge);
  });
  const cs = Math.abs(Math.cos(o.rotate ?? 0));
  const sn = Math.abs(Math.sin(o.rotate ?? 0));
  const pad = 0.04 * Math.min(w, h);
  return Math.min(1, (w / 2 - pad) / (hx * cs + hy * sn), (h / 2 - pad) / (hx * sn + hy * cs));
};
/** Texture chữ (cache theo nội dung). Dùng font hệ thống "Segoe UI Black" giống phụ đề. */
export const textTexture = (lines: string[], o: TextOpts = {}) => {
  const key = JSON.stringify([lines, o]);
  const hit = textCache.get(key);
  if (hit) return hit;
  const w = o.w ?? 512;
  const h = o.h ?? 256;
  const cv = document.createElement("canvas");
  cv.width = w;
  cv.height = h;
  const c = cv.getContext("2d")!;
  if (o.bg) {
    c.fillStyle = o.bg;
    c.fillRect(0, 0, w, h);
  }
  const size = o.size ?? 90;
  c.font = o.font ?? `900 ${size}px "Segoe UI Black", "Segoe UI", Arial`;
  c.textAlign = o.align ?? "center";
  c.textBaseline = "middle";
  const lh = o.lineH ?? size * 1.15;
  const y0 = h / 2 - ((lines.length - 1) * lh) / 2;
  c.translate(w / 2, 0);
  if (o.rotate) {
    c.translate(0, h / 2);
    c.rotate(o.rotate);
    c.translate(0, -h / 2);
  }
  const k = fitText(c, lines, w, h, y0, lh, o);
  if (k < 1) {
    c.translate(0, h / 2);
    c.scale(k, k);
    c.translate(0, -h / 2);
  }
  lines.forEach((ln, i) => {
    if (o.stroke) {
      c.lineJoin = "round";
      c.strokeStyle = o.stroke;
      c.lineWidth = o.strokeW ?? 14;
      c.strokeText(ln, 0, y0 + i * lh);
    }
    c.fillStyle = o.color ?? "#1d1d22";
    c.fillText(ln, 0, y0 + i * lh);
  });
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  textCache.set(key, t);
  return t;
};

/** Mặt phẳng có chữ. basic=true: không chịu ánh sáng (biển hiệu, chữ nổi). */
export const Label = ({
  lines,
  size,
  pos = [0, 0, 0],
  rot = [0, 0, 0],
  opts,
  basic,
  scale = 1,
}: {
  lines: string[];
  size: [number, number];
  pos?: V3;
  rot?: V3;
  opts?: TextOpts;
  basic?: boolean;
  scale?: number;
}) => {
  const tex = textTexture(lines, { w: 512, h: Math.round((512 * size[1]) / size[0]), ...opts });
  return (
    <mesh position={pos} rotation={rot} scale={scale} renderOrder={2}>
      <planeGeometry args={size} />
      {basic ? (
        <meshBasicMaterial map={tex} transparent toneMapped={false} depthWrite={false} />
      ) : (
        <meshStandardMaterial map={tex} transparent roughness={0.7} polygonOffset polygonOffsetFactor={-2} />
      )}
    </mesh>
  );
};

export const clamp01 =(x: number) => Math.min(1, Math.max(0, x));
export const smooth = (x: number) => {
  const t = clamp01(x);
  return t * t * (3 - 2 * t);
};
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const R = (deg: number) => (deg * Math.PI) / 180;
