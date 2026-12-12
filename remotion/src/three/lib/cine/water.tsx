// Mặt nước điện ảnh cho look "cine" (WebGPU): phản chiếu phẳng (TSL reflector, render lại mỗi khung → không trạng thái),
// khúc xạ đáy qua viewportSharedTexture, hấp thụ theo độ sâu (Beer–Lambert), fresnel Schlick, sóng Gerstner chỉ-pháp-tuyến
// (một bộ sóng dùng chung cho pháp tuyến, loá nắng và bọt), vân nhỏ lọc theo kích thước điểm ảnh, vòng gợn (dây câu),
// bọt ven bờ theo độ sâu. Đáy (mặt đất hồ) đọc cùng hàm độ sâu cineWaterDepth → bọt/hấp thụ khớp bờ thật.
// Giới hạn (đã biết): mặt nước phẳng (không dịch đỉnh); khúc xạ màn hình có thể lấy nhầm vật đứng trước mặt nước (giới
// hạn độ lệch nhỏ + mờ dần sát mép khung); độ sâu là hàm giải tích của bờ, không đọc depth buffer.
// Ý tưởng theo skill threejs-water-optics; code tự viết. Toạ độ Blender (x phải, y sâu, z lên).
import { useMemo } from "react";
import * as THREE from "three/webgpu";
import {
  abs, atan, clamp, color, cos, exp, float, fwidth, length, max, mix, mx_noise_float, mx_worley_noise_vec2, normalize,
  positionLocal, positionWorld, cameraPosition, pow, reflect as tslReflect, reflector, screenUV, sin, smoothstep, uniform, vec2, vec3, viewportSharedTexture,
} from "three/tsl";
import { B } from "../kit";
import { WIND } from "./style";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;
const noRaycast = () => {};

/** Hình hồ: ellipse (bán trục size/2) hoặc rect; bank = bề rộng dốc bờ (đáy từ 0 xuống depth); wobble = méo bờ 0…0.15. */
export type CineWaterShape = { at: readonly [number, number, number]; size: readonly [number, number]; shape?: "ellipse" | "rect"; depth?: number; bank?: number; wobble?: number };

const wob = (a: number, w: number) => 1 + w * (0.55 * Math.sin(3 * a + 1.3) + 0.3 * Math.sin(5 * a + 0.4) + 0.15 * Math.sin(9 * a + 2.2));

/** Khoảng cách (Blender) từ điểm (x, y) vào trong bờ (âm = ngoài bờ) — cùng công thức với shader. */
export const cineShoreDist = (s: CineWaterShape, x: number, y: number) => {
  const dx = x - s.at[0], dy = y - s.at[1];
  const hx = s.size[0] / 2, hy = s.size[1] / 2;
  if (s.shape === "rect") return Math.min(hx - Math.abs(dx), hy - Math.abs(dy));
  const a = Math.atan2(dy, dx);
  const r = Math.hypot(dx / hx, dy / hy) / wob(a, s.wobble ?? 0.06);
  return (1 - r) * Math.min(hx, hy);
};
/** Độ sâu nước (Blender, ≥ 0) tại (x, y): 0 ở bờ, xuống depth theo dốc bank (smoothstep). Đáy = at[2] − độ sâu. */
export const cineWaterDepth = (s: CineWaterShape, x: number, y: number) => {
  const e = cineShoreDist(s, x, y);
  if (e <= 0) return 0;
  const k = Math.min(1, e / (s.bank ?? 4));
  return (s.depth ?? 3) * k * k * (3 - 2 * k);
};
const shoreDistNode = (s: CineWaterShape, bx: N, by: N) => {
  const dx = bx.sub(s.at[0]), dy = by.sub(s.at[1]);
  const hx = s.size[0] / 2, hy = s.size[1] / 2;
  if (s.shape === "rect") return float(hx).sub(abs(dx)).min(float(hy).sub(abs(dy)));
  const a = atan(dy, dx);
  const w = s.wobble ?? 0.06;
  const wb = float(1).add(sin(a.mul(3).add(1.3)).mul(0.55).add(sin(a.mul(5).add(0.4)).mul(0.3)).add(sin(a.mul(9).add(2.2)).mul(0.15)).mul(w));
  const r = length(vec2(dx.div(hx), dy.div(hy))).div(wb);
  return float(1).sub(r).mul(Math.min(hx, hy));
};
const depthNode = (s: CineWaterShape, bx: N, by: N) => smoothstep(0, s.bank ?? 4, shoreDistNode(s, bx, by)).mul(s.depth ?? 3);

/** Vân sáng caustics trên đáy (TSL, 0…~1.5): hai lớp lưới Worley (biên tế bào = vệt hội tụ) trôi theo t. tU = uniform t,
 *  bx/by = toạ độ Blender của điểm đáy, scale = mật độ (1 ≈ ô 1.2 đơn vị). Nhân vào màu đáy (để vẫn tắt trong bóng). */
export const causticsNode = (tU: N, bx: N, by: N, scale = 1) => {
  // không vòng lặp (Worley 3D biên dịch rất chậm trên D3D/FXC): hai lớp méo miền bằng sin → mạng vệt sáng cong trôi
  const p: N = vec2(bx, by).mul(1.6 * scale);
  const w1: N = p.add(vec2(sin(p.y.mul(1.1).add(tU.mul(0.9))), sin(p.x.mul(1.3).sub(tU.mul(0.7)))).mul(0.65));
  const w2: N = w1.add(vec2(sin(w1.y.mul(2.1).sub(tU.mul(1.1))), sin(w1.x.mul(1.9).add(tU.mul(1.3)))).mul(0.35));
  const l1: N = pow(float(1).sub(abs(sin(w2.x.add(w2.y.mul(0.45))))), 7);
  const l2: N = pow(float(1).sub(abs(sin(w2.y.sub(w2.x.mul(0.55)).add(1.7)))), 7);
  const l3: N = pow(float(1).sub(abs(sin(w2.x.mul(0.7).sub(w2.y.mul(0.8)).add(4.1)))), 9);
  return l1.mul(0.6).add(l2.mul(0.6)).add(l3.mul(0.5)).min(1.5);
};

// bộ sóng: [góc lệch so với hướng gió (rad), bước sóng (Blender), biên độ]; micro = lớp vân nhỏ (có lọc footprint)
const SWELL: [number, number, number][] = [[0.15, 11, 0.07], [-0.5, 7.3, 0.05], [0.7, 4.6, 0.03]];
const DETAIL: [number, number, number][] = [
  [-0.3, 2.3, 0.016], [0.9, 1.55, 0.011], [-1.2, 1.05, 0.008], [0.35, 0.68, 0.0055], [-0.75, 0.47, 0.0038],
  [1.4, 0.33, 0.0027], [-0.1, 0.23, 0.0018], [0.6, 0.16, 0.0012],
];
const WA = Math.atan2(WIND.dir[1], WIND.dir[0]);

/** Độ dốc mặt nước (Blender ∂z/∂x, ∂z/∂y) tại (bx, by): cùng bộ SWELL + 3 dải DETAIL lớn như CineWater (không lọc
 *  footprint) → vật liệu đáy dùng để lệch toạ độ tra cứu (khúc xạ giả, không cần sao chép framebuffer). */
export const waveSlopeNode = (tU: N, windU: N, bx: N, by: N) => {
  let sx: N = float(0), sy: N = float(0);
  const list: [number, number, number, N][] = [
    ...SWELL.map((s) => [...s, windU.mul(0.6).add(0.4)] as [number, number, number, N]),
    ...DETAIL.slice(0, 3).map((s) => [...s, windU] as [number, number, number, N]),
  ];
  for (const [da, lam, A, gn] of list) {
    const a = WA + da;
    const d = [Math.cos(a), Math.sin(a)];
    const k = (Math.PI * 2) / lam;
    const w = Math.sqrt(9.8 * k) * 0.42;
    const ph: N = bx.mul(d[0] * k).add(by.mul(d[1] * k)).sub(tU.mul(w)).add(lam * 7.1);
    const c: N = cos(ph).mul(gn.mul(A * k));
    sx = sx.add(c.mul(d[0]));
    sy = sy.add(c.mul(d[1]));
  }
  return vec2(sx, sy);
};

export type CineWaterProps = CineWaterShape & {
  t: number;
  /** màu nước nông / sâu (tán xạ trong thân nước) */
  shallow?: string;
  deep?: string;
  /** độ trong (1 = trong vừa, 2 = rất trong, 0.5 = đục) */
  clarity?: number;
  /** gió (0 = lặng như gương, 1 = gợn vừa, 2 = lăn tăn mạnh) */
  wind?: number;
  /** mức phản chiếu 0…1 */
  reflect?: number;
  /** độ phân giải ảnh phản chiếu (0.25…1, mặc định 0.5) */
  quality?: number;
  /** hướng nắng (three, chuẩn hoá) + màu: loá nắng trên sóng */
  sun?: { dir: THREE.Vector3; color: string; power?: number };
  /** vòng gợn lan ra định kỳ tại các điểm (Blender x, y) — dây câu, giọt nước */
  rings?: [number, number][];
  /** bề rộng dải bọt ven bờ theo độ sâu (Blender, 0 = không bọt) */
  foam?: number;
};

/** Mặt hồ/ao điện ảnh (chỉ look "cine"/WebGPU): phản chiếu phẳng + khúc xạ đáy + hấp thụ theo độ sâu + fresnel + sóng
 *  Gerstner theo gió + loá nắng + bọt ven bờ + vòng gợn. Đáy hồ tự dựng theo cineWaterDepth (xem CineLakeside). */
export const CineWater = (p: CineWaterProps) => {
  const { t, shallow = "#5f9a8a", deep = "#1d4652", clarity = 1, wind = 1, reflect = 1, quality = 0.5, foam = 0.35 } = p;
  const key = JSON.stringify([p.at, p.size, p.shape, p.depth, p.bank, p.wobble, shallow, deep, clarity, quality, foam, p.rings, p.sun?.color, p.sun?.power]);
  const built = useMemo(() => {
    const tU = uniform(0);
    const windU = uniform(1);
    const reflU = uniform(1);
    const sunU = uniform(new THREE.Vector3(0, 1, 0));
    const pw = positionWorld;
    const bx: N = pw.x, by: N = pw.z.negate();
    const fp: N = max(fwidth(pw.x), fwidth(pw.z)).max(1e-4); // đơn vị thế giới mỗi điểm ảnh
    // vùng gió (mắt mèo): biên độ vân nhỏ đổi theo nhiễu trôi chậm
    const patch: N = mx_noise_float(vec3(bx.mul(0.09).sub(tU.mul(0.12 * WIND.dir[0])), by.mul(0.09).sub(tU.mul(0.12 * WIND.dir[1])), float(1.7))).mul(0.5).add(0.75);
    let sx: N = float(0), sy: N = float(0), crest: N = float(0);
    const phase = (x: N, y: N, da: number, lam: number) => {
      const a = WA + da;
      const d = [Math.cos(a), Math.sin(a)];
      const k = (Math.PI * 2) / lam;
      const w = Math.sqrt(9.8 * k) * 0.42; // tần số góc (thu nhỏ cho thang cảnh)
      return { ph: x.mul(d[0] * k).add(y.mul(d[1] * k)).sub(tU.mul(w)).add(lam * 7.1), d, k };
    };
    // dịch đỉnh (vertex): cùng bộ SWELL (+ 2 dải DETAIL lớn) → độ cao A·sin(ph), lệch ngang Gerstner nhỏ; tắt dần sát bờ
    const swellGain: N = windU.mul(0.6).add(0.4);
    let vDisp: N = vec3(0);
    {
      const c3 = B(p.at[0], p.at[1], p.at[2]);
      const vx: N = positionLocal.x.add(c3[0]), vy: N = positionLocal.z.add(c3[2]).negate();
      let hz: N = float(0), ox: N = float(0), oy: N = float(0);
      const vlist: [number, number, number, N][] = [...SWELL.map((s) => [...s, swellGain] as [number, number, number, N]), ...DETAIL.slice(0, 2).map((s) => [...s, windU] as [number, number, number, N])];
      for (const [da, lam, A, gn] of vlist) {
        const { ph, d } = phase(vx, vy, da, lam);
        const a: N = gn.mul(A);
        hz = hz.add(sin(ph).mul(a));
        const q: N = cos(ph).mul(a).mul(0.6); // Gerstner: dồn ngang về đỉnh
        ox = ox.add(q.mul(d[0]));
        oy = oy.add(q.mul(d[1]));
      }
      const fade: N = smoothstep(0.05, 0.8, depthNode(p, vx, vy));
      vDisp = vec3(ox.mul(fade), hz.mul(fade), oy.mul(fade).negate());
    }
    const band = (list: [number, number, number][], gain: N, filt: boolean) => {
      for (const [da, lam, A] of list) {
        const { ph, d, k } = phase(bx, by, da, lam);
        let amp: N = gain.mul(A * k); // biên độ độ dốc
        if (filt) amp = amp.mul(smoothstep(3, 8, fp.reciprocal().mul(lam))); // bỏ dải nhỏ hơn ~4 điểm ảnh
        const c = cos(ph).mul(amp);
        sx = sx.add(c.mul(d[0]));
        sy = sy.add(c.mul(d[1]));
        crest = crest.add(sin(ph).mul(amp));
      }
    };
    band(SWELL, windU.mul(0.6).add(0.4), false);
    band(DETAIL, windU.mul(patch), true);
    // vòng gợn: gói sóng xuyên tâm lan ra, chu kỳ 1.6 s (lệch pha theo chỉ số)
    (p.rings ?? []).forEach(([rx, ry], i) => {
      const dx = bx.sub(rx), dy = by.sub(ry);
      const r = length(vec2(dx, dy)).max(1e-3);
      for (let j = 0; j < 2; j++) {
        const age = tU.add(i * 0.53 + j * 0.8).div(1.6).fract().mul(1.6);
        const front = age.mul(0.9).add(0.05);
        const env = exp(r.sub(front).div(0.12).pow(2).negate()).mul(float(1).sub(age.div(1.6)).pow(1.5));
        const g = cos(r.sub(front).mul(34)).mul(env).mul(0.55);
        sx = sx.add(g.mul(dx.div(r)));
        sy = sy.add(g.mul(dy.div(r)));
      }
    });
    // pháp tuyến: Blender (−∂x, −∂y, 1) → three (−∂x, 1, +∂y)
    const n: N = normalize(vec3(sx.negate(), 1, sy));
    const V: N = normalize(cameraPosition.sub(pw));
    const cosV: N = clamp(V.dot(n), 0, 1);
    const fres: N = float(0.02).add(float(0.98).mul(pow(float(1).sub(cosV), 5)));
    // phản chiếu phẳng (render mỗi khung): lệch uv theo pháp tuyến, giảm theo khoảng cách để ở xa không vỡ
    // quality = 0 → không reflector (màu trời giả theo góc), rẻ hơn hẳn
    const refl = quality > 0 ? reflector({ resolutionScale: quality, bounces: false, samples: 1 }) : null;
    refl?.target.rotateX(-Math.PI / 2);
    const dist: N = length(cameraPosition.sub(pw));
    const distort: N = float(0.9).div(dist.add(4));
    if (refl) refl.uvNode = (refl.uvNode as N).add(vec2(n.x, n.z).mul(distort));
    const reflCol: N = refl ? vec3(refl.rgb) : mix(color("#d8dccf"), color("#8fb2d8"), clamp(tslReflect(V.negate(), n).y.mul(2.5), 0, 1));
    // độ sâu tại điểm (giải tích) → khúc xạ + hấp thụ
    const dep: N = depthNode(p, bx, by);
    // (viewportSharedTexture bỏ: sao chép framebuffer MSAA trong pass MRT làm render treo nhiều phút → nhìn xuyên = blend alpha)
    const vy: N = abs(V.y).max(0.12);
    const path: N = dep.mul(float(1).add(float(1).div(vy))); // nắng xuống + nhìn lên (đơn vị Blender)
    const absorb = vec3(0.42, 0.16, 0.11).div(clarity);
    const T: N = exp(absorb.mul(path).negate());
    const scat: N = mix(color(shallow), color(deep), float(1).sub(exp(dep.mul(-0.45)))).mul(0.55);

    // loá nắng: phản xạ nắng theo pháp tuyến sóng (nhọn + quầng), mạnh ở chỗ vân nhỏ (lấp lánh)
    const Rv: N = tslReflect(V.negate(), n);
    const s: N = clamp(Rv.dot(sunU), 0, 1);
    const sunC = new THREE.Color(p.sun?.color ?? "#ffe4b8").multiplyScalar(p.sun?.power ?? 1);
    const glint: N = vec3(sunC.r, sunC.g, sunC.b).mul(pow(s, 1400).mul(60).add(pow(s, 90).mul(0.5))).mul(reflU);
    // bọt ven bờ: dải độ sâu nông, vỡ theo nhiễu trôi + đỉnh sóng (cùng bộ sóng)
    const fN: N = mx_noise_float(vec3(bx.mul(1.8), by.mul(1.8), tU.mul(0.35))).mul(0.5).add(0.5);
    const lap: N = sin(dep.mul(28).sub(tU.mul(2.2)).add(fN.mul(3))).mul(0.5).add(0.5);
    const foamM: N = foam > 0 ? smoothstep(foam, 0, dep).mul(smoothstep(0.35, 0.75, fN.mul(0.7).add(lap.mul(0.5)).add(crest.mul(0.4)))) : float(0);
    const kr: N = fres.mul(reflU);
    // đáy nhìn xuyên qua bằng blend alpha (không sao chép framebuffer): phần đáy còn lại = T·(1−kr)·(1−bọt)
    // → alpha = 1 − độ truyền trung bình; màu nguồn = phần mặt nước tự phát / alpha (blend thường: src·a + dst·(1−a))

    const Tm: N = T.x.add(T.y).add(T.z).div(3);
    const fo: N = foamM.mul(0.85);
    const through: N = Tm.mul(float(1).sub(kr)).mul(float(1).sub(fo));
    const surf: N = scat.mul(vec3(1).sub(T)).mul(float(1).sub(kr)).add(reflCol.mul(kr)).add(glint);
    const own: N = mix(surf, vec3(sunC.r, sunC.g, sunC.b).mul(0.75).add(0.12), fo);
    // màu đáy nhuộm theo T (tỉ lệ kênh so với trung bình) — gộp vào phần tự phát để giữ sắc xanh của nước sâu
    const alpha: N = float(1).sub(through).clamp(0.02, 1);
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: true });
    m.colorNode = own.div(alpha);
    m.opacityNode = alpha;
    m.positionNode = positionLocal.add(vDisp);
    const hx = p.size[0] / 2, hy = p.size[1] / 2;
    // lưới dày (đỉnh trong lòng hồ) để dịch đỉnh có tác dụng; CircleGeometry chỉ là quạt tâm–viền
    const g = (p.shape === "rect" ? new THREE.PlaneGeometry(p.size[0] * 1.06, p.size[1] * 1.06, 160, 120) : new THREE.RingGeometry(0.0005, 1, 192, 140).scale(hx * 1.25, hy * 1.25, 1)).rotateX(-Math.PI / 2);
    const mesh = new THREE.Mesh(g, m);
    mesh.position.set(...B(p.at[0], p.at[1], p.at[2]));
    mesh.raycast = noRaycast;
    mesh.renderOrder = 1;
    const target = refl?.target ?? new THREE.Object3D();
    target.position.copy(mesh.position);
    return { mesh, target, tU, windU, reflU, sunU };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  built.tU.value = t;
  built.windU.value = wind;
  built.reflU.value = reflect;
  if (p.sun) built.sunU.value.copy(p.sun.dir).normalize();
  return (
    <>
      <primitive object={built.mesh} />
      <primitive object={built.target} />
    </>
  );
};
