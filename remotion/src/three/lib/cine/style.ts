// Phong cách chung của series "cine" (story.json "renderer": "cine"): bảng màu, gió, nhiễu, quy ước độ sáng phát quang.
// character.tsx / fx.tsx dựng trên file này — giữ API gọn, mọi thứ tất định theo t (không đồng hồ thật, không random).
// Toạ độ: hàm JS nhận Blender (x, y); hàm TSL nhận vị trí three (positionWorld) và tự đổi trục.
import { float, mx_fractal_noise_float, mx_noise_float, sin, vec3 } from "three/tsl";
import { createContext, useContext } from "react";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;

/** Bảng màu series: tông ấm dịu, bão hoà vừa (AgX + grade của look "cine" đã ấm sẵn — đừng chọn màu quá gắt). */
export const CINE_PALETTE = {
  cream: "#efe4cf",
  plaster: "#e6d8c0",
  sage: "#8fa98a",
  teal: "#4f8c8a",
  terracotta: "#c4683f",
  mustard: "#d9a23a",
  berry: "#8e3b52",
  navy: "#2f3e5c",
  ink: "#24222a",
  oak: "#a8743f",
  walnut: "#6b4428",
  linen: "#d9cdb8",
  leaf: "#4f7d3a",
  sky: "#9cc3e8",
  sun: "#ffd9a8",
  lamp: "#ffc27a",
} as const;

/** Tên màu trong CINE_PALETTE. */
export type CineColor = keyof typeof CINE_PALETTE;

/** Màu hex sáng/tối hơn theo k (k > 1 sáng hơn, < 1 tối hơn; giữ sắc độ), tuỳ chọn lệch bão hoà sat (1 = giữ). */
export const shade = (hex: string, k: number, sat = 1) => {
  const n = parseInt(hex.replace("#", ""), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => v / 255);
  const y = c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722;
  const out = c.map((v) => Math.min(1, Math.max(0, (y + (v - y) * sat) * k)));
  return "#" + out.map((v) => Math.round(v * 255).toString(16).padStart(2, "0")).join("");
};

/** Chọn tất định một phần tử của list theo seed (số nguyên bất kỳ). */
export const pick = <T,>(seed: number, list: readonly T[]): T => list[Math.abs(Math.floor(hash1(seed) * list.length)) % list.length];

/** Băm một số → 0…1 (tất định, dùng thay Math.random). */
export const hash1 = (n: number) => {
  let h = Math.imul((n | 0) ^ 0x9e3779b9, 0x85ebca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
};

// ---------------- gió ----------------
/** Gió chung của series: một hướng (Blender x, y, đã chuẩn hoá), tốc độ lan sóng gió và chu kỳ cơn gió. */
export const WIND = { dir: [0.8, 0.6] as const, speed: 1.6, wave: 0.35 };

/** Gió tại vị trí Blender (x, y) lúc t: gust 0…1 (cơn gió chung, chậm), sway −1…1 (lay nhanh, lan theo hướng gió),
 *  dir = hướng gió. Nhân sway với biên độ riêng của từng vật (lá 0.1 rad, rèm 0.2…). strength 0 = lặng. */
export const wind = (t: number, pos: readonly [number, number] = [0, 0], strength = 1) => {
  const along = pos[0] * WIND.dir[0] + pos[1] * WIND.dir[1];
  const gust = 0.5 + 0.3 * Math.sin(t * 0.9 - along * 0.12) + 0.2 * Math.sin(t * 2.3 + 1.7 - along * 0.2);
  const sway = Math.sin(along * WIND.wave * 3 - t * WIND.speed * 2) * 0.6 + Math.sin(along * 1.7 - t * 4.1 + 0.6) * 0.4;
  return { gust: gust * strength, sway: sway * gust * strength, dir: WIND.dir };
};

/** Bản TSL của wind().sway: tNode = uniform thời gian, p = vị trí three (vd positionWorld). Cùng công thức với JS. */
export const windNode = (tNode: N, p: N, strength: N = 1) => {
  const along = p.x.mul(WIND.dir[0]).sub(p.z.mul(WIND.dir[1])); // three (x, −z) = Blender (x, y)
  const gust = float(0.5).add(sin(tNode.mul(0.9).sub(along.mul(0.12))).mul(0.3)).add(sin(tNode.mul(2.3).add(1.7).sub(along.mul(0.2))).mul(0.2));
  const sway = sin(along.mul(WIND.wave * 3).sub(tNode.mul(WIND.speed * 2))).mul(0.6).add(sin(along.mul(1.7).sub(tNode.mul(4.1)).add(0.6)).mul(0.4));
  return sway.mul(gust).mul(strength);
};

/** Bản TSL của wind().gust (0…1). */
export const windGustNode = (tNode: N, p: N) => {
  const along = p.x.mul(WIND.dir[0]).sub(p.z.mul(WIND.dir[1]));
  return float(0.5).add(sin(tNode.mul(0.9).sub(along.mul(0.12))).mul(0.3)).add(sin(tNode.mul(2.3).add(1.7).sub(along.mul(0.2))).mul(0.2));
};

// ---------------- nhiễu ----------------
/** Tỉ lệ nhiễu chung: 1 chu kỳ ≈ NOISE_SCALE đơn vị Blender cho "vân lớn"; chi tiết nhỏ dùng bội số của nó. */
export const NOISE_SCALE = 1.2;

const lat = (x: number, y: number, z: number) => hash1((x * 73856093) ^ (y * 19349663) ^ (z * 83492791));
const sm = (x: number) => x * x * (3 - 2 * x);

/** Nhiễu giá trị 3D (JS) → 0…1, mượt, tất định. Toạ độ đã nhân tỉ lệ (vd x / NOISE_SCALE). */
export const noise3 = (x: number, y: number, z: number) => {
  const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z);
  const u = sm(x - xi), v = sm(y - yi), w = sm(z - zi);
  const l = (a: number, b: number, k: number) => a + (b - a) * k;
  const p = (dx: number, dy: number, dz: number) => lat(xi + dx, yi + dy, zi + dz);
  return l(
    l(l(p(0, 0, 0), p(1, 0, 0), u), l(p(0, 1, 0), p(1, 1, 0), u), v),
    l(l(p(0, 0, 1), p(1, 0, 1), u), l(p(0, 1, 1), p(1, 1, 1), u), v),
    w,
  );
};

/** fbm 3D (JS) → ~0…1: oct lớp noise3, mỗi lớp tần số ×2, biên độ ×0.5. */
export const fbm3 = (x: number, y: number, z: number, oct = 4) => {
  let s = 0, a = 0.5, f = 1, n = 0;
  for (let i = 0; i < oct; i++) {
    s += noise3(x * f, y * f, z * f) * a;
    n += a;
    a *= 0.5;
    f *= 2;
  }
  return s / n;
};

/** Nhiễu TSL −1…1 ở tỉ lệ chung (p = vị trí three; freq nhân thêm tần số). */
export const noiseNode = (p: N, freq = 1) => mx_noise_float(vec3(p).mul(freq / NOISE_SCALE));

/** fbm TSL ~−1…1 ở tỉ lệ chung (oct lớp). */
export const fbmNode = (p: N, freq = 1, oct = 4) => mx_fractal_noise_float(vec3(p).mul(freq / NOISE_SCALE), oct, 2, 0.5, 1);

// ---------------- phát quang / viền ----------------
/** Quy ước emissiveIntensity (look "cine": bloom bắt đầu ~0.85 sau exposure): soft = màn hình/đèn ngủ không loá,
 *  lamp = bóng đèn có quầng nhẹ, hot = lửa/phép thuật loá rõ, spark = tia lửa nhỏ loá mạnh. */
export const GLOW = { soft: 0.8, lamp: 2.2, hot: 4.5, spark: 8 } as const;

/** Quy ước ánh sáng viền (rim) cho nhân vật: cường độ theo giờ và màu ấm/lạnh. */
export const RIM = { day: 1.2, night: 0.6, warm: "#ffe2b8", cool: "#a9c4ff" } as const;

/** Giờ trong ngày của series. */
export type CineHour = "morning" | "afternoon" | "night";

/** Nắng theo giờ: độ cao/phương (cho sunDir/SkyDome), màu, cường độ, màu & cường độ trời hắt. */
export const CINE_SUN: Record<CineHour, { elev: number; az: number; color: string; power: number; sky: string; fill: number }> = {
  morning: { elev: 24, az: -58, color: "#ffd6a0", power: 5.2, sky: "#b9d2ff", fill: 0.32 },
  afternoon: { elev: 40, az: -80, color: "#fff0dc", power: 4.6, sky: "#c4dcff", fill: 0.38 },
  night: { elev: 30, az: -70, color: "#8fa8ff", power: 0.35, sky: "#26305a", fill: 0.08 },
};

// ---------------- look (story.json "cine_look" / shot.look) ----------------
/** Look của series cine: "film" (mặc định: nắng gắt, bóng sâu, sương) hoặc "bright" (sáng sạch kiểu quảng cáo đồ chơi:
 *  fill trời + nảy sàn mạnh, nắng chỉ thành vệt dịu, không sương/tia nắng). EngineGPU đặt context; rig ánh sáng đọc. */
export type CineLook = "film" | "bright";
export const CineLookContext = createContext<CineLook>("film");
export const useCineLook = () => useContext(CineLookContext);
