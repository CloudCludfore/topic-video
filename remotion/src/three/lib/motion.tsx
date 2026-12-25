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
export type GestureV2 = "panic" | "palmFace" | "shiver" | "jumpScare" | "slumpOnDesk" | "hooray" | "thinkChin" | "nervousFidget" | ActionGesture;
/** Động tác HÀNH ĐỘNG (chồng được lên run/walk: chân vẫn chạy, thân và tay diễn): stumble = vấp chúi người, hai tay quờ giữ thăng bằng;
 *  flail = quay tay loạn xạ, ngả ra sau (trượt chân, bị xoay); dodge = né nghiêng hẳn sang một bên; duck = thụp xuống ôm đầu; lookBack = ngoái lại
 *  sau vai (khi chạy trốn); reach = nhào tới với tay chộp; shakeFist = giơ nắm đấm dứ dứ đòi nợ; shove = đẩy mạnh hai tay; kick = co chân đạp
 *  thẳng; dizzy = chóng mặt lảo đảo; fallDown = ngã ngồi bệt xuống đất. side "L" để đổi bên. */
export type ActionGesture = "stumble" | "flail" | "dodge" | "duck" | "lookBack" | "reach" | "shakeFist" | "shove" | "kick" | "dizzy" | "fallDown";
export type Gesture = Gesture0 | GestureV2;
const V2: readonly string[] = ["panic", "palmFace", "shiver", "jumpScare", "slumpOnDesk", "hooray", "thinkChin", "nervousFidget",
  "stumble", "flail", "dodge", "duck", "lookBack", "reach", "shakeFist", "shove", "kick", "dizzy", "fallDown"];
/** Ghi đè khuỷu tay (rad, gập ra trước) + dáng bàn tay cho một cánh tay; w = trọng số trộn của động tác. */
export type ArmOv = { elbow: number; w: number; hand?: "relax" | "open" | "point" | "fist" };
/** Đi / chạy / rón rén theo path (Blender x,y; điểm đầu = chỗ đang đứng); face = rotz khi tới nơi.
 *  avoid: danh sách vật cản (vd. CINE_LIVING.solids) → tự đi vòng quanh, cách mép ≥ pad (mặc định 0.8); góc cua được bo. */
export type WalkAct = { do: "walk" | "run" | "tiptoe"; from: number; to: number; path: [number, number][]; face?: number; avoid?: Obstacle[]; pad?: number };
/** Ngồi xuống: đứng quay lưng về chỗ ngồi, cách mép ghế ~back (mặc định 0.6), lùi lại rồi hạ người xuống mặt ghế cao seat
 *  (z Blender, vd. CINE_LIVING.seatZ) trong [from, to] (~0.8 s). Sau đó giữ tư thế ngồi. Không truyền prop sit. */
export type SitDownAct = { do: "sitDown"; from: number; to: number; seat: number; back?: number };
/** Đứng dậy: từ tư thế ngồi (prop sit, hoặc sau sitDown) chống người đứng lên và bước ra trước back (mặc định 0.6). */
export type StandUpAct = { do: "standUp"; from: number; to: number; back?: number };
export type Act =
  | WalkAct
  | SitDownAct
  | StandUpAct
  | { do: "turn"; from: number; to: number; rotz: number } // xoay người tới rotz (độ)
  | { do: "jump"; from: number; to?: number; height?: number } // bật nhảy tại chỗ (height Blender, mặc định 0.8)
  | { do: "leap"; from: number; to?: number; height?: number } // nhảy vượt chướng ngại KHI ĐANG CHẠY (đặt chồng lên một act run): xoạc chân, tay dang, đáp đất nhún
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
    case "stumble": {
      // chúi tới rồi gượng lại: tay quờ hai bên lệch nhịp
      const k = Math.exp(-2.2 * d), w = 2 * Math.PI * 2.4 * d;
      return {
        pose: { torso: [R(12 + 30 * k), R(10) * Math.sin(w), R(12) * Math.sin(w * 0.6) * k], head: [R(-18 * k), 0, R(6) * Math.sin(w)], armL: [R(-60 + 50 * Math.sin(w)), 0, R(70)], armR: [R(-60 - 50 * Math.sin(w)), 0, R(-70)] },
        elbowL: R(20), elbowR: R(20), handL: "open", handR: "open", lift: -0.12 * k,
      };
    }
    case "flail": {
      const w = 2 * Math.PI * 2.8 * d;
      return {
        pose: { torso: [R(-16) + tr(1.7, 6), tr(1.4, 8), tr(1.9, 8)], head: [R(-10), tr(2.1, 10), tr(1.6, 6)], armL: [R(-90) + R(80) * Math.sin(w), 0, R(60) + R(30) * Math.cos(w)], armR: [R(-90) - R(80) * Math.sin(w), 0, R(-60) + R(30) * Math.cos(w)] },
        elbowL: R(15), elbowR: R(15), handL: "open", handR: "open",
      };
    }
    case "dodge":
      return {
        pose: { torso: [R(8), R(14), R(-26)], head: [0, R(-10), R(12)], armL: [R(-30), 0, R(105)], armR: [R(-75), 0, R(-30)], legL: [0, 0, R(26)] },
        elbowL: R(25), elbowR: R(80), handL: "open", handR: "open", lift: -0.1 + 0.3 * Math.max(0, Math.sin(Math.PI * clamp01(d / 0.3))), gaze: 0.7,
      };
    case "duck":
      return {
        pose: { torso: [R(34) + tr(7, 1), 0, 0], head: [R(18) + tr(6, 2), 0, 0], armL: [R(-150), R(-45), R(5)], armR: [R(-150), R(45), R(-5)] },
        elbowL: R(105), elbowR: R(105), handL: "open", handR: "open", squash: 0.8,
      };
    case "lookBack":
      return { pose: { torso: [R(10), R(-42), 0], head: [R(-4), R(-66) + tr(1.2, 4), R(-4)], armL: [R(-45) + tr(2.6, 25), 0, R(12)] }, elbowL: R(70), handL: "fist", gaze: -0.8 };
    case "reach": {
      const s = tr(3.2, 5);
      return {
        pose: { torso: [R(24), R(16), 0], head: [R(-16), R(-10), 0], armR: [R(-104) + s, 0, R(4)], armL: [R(25), 0, R(28)] },
        elbowR: R(4), elbowL: R(35), handR: "open", handL: "open",
      };
    }
    case "shakeFist":
      return {
        pose: { armR: [R(-128) + tr(3.4, 16), 0, R(-10)], armL: [R(8), 0, R(24)], torso: [R(8), tr(1.7, 5), 0], head: [R(-4) + tr(3.4, 4), 0, 0] },
        elbowR: R(62) + tr(3.4, 22), elbowL: R(75), handR: "fist", handL: "fist",
      };
    case "shove": {
      const k = d < 0.16 ? -0.35 * (d / 0.16) : ease.outBack(clamp01((d - 0.16) / 0.18)); // co lại rồi bung ra
      return { pose: { armL: [R(-80), 0, R(-6)], armR: [R(-80), 0, R(6)], torso: [R(20) * k, 0, 0], head: [R(-8) * k, 0, 0] }, elbowL: R(80 * (1 - Math.max(0, k))), elbowR: R(80 * (1 - Math.max(0, k))), handL: "open", handR: "open" };
    }
    case "kick": {
      // co gối lấy đà 0.18 s, đạp thẳng, giữ, thu chân
      const k = d < 0.18 ? 0.45 * ease.inOut(d / 0.18) : 0.45 + 0.55 * ease.outBack(clamp01((d - 0.18) / 0.12));
      return { pose: { legR: [R(-92) * k, 0, 0], torso: [R(-22) * k, 0, 0], head: [R(10) * k, 0, 0], armL: [R(-30), 0, R(62) * k], armR: [R(20), 0, R(-62) * k] }, elbowL: R(30), elbowR: R(30), handL: "fist", handR: "fist" };
    }
    case "dizzy": {
      const w = 2 * Math.PI * 1.1 * d;
      return { pose: { torso: [R(8) * Math.sin(w), 0, R(10) * Math.cos(w)], head: [R(10) + R(12) * Math.cos(w), 0, R(16) * Math.sin(w)], armL: [R(-20) + tr(0.8, 14), 0, R(38)], armR: [R(-20) - tr(0.8, 14), 0, R(-38)] }, elbowL: R(25), elbowR: R(25), handL: "open", handR: "open" };
    }
    case "fallDown": {
      // chân hất lên, ngồi bệt; nảy nhẹ một cái
      const k = ease.in(clamp01(d / 0.28)), b = d > 0.28 ? 0.35 * Math.exp(-7 * (d - 0.28)) * Math.abs(Math.sin(11 * (d - 0.28))) : 0;
      return {
        pose: { legL: [R(-84) - R(25) * b, 0, R(9)], legR: [R(-84) - R(25) * b, 0, R(-9)], torso: [R(-14) + R(10) * b, 0, 0], head: [R(6), tr(1.1, 5), 0], armL: [R(28), 0, R(32)], armR: [R(28), 0, R(-32)] },
        elbowL: R(12), elbowR: R(12), handL: "open", handR: "open", lift: -1.86 * k + b,
      };
    }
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

// ---------------- tránh vật cản (đường đi tự vòng) ----------------
/** Vật cản trên sàn (Blender x, y): hộp chữ nhật {box: [x0, y0, x1, y1]} hoặc tròn {at: [x, y], r}. */
export type Obstacle = { box: [number, number, number, number] } | { at: [number, number]; r: number };
type P2 = [number, number];
const EPS = 1e-3;
const inflate = (o: Obstacle, pad: number): Obstacle =>
  "box" in o ? { box: [o.box[0] - pad, o.box[1] - pad, o.box[2] + pad, o.box[3] + pad] } : { at: o.at, r: o.r + pad };
const inside = (o: Obstacle, p: P2, eps = EPS) =>
  "box" in o
    ? p[0] > o.box[0] + eps && p[0] < o.box[2] - eps && p[1] > o.box[1] + eps && p[1] < o.box[3] - eps
    : Math.hypot(p[0] - o.at[0], p[1] - o.at[1]) < o.r - eps;
/** Đoạn a→b có đi xuyên vào trong vật cản (đã nới) không — đi sát mép thì không tính. */
const crosses = (o: Obstacle, a: P2, b: P2) => {
  if ("box" in o) {
    const [x0, y0, x1, y1] = [o.box[0] + EPS, o.box[1] + EPS, o.box[2] - EPS, o.box[3] - EPS];
    let t0 = 0, t1 = 1;
    const d = [b[0] - a[0], b[1] - a[1]];
    for (const [k, lo, hi] of [[0, x0, x1], [1, y0, y1]] as [number, number, number][]) {
      if (Math.abs(d[k]) < 1e-9) {
        if (a[k] <= lo || a[k] >= hi) return false;
        continue;
      }
      let u0 = (lo - a[k]) / d[k], u1 = (hi - a[k]) / d[k];
      if (u0 > u1) [u0, u1] = [u1, u0];
      t0 = Math.max(t0, u0);
      t1 = Math.min(t1, u1);
      if (t0 >= t1) return false;
    }
    return true;
  }
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const L2 = dx * dx + dy * dy;
  const u = L2 > 0 ? clamp01(((o.at[0] - a[0]) * dx + (o.at[1] - a[1]) * dy) / L2) : 0;
  return Math.hypot(a[0] + dx * u - o.at[0], a[1] + dy * u - o.at[1]) < o.r - EPS;
};
const corners = (o: Obstacle): P2[] => {
  const e = 0.02;
  if ("box" in o) {
    const [x0, y0, x1, y1] = o.box;
    return [[x0 - e, y0 - e], [x1 + e, y0 - e], [x1 + e, y1 + e], [x0 - e, y1 + e]];
  }
  const R8 = (o.r + e) / Math.cos(Math.PI / 8); // bát giác ngoại tiếp
  return Array.from({ length: 8 }, (_, i) => [o.at[0] + R8 * Math.cos((i * Math.PI) / 4), o.at[1] + R8 * Math.sin((i * Math.PI) / 4)] as P2);
};
const ROUTES = new Map<string, P2[]>();
/** Đường đi ngắn nhất từ a tới b vòng quanh vật cản (cách mép ≥ pad). Vật cản đang chứa a hoặc b (vd. đứng sát sofa để
 *  ngồi) được bỏ qua. Không có đường thì trả [a, b]. Ví dụ: path: route([4, -2], [-1.9, 5.4], CINE_LIVING.solids). */
export const route = (a: P2, b: P2, avoid: Obstacle[] = [], pad = 0.8): P2[] => {
  const key = JSON.stringify([a, b, avoid, pad]);
  const hit = ROUTES.get(key);
  if (hit) return hit;
  const obs = avoid.map((o) => inflate(o, pad)).filter((o) => !inside(o, a) && !inside(o, b));
  const free = (p: P2, q: P2) => !obs.some((o) => crosses(o, p, q));
  let out: P2[] = [a, b];
  if (!free(a, b)) {
    const nodes: P2[] = [a, b, ...obs.flatMap(corners).filter((p) => !obs.some((o) => inside(o, p)))];
    const n = nodes.length;
    const dist = new Array(n).fill(Infinity);
    const prev = new Array(n).fill(-1);
    const done = new Array(n).fill(false);
    dist[0] = 0;
    for (let it = 0; it < n; it++) {
      let i = -1;
      for (let k = 0; k < n; k++) if (!done[k] && (i < 0 || dist[k] < dist[i])) i = k;
      if (i < 0 || dist[i] === Infinity || i === 1) break;
      done[i] = true;
      for (let k = 0; k < n; k++) {
        if (done[k]) continue;
        const dd = dist[i] + Math.hypot(nodes[k][0] - nodes[i][0], nodes[k][1] - nodes[i][1]);
        if (dd < dist[k] && free(nodes[i], nodes[k])) {
          dist[k] = dd;
          prev[k] = i;
        }
      }
    }
    if (prev[1] >= 0) {
      const p: P2[] = [];
      for (let k = 1; k >= 0; k = prev[k]) p.unshift(nodes[k]);
      out = p;
    }
  }
  if (ROUTES.size > 500) ROUTES.clear();
  ROUTES.set(key, out);
  return out;
};
/** Bo góc cua của path (bán kính tối đa r) để người đi lượn, không bẻ gắt. */
const roundCorners = (p: P2[], r = 0.45): P2[] => {
  if (p.length < 3) return p;
  const out: P2[] = [p[0]];
  for (let i = 1; i < p.length - 1; i++) {
    const [a, b, c] = [p[i - 1], p[i], p[i + 1]];
    const la = Math.hypot(b[0] - a[0], b[1] - a[1]), lc = Math.hypot(c[0] - b[0], c[1] - b[1]);
    const k = Math.min(r, la / 2.2, lc / 2.2);
    if (k < 0.05) {
      out.push(b);
      continue;
    }
    const p0: P2 = [b[0] + ((a[0] - b[0]) * k) / la, b[1] + ((a[1] - b[1]) * k) / la];
    const p2: P2 = [b[0] + ((c[0] - b[0]) * k) / lc, b[1] + ((c[1] - b[1]) * k) / lc];
    for (let j = 0; j <= 4; j++) {
      const u = j / 4; // Bézier bậc 2 qua đỉnh góc
      out.push([(1 - u) * (1 - u) * p0[0] + 2 * u * (1 - u) * b[0] + u * u * p2[0], (1 - u) * (1 - u) * p0[1] + 2 * u * (1 - u) * b[1] + u * u * p2[1]]);
    }
  }
  out.push(p[p.length - 1]);
  return out;
};
/** Path của act đi: nếu có avoid thì nối các chặng bằng route() rồi bo góc. */
export const walkPath = (a: WalkAct): P2[] => {
  if (!a.avoid?.length || a.path.length < 2) return a.path;
  const pts: P2[] = [a.path[0]];
  for (let i = 1; i < a.path.length; i++) pts.push(...route(a.path[i - 1], a.path[i], a.avoid, a.pad ?? 0.8).slice(1));
  return roundCorners(pts);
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
/** Hướng mặt khi đi: nhìn trước look đơn vị trên path (cua mượt, không xoay giật ở góc). */
const pathHead = (p: [number, number][], s: number, L: number, look = 0.6): number => {
  const here = pathAt(p, s);
  const ahead = pathAt(p, Math.min(L, s + look));
  const dx = ahead.x - here.x, dy = ahead.y - here.y;
  return Math.hypot(dx, dy) > 0.05 ? (Math.atan2(dx, -dy) * 180) / Math.PI : here.head;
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
/** talking: đang trong một act "talk" (đã trộn vào); bước kiểm bố cục coi người đang nói là chủ thể không được che. */
/** seated: đang ở tư thế ngồi lúc t (prop sit, hoặc sau sitDown / trước standUp) — bước kiểm chồng hình bỏ qua ghế. */
export type Performance = {
  at: [number, number, number]; rotz: number; pose: Pose; lift: number; squash: number; mouth: number; blink: boolean; talking: boolean; seated: boolean;
  /** v2 (tuỳ chọn): ghi đè khuỷu tay/bàn tay của động tác v2 đang chạy (trái/phải theo nhân vật), hướng liếc mắt −1..1,
   *  độ mở mi 0..1 (chớp mắt mượt), động tác v2 mạnh nhất lúc này (để chọn biểu cảm). */
  elbowL?: ArmOv; elbowR?: ArmOv; gaze?: number; lid?: number; cue?: GestureV2;
};

/** Tính diễn xuất ở thời điểm t: vị trí, hướng, tư thế, nhún/nhảy, miệng, chớp mắt.
 *  scale = scale đã nhân HEIGHT (để đổi độ cao Blender sang đơn vị gốc của nhân vật). */
export const perform = (
  t: number,
  o: {
    at: [number, number, number]; rotz: number; pose: Pose; acts: Act[]; idle: boolean; seed: number; sitting: boolean; scale: number;
    /** chiều cao mặt ghế của prop sit (nếu có) */
    sit?: number;
    /** nhân vật ngồi: gốc đặt ở sit − seatDrop·scale (mỗi kiểu nhân vật một hằng số) */
    seatDrop?: number;
  },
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
  let talking = false;
  const acts = [...o.acts].sort((p, q) => p.from - q.from);
  // ngồi: sitW 0 = đứng, 1 = ngồi hẳn; seatH = mặt ghế; bend = cúi người lúc đang ngồi xuống / đứng lên
  const drop = o.seatDrop ?? 1.92;
  let sitW = o.sitting ? 1 : 0;
  let seatH = o.sit ?? 0;
  let bend = 0;
  const hasSitAct = acts.some((a) => a.do === "sitDown" || a.do === "standUp");

  // 1) di chuyển + xoay theo thứ tự thời gian
  for (const a of acts) {
    if (t < a.from) break;
    if (a.do === "walk" || a.do === "run" || a.do === "tiptoe") {
      const path = walkPath(a);
      if (path.length < 2) continue;
      const L = pathLen(path);
      const u = clamp01((t - a.from) / Math.max(1e-3, a.to - a.from));
      const s = L * travel(u);
      const p = pathAt(path, s);
      const head = pathHead(path, s, L);
      x = p.x;
      y = p.y;
      const r0 = rotz;
      // quay người về hướng đi: góc càng lớn quay càng lâu (0,22–0,55 s), không xoay giật
      const turn0 = Math.abs(((((pathHead(path, 0, L) - r0) % 360) + 540) % 360) - 180);
      rotz = angLerp(r0, head, ease.inOut(clamp01((t - a.from) / Math.min(0.55, Math.max(0.22, turn0 / 250)))));
      if (t > a.to && a.face !== undefined) rotz = angLerp(head, a.face, ease.inOut(clamp01((t - a.to) / 0.3)));
      if (sitW < 0.5) {
        // dồn trọng tâm: chồm tới khi bắt đầu đi, ngả nhẹ ra sau khi dừng rồi lắng lại (không đứng khựng)
        const k = u < 0.18 ? Math.sin((Math.PI * u) / 0.18) : u > 0.82 && u < 1 ? -0.7 * Math.sin((Math.PI * (u - 0.82)) / 0.18) : 0;
        const settle = t > a.to ? wobble(t, a.to, 0.5, 2.2, 5) : 0;
        const lean = R(a.do === "run" ? 9 : 6) * (k + settle);
        pose = addPose(pose, { torso: [lean, 0, 0], head: [-0.5 * lean, 0, 0] });
      }
      if (sitW < 0.5) {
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
      const u = clamp01((t - a.from) / Math.max(1e-3, a.to - a.from));
      const d = ((((a.rotz - rotz) % 360) + 540) % 360) - 180;
      // đầu quay trước thân (dẫn hướng), thân theo sau
      if (u < 1) pose = addPose(pose, { head: [0, R(Math.max(-40, Math.min(40, d * 0.4))) * Math.sin(Math.PI * Math.min(1, u * 1.6)), 0] });
      rotz = angLerp(rotz, a.rotz, ease.inOut(u));
    } else if (a.do === "sitDown" || a.do === "standUp") {
      const u = clamp01((t - a.from) / Math.max(0.2, a.to - a.from));
      const k = ease.inOut(u);
      const down = a.do === "sitDown";
      const back = a.back ?? 0.6;
      const off = (down ? -back : back) * ease.inOut(clamp01(down ? u * 1.4 : (u - 0.3) / 0.7)); // ngồi: lùi trước rồi hạ; đứng: lên rồi bước
      x += Math.sin(R(rotz)) * off;
      y += -Math.cos(R(rotz)) * off;
      if (down) seatH = a.seat;
      sitW = down ? k : 1 - k;
      bend = Math.sin(Math.PI * u);
    }
  }

  // 1b) ngồi xuống / đứng dậy: hạ/nâng người giữa mặt sàn và mặt ghế, chân gập, cúi người lấy đà
  if (hasSitAct) {
    const base = o.sitting ? (o.sit ?? seatH) - drop * o.scale : z;
    const target = lerp(z, seatH - drop * o.scale, sitW);
    lift += (target - base) / o.scale;
    if (sitW > 1e-3) {
      const zero: V3 = [0, 0, 0];
      pose = mixPose({ ...pose, legL: pose.legL ?? zero, legR: pose.legR ?? zero }, { legL: [R(-80), 0, R(4)], legR: [R(-80), 0, R(-4)] }, sitW);
    } else if (o.sitting) pose = { ...pose, legL: pose.legL ?? [0, 0, 0], legR: pose.legR ?? [0, 0, 0] }; // đã đứng dậy: bỏ chân gập mặc định
    if (bend > 0) pose = addPose(pose, { torso: [R(26) * bend, 0, 0], head: [R(-12) * bend, 0, 0], armL: [R(-30) * bend, 0, 0], armR: [R(-30) * bend, 0, 0] });
  }
  const seated = sitW >= 0.5;

  // 2) động tác (trộn theo cửa sổ thời gian)
  for (const a of acts) {
    if (a.do === "walk" || a.do === "run" || a.do === "tiptoe" || a.do === "turn" || a.do === "sitDown" || a.do === "standUp") continue;
    if (a.do === "jump" || a.do === "leap") {
      const leap = a.do === "leap";
      const dur = (a.to ?? a.from + 0.75) - a.from;
      const H = (a.height ?? 0.8) / o.scale;
      const pre = 0.14; // nhún lấy đà
      const d = t - a.from;
      if (d > -pre && d < dur + 0.5) {
        if (d < 0) squash *= 1 - 0.16 * Math.sin((Math.PI / 2) * ((d + pre) / pre));
        else if (d < dur) {
          const u = d / dur;
          lift += H * 4 * u * (1 - u);
          squash *= 1 + 0.12 * (1 - Math.abs(2 * u - 1)) ** 0.5 * (1 - 0.6 * Math.min(1, Math.max(0, (u - 0.35) / 0.3)));
          pose = leap
            ? mixPose(pose, { torso: [R(26 - 34 * u), R(8), 0], head: [R(-14 + 20 * u), 0, 0], armL: [R(-118), 0, R(34)], armR: [R(38), 0, R(-52)], legL: [R(48 - 20 * u), 0, 0], legR: [R(-86 + 34 * u), 0, 0] }, clamp01(Math.sin(Math.PI * u) * 2.2))
            : mixPose(pose, { armL: [0, 0, R(60)], armR: [0, 0, R(-60)], legL: [R(-18), 0, 0], legR: [R(12), 0, 0] }, Math.sin(Math.PI * u));
        } else squash *= 1 - 0.16 * Math.exp(-9 * (d - dur)) * Math.cos(16 * (d - dur));
      }
      continue;
    }
    if (t < a.from - 0.01 || t > a.to + 0.01) continue;
    if (a.do === "talk") {
      const w = fade(t, a.from, a.to, 0.08, 0.1);
      const n = Math.floor(t * 9);
      const v = hash(n + o.seed * 13);
      if (w > 0.5) talking = true;
      mouth = w > 0.5 ? (v < 0.22 ? 0 : v < 0.5 ? 1 : v < 0.8 ? 2 : 3) : 0;
      const d = t - a.from;
      pose = addPose(pose, { head: [R(4) * osc(d, 1.9, o.seed), R(5) * osc(d, 0.6, o.seed), R(3) * osc(d, 0.8)], torso: [R(1.5) * osc(d, 0.5, o.seed + 1), R(2.5) * osc(d, 0.3, o.seed), R(2) * osc(d, 0.35, o.seed + 2)] }, w);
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
    pose = mixPose(pose, seated ? { ...gp, legL: undefined, legR: undefined } : gp, w);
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
  return { at: [x, y, z], rotz, pose, lift, squash, mouth, blink, talking, seated, elbowL, elbowR, gaze, lid, cue };
};
