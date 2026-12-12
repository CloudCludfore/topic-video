// Diễn xuất cho shot three.js: easing kiểu keyframe Blender, tư thế đặt tên sẵn, động tác (act) theo khoảng thời gian,
// chuyển động "sống" khi đứng yên (thở, đung đưa, chớp mắt). Mọi thứ là hàm thuần của t (giây tuyệt đối) — không state.
import { R, clamp01, lerp, type V3 } from "./kit";
import type { Pose } from "./Roblox";

// ---------------- easing + keyframe ----------------
export type EaseName = "linear" | "in" | "out" | "inOut" | "outBack" | "inBack" | "outElastic" | "outBounce";
export type Ease = EaseName | ((x: number) => number);

export const ease: Record<EaseName, (x: number) => number> = {
  linear: (x) => x,
  in: (x) => x * x * x,
  out: (x) => 1 - (1 - x) ** 3,
  inOut: (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2), // giống keyframe Bezier mặc định của Blender
  outBack: (x) => 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2, // vượt quá đích một chút rồi về
  inBack: (x) => 2.70158 * x * x * x - 1.70158 * x * x, // lùi lại lấy đà rồi đi
  outElastic: (x) => (x <= 0 ? 0 : x >= 1 ? 1 : 2 ** (-10 * x) * Math.sin(((x * 10 - 0.75) * 2 * Math.PI) / 3) + 1),
  outBounce: (x) => {
    const n = 7.5625, d = 2.75;
    if (x < 1 / d) return n * x * x;
    if (x < 2 / d) return n * (x -= 1.5 / d) * x + 0.75;
    if (x < 2.5 / d) return n * (x -= 2.25 / d) * x + 0.9375;
    return n * (x -= 2.625 / d) * x + 0.984375;
  },
};
const E = (e: Ease) => (typeof e === "function" ? e : ease[e]);

/** Keyframe số: keys(t, [[1.0, 0], [1.5, 2], [2.4, 2.3]]) — giữa hai key nội suy theo ease (mặc định inOut như Blender).
 *  Key có phần tử thứ 3 thì dùng ease đó cho đoạn ĐI TỚI key ấy: [[1, 0], [1.4, 1, "outBack"]]. Trước key đầu / sau key cuối: giữ nguyên. */
export function keys(t: number, k: [number, number, Ease?][], e: Ease = "inOut"): number {
  if (!k.length) return 0;
  if (t <= k[0][0]) return k[0][1];
  for (let i = 1; i < k.length; i++) {
    if (t <= k[i][0]) {
      const [t0, v0] = k[i - 1];
      const [t1, v1, ei] = k[i];
      const u = t1 > t0 ? (t - t0) / (t1 - t0) : 1;
      return lerp(v0, v1, E(ei ?? e)(u));
    }
  }
  return k[k.length - 1][1];
}

/** Keyframe véc-tơ (toạ độ, màu…): keysV(t, [[1, [0, 0, 0]], [2, [1, 2, 0]]]). */
export function keysV<T extends number[]>(t: number, k: [number, T, Ease?][], e: Ease = "inOut"): T {
  if (!k.length) return [] as unknown as T;
  return k[0][1].map((_, i) => keys(t, k.map(([tt, v, ee]) => [tt, v[i], ee] as [number, number, Ease?]), e)) as T;
}

/** Lò xo: 0 trước t0, rồi lên 1 có vượt quá và rung tắt dần (độ nảy khi vật / người đáp xuống, bật ra). */
export const spring = (t: number, t0: number, freq = 2.2, damp = 5) => {
  const d = t - t0;
  return d <= 0 ? 0 : 1 - Math.exp(-damp * d) * Math.cos(2 * Math.PI * freq * d);
};
/** Rung tắt dần quanh 0 (va chạm, rùng mình): biên độ amp lúc t0, tắt sau ~1/damp giây. */
export const wobble = (t: number, t0: number, amp = 1, freq = 6, damp = 6) => {
  const d = t - t0;
  return d < 0 ? 0 : amp * Math.exp(-damp * d) * Math.sin(2 * Math.PI * freq * d);
};
/** Trọng số vào/ra của một khoảng [a, b]: lên 1 trong inT giây đầu, về 0 trong outT giây cuối (ease inOut). */
export const fade = (t: number, a: number, b: number, inT = 0.2, outT = 0.25) =>
  ease.inOut(clamp01((t - a) / Math.max(1e-3, inT))) * (1 - ease.inOut(clamp01((t - (b - outT)) / Math.max(1e-3, outT))));

// ---------------- tư thế ----------------
const Z: V3 = [0, 0, 0];
type Joint = keyof Pose;
const JOINTS: Joint[] = ["armL", "armR", "legL", "legR", "head", "torso"];

/** Trộn hai tư thế (k = 0 → a, 1 → b). Khớp chỉ có ở b thì trộn từ 0. */
export const mixPose = (a: Pose, b: Pose, k: number): Pose => {
  if (k <= 0) return a;
  const out: Pose = { ...a };
  for (const j of JOINTS) {
    const bj = b[j];
    if (!bj) continue;
    const aj = a[j] ?? Z;
    out[j] = [lerp(aj[0], bj[0], k), lerp(aj[1], bj[1], k), lerp(aj[2], bj[2], k)];
  }
  return out;
};
/** Cộng thêm độ lệch d (k lần) vào tư thế. */
export const addPose = (a: Pose, d: Pose, k = 1): Pose => {
  const out: Pose = { ...a };
  for (const j of JOINTS) {
    const dj = d[j];
    if (!dj) continue;
    const aj = a[j] ?? Z;
    out[j] = [aj[0] + dj[0] * k, aj[1] + dj[1] * k, aj[2] + dj[2] * k];
  }
  return out;
};
/** Lật trái ↔ phải (động tác tay phải thành tay trái). */
export const mirrorPose = (p: Pose): Pose => {
  const m = (v?: V3): V3 | undefined => (v ? [v[0], -v[1], -v[2]] : undefined);
  return { armL: m(p.armR), armR: m(p.armL), legL: m(p.legR), legR: m(p.legL), head: m(p.head), torso: m(p.torso) };
};

/** Tư thế đặt tên sẵn (tay phải làm động tác chính; dùng side "L" để lật). Góc radian theo quy ước Pose. */
export const POSES = {
  stand: {},
  armsUp: { armL: [0, 0, R(155)], armR: [0, 0, R(-155)] },
  armsOut: { armL: [0, 0, R(80)], armR: [0, 0, R(-80)] },
  present: { armL: [R(-75), 0, R(-6)], armR: [R(-75), 0, R(6)] }, // chìa hai tay ra trước (đưa đồ, mời)
  point: { armR: [R(-90), 0, R(4)], head: [0, R(-6), 0] }, // chỉ thẳng ra trước
  pointUp: { armR: [R(-170), 0, R(-8)], head: [R(-14), 0, 0] },
  raiseHand: { armR: [0, 0, R(-160)] }, // giơ tay phát biểu
  shrug: { armL: [R(-25), 0, R(38)], armR: [R(-25), 0, R(-38)], head: [0, 0, R(10)] },
  facepalm: { armR: [R(-122), 0, R(32)], head: [R(16), 0, 0] },
  think: { armR: [R(-112), 0, R(30)], head: [R(-6), 0, R(9)] }, // tay chống cằm
  handsOnHead: { armL: [R(-150), 0, R(-35)], armR: [R(-150), 0, R(35)], head: [R(6), 0, 0] }, // ôm đầu
  coverEyes: { armL: [R(-128), 0, R(-34)], armR: [R(-128), 0, R(34)], head: [R(14), 0, 0] }, // che mặt / khóc
  crossArms: { armL: [R(-62), 0, R(-38)], armR: [R(-56), 0, R(38)], head: [R(-4), 0, 0] }, // khoanh tay
  sad: { armL: [R(4), 0, R(-4)], armR: [R(4), 0, R(4)], head: [R(22), 0, 0], torso: [R(8), 0, 0] }, // cúi đầu buồn
  proud: { armL: [0, 0, R(22)], armR: [0, 0, R(-22)], head: [R(-12), 0, 0], torso: [R(-5), 0, 0] }, // ưỡn ngực
  scared: { armL: [R(-70), 0, R(-20)], armR: [R(-70), 0, R(20)], torso: [R(-10), 0, 0], head: [R(-6), 0, 0] }, // co rúm, tay đỡ trước ngực
  bow: { torso: [R(35), 0, 0], head: [R(10), 0, 0], armL: [R(-8), 0, 0], armR: [R(-8), 0, 0] }, // cúi chào
} satisfies Record<string, Pose>;
export type PoseName = keyof typeof POSES;
const asPose = (p: Pose | PoseName): Pose => (typeof p === "string" ? (POSES[p] as Pose) : p);

/** Keyframe tư thế: poseKeys(t, [[1, "stand"], [1.4, "armsUp", "outBack"], [2.5, "armsUp"], [2.9, "stand"]]). */
export const poseKeys = (t: number, k: [number, Pose | PoseName, Ease?][], e: Ease = "inOut"): Pose => {
  if (!k.length) return {};
  if (t <= k[0][0]) return asPose(k[0][1]);
  for (let i = 1; i < k.length; i++) {
    if (t <= k[i][0]) {
      const [t0, p0] = k[i - 1];
      const [t1, p1, ei] = k[i];
      const u = t1 > t0 ? (t - t0) / (t1 - t0) : 1;
      return mixPose(mixPose({}, asPose(p0), 1), asPose(p1), E(ei ?? e)(u));
    }
  }
  return asPose(k[k.length - 1][1]);
};

// ---------------- động tác ----------------
/** Động tác có sẵn (from/to = giây tuyệt đối). Tay phải mặc định; side: "L" để dùng tay trái. */
type Gesture0 =
  | "wave" | "cheer" | "point" | "pointUp" | "raiseHand" | "shrug" | "facepalm" | "think" | "clap" | "nod" | "headShake"
  | "laugh" | "jolt" | "cry" | "present" | "crossArms" | "handsOnHead" | "scared" | "sad" | "proud" | "bow" | "dance" | "stomp";
/** Động tác diễn xuất v2 (có rung/thở phụ theo t, khuỷu tay + dáng bàn tay riêng, gợi ý biểu cảm cho nhân vật cine kiểu roblox):
 *  panic = hai tay ôm đầu hoảng loạn; palmFace = úp tay lên mặt; shiver = ôm người run cầm cập; jumpScare = giật nảy người
 *  rồi co rúm; slumpOnDesk = gục xuống bàn (khi ngồi); hooray = nhảy reo hai nắm tay; thinkChin = chống cằm suy nghĩ;
 *  nervousFidget = xoắn tay bồn chồn, liếc ngang. */
export type GestureV2 = "panic" | "palmFace" | "shiver" | "jumpScare" | "slumpOnDesk" | "hooray" | "thinkChin" | "nervousFidget";
export type Gesture = Gesture0 | GestureV2;
const V2: readonly string[] = ["panic", "palmFace", "shiver", "jumpScare", "slumpOnDesk", "hooray", "thinkChin", "nervousFidget"];
/** Ghi đè khuỷu tay (rad, gập ra trước) + dáng bàn tay cho một cánh tay; w = trọng số trộn của động tác. */
export type ArmOv = { elbow: number; w: number; hand?: "relax" | "open" | "point" | "fist" };
export type Act =
  | { do: "walk" | "run" | "tiptoe"; from: number; to: number; path: [number, number][]; face?: number } // đi theo path (Blender x,y; điểm đầu = chỗ đang đứng); face = rotz khi tới nơi
  | { do: "turn"; from: number; to: number; rotz: number } // xoay người tới rotz (độ)
  | { do: "jump"; from: number; to?: number; height?: number } // bật nhảy tại chỗ (height Blender, mặc định 0.8)
  | { do: "talk"; from: number; to: number; hands?: boolean } // nói: miệng mở/đóng, đầu gật nhẹ, tay vung nhẹ (hands mặc định true)
  | { do: "pose"; from: number; to: number; pose: Pose | PoseName; ease?: Ease } // giữ một tư thế (vào/ra mượt)
  | { do: Gesture; from: number; to: number; side?: "L" | "R" };

const hash = (n: number) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
const osc = (t: number, hz: number, ph = 0) => Math.sin(2 * Math.PI * hz * t + ph);

type Out = { pose: Pose; lift?: number; squash?: number; elbowL?: number; elbowR?: number; handL?: ArmOv["hand"]; handR?: ArmOv["hand"]; gaze?: number };
const D = (v: V3): V3 => [R(v[0]), R(v[1]), R(v[2])];
/** Động tác v2: tư thế đã giải ngược để bàn tay chạm đúng chỗ (đầu, mặt, cằm, bàn), cộng rung/thở phụ theo d. */
const gestureV2 = (g: GestureV2, d: number): Out => {
  const tr = (hz: number, a: number, ph = 0) => R(a) * osc(d, hz, ph);
  switch (g) {
    case "panic": {
      // ôm đầu: lắc đầu nhanh, tay run, người lắc lư, thở gấp
      const sh = tr(7.5, 2.2), sway = tr(1.6, 4);
      return {
        pose: {
          armL: [R(-140) + tr(9, 3), R(-50) + tr(8, 2, 1), R(5)], armR: [R(-140) + tr(9, 3, 2), R(50) + tr(8, 2, 3), R(-5)],
          head: [R(4) + tr(3.1, 2), R(9) * osc(d, 2.3) + sh, R(5) * osc(d, 1.6, 1)], torso: [R(-4) + tr(2.2, 2), sway * 0.6, R(3) * osc(d, 1.6)],
        },
        elbowL: R(105), elbowR: R(105), handL: "open", handR: "open", lift: 0.03 * Math.abs(osc(d, 3.2)),
      };
    }
    case "palmFace":
      return {
        pose: { armR: [R(-112) + tr(0.7, 2), R(-10), R(50)], armL: [R(-4), 0, R(6)], head: [R(14) + tr(0.5, 2), R(-8), R(-5) + tr(0.35, 3)], torso: [R(6) + tr(0.32, 1.5), 0, 0] },
        elbowR: R(18), handR: "open",
      };
    case "shiver": {
      // ôm lấy người, run bần bật (biên độ nhỏ, tần số cao) + răng va
      const s = tr(13, 1.6), s2 = tr(11, 1.4, 1);
      return {
        pose: { armL: [R(-62) + s, R(-40), R(-45)], armR: [R(-62) + s2, R(40), R(45)], head: [R(8) + s2, s, R(2) * osc(d, 9)], torso: [R(8) + s * 0.5, s2 * 0.5, s * 0.6] },
        elbowL: R(70), elbowR: R(70), handL: "fist", handR: "fist", squash: 0.97 + 0.01 * osc(d, 13),
      };
    }
    case "jumpScare": {
      // bật nảy (0–0.3 s), tay bung ra; rồi co rúm ôm đầu lùi, run
      const k = ease.outBack(clamp01(d / 0.18));
      const cower = ease.inOut(clamp01((d - 0.45) / 0.35));
      const jolt: Pose = { torso: [R(-16) * k, 0, 0], head: [R(-14) * k, 0, 0], armL: [R(-50) * k, 0, R(95) * k], armR: [R(-50) * k, 0, R(-95) * k] };
      const curl: Pose = {
        torso: [R(14) + tr(10, 1.5), 0, 0], head: [R(12) + tr(9, 2), tr(8, 2), 0],
        armL: [R(-140) + tr(10, 3), R(-50), R(5)], armR: [R(-140) + tr(10, 3, 1), R(50), R(-5)],
      };
      return {
        pose: mixPose(jolt, curl, cower), lift: 0.6 * Math.max(0, Math.sin(Math.PI * clamp01(d / 0.36))),
        squash: d < 0.36 ? 1.1 : 0.93 + 0.04 * Math.exp(-6 * (d - 0.36)) * Math.cos(16 * (d - 0.36)),
        elbowL: lerp(R(10), R(105), cower), elbowR: lerp(R(10), R(105), cower), handL: "open", handR: "open",
      };
    }
    case "slumpOnDesk": {
      // gục lên bàn: hai tay khoanh trên mặt bàn, đầu gục, thở dài chậm (vai nhô lên xuống)
      const br = osc(d, 0.28);
      return {
        pose: { torso: [R(38) + R(2.5) * br, R(2) * osc(d, 0.13), 0], head: [R(24) + R(2) * br, R(-8), R(10)], armL: [R(-65), 0, R(-55)], armR: [R(-65), 0, R(55)] },
        elbowL: R(90), elbowR: R(90), handL: "relax", handR: "relax",
      };
    }
    case "hooray": {
      // nhảy reo: hai nắm tay đấm lên trời theo nhịp, người bật nảy
      const b = Math.abs(osc(d, 1.8));
      return {
        pose: { armL: [R(-20) + tr(3.6, 8), 0, R(140) + R(18) * b], armR: [R(-20) + tr(3.6, 8, 1), 0, R(-140) - R(18) * b], head: [R(-14) + tr(3.6, 3), 0, tr(1.8, 4)], torso: [R(-6), tr(1.8, 4), 0], legL: [R(-10) * b, 0, 0], legR: [R(8) * b, 0, 0] },
        elbowL: R(35) + R(20) * b, elbowR: R(35) + R(20) * b, handL: "fist", handR: "fist", lift: 0.35 * b, squash: 1 + 0.05 * (b - 0.5),
      };
    }
    case "thinkChin":
      // chống cằm, đầu nghiêng, gõ ngón (tay hơi nhấp), mắt liếc lên
      return {
        pose: { armR: [R(-65) + tr(1.3, 2), R(10), R(55)], armL: [R(-45), R(-40), R(-40)], head: [R(-8) + tr(0.4, 2), R(10) + tr(0.25, 4), R(10)], torso: [R(4), 0, 0] },
        elbowR: R(55) + tr(1.3, 4), elbowL: R(80), handR: "fist", handL: "relax", gaze: 0.6,
      };
    case "nervousFidget": {
      // xoắn hai tay trước bụng, nhún vai, liếc trái phải
      const f = osc(d, 2.6);
      return {
        pose: { armL: [R(-60) + R(6) * f, R(-40), R(-45)], armR: [R(-60) - R(6) * f, R(40), R(45)], head: [R(6), R(14) * Math.sign(osc(d, 0.6)) * clamp01(Math.abs(osc(d, 0.6)) * 3), R(2) * f], torso: [R(3), R(3) * osc(d, 0.6), 0] },
        elbowL: R(45) + R(8) * f, elbowR: R(45) - R(8) * f, handL: "fist", handR: "fist", lift: 0.03 * Math.abs(osc(d, 1.3)),
        gaze: Math.sign(osc(d, 0.6)) * clamp01(Math.abs(osc(d, 0.6)) * 3),
      };
    }
  }
};
/** Tư thế của một động tác ở thời điểm d (giây kể từ from), trước khi trộn trọng số. */
const gesture = (g: Gesture, d: number): Out => {
  if (V2.includes(g)) return gestureV2(g as GestureV2, d);
  switch (g as Gesture0) {
    case "wave":
      return { pose: { armR: [R(-10), 0, R(-150) + R(18) * osc(d, 2.6)], head: [0, 0, R(-5)] } };
    case "cheer":
      return { pose: { armL: [0, 0, R(150) + R(12) * osc(d, 3)], armR: [0, 0, R(-150) - R(12) * osc(d, 3)], head: [R(-10), 0, 0] }, lift: 0.22 * Math.abs(osc(d, 1.5)) };
    case "clap": {
      const c = 0.5 + 0.5 * osc(d, 3.2);
      return { pose: { armL: [R(-72), 0, R(-6) - R(14) * c], armR: [R(-72), 0, R(6) + R(14) * c] } };
    }
    case "nod":
      return { pose: { head: [R(10) + R(9) * osc(d, 2.4), 0, 0] } };
    case "headShake":
      return { pose: { head: [R(4), R(22) * osc(d, 2.8), 0] } };
    case "laugh":
      return { pose: { torso: [R(-7) + R(4) * osc(d, 5), 0, 0], head: [R(-14) + R(5) * osc(d, 5), 0, 0], armL: [R(-30), 0, R(-10)], armR: [R(-30), 0, R(10)] }, lift: 0.06 * Math.abs(osc(d, 2.5)) };
    case "jolt": {
      // giật mình: bật lên, ngả ra sau, tay hất lên — có vượt quá rồi lắng
      const k = ease.outBack(clamp01(d / 0.22));
      const settle = 1 - 0.35 * clamp01((d - 0.35) / 0.5);
      return {
        pose: { torso: [R(-14) * k * settle, 0, 0], head: [R(-12) * k, 0, 0], armL: [R(-40) * k, 0, R(70) * k * settle], armR: [R(-40) * k, 0, R(-70) * k * settle] },
        lift: 0.55 * Math.max(0, Math.sin(Math.PI * clamp01(d / 0.38))),
        squash: d < 0.38 ? 1.08 : 1 - 0.1 * Math.exp(-8 * (d - 0.38)) * Math.cos(14 * (d - 0.38)),
      };
    }
    case "cry":
      return { pose: addPose(POSES.coverEyes as Pose, { torso: [R(2) * osc(d, 6), 0, 0], head: [R(3) * osc(d, 6, 1), 0, 0] }) };
    case "dance": {
      const s = osc(d, 2);
      return {
        pose: { armL: [R(-20), 0, R(70) + R(50) * s], armR: [R(-20), 0, R(-70) + R(50) * s], torso: [0, R(12) * s, R(5) * s], head: [0, R(-10) * s, R(6) * osc(d, 2, 1)], legL: [R(-14) * Math.max(0, s), 0, 0], legR: [R(14) * Math.min(0, s), 0, 0] },
        lift: 0.15 * Math.abs(osc(d, 2)),
      };
    }
    case "stomp": {
      const s = Math.max(0, osc(d, 2.2));
      return { pose: { legR: [R(-35) * s, 0, 0], armL: [0, 0, R(25)], armR: [0, 0, R(-25)], head: [R(10), 0, 0] }, squash: 1 - 0.04 * (1 - s) };
    }
    case "point":
    case "pointUp":
    case "raiseHand":
    case "shrug":
    case "facepalm":
    case "think":
    case "present":
    case "crossArms":
    case "handsOnHead":
    case "scared":
    case "sad":
    case "proud":
    case "bow":
      // giữ tư thế + "sống" nhẹ để không đứng hình
      return { pose: addPose(POSES[g as PoseName] as Pose, { head: [R(2) * osc(d, 0.7), R(2) * osc(d, 0.45), 0], armR: [R(2) * osc(d, 0.9), 0, 0] }) };
  }
};

// ---------------- đi lại ----------------
const angLerp = (a: number, b: number, k: number) => {
  const d = ((((b - a) % 360) + 540) % 360) - 180;
  return a + d * k;
};
const pathLen = (p: [number, number][]) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - p[i][0], q[1] - p[i][1]), 0);
const pathAt = (p: [number, number][], s: number): { x: number; y: number; head: number } => {
  for (let i = 1; i < p.length; i++) {
    const [x0, y0] = p[i - 1];
    const [x1, y1] = p[i];
    const L = Math.hypot(x1 - x0, y1 - y0);
    if (s <= L || i === p.length - 1) {
      const k = L > 0 ? clamp01(s / L) : 1;
      return { x: lerp(x0, x1, k), y: lerp(y0, y1, k), head: (Math.atan2(x1 - x0, -(y1 - y0)) * 180) / Math.PI };
    }
    s -= L;
  }
  return { x: p[0][0], y: p[0][1], head: 0 };
};
/** Tiến độ quãng đường: tăng tốc 18% đầu, giảm tốc 18% cuối, giữa đều (chân không trượt). */
const travel = (u: number, r = 0.18) => {
  const v = 1 / (1 - r); // vận tốc đoạn giữa (quãng = 1)
  if (u <= 0) return 0;
  if (u >= 1) return 1;
  if (u < r) return (v * u * u) / (2 * r);
  if (u > 1 - r) return 1 - (v * (1 - u) * (1 - u)) / (2 * r);
  return (v * r) / 2 + v * (u - r);
};

// ---------------- tổng hợp ----------------
export type Performance = {
  at: [number, number, number]; rotz: number; pose: Pose; lift: number; squash: number; mouth: number; blink: boolean;
  /** v2 (tuỳ chọn): ghi đè khuỷu tay/bàn tay của động tác v2 đang chạy (trái/phải theo nhân vật), hướng liếc mắt −1..1,
   *  độ mở mi 0..1 (chớp mắt mượt), động tác v2 mạnh nhất lúc này (để chọn biểu cảm). */
  elbowL?: ArmOv; elbowR?: ArmOv; gaze?: number; lid?: number; cue?: GestureV2;
};

/** Tính diễn xuất ở thời điểm t: vị trí, hướng, tư thế, nhún/nhảy, miệng, chớp mắt.
 *  scale = scale đã nhân HEIGHT (để đổi độ cao Blender sang đơn vị gốc của nhân vật). */
export const perform = (
  t: number,
  o: { at: [number, number, number]; rotz: number; pose: Pose; acts: Act[]; idle: boolean; seed: number; sitting: boolean; scale: number },
): Performance => {
  let [x, y] = o.at;
  const z = o.at[2];
  let rotz = o.rotz;
  let pose: Pose = o.pose;
  let lift = 0;
  let squash = 1;
  let mouth = 0;
  let elbowL: ArmOv | undefined, elbowR: ArmOv | undefined, gaze: number | undefined, cue: GestureV2 | undefined;
  let cueW = 0;
  let lid = 1;
  const acts = [...o.acts].sort((p, q) => p.from - q.from);

  // 1) di chuyển + xoay theo thứ tự thời gian
  for (const a of acts) {
    if (t < a.from) break;
    if (a.do === "walk" || a.do === "run" || a.do === "tiptoe") {
      if (a.path.length < 2) continue;
      const L = pathLen(a.path);
      const u = clamp01((t - a.from) / Math.max(1e-3, a.to - a.from));
      const s = L * travel(u);
      const p = pathAt(a.path, s);
      x = p.x;
      y = p.y;
      const r0 = rotz;
      rotz = angLerp(r0, p.head, ease.inOut(clamp01((t - a.from) / 0.22)));
      if (t > a.to && a.face !== undefined) rotz = angLerp(p.head, a.face, ease.inOut(clamp01((t - a.to) / 0.3)));
      if (!o.sitting) {
        const run = a.do === "run";
        const tip = a.do === "tiptoe";
        const stride = (run ? 6.2 : tip ? 2.4 : 4.2) * (o.scale / 0.92); // quãng (Blender) cho một chu kỳ 2 bước
        const ph = (2 * Math.PI * s) / stride;
        const A = R(run ? 55 : tip ? 22 : 34);
        const w = fade(t, a.from, a.to, 0.15, 0.2);
        const sw = Math.sin(ph);
        pose = mixPose(pose, {
          legL: [-A * sw, 0, 0], legR: [A * sw, 0, 0],
          armL: [A * 0.85 * sw + (run ? R(-20) : 0), 0, R(tip ? -20 : 4)], armR: [-A * 0.85 * sw + (run ? R(-20) : 0), 0, R(tip ? 20 : -4)],
          torso: [R(run ? 12 : tip ? 10 : 3), R(4) * sw, 0], head: [R(run ? -6 : 0), R(-3) * sw, 0],
        }, w);
        lift += w * (run ? 0.35 : tip ? 0.08 : 0.12) * Math.abs(Math.cos(ph));
      }
    } else if (a.do === "turn") {
      rotz = angLerp(rotz, a.rotz, ease.inOut(clamp01((t - a.from) / Math.max(1e-3, a.to - a.from))));
    }
  }

  // 2) động tác (trộn theo cửa sổ thời gian)
  for (const a of acts) {
    if (a.do === "walk" || a.do === "run" || a.do === "tiptoe" || a.do === "turn") continue;
    if (a.do === "jump") {
      const dur = (a.to ?? a.from + 0.75) - a.from;
      const H = (a.height ?? 0.8) / o.scale;
      const pre = 0.14; // nhún lấy đà
      const d = t - a.from;
      if (d > -pre && d < dur + 0.5) {
        if (d < 0) squash *= 1 - 0.16 * Math.sin((Math.PI / 2) * ((d + pre) / pre));
        else if (d < dur) {
          const u = d / dur;
          lift += H * 4 * u * (1 - u);
          squash *= 1 + 0.12 * (1 - Math.abs(2 * u - 1)) ** 0.5 * (u < 0.5 ? 1 : 0.4);
          pose = mixPose(pose, { armL: [0, 0, R(60)], armR: [0, 0, R(-60)], legL: [R(-18), 0, 0], legR: [R(12), 0, 0] }, Math.sin(Math.PI * u));
        } else squash *= 1 - 0.16 * Math.exp(-9 * (d - dur)) * Math.cos(16 * (d - dur));
      }
      continue;
    }
    if (t < a.from - 0.01 || t > a.to + 0.01) continue;
    if (a.do === "talk") {
      const w = fade(t, a.from, a.to, 0.08, 0.1);
      const n = Math.floor(t * 9);
      const v = hash(n + o.seed * 13);
      mouth = w > 0.5 ? (v < 0.22 ? 0 : v < 0.5 ? 1 : v < 0.8 ? 2 : 3) : 0;
      const d = t - a.from;
      pose = addPose(pose, { head: [R(4) * osc(d, 1.9, o.seed), R(5) * osc(d, 0.6, o.seed), R(3) * osc(d, 0.8)] }, w);
      if (a.hands !== false) pose = addPose(pose, { armR: [R(-22) + R(12) * osc(d, 1.1, o.seed), 0, R(-6) + R(5) * osc(d, 0.7)], armL: [R(-6) * osc(d, 0.9, 2), 0, 0] }, w);
      continue;
    }
    const w = fade(t, a.from, a.to, a.do === "jolt" ? 0.04 : 0.2, 0.25);
    if (a.do === "pose") {
      pose = mixPose(pose, asPose(a.pose), w);
      continue;
    }
    const ga = a as { do: Gesture; side?: "L" | "R" };
    const g = gesture(ga.do, t - a.from);
    const gp = ga.side === "L" ? mirrorPose(g.pose) : g.pose;
    pose = mixPose(pose, o.sitting ? { ...gp, legL: undefined, legR: undefined } : gp, w);
    if (g.lift) lift += g.lift * w;
    if (g.squash) squash *= lerp(1, g.squash, w);
    // v2: khuỷu tay / bàn tay / liếc mắt của động tác (lật trái↔phải theo side), động tác mạnh nhất = cue biểu cảm
    if (V2.includes(ga.do)) {
      const mir = ga.side === "L";
      const eL = mir ? g.elbowR : g.elbowL, eR = mir ? g.elbowL : g.elbowR;
      const hL = mir ? g.handR : g.handL, hR = mir ? g.handL : g.handR;
      if (eL !== undefined && w > (elbowL?.w ?? 0)) elbowL = { elbow: eL, w, hand: hL };
      if (eR !== undefined && w > (elbowR?.w ?? 0)) elbowR = { elbow: eR, w, hand: hR };
      if (g.gaze !== undefined) gaze = lerp(gaze ?? 0, mir ? -g.gaze : g.gaze, w);
      if (w > cueW) {
        cueW = w;
        cue = ga.do as GestureV2;
      }
    }
  }

  // 3) "sống" khi đứng yên: thở, đung đưa, chớp mắt (cộng thêm, rất nhỏ)
  let blink = false;
  if (o.idle) {
    const ph = o.seed * 1.7;
    const br = osc(t, 0.32, ph); // nhịp thở ~3 s
    pose = addPose(pose, {
      torso: [R(1.4) * br, R(1.2) * osc(t, 0.13, ph), R(0.8) * osc(t, 0.21, ph)],
      head: [R(2.2) * osc(t, 0.27, ph + 1), R(4) * osc(t, 0.11, ph + 2), R(1.5) * osc(t, 0.19, ph)],
      armL: [R(1.5) * osc(t, 0.32, ph + 0.5), 0, R(1.8) * (br + 1)],
      armR: [R(1.5) * osc(t, 0.32, ph + 0.9), 0, -R(1.8) * (br + 1)],
    });
    lift += 0.02 * (br + 1);
    // chớp mắt: mỗi chu kỳ 2.6–4.2 s (theo seed), nhắm 0.12 s
    const per = 2.6 + 1.6 * hash(o.seed);
    const k = Math.floor((t + hash(o.seed + 3) * per) / per);
    const tb = k * per - hash(o.seed + 3) * per + per * (0.2 + 0.6 * hash(k + o.seed * 7));
    blink = t >= tb && t < tb + 0.12;
    // độ mở mi mượt: khép 0.05 s → nhắm 0.04 s → mở 0.09 s quanh cùng nhịp chớp (blink vẫn như cũ)
    const db = t - (tb - 0.03);
    lid = db < 0 || db > 0.18 ? 1 : db < 0.05 ? 1 - db / 0.05 : db < 0.09 ? 0 : (db - 0.09) / 0.09;
  }
  return { at: [x, y, z], rotz, pose, lift, squash, mouth, blink, elbowL, elbowR, gaze, lid, cue };
};
