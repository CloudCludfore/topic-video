// Khối CHỈ cho renderer "film" (story.json "renderer": "film", three.js Phim): bối cảnh nướng sẵn bằng Blender và đèn
// diện tích (bóng mềm). Danh sách bối cảnh, chỗ đứng và đồ đạc của từng bối cảnh nằm trong mục "Baked film sets" của API3D.md.
import * as THREE from "three";
import type { V3 } from "./kit";
import type { Cam } from "./shot";

type FilmCfg = {
  unit: number; bounds: [number[], number[]]; cam: { x: number[]; y: number[]; z: number[] };
  mirrors?: Record<string, { name: string; at: number[]; n: number[]; w: number; h: number }>;
  solids: { name: string; min: number[]; max: number[]; parts?: number[][][]; dong?: string }[];
  movers?: Record<string, { name: string; at: number[]; rotz: number }>;
  spots: Record<string, { at: [number, number]; rotz: number; sit?: number }>;
};
const cfgOf = (name: string): FilmCfg => {
  const f = (window as unknown as { __roboFilm?: { sets: Record<string, FilmCfg> } }).__roboFilm;
  if (!f) throw new Error('FilmSet / filmSpot chỉ dùng được với renderer "film"');
  const c = f.sets[name];
  if (!c) throw new Error(`không có bối cảnh film "${name}"; đang có: ${Object.keys(f.sets).join(", ") || "(chưa nướng bối cảnh nào)"}`);
  return c;
};

/** Chỗ đứng/ngồi đặt sẵn trong một bối cảnh nướng sẵn → { at, rotz, sit? } để trải vào nhân vật: <Kid t={t} {...filmSpot("bep_viet", "giua")} />. */
export const filmSpot = (set: string, spot: string): { at: [number, number]; rotz: number; sit?: number } => {
  const s = cfgOf(set).spots;
  const p = s[spot];
  if (!p) throw new Error(`bối cảnh ${set} không có chỗ "${spot}"; có: ${Object.keys(s).join(", ")}`);
  return p.sit === undefined ? { at: p.at, rotz: p.rotz } : { at: p.at, rotz: p.rotz, sit: p.sit };
};

/** Ảnh trong gương: điểm (Blender x, y, z) nằm Ở ĐÂU khi nhìn qua tấm gương `mirror` của bối cảnh (danh sách ở "Mirrors"). Dùng để lấy nét
 *  hoặc hướng máy vào khuôn mặt thấy trong gương: cam: { …, focus: filmMirror("ten_phong", [x, y, z]) }. */
export const filmMirror = (set: string, p: [number, number, number], mirror = "guong1"): [number, number, number] => {
  const c = cfgOf(set), m = c.mirrors?.[mirror];
  if (!m) throw new Error(`bối cảnh ${set} không có gương "${mirror}"; có: ${Object.keys(c.mirrors ?? {}).join(", ") || "(không có gương)"}`);
  const k = 2 * p.reduce((s, x, i) => s + (x - m.at[i] * c.unit) * m.n[i], 0);
  return [p[0] - k * m.n[0], p[1] - k * m.n[1], p[2] - k * m.n[2]];
};

/** Một người trong khung cho filmCam: at = chỗ đứng/ngồi; h = cao (người lớn 4.9, trẻ 3.9); sit = cao mặt ghế nếu đang ngồi; rotz = hướng mặt
 *  (để máy chọn phía thấy mặt; bỏ trống = không quan trọng). Người đi trong shot: đưa chỗ ĐẾN (và cả chỗ xuất phát nếu cần thấy). */
export type FilmPerson = { at: [number, number]; h?: number; sit?: number; rotz?: number };
type P3 = [number, number, number];
type Hop = { a: P3; b: P3; who: number };
/** Điểm trên mặt gương mà tia từ mắt o tới ảnh ảo p đi qua; null = không lọt vào tấm gương nào. */
const throughGlass = (c: FilmCfg, o: P3, p: P3): P3 | null => {
  for (const m of Object.values(c.mirrors ?? {})) {
    const at = m.at.map((x) => x * c.unit), n = m.n, side = (q: number[]) => q.reduce((s, x, i) => s + (x - at[i]) * n[i], 0);
    const a = side(o), b = side(p);
    if (a <= 0 || b >= 0) continue;
    const k = a / (a - b), h = o.map((x, i) => x + (p[i] - x) * k) as P3;
    const l = Math.hypot(n[0], n[1]);
    if (l < 0.3) continue; // gương nằm ngang: không dùng để soi mặt
    const x = Math.abs(((h[0] - at[0]) * -n[1] + (h[1] - at[1]) * n[0]) / l), z = Math.abs(h[2] - at[2]) / l;
    if (x < (m.w * c.unit) / 2 - 0.12 && z < (m.h * c.unit) / 2 - 0.12) return h;
  }
  return null;
};
/** Mặt ở điểm p (Blender) nhìn về hướng f có thấy được TRONG gương từ mắt o không; blocked(a, b) = đoạn a→b có bị vật gì chắn. Bước kiểm dùng. */
export const seenInMirror = (set: string, o: P3, p: P3, f: P3, blocked: (a: P3, b: P3) => boolean): boolean => {
  const c = cfgOf(set);
  return Object.keys(c.mirrors ?? {}).some((k) => {
    const h = throughGlass(c, o, filmMirror(set, p, k));
    return !!h && h.reduce((s, x, i) => s + (x - p[i]) * f[i], 0) > 0 && !blocked(o, h) && !blocked(h, p);
  });
};
const slab = (o: P3, d: P3, a: P3, b: P3): number => {
  let t0 = 1e-4, t1 = Infinity;
  for (let i = 0; i < 3; i++) {
    const v = Math.abs(d[i]) < 1e-9 ? 1e-9 : d[i];
    const p = (a[i] - o[i]) / v, q = (b[i] - o[i]) / v;
    t0 = Math.max(t0, Math.min(p, q)), t1 = Math.min(t1, Math.max(p, q));
  }
  return t0 <= t1 ? t0 : Infinity;
};
/** MÁY QUAY CHO BỐI CẢNH NƯỚNG SẴN, dùng trước mọi helper khác: tự tìm chỗ đặt máy trong phòng sao cho mọi mặt nằm trọn trong khung, thấy rõ,
 *  không ai che ai, và trần + sàn trống ít nhất (khung dọc rất hay bị trống). cam: filmCam("ten_phong", [{ at: [x, y], rotz }, …], { from: -20 }).
 *  from = phía muốn đặt máy (độ, 0 = phía -Y), sweep = được lệch tối đa bao nhiêu độ (mặc định 45, có gương 75; 0 = đúng góc đó); push = tiến vào chậm (0.06);
 *  lens = ép tiêu cự; keep = điểm phải nằm trong khung (đồ vật quan trọng, mặt trong gương). Trả Cam đã nằm trong phòng, trải ra để thêm:
 *  { ...filmCam(…), handheld: 0.3 }. */
export const filmCam = (set: string, people: FilmPerson[], o: { from?: number; sweep?: number; push?: number; lens?: number; keep?: P3[]; ease?: Cam["ease"] } = {}): Cam => {
  if (!people.length) throw new Error("filmCam: cần ít nhất một người");
  const c = cfgOf(set), u = c.unit;
  const ratio = (window as unknown as { __roboFilm?: { ratio?: number } }).__roboFilm?.ratio ?? 9 / 16;
  const [lo, hi] = c.bounds.map((b) => b.map((x) => x * u)) as [P3, P3];
  const m = 0.15, lim = [c.cam.x, c.cam.y, c.cam.z].map(([a, b]) => [a + m, b - m]);
  const who = people.map((p) => {
    const h = p.h ?? 4.9;
    return { ...p, h, z: p.sit === undefined ? 0 : p.sit - 0.362 * h };
  });
  const box = (i: number, w: number, a: number, b: number): Hop => {
    const p = who[i];
    return { a: [p.at[0] - w * p.h, p.at[1] - w * p.h, p.z + a * p.h], b: [p.at[0] + w * p.h, p.at[1] + w * p.h, p.z + b * p.h], who: i };
  };
  const heads = who.map((_, i) => box(i, 0.17, 0.76, 1.1));
  const frames = who.map((_, i) => box(i, 0.205, 0.76, 1.1)); // đầu kể cả tóc, mũ: phần phải nằm trọn trong khung
  const bodies = who.flatMap((_, i) => [heads[i], box(i, 0.2, 0, 0.76)]);
  // người ngoảnh vào gương: ảnh khuôn mặt họ trong từng gương
  const guong = who.map((p): P3[] => {
    if (p.rotz === undefined) return [];
    const a = (p.rotz * Math.PI) / 180, F: P3 = [p.at[0] + Math.sin(a) * 0.12 * p.h, p.at[1] - Math.cos(a) * 0.12 * p.h, p.z + 0.9 * p.h];
    return Object.entries(c.mirrors ?? {}).filter(([, m]) => Math.sin(a) * m.n[0] - Math.cos(a) * m.n[1] < -0.3).map(([k]) => filmMirror(set, F, k));
  });
  const bulky = who.flatMap((_, i) => [box(i, 0.21, 0.76, 1.28), box(i, 0.31, 0, 0.74)]); // kể cả tóc dựng, tay, áo choàng: chắn đường nhìn vào gương
  const still = c.solids.filter((s) => !s.dong);
  const things = still.map((s) => ({
    a: s.min.map((x) => x * u) as P3, b: s.max.map((x) => x * u) as P3,
    parts: (s.parts?.length ? s.parts : [[s.min, s.max]]).map(([a, b]) => ({ a: a.map((x) => x * u) as P3, b: b.map((x) => x * u) as P3 })),
  }));
  /** Tia từ o theo v có chạm hình thật của món đồ nào trước tham số k không (khối bao trước cho nhanh). tru = điểm trên mặt kính: bỏ món mang gương. */
  const cham = (o: P3, v: P3, k: number, tru?: P3) => things.some((t) => slab(o, v, t.a, t.b) < k
    && t.parts.some((b) => !(tru && tru.every((w, i) => w > b.a[i] - 0.1 && w < b.b[i] + 0.1)) && slab(o, v, b.a, b.b) < k));
  const mid = [0, 1].map((k) => (Math.min(...who.map((p) => p.at[k])) + Math.max(...who.map((p) => p.at[k]))) / 2);
  const top = Math.max(...heads.map((h) => h.b[2])), hm = Math.max(...who.map((p) => p.h)), push = o.push ?? 0.06;
  // điểm nằm ngoài phòng = ảnh trong gương (filmMirror): phải nhìn lọt qua mặt kính, không bị đầu hay lưng ai chắn
  const keep = (o.keep ?? []).map((p) => ({ p, glass: p.some((x, i) => x < lo[i] - 0.05 || x > hi[i] + 0.05) }));
  const inGlass = keep.find((q) => q.glass)?.p;
  const base = o.from ?? 0, sweep = o.sweep ?? (inGlass ? 75 : 45), N = [9, 16];
  let best: { s: number; cam: Cam } | null = null;
  // người đang soi gương = người có ảnh gần điểm keep nhất
  const soi = inGlass ? who.map((p, i) => [Math.min(...Object.keys(c.mirrors ?? {}).map((k) => { const q = filmMirror(set, [...p.at, 0], k); return Math.hypot(q[0] - inGlass[0], q[1] - inGlass[1]); })), i]).sort((a, b) => a[0] - b[0])[0][1] : -1;
  const goc: number[] = [];
  for (let az = -sweep; az <= sweep + 1e-6; az += sweep ? Math.max(5, sweep / 5) : 1) goc.push(az);
  const gan = goc.length;
  // phía được yêu cầu không có góc nào ra hồn (người này che người kia, đứng sát tường): tìm nốt quanh phòng
  if (o.sweep !== 0) for (let az = sweep + 9; az < 360 - sweep; az += 9) goc.push(az);
  for (let ig = 0; ig < goc.length; ig++) {
    const az = goc[ig], lech = Math.min(Math.abs(az), 360 - Math.abs(az));
    if (ig === gan && best && (o.sweep !== undefined || best.s < 0.85)) break;
    const r = ((base + az) * Math.PI) / 180, dir = [Math.sin(r), -Math.cos(r)];
    for (const lens of o.lens ? [o.lens] : [28, 32, 36, 42, 50]) {
      const tx = 18 / lens, ty = tx / ratio;
      for (const zk of [0.45, 0.65, 0.85, 1.05, 1.3])
        for (let d = 2.4; d < 16; d += 0.5) {
          const e: P3 = [mid[0] + dir[0] * d, mid[1] + dir[1] * d, top - hm + zk * hm];
          if (e.some((x, i) => x < lim[i][0] || x > lim[i][1])) continue;
          if (things.some((t) => e.every((x, i) => x > t.a[i] - 0.5 && x < t.b[i] + 0.5))) continue; // máy kề sát hay lọt trong đồ đạc
          if (who.some((p) => Math.hypot(e[0] - p.at[0], e[1] - p.at[1]) < 0.55 * p.h)) continue;
          for (const head of [0.45, 0.54, 0.62, 0.8]) {
            // hướng nhìn: ngang = giữa các đầu trên màn hình, dọc = đỉnh đầu cao nhất nằm ở `head` nửa khung trên
            const g: P3 = [mid[0], mid[1], top - (head * ty) * d];
            if (inGlass) {
              // có mặt trong gương: nhắm vào khoảng giữa người thật và ảnh của họ
              const a = [inGlass[0] - e[0], inGlass[1] - e[1]], l = Math.hypot(...a), v = [(mid[0] - e[0]) / d + a[0] / l, (mid[1] - e[1]) / d + a[1] / l], w = Math.hypot(...v);
              g[0] = e[0] + (v[0] / w) * d, g[1] = e[1] + (v[1] / w) * d;
            }
            let ok = true, empty = 0, s = 0, up: P3 = [0, 0, 1], ri: P3 = [1, 0, 0], f: P3 = [0, 1, 0], eye = e;
            const see = (q: P3) => {
              const v = [q[0] - eye[0], q[1] - eye[1], q[2] - eye[2]];
              const z = v[0] * f[0] + v[1] * f[1] + v[2] * f[2];
              return [(v[0] * ri[0] + v[1] * ri[1]) / (z * tx), (v[0] * up[0] + v[1] * up[1] + v[2] * up[2]) / (z * ty), z];
            };
            const aim = (k: number) => {
              eye = [e[0] + (g[0] - e[0]) * k, e[1] + (g[1] - e[1]) * k, e[2] + (g[2] - e[2]) * k];
              const v = [g[0] - eye[0], g[1] - eye[1], g[2] - eye[2]], l = Math.hypot(...v), w = Math.hypot(v[0], v[1]);
              f = [v[0] / l, v[1] / l, v[2] / l], ri = [v[1] / w, -v[0] / w, 0];
              up = [ri[1] * f[2], -ri[0] * f[2], ri[0] * f[1] - ri[1] * f[0]];
            };
            const rect = (b: Hop) => {
              const q = { x0: 9, x1: -9, y0: 9, y1: -9, z: 9 };
              for (let i = 0; i < 8; i++) {
                const [x, y, z] = see([i & 1 ? b.b[0] : b.a[0], i & 2 ? b.b[1] : b.a[1], i & 4 ? b.b[2] : b.a[2]]);
                q.x0 = Math.min(q.x0, x), q.x1 = Math.max(q.x1, x), q.y0 = Math.min(q.y0, y), q.y1 = Math.max(q.y1, y), q.z = Math.min(q.z, z);
              }
              return q;
            };
            const clear = (q: P3) => {
              const h = throughGlass(c, eye, q);
              const v = h && (h.map((w, i) => w - eye[i]) as P3);
              // khối chứa chính mặt kính là món đồ mang gương (bàn, tủ): không tính là chắn
              return !!v && !bulky.some((b) => slab(eye, v, b.a, b.b) < 0.97) && !cham(eye, v, 0.97, h!);
            };
            for (const k of push ? [push, 0] : [0]) {
              aim(k);
              for (const h of frames) {
                const q = rect(h);
                if (q.z < 0.5 || q.x0 < -0.97 || q.x1 > 0.97 || q.y1 > 0.95 || q.y0 < -0.35) ok = false;
              }
              for (const { p, glass } of keep) {
                const [x, y, z] = see(p);
                if (z < 0.3 || Math.abs(x) > 0.92 || Math.abs(y) > 0.92) ok = false;
                if (!ok || !glass) continue;
                if (!clear(p)) ok = false;
                // cả khuôn mặt chứ không chỉ một điểm: cằm và hai má
                else for (const [dx, dz] of [[0, -0.55], [-0.45, 0], [0.45, 0]]) if (!clear([p[0] + dx, p[1], p[2] + dz])) s += 0.3;
              }
              if (!ok) break;
            }
            if (!ok) continue;
            // (đang ở k = 0) mặt bị che, hai thân chồng nhau, quay lưng, cỡ
            const R = who.map((_, i) => rect({ ...bodies[2 * i + 1], b: heads[i].b })), H = heads.map(rect);
            // thân kể cả hai tay, đo như bước kiểm: ±0.3 chiều cao theo bề ngang màn hình
            const A = who.map((p, i) => { const cx = (R[i].x0 + R[i].x1) / 2, z = Math.hypot(e[0] - p.at[0], e[1] - p.at[1]); return [cx - (0.3 * p.h) / (z * tx), cx + (0.3 * p.h) / (z * tx)]; });
            for (let i = 0; i < who.length; i++) {
              const p = who[i], cz = p.z + 0.9 * p.h;
              let hid = 0;
              for (const [dx, dz] of [[0, 0], [-0.1, 0], [0.1, 0], [0, 0.09], [0, -0.09]]) {
                const q: P3 = [p.at[0] + ri[0] * dx * p.h, p.at[1] + ri[1] * dx * p.h, cz + dz * p.h];
                const v: P3 = [q[0] - e[0], q[1] - e[1], q[2] - e[2]];
                if (bodies.some((b) => b.who !== i && slab(e, v, b.a, b.b) < 0.95) || cham(e, v, 0.95)) hid++;
              }
              // mặt đã thấy trong gương thì khỏi cần thấy mặt thật (người đó quay lưng về phía máy)
              const glass = i === soi;
              const a = ((p.rotz ?? 0) * Math.PI) / 180, l = Math.hypot(e[0] - p.at[0], e[1] - p.at[1]);
              const cos = (Math.sin(a) * (e[0] - p.at[0]) - Math.cos(a) * (e[1] - p.at[1])) / l;
              const soiThay = !glass && cos < 0.3 && guong[i].some((q) => { const [x, y] = see(q); return Math.abs(x) < 0.88 && Math.abs(y) < 0.9 && clear(q); });
              if (soiThay) s += (hid > 2 ? 0.15 : 0) + 0.02 * l;
              else if (!glass) s += (hid > 1 ? 0.5 : 0) + hid * 0.06;
              else s += (hid > 2 ? 0.3 : 0) + 0.03 * Math.hypot(inGlass![0] - e[0], inGlass![1] - e[1]); // vẫn phải thấy người thật; mặt trong gương càng to càng tốt
              s += 0.3 * Math.max(0, (Math.max(0, A[i][1] - 1) + Math.max(0, -1 - A[i][0])) / (A[i][1] - A[i][0]) - 0.12);
              // quay lưng về máy mà gương cũng không cho thấy mặt: gần như loại
              if (!glass && !soiThay && p.rotz !== undefined) s += 0.45 * Math.max(0, 0.45 - cos) + (cos < 0.1 ? 0.35 : 0);
              for (let j = i + 1; j < who.length; j++) {
                const w = Math.max(0, Math.min(A[i][1], A[j][1]) - Math.max(A[i][0], A[j][0])) / Math.min(A[i][1] - A[i][0], A[j][1] - A[j][0]);
                s += 1.2 * Math.max(0, w - 0.4);
              }
            }
            const big = Math.max(...H.map((q) => q.y1 - q.y0)) / 2, tall = Math.max(...R.map((q) => Math.min(1, q.y1) - Math.max(-1, q.y0))) / 2;
            s += 2.5 * Math.max(0, big - 0.25) + Math.max(0, 0.5 - tall) + 0.0016 * lech;
            if (best && s > best.s) continue;
            let sat = 0; // đồ đạc sát ống kính choán khung
            for (let i = 0; i < N[0]; i++)
              for (let j = 0; j < N[1]; j++) {
                const x = ((i + 0.5) / N[0]) * 2 - 1, y = ((j + 0.5) / N[1]) * 2 - 1;
                const v: P3 = [f[0] + ri[0] * x * tx + up[0] * y * ty, f[1] + ri[1] * x * tx + up[1] * y * ty, f[2] + up[2] * y * ty];
                if (cham(e, v, 1.7)) sat++;
                const wall = Math.min(...[0, 1].map((q) => ((v[q] > 0 ? hi[q] : lo[q]) - e[q]) / (Math.abs(v[q]) < 1e-9 ? 1e-9 : v[q])));
                const flat = ((v[2] > 0 ? hi[2] : lo[2]) - e[2]) / v[2];
                if (flat < wall && !bodies.some((b) => slab(e, v, b.a, b.b) < flat) && !cham(e, v, flat - 0.02)) empty++;
              }
            s += (1.6 * empty + 2 * sat) / (N[0] * N[1]);
            s += 3 * Math.max(0, empty / (N[0] * N[1]) - 0.32); // bước kiểm đo kỹ hơn, ra cao hơn ước lượng này khoảng 0.06
            s += 2.5 * Math.max(0, Math.abs(f[2]) - 0.28); // máy chúi hay ngửa quá 16 độ thì cả khung là sàn hoặc trần
            s += 0.5 * Math.max(0, 0.62 - head); // mặt ở khoảng một phần ba trên; hạ thấp hơn thì trên đầu thừa một mảng trần
            if (!best || s < best.s) {
              const p1: P3 = [e[0] + (g[0] - e[0]) * push, e[1] + (g[1] - e[1]) * push, e[2] + (g[2] - e[2]) * push];
              best = { s, cam: { p0: e, p1, g0: g, g1: g, lens, ease: o.ease ?? "inOut" } };
            }
          }
        }
    }
  }
  if (!best) throw new Error(`filmCam(${set}): không có chỗ đặt máy nào thấy trọn mọi mặt ${o.sweep !== 0 ? "quanh phòng" : `ở phía from=${base} ± ${sweep}°`}: cho mọi người đứng gần nhau hơn hoặc bớt keep`);
  return best.cam;
};

/** Chỗ mới của một đồ cử động: rotz tuyệt đối (độ, cùng nghĩa với rotz của Actor), at = trục ở đâu (Blender x, y), z = nâng lên.
 *  lean = ngã nghiêng sang bên quanh chân món đồ (độ; > 0 = về phía tay trái của món đồ, xe máy nằm đất chừng 64); pitch = chúi tới (> 0) / bật ngửa (< 0). */
export type FilmMove = { rotz?: number; at?: [number, number]; z?: number; lean?: number; pitch?: number };

const invisible = new THREE.MeshBasicMaterial();
/** Bối cảnh nướng sẵn: trọn căn phòng có vân bề mặt, nắng, ánh sáng dội, tia nắng, hơi nước. Mỗi shot đặt ĐÚNG MỘT, không
 *  kèm DayLights/Room. keyAt = điểm (Blender x, y, z) đèn chính rọi vào, đặt ở ngực–mặt nhân vật chính (bỏ trống: giữa phòng).
 *  move = xoay/dời đồ cử động của bối cảnh (danh sách ở "Furniture that can MOVE"): move={{ ghe: { rotz: deg } }}. */
export const FilmSet = ({ name, keyAt, move }: { name: string; keyAt?: [number, number, number]; move?: Record<string, FilmMove> }) => {
  const c = cfgOf(name);
  const la = Object.keys(move ?? {}).filter((k) => !c.movers?.[k]);
  if (la.length) throw new Error(`bối cảnh ${name} không có đồ cử động "${la.join(", ")}"; có: ${Object.keys(c.movers ?? {}).join(", ") || "(không có: mọi đồ đều cố định)"}`);
  // ma trận dời/xoay của từng đồ cử động, tính bằng mét trong hệ Blender (z lên) quanh trục của món đồ
  const M: Record<string, THREE.Matrix4> = {};
  for (const [k, m] of Object.entries(c.movers ?? {})) {
    const v = move?.[k] ?? {};
    const to = [v.at ? v.at[0] / c.unit : m.at[0], v.at ? v.at[1] / c.unit : m.at[1], m.at[2] + (v.z ?? 0) / c.unit];
    M[k] = new THREE.Matrix4().makeTranslation(to[0], to[1], to[2])
      .multiply(new THREE.Matrix4().makeRotationZ(((v.rotz ?? m.rotz) * Math.PI) / 180))
      .multiply(new THREE.Matrix4().makeRotationY(((v.lean ?? 0) * Math.PI) / 180))
      .multiply(new THREE.Matrix4().makeRotationX(((v.pitch ?? 0) * Math.PI) / 180))
      .multiply(new THREE.Matrix4().makeRotationZ((-m.rotz * Math.PI) / 180))
      .multiply(new THREE.Matrix4().makeTranslation(-m.at[0], -m.at[1], -m.at[2]));
  }
  // hộp vô hình theo hình thật của từng món: chỉ bước kiểm chồng hình đọc, quay thật thì khỏi dựng
  const check = (window as unknown as { __roboFilm?: { check?: boolean } }).__roboFilm?.check;
  const u = c.unit;
  const toThree = new THREE.Matrix4().set(u, 0, 0, 0, 0, 0, u, 0, 0, -u, 0, 0, 0, 0, 0, 1);
  return (
    <group userData={{ filmSet: name, filmKey: keyAt ? keyAt.map((x) => x / c.unit) : null, filmMove: M }}>
      {check && c.solids.map((s, i) => (
        <group key={i} matrixAutoUpdate={false} matrix={s.dong ? toThree.clone().multiply(M[s.dong]) : toThree} userData={{ robo: { kind: "solid", name: s.name }, filmProxy: true }}>
          {(s.parts?.length ? s.parts : [[s.min, s.max]]).map(([a, b], j) => (
            <mesh key={j} position={[(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2]} material={invisible}>
              <boxGeometry args={[b[0] - a[0] + 0.004, b[1] - a[1] + 0.004, b[2] - a[2] + 0.004]} />
            </mesh>
          ))}
        </group>
      ))}
    </group>
  );
};

/** Đèn diện tích bóng mềm (như softbox): đặt ở at, rọi về to (toạ độ B(...)), size = rộng × cao, power ~ 5–40. Dùng làm đèn
 *  viền/đèn nhấn trong FilmSet (tối đa 1 đèn thêm) hoặc chiếu cảnh tự dựng bằng khối @robo3d (tối đa 6). */
export const FilmArea = ({ at, to, size = [3, 3], power = 16, color = "#ffe2c0" }: { at: V3; to: V3; size?: [number, number]; power?: number; color?: string }) => (
  <group position={at} userData={{ filmArea: { to, size, power, color } }} />
);
