// Bộ dựng khối dùng chung cho cảnh three.js (bài thử): hộp bo cạnh, texture vẽ bằng canvas, PRNG cố định.
// Mọi thứ phải tất định: không Math.random, không đồng hồ — Remotion chụp từng khung độc lập.
import { useMemo } from "react";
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

export const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
export const smooth = (x: number) => {
  const t = clamp01(x);
  return t * t * (3 - 2 * t);
};
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const R = (deg: number) => (deg * Math.PI) / 180;
