// Kiểm lớp diễn xuất (lib/motion.tsx) không cần trình duyệt: đường đi tránh vật, ngồi xuống / đứng dậy, quay người mượt.
//   node scripts/test_motion.mjs        (chạy từ thư mục remotion/)
import { build } from "esbuild";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const out = await build({
  stdin: {
    contents: `export * from "./src/three/lib/motion"; export { CINE_LIVING } from "./src/three/lib/cine/rooms";
               export { CINE_YARD } from "./src/three/lib/cine/yard"; export { CINE_KITCHEN, CINE_BEDROOM, CINE_CLASSROOM } from "./src/three/lib/cine/sets";`,
    resolveDir: ROOT, loader: "ts",
  },
  bundle: true, write: false, format: "esm", platform: "node", jsx: "automatic", logLevel: "silent",
});
const m = await import(`data:text/javascript;base64,${Buffer.from(out.outputFiles[0].text).toString("base64")}`);
const { route, walkPath, perform, CINE_LIVING, CINE_YARD, CINE_KITCHEN, CINE_BEDROOM, CINE_CLASSROOM } = m;

let n = 0;
const ok = (c, what) => {
  if (!c) throw new Error(what);
  n++;
};
const near = (a, b, e = 1e-6) => Math.abs(a - b) <= e;
/** khoảng cách điểm tới vật cản (âm = ở trong) */
const gap = (o, [x, y]) => {
  if (o.box) {
    const [x0, y0, x1, y1] = o.box;
    const dx = Math.max(x0 - x, 0, x - x1), dy = Math.max(y0 - y, 0, y - y1);
    return dx || dy ? Math.hypot(dx, dy) : -Math.min(x - x0, x1 - x, y - y0, y1 - y);
  }
  return Math.hypot(x - o.at[0], y - o.at[1]) - o.r;
};
const sample = (p, step = 0.05) => {
  const pts = [];
  for (let i = 1; i < p.length; i++) {
    const L = Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]);
    const k = Math.max(1, Math.ceil(L / step));
    for (let j = 0; j <= k; j++) pts.push([p[i - 1][0] + ((p[i][0] - p[i - 1][0]) * j) / k, p[i - 1][1] + ((p[i][1] - p[i - 1][1]) * j) / k]);
  }
  return pts;
};

// ---- route ----
const len = (p) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - p[i][0], q[1] - p[i][1]), 0);
const box = { box: [-1, -1, 1, 1] };
ok(route([0, -5], [0, 5], []).length === 2, "không vật cản: đi thẳng");
ok(route([-5, -5], [-5, 5], [box]).length === 2, "vật không chắn: đi thẳng");
const r1 = route([0, -5], [0, 5], [box], 0.8);
ok(r1.length > 2 && sample(r1).every((p) => gap(box, p) >= 0.79), `vòng quanh hộp, cách ≥ 0.8: ${JSON.stringify(r1)}`);
ok(len(r1) < 12, `đường vòng phải ngắn: ${len(r1).toFixed(2)}`);
const circ = { at: [0, 0], r: 1 };
ok(sample(route([0, -5], [0, 5], [circ], 0.8)).every((p) => gap(circ, p) >= 0.78), "vòng quanh vật tròn");
ok(route([0, 0.5], [0, 5], [box]).length === 2, "điểm đầu nằm trong vật (đứng sát ghế) thì bỏ qua vật đó");
ok(len(route([0, -5], [0, 5], [{ box: [-30, -1, 30, 1] }])) > 60, "tường dài: vẫn tìm đường vòng qua đầu tường");
const cage = [[-3, 3, 3, 3.2], [-3, 6.8, 3, 7], [-3, 3, -2.8, 7], [2.8, 3, 3, 7]].map((b) => ({ box: b }));
ok(route([0, -5], [0, 5], cage).length === 2, "không có đường: trả đường thẳng, không treo");

// ---- bộ dựng có solids ----
for (const [name, set] of Object.entries({ CINE_LIVING, CINE_YARD, CINE_KITCHEN, CINE_BEDROOM, CINE_CLASSROOM }))
  ok(Array.isArray(set.solids) && set.solids.length >= 3, `${name}.solids thiếu`);
const table = CINE_LIVING.solids[1];
const wp = walkPath({ do: "walk", from: 0, to: 3, path: [[4.5, 0.5], [-4.5, 5.0]], avoid: CINE_LIVING.solids });
ok(sample(wp).every((p) => CINE_LIVING.solids.every((o) => gap(o, p) >= 0.6 || gap(o, [4.5, 0.5]) < 0.8 || gap(o, [-4.5, 5.0]) < 0.8)),
  "đi chéo phòng khách không xuyên sofa / bàn trà / giá sách / chậu cây");
ok(sample(wp).every((p) => gap(table, p) >= 0.6), "đi vòng bàn trà");
const yp = walkPath({ do: "walk", from: 0, to: 4, path: [[-8, -16], [-6, 0]], avoid: CINE_YARD.solids });
ok(sample(yp).every((p) => CINE_YARD.solids.slice(1, 3).every((o) => gap(o, p) >= 0.6)), "ngoài sân đi qua cổng, không xuyên hàng rào");

// ---- perform: đi, quay mượt ----
const base = { at: [4.5, 0.5, 0], rotz: 0, pose: {}, idle: true, seed: 1, sitting: false, scale: 0.92, seatDrop: 1.57 };
let prev = null;
let maxTurn = 0;
let maxStep = 0;
const turns = [];
for (let f = 0; f <= 120; f++) {
  const pf = perform(f / 30, { ...base, acts: [{ do: "walk", from: 0.2, to: 3.5, path: [[4.5, 0.5], [-4.5, 5.0]], avoid: CINE_LIVING.solids }] });
  ok([...pf.at, pf.rotz, pf.lift].every(Number.isFinite), "perform ra NaN");
  if (prev) {
    const dT = Math.abs(((((pf.rotz - prev.rotz) % 360) + 540) % 360) - 180);
    turns.push(dT.toFixed(0));
    maxTurn = Math.max(maxTurn, dT);
    maxStep = Math.max(maxStep, Math.hypot(pf.at[0] - prev.at[0], pf.at[1] - prev.at[1]));
  }
  prev = pf;
}
if (process.env.DBG) console.log(turns.join(" "));
ok(maxTurn < 22, `quay người phải mượt (≤ 22°/khung, cả lúc bắt đầu đi), đang ${maxTurn.toFixed(1)}`);
ok(maxStep < 0.25, `không nhảy cóc vị trí: ${maxStep.toFixed(3)}`);

// ---- ngồi xuống / đứng dậy ----
const seat = 1.45;
const sd = (t) => perform(t, { ...base, at: [-1.9, 5.6, 0], rotz: 0, acts: [{ do: "sitDown", from: 1, to: 1.8, seat }] });
ok(near(sd(0.5).lift, perform(0.5, { ...base, at: [-1.9, 5.6, 0], acts: [] }).lift, 1e-9) && !sd(0.5).seated, "trước sitDown: đứng như cũ");
const end = sd(2.5);
ok(end.seated && near(end.lift, (seat - 1.57 * 0.92) / 0.92 + perform(2.5, { ...base, at: [-1.9, 5.6, 0], acts: [] }).lift, 0.02),
  `sau sitDown: hạ đúng mặt ghế (${end.lift.toFixed(3)})`);
ok(near(end.at[1], 5.6 + 0.6, 1e-6), `sitDown lùi 0.6 về phía ghế (rotz 0 nhìn -y → lùi +y): ${end.at[1]}`);
ok(Math.abs(end.pose.legL[0] + Math.PI * 80 / 180) < 0.01, "ngồi xong chân gập 80°");
let jump = 0;
for (let f = 25; f < 60; f++) jump = Math.max(jump, Math.abs(sd((f + 1) / 30).lift - sd(f / 30).lift));
ok(jump < 0.35, `hạ người mượt, không giật: ${jump.toFixed(3)}`);
const su = (t) => perform(t, { ...base, at: [-1.9, 6.2, 0], sitting: true, sit: seat, acts: [{ do: "standUp", from: 1, to: 1.8 }] });
ok(su(0.5).seated && near(su(0.5).lift, perform(0.5, { ...base, at: [-1.9, 6.2, 0], sitting: true, sit: seat, acts: [] }).lift, 1e-9), "trước standUp: ngồi như cũ");
const up = su(2.5);
ok(!up.seated && near(up.lift, (0 - (seat - 1.57 * 0.92)) / 0.92 + perform(2.5, { ...base, at: [-1.9, 6.2, 0], acts: [] }).lift, 0.02),
  `sau standUp: đứng đúng mặt sàn (${up.lift.toFixed(3)})`);
ok(Math.abs(up.pose.legL[0]) < 0.01 && near(up.at[1], 6.2 - 0.6, 1e-6), "đứng dậy: duỗi chân, bước ra trước 0.6");
const walkAfter = perform(3.5, { ...base, at: [-1.9, 6.2, 0], sitting: true, sit: seat, acts: [{ do: "standUp", from: 1, to: 1.8 }, { do: "walk", from: 2, to: 4, path: [[-1.9, 5.6], [3, 0]] }] });
ok(Math.abs(walkAfter.pose.legL[0]) > 0.01 || Math.abs(walkAfter.pose.legR[0]) > 0.01, "đứng dậy rồi đi: chân bước");
// không có act ngồi: không đổi gì so với trước (chân để component tự đặt)
ok(perform(1, { ...base, sitting: true, sit: seat, acts: [{ do: "talk", from: 0, to: 2 }] }).pose.legL === undefined, "ngồi sẵn không act ngồi: chân giữ mặc định");
console.log(`OK ${n} kiểm tra motion`);
