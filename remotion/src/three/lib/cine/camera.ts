// Ngôn ngữ máy quay cho shot three.js: helper trả sẵn Cam (dollyIn, pushInFace, overShoulder, twoShot, crane…)
// + bộ tính tư thế camera cho các trường mới của Cam (path spline, ease, lens1, roll, handheld, follow).
// Mọi thứ là hàm thuần của tiến độ u / thời gian t — không state, không random: khung nào cũng tính lại được.
// Toạ độ Blender: Z lên; góc "from" như orbit: 0 = camera ở phía -Y của nhân vật, 90 = phía +X, -90 = phía -X.
import { B, R, lerp, smooth, type V3 } from "../kit";
import { ease as EASE, type EaseName } from "../motion";
import type { BV, Cam, CamKey } from "../shot";

/** Chỗ đứng: [x, y] (trên sàn) hoặc [x, y, z] (z = chân, vd. đứng trên bục). */
export type Spot = [number, number] | [number, number, number];
/** Khung hình: "short" = dọc 9:16 (mặc định), "long" = ngang 16:9. */
export type Aspect = "short" | "long";

/** Người lớn cao ≈ 4.9 đơn vị, mắt ≈ 4.3 (Actor scale 1). Trẻ con: nhân với scale (Tun 0.8, Bi 0.65). */
export const ADULT_H = 4.9;
const EYE = 0.88; // mắt / chiều cao người

const v3 = (s: Spot): BV => [s[0], s[1], s[2] ?? 0];
const add = (a: BV, b: BV, k = 1): BV => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const sub = (a: BV, b: BV): BV => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mix3 = (a: BV, b: BV, k: number): BV => [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)];
const len3 = (a: BV) => Math.hypot(a[0], a[1], a[2]);
/** hướng ngang (Blender) theo góc from: camera nằm ở phía này của chủ thể */
const dirOf = (from: number): BV => [Math.sin(R(from)), -Math.cos(R(from)), 0];
/** vector "phải" của khung hình khi camera nhìn chủ thể từ góc from */
const rightOf = (from: number): BV => [Math.cos(R(from)), Math.sin(R(from)), 0];
const clampLens = (l: number) => Math.min(200, Math.max(12, l));
/** H/W của khung */
const hw = (aspect: Aspect = "short") => (aspect === "long" ? 9 / 16 : 16 / 9);

// ======================================================================================================
// frame(): đặt camera để chủ thể chiếm đúng phần khung, mắt trên đường 1/3 trên (rule of thirds)
// ======================================================================================================

export type FrameOpts = {
  /** phần chiều cao khung mà chủ thể chiếm (mặc định 0.6 = toàn thân thoáng; 0.9 = sát; >1 = cận, cắt bớt) */
  fill?: number;
  /** góc đứng của camera quanh chủ thể (độ, 0 = phía -Y) */
  from?: number;
  /** tiêu cự mm (mặc định 35) — bỏ qua nếu có dist */
  lens?: number;
  /** khoảng cách ngang cố định → tự tính lens */
  dist?: number;
  /** -1 = chủ thể ở đường 1/3 trái, 1 = 1/3 phải, 0 = giữa (mặc định) */
  third?: number;
  /** điểm "mắt" theo tỉ lệ chiều cao chủ thể, đặt trên đường 1/3 trên (mặc định 0.88 = mắt người) */
  eye?: number;
  /** độ cao camera (Blender z). Mặc định ngang mắt chủ thể (hơi thấp hơn chút) */
  camZ?: number;
  aspect?: Aspect;
};

/** Đặt khung: chủ thể cao size đứng ở subjectAt chiếm fill chiều cao khung (dọc 9:16), mắt trên đường 1/3 trên → { p, g, lens }. */
export function frame(subjectAt: Spot, size: number, o: FrameOpts = {}): { p: BV; g: BV; lens: number; dist: number } {
  const s = v3(subjectAt);
  const fill = o.fill ?? 0.6;
  const k = hw(o.aspect);
  const from = o.from ?? 0;
  // khung cao (đơn vị) ở khoảng cách d: frameH = 36·d/lens·(H/W)
  const want = size / fill;
  let lens = clampLens(o.lens ?? 35);
  let d = (want * lens) / (36 * k);
  if (o.dist != null) {
    d = Math.max(0.3, o.dist);
    lens = clampLens((36 * k * d) / want);
  }
  const frameH = (36 * k * d) / lens;
  const frameW = frameH / k;
  const eyeZ = s[2] + size * (o.eye ?? EYE);
  const camZ = o.camZ ?? s[2] + size * (o.eye ?? EYE) * 0.96;
  const p: BV = add([s[0], s[1], camZ], dirOf(from), d);
  // điểm nhìn ở độ sâu của chủ thể, lệch để chủ thể rơi vào đường 1/3
  const g: BV = add([s[0], s[1], eyeZ - frameH / 6], rightOf(from), (-(o.third ?? 0) * frameW) / 6);
  return { p, g, lens, dist: d };
}

// ======================================================================================================
// helper ngôn ngữ máy quay — trả Cam; muốn thêm gì thì trải ra: { ...dollyIn([0, 0]), handheld: 0.3 }
// ======================================================================================================

/** Tuỳ chọn chung cho helper một chủ thể. h = chiều cao chủ thể (mặc định người lớn 4.9; Tun 3.9, Bi 3.2). */
export type ShotOpts = Omit<FrameOpts, "fill"> & { h?: number; ease?: EaseName; handheld?: number; roll?: number };

const extra = (o: ShotOpts) => ({
  ...(o.ease ? { ease: o.ease } : {}),
  ...(o.handheld ? { handheld: o.handheld } : {}),
  ...(o.roll ? { roll: o.roll } : {}),
});
const lin = (a: ReturnType<typeof frame>, b: ReturnType<typeof frame>, o: ShotOpts, ez: EaseName = "inOut"): Cam => ({
  p0: a.p, p1: b.p, g0: a.g, g1: b.g, lens: a.lens, ...(Math.abs(b.lens - a.lens) > 1e-3 ? { lens1: b.lens } : {}),
  ease: ez, ...extra(o),
});

/** Dolly in: camera tiến dần về chủ thể (fill0 → fill1, mặc định 0.55 → 0.85), cùng một trục nhìn. */
export function dollyIn(at: Spot, o: ShotOpts & { fill0?: number; fill1?: number } = {}): Cam {
  const h = o.h ?? ADULT_H;
  return lin(frame(at, h, { ...o, fill: o.fill0 ?? 0.55 }), frame(at, h, { ...o, fill: o.fill1 ?? 0.85 }), o, o.ease ?? "inOut");
}

/** Dolly out: camera lùi dần khỏi chủ thể (fill0 → fill1, mặc định 0.85 → 0.5) — mở ra không gian xung quanh. */
export function dollyOut(at: Spot, o: ShotOpts & { fill0?: number; fill1?: number } = {}): Cam {
  const h = o.h ?? ADULT_H;
  return lin(frame(at, h, { ...o, fill: o.fill0 ?? 0.85 }), frame(at, h, { ...o, fill: o.fill1 ?? 0.5 }), o, o.ease ?? "inOut");
}

/** Truck: camera trượt ngang song song khung hình một đoạn width (mặc định 2.5; âm = sang trái), điểm nhìn trượt theo. */
export function truck(at: Spot, o: ShotOpts & { fill?: number; width?: number } = {}): Cam {
  const h = o.h ?? ADULT_H;
  const f = frame(at, h, { ...o, fill: o.fill ?? 0.6 });
  const w = o.width ?? 2.5;
  const r = rightOf(o.from ?? 0);
  return {
    p0: add(f.p, r, -w / 2), p1: add(f.p, r, w / 2),
    // điểm nhìn trượt ít hơn camera một chút: có thị sai, chủ thể trôi qua khung nhẹ nhàng
    g0: add(f.g, r, -w * 0.35), g1: add(f.g, r, w * 0.35),
    lens: f.lens, ease: o.ease ?? "inOut", ...extra(o),
  };
}

/** Pedestal: camera nâng thẳng đứng từ z0 lên z1 (mặc định thấp ngang hông → cao hơn đầu), vẫn giữ chủ thể trong khung. */
export function pedestal(at: Spot, o: ShotOpts & { fill?: number; z0?: number; z1?: number } = {}): Cam {
  const h = o.h ?? ADULT_H;
  const s = v3(at);
  const a = frame(at, h, { ...o, fill: o.fill ?? 0.6, camZ: s[2] + (o.z0 ?? h * 0.45) });
  const b = frame(at, h, { ...o, fill: o.fill ?? 0.6, camZ: s[2] + (o.z1 ?? h * 1.25) });
  return lin(a, b, o, o.ease ?? "inOut");
}

/** Lượn vòng quanh chủ thể từ góc a0 → a1 (độ, mặc định -35 → 35) ở bán kính r (mặc định theo fill 0.6), nhìn ngang mắt. */
export function orbitAround(at: Spot, o: ShotOpts & { fill?: number; a0?: number; a1?: number; r?: number; z?: number } = {}): Cam {
  const h = o.h ?? ADULT_H;
  const s = v3(at);
  const f = frame(at, h, { ...o, fill: o.fill ?? 0.6, from: 0, third: 0 });
  const r = o.r ?? f.dist;
  const z = o.z ?? f.p[2];
  return {
    p0: f.p, p1: f.p, g0: f.g, g1: f.g, lens: f.lens,
    orbit: { c: s, r, a0: o.a0 ?? -35, a1: o.a1 ?? 35, z0: z, z1: z },
    ease: o.ease ?? "inOut", ...extra(o),
  };
}

/** Đẩy vào mặt: từ trung cảnh (nửa người) tiến tới cận mặt ở độ cao đầu nhân vật — khoảnh khắc cảm xúc. */
export function pushInFace(at: Spot, o: ShotOpts & { tight?: number } = {}): Cam {
  const h = o.h ?? ADULT_H;
  const s = v3(at);
  // khung tính trên phần thân trên: đáy = hông (0.5h), đỉnh = đỉnh đầu
  const top: Spot = [s[0], s[1], s[2] + h * 0.5];
  const part = h * 0.5;
  const eye = (EYE * h - h * 0.5) / part; // mắt trong phần thân trên
  const camZ = s[2] + h * EYE * 0.97;
  const a = frame(top, part, { ...o, fill: 0.7, eye, camZ });
  let b = frame(top, part, { ...o, fill: 1.0 * (o.tight ?? 1), eye, camZ });
  // không lại gần hơn 0.6·h (≈ 2.9 với người lớn): đầu/thân khối dày, gần hơn là camera chui vào người → dùng lens dài bù
  const minD = h * 0.6;
  if (b.dist < minD) b = frame(top, part, { ...o, fill: 1.0 * (o.tight ?? 1), eye, camZ, dist: minD });
  const a2 = frame(top, part, { ...o, fill: 0.7, eye, camZ, lens: b.lens });
  return lin(a2.dist > a.dist ? a2 : a, b, o, o.ease ?? "inOut");
}

/** Qua vai (OTS): camera sau vai nhân vật a nhìn nhân vật b; b ở đường 1/3, vai/đầu a mờ ở mép khung. side 1 = vai phải a. */
export function overShoulder(a: Spot, b: Spot, o: { ha?: number; hb?: number; side?: 1 | -1; lens?: number; back?: number; push?: number; ease?: EaseName; handheld?: number } = {}): Cam {
  const A = v3(a);
  const Bp = v3(b);
  const ha = o.ha ?? ADULT_H;
  const hb = o.hb ?? ADULT_H;
  const side = o.side ?? 1;
  const ab = sub(Bp, A);
  const d = Math.max(0.5, Math.hypot(ab[0], ab[1]));
  const f: BV = [ab[0] / d, ab[1] / d, 0]; // hướng a → b
  const right: BV = [f[1], -f[0], 0]; // phải của a khi nhìn b
  // đầu/vai Actor rất to (đầu rộng ≈ 1.3·scale): camera phải lùi xa sau lưng và lệch hẳn ra ngoài vai, lens dài
  // để vai a chỉ chiếm một mép khung còn b rõ ở đường 1/3 phía kia
  const back = o.back ?? 3.2;
  const shoulderZ = A[2] + ha * 0.83;
  const p0: BV = add(add([A[0], A[1], shoulderZ + 0.1], f, -back), right, side * 1.35 * (ha / ADULT_H));
  const p1: BV = add(p0, f, o.push ?? 0.4);
  // nhìn vào mặt b, lệch về phía vai a để b rơi vào đường 1/3 phía kia
  const g: BV = add([Bp[0], Bp[1], Bp[2] + hb * 0.72], right, side * 0.25);
  return {
    p0, p1, g0: g, g1: g, lens: o.lens ?? 45, ease: o.ease ?? "inOut",
    ...(o.handheld ? { handheld: o.handheld } : {}),
  };
}

/** Hai người trong một khung (two-shot): camera vuông góc đường nối a–b, đủ rộng cho cả hai, đẩy vào chậm (push 0..1). */
export function twoShot(a: Spot, b: Spot, o: { h?: number; lens?: number; side?: 1 | -1; push?: number; camZ?: number; aspect?: Aspect; ease?: EaseName; handheld?: number } = {}): Cam {
  const A = v3(a);
  const Bp = v3(b);
  const h = o.h ?? ADULT_H;
  const k = hw(o.aspect);
  const lens = clampLens(o.lens ?? 28);
  const mid = mix3(A, Bp, 0.5);
  const ab = sub(Bp, A);
  const sep = Math.max(0.5, Math.hypot(ab[0], ab[1]));
  let n: BV = [ab[1] / sep, -ab[0] / sep, 0];
  // mặc định đứng phía -Y (phía camera thường đứng)
  const side = o.side ?? (n[1] <= 0 ? 1 : -1);
  n = [n[0] * side, n[1] * side, 0];
  // đủ rộng: (khoảng cách + 2 lề) ≤ frameW, và đủ cao: h / 0.7 ≤ frameH
  // lề: mỗi người rộng ≈ 2 (cả tay) + chừa khoảng thở hai bên
  const dW = ((sep + 4.2 * (h / ADULT_H)) * lens) / 36;
  const dH = ((h / 0.7) * lens) / (36 * k);
  const d = Math.max(dW, dH);
  const frameH = (36 * k * d) / lens;
  const camZ = o.camZ ?? mid[2] + h * 0.8;
  const g: BV = [mid[0], mid[1], mid[2] + h * EYE - frameH / 6];
  const p0 = add([mid[0], mid[1], camZ], n, d);
  const p1 = add([mid[0], mid[1], camZ], n, d * (1 - 0.18 * (o.push ?? 1)));
  return { p0, p1, g0: g, g1: g, lens, ease: o.ease ?? "inOut", ...(o.handheld ? { handheld: o.handheld } : {}) };
}

/** Toàn cảnh mở đầu: góc rộng, cao, trôi rất chậm ngang + hạ nhẹ — giới thiệu không gian (center = giữa phòng). */
export function establishing(center: Spot, o: { from?: number; dist?: number; z?: number; lens?: number; drift?: number; lookZ?: number; ease?: EaseName } = {}): Cam {
  const c = v3(center);
  const from = o.from ?? 0;
  const d = o.dist ?? 7;
  const z = o.z ?? 5.2;
  const drift = o.drift ?? 1.2;
  const r = rightOf(from);
  const base: BV = add([c[0], c[1], z], dirOf(from), d);
  const g: BV = [c[0], c[1], o.lookZ ?? c[2] + 1.8];
  return {
    p0: add(base, r, -drift / 2), p1: add(add(base, r, drift / 2), [0, 0, -0.4]),
    g0: add(g, r, -drift * 0.15), g1: add(g, r, drift * 0.15),
    lens: o.lens ?? 18, ease: o.ease ?? "inOut",
  };
}

/** Cần cẩu: bắt đầu thấp gần chủ thể, vừa nâng lên cao vừa lùi ra, cuối shot nhìn xuống (đường spline 3 nhịp). */
export function crane(at: Spot, o: { h?: number; from?: number; lens?: number; z0?: number; z1?: number; d0?: number; d1?: number; ceil?: number; reverse?: boolean; ease?: EaseName } = {}): Cam {
  const s = v3(at);
  const h = o.h ?? ADULT_H;
  const from = o.from ?? 0;
  const dir = dirOf(from);
  // ceil = trần phòng (mặc định 7.5 như Room): camera luôn thấp hơn trần 0.8 — không chui ra ngoài phòng
  const top = (o.ceil ?? 7.5) - 0.8;
  const z0 = Math.min(top, s[2] + (o.z0 ?? h * 0.55));
  const z1 = Math.min(top, s[2] + (o.z1 ?? h * 1.3));
  const d0 = o.d0 ?? 4.6;
  const d1 = o.d1 ?? 7.5;
  const at3 = (k: number, z: number): BV => add([s[0], s[1], z], dir, lerp(d0, d1, k));
  const keys: CamKey[] = [
    { at: 0, p: at3(0, z0), g: [s[0], s[1], s[2] + h * 0.75] },
    // nhịp giữa: lên nhanh hơn lùi → cung cong như cánh cần cẩu
    { at: 0.5, p: at3(0.35, lerp(z0, z1, 0.62)), g: [s[0], s[1], s[2] + h * 0.6] },
    { at: 1, p: at3(1, z1), g: [s[0], s[1], s[2] + h * 0.35] },
  ];
  const path = o.reverse ? keys.map((k) => ({ ...k, at: 1 - k.at })).reverse() : keys;
  return { path, lens: o.lens ?? 28, ease: o.ease ?? "inOut" };
}

/** Lia nhanh (whip pan): camera đứng yên ở p, giữ nhìn `from`, quét vụt sang `to` (giữa shot), hơi vượt rồi dừng; nghiêng theo đà. */
export function whipPan(p: BV, from: BV, to: BV, o: { lens?: number; start?: number; dur?: number; lean?: number; handheld?: number } = {}): Cam {
  const st = o.start ?? 0.3;
  const du = o.dur ?? 0.3;
  const lean = o.lean ?? 4;
  // vượt quá đích ~6% góc quét rồi về
  const over = add(to, sub(to, from), 0.06);
  return {
    path: [
      { at: 0, p, g: from, roll: 0 },
      { at: st, p, g: from, roll: 0 },
      { at: st + du * 0.5, p, g: mix3(from, to, 0.5), roll: -lean, ease: "in" },
      { at: st + du, p, g: over, roll: lean * 0.3, ease: "out" },
      { at: Math.min(1, st + du + 0.2), p, g: to, roll: 0, ease: "inOut" },
      ...(st + du + 0.2 < 1 ? [{ at: 1, p, g: to, roll: 0 }] : []),
    ],
    lens: o.lens ?? 32,
    ease: "linear",
    ...(o.handheld ? { handheld: o.handheld } : {}),
  };
}

/** Dolly zoom (hiệu ứng Vertigo): camera lùi/tiến từ d0 → d1 trong khi lens đổi bù — chủ thể giữ nguyên cỡ, phông nền co giãn. */
export function dollyZoom(at: Spot, o: ShotOpts & { fill?: number; d0?: number; d1?: number } = {}): Cam {
  const h = o.h ?? ADULT_H;
  const a = frame(at, h, { ...o, fill: o.fill ?? 0.6, dist: o.d0 ?? 4 });
  const b = frame(at, h, { ...o, fill: o.fill ?? 0.6, dist: o.d1 ?? 11 });
  // lens tỉ lệ thuận khoảng cách: nội suy cùng tiến độ → cỡ chủ thể không đổi suốt shot
  return lin(a, b, o, o.ease ?? "inOut");
}

// ======================================================================================================
// engine: tính tư thế camera cho Cam (dùng trong CameraRig). Shot không cần gọi trực tiếp.
// ======================================================================================================

const legacyEase = (u: number) => lerp(u, smooth(u), 0.6);

/** true khi Cam dùng trường mới (path / ease / lens1 / roll / handheld / follow) — engine chỉ khi đó mới dùng camPose. */
export const isCine = (c: Cam) =>
  !!(c.path || c.ease || c.lens1 != null || c.roll || c.roll1 != null || c.handheld || c.follow);

/** Catmull-Rom hướng tâm (alpha 0.5): không vòng lố, không xoắn ở chỗ key gần nhau. */
function centripetal(p0: BV, p1: BV, p2: BV, p3: BV, s: number): BV {
  const kn = (a: BV, b: BV) => Math.max(1e-4, Math.sqrt(len3(sub(b, a))));
  const t1 = kn(p0, p1);
  const t2 = t1 + kn(p1, p2);
  const t3 = t2 + kn(p2, p3);
  const tt = lerp(t1, t2, s);
  const L = (a: BV, b: BV, ta: number, tb: number): BV => mix3(a, b, (tt - ta) / (tb - ta));
  const a1 = L(p0, p1, 0, t1);
  const a2 = L(p1, p2, t1, t2);
  const a3 = L(p2, p3, t2, t3);
  const b1 = L(a1, a2, 0, t2);
  const b2 = L(a2, a3, t1, t3);
  return L(b1, b2, t1, t2);
}

type Pose = { p: BV; g: BV; lens: number; roll: number };

function pathPose(cam: Cam, u: number): Pose {
  const ks = [...(cam.path ?? [])].sort((x, y) => x.at - y.at);
  const baseLens = cam.lens ?? 35;
  // lens / roll thiếu thì giữ giá trị key trước
  const lens: number[] = [];
  const roll: number[] = [];
  ks.forEach((k, i) => {
    lens.push(k.lens ?? (i ? lens[i - 1] : baseLens));
    roll.push(k.roll ?? (i ? roll[i - 1] : cam.roll ?? 0));
  });
  if (ks.length === 1) return { p: ks[0].p, g: ks[0].g, lens: lens[0], roll: roll[0] };
  let i = 0;
  while (i < ks.length - 2 && u > ks[i + 1].at) i++;
  const k1 = ks[i];
  const k2 = ks[i + 1];
  const span = k2.at - k1.at;
  const raw = span > 1e-6 ? Math.min(1, Math.max(0, (u - k1.at) / span)) : 1;
  const s = EASE[k2.ease ?? "linear"](raw);
  const P = (j: number, f: (k: CamKey) => BV): BV => {
    if (j < 0) return add(f(ks[0]), sub(f(ks[0]), f(ks[1]))); // điểm ảo phản chiếu ở hai đầu
    if (j >= ks.length) return add(f(ks[ks.length - 1]), sub(f(ks[ks.length - 1]), f(ks[ks.length - 2])));
    return f(ks[j]);
  };
  const fp = (k: CamKey) => k.p;
  const fg = (k: CamKey) => k.g;
  return {
    p: centripetal(P(i - 1, fp), P(i, fp), P(i + 1, fp), P(i + 2, fp), s),
    g: centripetal(P(i - 1, fg), P(i, fg), P(i + 1, fg), P(i + 2, fg), s),
    lens: lerp(lens[i], lens[i + 1], s),
    roll: lerp(roll[i], roll[i + 1], s),
  };
}

/** Lớp sóng mượt có pha cố định (giả nhiễu, tất định): biên độ ~1, chu kỳ chính ~ 1/f giây. */
const wave = (t: number, f: number, ph: number) =>
  0.55 * Math.sin(2 * Math.PI * f * t + ph) +
  0.3 * Math.sin(2 * Math.PI * f * 2.13 * t + ph * 1.7 + 1.1) +
  0.15 * Math.sin(2 * Math.PI * f * 4.71 * t + ph * 2.3 + 2.9);

/** Engine: tư thế camera (Blender) của Cam tại tiến độ u (0..1) và thời gian t. Trả thêm xoay cầm tay (radian, quanh trục camera). */
export function camPose(cam: Cam, u: number, t: number): Pose & { shake: { yaw: number; pitch: number; roll: number; off: BV } } {
  const e = cam.ease ? EASE[cam.ease](u) : legacyEase(u);
  let pose: Pose;
  if (cam.path && cam.path.length) {
    pose = pathPose(cam, e);
  } else {
    let p: BV;
    if (cam.orbit) {
      const o = cam.orbit;
      const a = R(lerp(o.a0, o.a1, e));
      p = [o.c[0] + Math.sin(a) * o.r, o.c[1] - Math.cos(a) * o.r, lerp(o.z0, o.z1, e)];
    } else {
      p = mix3(cam.p0 as BV, cam.p1 as BV, e);
    }
    // orbit nhìn tâm c nếu g0/g1 trùng nhau quanh tâm; còn lại nhìn g0 → g1 như cũ
    const g = mix3(cam.g0 as BV, cam.g1 as BV, e);
    const l0 = cam.lens ?? 35;
    const r0 = cam.roll ?? 0;
    pose = { p, g, lens: lerp(l0, cam.lens1 ?? l0, e), roll: lerp(r0, cam.roll1 ?? r0, e) };
  }
  if (cam.follow) {
    // làm mượt giải tích: trung bình có trọng số mũ của vị trí mục tiêu trong quá khứ (≈ bộ lọc trễ "lag" giây)
    const lag = Math.max(0, cam.follow.lag ?? 0.25);
    let acc: BV = [0, 0, 0];
    let wsum = 0;
    const N = lag > 0 ? 12 : 1;
    for (let i = 0; i < N; i++) {
      const tau = lag > 0 ? (i / (N - 1)) * lag * 3 : 0;
      const w = Math.exp(-tau / Math.max(lag, 1e-6));
      acc = add(acc, cam.follow.at(t - tau), w);
      wsum += w;
    }
    const target: BV = [acc[0] / wsum, acc[1] / wsum, acc[2] / wsum];
    pose = { ...pose, g: mix3(pose.g, target, Math.min(1, Math.max(0, cam.follow.mix ?? 1))) };
  }
  const amp = Math.min(1.5, Math.max(0, cam.handheld ?? 0));
  const shake = { yaw: 0, pitch: 0, roll: 0, off: [0, 0, 0] as BV };
  if (amp > 0) {
    // xoay là chính (như người cầm máy thở), biên độ góc giảm nhẹ khi lens dài để rung trên màn hình không quá tay
    const k = amp * Math.sqrt(35 / Math.max(12, pose.lens));
    shake.yaw = R(0.55) * k * wave(t, 0.31, 0.7);
    shake.pitch = R(0.45) * k * wave(t, 0.43, 2.1);
    shake.roll = R(0.35) * k * wave(t, 0.23, 4.3);
    shake.off = [0.025 * amp * wave(t, 0.19, 1.3), 0.02 * amp * wave(t, 0.27, 5.2), 0.03 * amp * wave(t, 0.37, 3.6)];
  }
  return { ...pose, shake };
}

/** Engine: Blender → three cho vị trí camera. */
export const toThree = (v: BV): V3 => B(v[0], v[1], v[2]);
