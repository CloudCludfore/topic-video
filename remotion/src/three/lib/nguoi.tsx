// Người kiểu Roblox cho renderer "film": vẫn dáng khối của RobloxChar nhưng áo quần là vải may (nếp, gấu, đường chỉ), da mờ,
// tóc từng sợi, mắt mũi miệng nổi khối, màu dịu cho hợp bối cảnh nướng sẵn. Bật bằng story.json "film_nguoi": "chat_lieu".
// RobloxChar tự chuyển sang đây; shot và cast.tsx không gọi file này. Mọi hình đều tất định và chỉ dựng một lần cho mỗi kiểu.
import type { ReactNode } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { R, type V3, rng } from "./kit";
import type { CharProps, Face, Look } from "./Roblox";

export const nguoiMoi = () => !!(window as unknown as { __roboFilm?: { nguoi?: string } }).__roboFilm?.nguoi;

// ---------- màu: OKLab, giảm độ rực nhưng giữ đúng tên màu (áo cam vẫn là cam) ----------
const toLab = (hex: THREE.ColorRepresentation): V3 => {
  const c = new THREE.Color(hex);
  const l = Math.cbrt(0.4122214708 * c.r + 0.5363325363 * c.g + 0.0514459929 * c.b), m = Math.cbrt(0.2119034982 * c.r + 0.6806995451 * c.g + 0.1073969566 * c.b), s = Math.cbrt(0.0883024619 * c.r + 0.2817188376 * c.g + 0.6299787005 * c.b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
};
const fromLab = ([L, a, b]: V3) => {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const k = (x: number) => Math.min(1, Math.max(0, x));
  return new THREE.Color(k(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s), k(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s), k(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s));
};
/** Màu vải, giày, tóc: bớt rực, trắng ngả ngà, đen không đen kịt. */
export const diu = (hex: THREE.ColorRepresentation, giu = 0.72, tran = 0.12) => {
  const [L, a, b] = toLab(hex), C = Math.hypot(a, b), k = C > 1e-4 ? Math.min(C * giu, tran) / C : 0;
  return fromLab([0.17 + 0.74 * L, a * k, b * k + 0.006]);
};
/** Màu da: vàng Roblox → da người ấm; da màu lạ (xanh, tím) chỉ dịu đi. */
const mauDa = (hex: string) => {
  const [L, a, b] = toLab(hex), h = (Math.atan2(b, a) * 180) / Math.PI;
  if (h < 20 || h > 115 || Math.hypot(a, b) < 0.02) return diu(hex, 0.7, 0.1);
  const l = Math.min(0.755, 0.1 + 0.74 * L), t = R(58 + (h - 70) * 0.12), c = 0.082;
  return fromLab([l, c * Math.cos(t), c * Math.sin(t)]);
};

// ---------- nhiễu ----------
const bam = (x: number, y: number, z: number) => {
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
};
const nhieu = (x: number, y: number, z: number) => {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), s = (t: number) => t * t * t * (t * (t * 6 - 15) + 10), u = s(x - i), v = s(y - j), w = s(z - k);
  const l = (a: number, b: number, t: number) => a + (b - a) * t;
  return l(l(l(bam(i, j, k), bam(i + 1, j, k), u), l(bam(i, j + 1, k), bam(i + 1, j + 1, k), u), v), l(l(bam(i, j, k + 1), bam(i + 1, j, k + 1), u), l(bam(i, j + 1, k + 1), bam(i + 1, j + 1, k + 1), u), v), w);
};
const muot = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
const chuong = (x: number, w: number) => Math.exp(-(x * x) / (w * w));
/** Sống nếp vải: 0 = lòng nếp, 1 = sống nếp. */
const song = (x: number, y: number, z: number) => 1 - Math.abs(2 * nhieu(x, y, z) - 1);

// ---------- hộp bo cạnh nhiều đỉnh, đẩy lồi lõm + tô sắc độ theo đỉnh ----------
type Dan = { r: number; n: V3; day?: (p: V3, n: V3) => number; keo?: (p: V3) => V3; sac?: (p: V3, n: V3, day: number) => number | V3 };
const kho = new Map<string, THREE.BufferGeometry>();
const nho = (key: string, dung: () => THREE.BufferGeometry) => {
  let g = kho.get(key);
  if (!g) kho.set(key, (g = dung()));
  return g;
};
const hop = (w: number, h: number, d: number, o: Dan) => {
  const S = [w, h, d], r = Math.min(o.r, w / 2 - 1e-3, h / 2 - 1e-3, d / 2 - 1e-3);
  const ax = S.map((L, a) => {
    const e = [0, 0.12, 0.35, 0.65, 1].map((k) => -L / 2 + r * k), t: number[] = [];
    for (let i = 1; i < o.n[a]; i++) t.push(-L / 2 + r + ((L - 2 * r) * i) / o.n[a]);
    return [...e, ...t, ...e.map((x) => -x).reverse()];
  });
  const pos: number[] = [], ix: number[] = [], col: number[] = [], seen = new Map<string, number>();
  const dinh = (c: number[]) => {
    const key = c.map((x) => Math.round(x * 1e5)).join();
    const old = seen.get(key);
    if (old !== undefined) return old;
    const q = c.map((x, a) => Math.min(S[a] / 2 - r, Math.max(r - S[a] / 2, x))), v = c.map((x, a) => x - q[a]), l = Math.hypot(...v) || 1;
    const n = v.map((x) => x / l) as V3, p = q.map((x, a) => x + n[a] * r) as V3;
    const k = o.day?.(p, n) ?? 0, s = o.sac?.(p, n, k) ?? 1, e = o.keo?.(p) ?? [0, 0, 0];
    pos.push(p[0] + n[0] * k + e[0], p[1] + n[1] * k + e[1], p[2] + n[2] * k + e[2]);
    col.push(...(typeof s === "number" ? [s, s, s] : s));
    seen.set(key, pos.length / 3 - 1);
    return pos.length / 3 - 1;
  };
  for (let a = 0; a < 3; a++) {
    const u = (a + 1) % 3, v = (a + 2) % 3;
    for (const s of [-1, 1])
      for (let i = 0; i < ax[u].length - 1; i++)
        for (let j = 0; j < ax[v].length - 1; j++) {
          const c = (x: number, y: number) => {
            const p = [0, 0, 0];
            p[a] = (s * S[a]) / 2, p[u] = ax[u][x], p[v] = ax[v][y];
            return dinh(p);
          };
          const [A, B, C, D] = [c(i, j), c(i + 1, j), c(i + 1, j + 1), c(i, j + 1)];
          ix.push(...(s > 0 ? [A, B, C, A, C, D] : [A, C, B, A, D, C]));
        }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(ix);
  g.computeVertexNormals();
  return g;
};

// ---------- vật liệu ----------
const vlKho = new Map<string, THREE.MeshPhysicalMaterial>();
type Loai = "vai" | "da" | "cheo" | "giay" | "tron";
const vl = (loai: Loai, c: THREE.Color, rough = 0.8, o: { coat?: number; metal?: number; k?: number } = {}) => {
  const m0 = c.clone().multiplyScalar(o.k ?? 1), key = `${loai}|${m0.getHexString()}|${rough}|${o.coat ?? 0}|${o.metal ?? 0}`;
  let m = vlKho.get(key);
  if (!m) {
    m = new THREE.MeshPhysicalMaterial({ color: m0, roughness: rough, metalness: o.metal ?? 0, clearcoat: o.coat ?? 0, clearcoatRoughness: 0.06, vertexColors: true });
    m.userData.surface = loai;
    vlKho.set(key, m);
  }
  return m;
};
const trang = (g: THREE.BufferGeometry) => {
  if (!g.attributes.color) g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 3).fill(1), 3));
  return g;
};
const Hinh = ({ g, m, pos, rot, shadow = true }: { g: THREE.BufferGeometry; m: THREE.Material; pos?: V3; rot?: V3; shadow?: boolean }) => (
  <mesh geometry={g} material={m} position={pos} rotation={rot} castShadow={shadow} receiveShadow />
);
const gop = (gs: THREE.BufferGeometry[]) => {
  const g = mergeGeometries(gs.map((x) => {
    const y = trang(x.index ? x.toNonIndexed() : x);
    y.deleteAttribute("uv");
    return y;
  }));
  if (!g) throw new Error("nguoi.tsx: không gộp được hình");
  return g;
};

// ---------- đường chỉ: mũi khâu nhỏ chạy quanh hộp ở độ cao y ----------
const muiChi = (diem: { p: V3; doc: V3; ra: V3 }[], dai = 0.042, day = 0.011) =>
  gop(diem.map(({ p, doc, ra }) => {
    const x = new THREE.Vector3(...doc).normalize(), z = new THREE.Vector3(...ra).normalize(), y = z.clone().cross(x);
    return new THREE.CapsuleGeometry(day * 0.6, dai, 2, 5).rotateZ(Math.PI / 2).applyMatrix4(new THREE.Matrix4().makeBasis(x, y, z).setPosition(...p));
  }));
const vongChi = (w: number, d: number, r: number, y: number, ra = 0.012, buoc = 0.075) => {
  const a = w / 2 - r, b = d / 2 - r, L = 4 * (a + b) + 2 * Math.PI * r, n = Math.round(L / buoc), out: { p: V3; doc: V3; ra: V3 }[] = [];
  for (let i = 0; i < n; i++) {
    let s = (i / n) * L;
    const doan = [2 * b, (Math.PI / 2) * r, 2 * a, (Math.PI / 2) * r, 2 * b, (Math.PI / 2) * r, 2 * a, (Math.PI / 2) * r];
    let k = 0;
    while (s > doan[k] && k < 7) s -= doan[k++];
    const q = k >> 1, th = (q * Math.PI) / 2 + (k & 1 ? s / r : 0), nx = Math.cos(th), nz = Math.sin(th);
    const goc = [[a, b], [-a, b], [-a, -b], [a, -b]][q], len = k & 1 ? 0 : s - doan[k];
    const x = goc[0] + nx * (r + ra) - nz * len, z = goc[1] + nz * (r + ra) + nx * len;
    out.push({ p: [x, y, z], doc: [-nz, 0, nx], ra: [nx, 0, nz] });
  }
  return out;
};

// ---------- quần áo ----------
/** Sắc độ vải: lòng nếp tối, cạnh sờn sáng, loang nhẹ như vải đã giặt. */
const sacVai = (sau: (p: V3) => number) => (p: V3, n: V3, k: number) => {
  const canh = 1 - Math.max(Math.abs(n[0]), Math.abs(n[1]), Math.abs(n[2]));
  return Math.min(1.12, (0.86 + 3.2 * k + 0.22 * canh) * (0.94 + 0.12 * nhieu(p[0] * 2.1 + 9, p[1] * 2.1, p[2] * 2.1)) * (1 - 0.35 * sau(p)));
};
const than = () => nho("than", () => {
  const duong = (p: V3) => chuong(p[1] + 0.86, 0.014);
  return hop(2, 2, 1, {
    r: 0.15, n: [34, 40, 16],
    day: (p, n) => {
      const eo = muot(0.55, -0.75, p[1]), gau = muot(-0.92, -0.74, p[1]), vai = muot(0.98, 0.7, p[1]);
      const doc = song(p[0] * 1.5 + p[1] * 0.35, p[1] * 0.5 + 3, p[2] * 1.5) ** 3, ngang = song(p[0] * 0.8 + 7, p[1] * 2.6 + Math.abs(p[0]) * 1.1, p[2] * 1.2) ** 3;
      const nach = chuong(Math.abs(p[0]) - 0.95, 0.5) * chuong(p[1] - 0.35, 0.4) * song(p[0] * 2 + p[1] * 3, p[1] * 1.2, p[2] * 2) ** 2;
      return (0.018 * doc + 0.05 * ngang * eo + 0.035 * nach) * gau * vai - 0.01 + 0.03 * (1 - gau) - 0.022 * duong(p) - 0.012 * Math.max(0, n[1]);
    },
    sac: sacVai((p) => duong(p) + 0.6 * muot(-0.97, -1, p[1])),
  });
});
const chiThan = () => nho("chiThan", () => muiChi(vongChi(2, 1, 0.15, -0.9, 0.022)));
const tayAo = () => nho("tayAo", () => {
  const duong = (p: V3) => chuong(p[1] + 0.21, 0.013);
  return hop(1.0, 0.76, 1.0, {
    r: 0.15, n: [16, 14, 16],
    day: (p) => {
      const gau = muot(-0.26, -0.12, p[1]), vai = muot(0.36, 0.15, p[1]);
      return 0.05 * song(p[0] * 1.6 + p[1] * 1.8, p[1] * 1.5 + 5, p[2] * 1.6) ** 3 * gau * (0.35 + 0.65 * vai) - 0.012 + 0.02 * (1 - gau) - 0.02 * duong(p);
    },
    sac: sacVai((p) => duong(p) + 0.7 * muot(-0.36, -0.38, p[1])),
  });
});
const chiTay = () => nho("chiTay", () => muiChi(vongChi(1, 1, 0.15, -0.255, 0.012)));
const ongQuan = () => nho("ongQuan", () => {
  const duong = (p: V3) => chuong(p[1] + 0.66, 0.013), suon = (p: V3) => chuong(p[2], 0.012) * muot(0.46, 0.48, Math.abs(p[0]));
  return hop(0.98, 1.68, 0.98, {
    r: 0.13, n: [16, 40, 16],
    day: (p) => {
      const gau = muot(-0.72, -0.55, p[1]), goi = 0.35 + 0.65 * Math.max(chuong(p[1] - 0.02, 0.28), chuong(p[1] + 0.45, 0.22), chuong(p[1] - 0.72, 0.16));
      return 0.055 * song(p[0] * 0.9 + 3, p[1] * 3.4 + p[0] * 0.8 + p[2] * 0.5, p[2] * 0.9) ** 3 * goi * gau - 0.012 + 0.024 * (1 - gau) - 0.02 * duong(p) - 0.014 * suon(p);
    },
    sac: sacVai((p) => duong(p) + suon(p) + 0.6 * muot(-0.8, -0.84, p[1])),
  });
});
const chiQuan = () => nho("chiQuan", () => {
  const tui: { p: V3; doc: V3; ra: V3 }[] = [];
  for (let i = 0; i < 9; i++) tui.push({ p: [0.16 + i * 0.03, 0.7 - i * 0.055, 0.498], doc: [0.03, -0.055, 0], ra: [0, 0, 1] });
  return muiChi([...vongChi(0.98, 0.98, 0.13, -0.71, 0.014), ...tui]);
});
const deGiay = () => nho("deGiay", () => hop(1.02, 0.13, 1.1, { r: 0.06, n: [8, 1, 10], sac: (p) => 0.86 + 0.14 * muot(-0.05, 0.03, p[1]) }));
const thanGiay = () => nho("thanGiay", () =>
  hop(0.98, 0.32, 1.05, {
    r: 0.14, n: [14, 4, 18], keo: (p) => [0, -0.08 * muot(0.24, 0.52, p[2]) * muot(-0.1, 0.16, p[1]), 0],
    day: (p) => -0.016 * chuong(p[2] - 0.36, 0.014) - 0.006, sac: (p) => (0.94 + 0.12 * nhieu(p[0] * 4, p[1] * 4, p[2] * 4)) * (1 - 0.3 * chuong(p[2] - 0.36, 0.016)),
  }));
const canhTay = () => nho("canhTay", () =>
  hop(0.92, 1.34, 0.92, {
    r: 0.2, n: [14, 26, 26],
    keo: (p) => {
      const k = -0.07 * muot(0.4, -0.2, p[1]) + 0.05 * muot(-0.22, -0.42, p[1]);
      return [p[0] * k, 0, p[2] * k];
    },
    // ngón tay: ba rãnh nông ở phần bàn tay, chạy qua cả mặt dưới
    day: (p) => -0.03 * muot(-0.3, -0.42, p[1]) * (chuong(p[2] - 0.2, 0.022) + chuong(p[2], 0.022) + chuong(p[2] + 0.2, 0.022)) - 0.012 * chuong(p[1] + 0.2, 0.025),
    sac: (p, _n, k) => {
      const m = 1 + 5 * Math.min(0, k), h = 0.06 * muot(-0.35, -0.6, p[1]);
      return [m, m * (1 - h), m * (1 - h * 1.1)];
    },
  }));
const dauNguoi = (bong: boolean) => nho(`dau${bong}`, () =>
  hop(1.22, 1.18, 1.18, {
    r: 0.3, n: [22, 22, 14],
    sac: (p) => {
      const truoc = muot(0.3, 0.5, p[2]), ma = truoc * Math.max(chuong(Math.hypot(p[0] - 0.33, (p[1] + 0.13) * 1.35), 0.13), chuong(Math.hypot(p[0] + 0.33, (p[1] + 0.13) * 1.35), 0.13));
      const q = bong ? truoc * Math.max(chuong(Math.hypot(p[0] - 0.172, (p[1] + 0.075) * 2.2), 0.09), chuong(Math.hypot(p[0] + 0.172, (p[1] + 0.075) * 2.2), 0.09)) : 0;
      const m = (1 - 0.1 * muot(-0.35, -0.59, p[1])) * (0.97 + 0.06 * nhieu(p[0] * 3, p[1] * 3, p[2] * 3));
      return [m * (1 - 0.34 * q), m * (1 - 0.26 * ma) * (1 - 0.46 * q), m * (1 - 0.3 * ma) * (1 - 0.3 * q)];
    },
  }));
const coAo = () => nho("coAo", () => trang(new THREE.TorusGeometry(0.36, 0.075, 12, 48).rotateX(Math.PI / 2).scale(1, 1, 0.96)));
const veCo = () => nho("veCo", () => hop(0.52, 0.06, 0.3, { r: 0.028, n: [14, 1, 8], keo: (p) => [0, -0.05 * muot(-0.05, 0.15, p[2]), 0], day: (p) => -0.008 * chuong(p[2] - 0.1, 0.01) }));

// ---------- mặt ----------
const PX = 1.05 / 256; // mặt cũ vẽ trên ô 256: giữ nguyên chỗ mắt, miệng
const X = (x: number) => (x - 128) * PX, Y = (y: number) => (128 - y) * PX;
const net = (key: string, pts: [number, number][], r: number, det = 0.55) => nho(`net${key}`, () => {
  const c = new THREE.CatmullRomCurve3(pts.map(([x, y]) => new THREE.Vector3(X(x), Y(y), 0)));
  const dau = [pts[0], pts[pts.length - 1]].map(([x, y]) => new THREE.SphereGeometry(r, 10, 8).translate(X(x), Y(y), 0));
  return gop([new THREE.TubeGeometry(c, 24, r, 10), ...dau]).scale(1, 1, det);
});
const mang = (pts: [number, number][], z: number) => trang(new THREE.ShapeGeometry(new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y))), 1).translate(0, 0, z));
/** Miệng mở: lòng miệng tối, răng trên, lưỡi, viền môi. kieu "cuoi" = mép trên thẳng, "tron" = chữ O. */
const mieng = (kieu: "cuoi" | "tron", rong: number, sau: number, y0: number) => {
  const N = 28, W = rong * PX, D = sau * PX, y = Y(y0), key = `${kieu}|${rong}|${sau.toFixed(1)}|${y0}`;
  const duoi = (x: number) => (kieu === "cuoi" ? y - D * (1 - (x / W) ** 2) : y - D * Math.sqrt(Math.max(0, 1 - (x / W) ** 2)));
  const tren = (x: number) => (kieu === "cuoi" ? y - 0.1 * D * (1 - (x / W) ** 2) : y + D * Math.sqrt(Math.max(0, 1 - (x / W) ** 2)));
  const xs = (a: number) => Array.from({ length: N + 1 }, (_, i) => -a + (2 * a * i) / N);
  const vien: [number, number][] = [...xs(W * 0.999).map((x) => [x, duoi(x)] as [number, number]), ...xs(W * 0.999).reverse().slice(1, -1).map((x) => [x, tren(x)] as [number, number])];
  const long = nho(`long${key}`, () => mang(vien, 0.006));
  const luoi = nho(`luoi${key}`, () => {
    const a = W * 0.62, cao = (x: number) => Math.max(duoi(x) + 0.001, (kieu === "cuoi" ? y - D * 0.58 : y - D * 0.3) - 0.9 * D * (x / W) ** 2);
    return mang([...xs(a).map((x) => [x, duoi(x)] as [number, number]), ...xs(a).reverse().map((x) => [x, cao(x)] as [number, number])], 0.009);
  });
  const rang = kieu === "cuoi" && sau > 20 ? nho(`rang${key}`, () => {
    const a = W * 0.8, thap = (x: number) => Math.max(duoi(x) + 0.004, tren(x) - Math.min(0.036, D * 0.24));
    return mang([...xs(a).map((x) => [x, thap(x)] as [number, number]), ...xs(a).reverse().map((x) => [x, tren(x)] as [number, number])], 0.009);
  }) : null;
  const moi = nho(`moi${key}`, () => {
    const c = new THREE.CatmullRomCurve3(vien.map(([x, v]) => new THREE.Vector3(x, v, 0.004)), true);
    return trang(new THREE.TubeGeometry(c, 72, 0.013, 8, true));
  });
  return { long, luoi, rang, moi };
};
const Mat = ({ face, blink, mouth, da, may }: { face: Face; blink?: boolean; mouth: number; da: THREE.Color; may: THREE.Color }) => {
  const den = vl("tron", new THREE.Color("#17120f"), 0.22, { coat: 1 }), mi = vl("tron", new THREE.Color("#2a1b15"), 0.6), chan = vl("tron", may.clone().lerp(da, 0.16), 0.9);
  const moi = vl("da", da.clone().multiply(new THREE.Color(0.8, 0.56, 0.5)), 0.55);
  const cong = face === "happy" || face === "laugh", nham = blink && !cong && face !== "sleep";
  const ry = { smile: 18, surprised: 21, shock: 24, stern: 16 }[face as "smile"] ?? 18;
  const y0 = { surprised: 58, shock: 52, stern: 78, sleep: 72, laugh: 60, happy: 63 }[face as "stern"] ?? 71;
  const net3 = (k: string, p: [number, number][], r = 0.017) => <Hinh g={net(`${k}|${r}`, p, r)} m={mi} shadow={false} />;
  const M = (kieu: "cuoi" | "tron", rong: number, sau: number, y: number) => {
    const g = mieng(kieu, rong, sau, y);
    return (
      <>
        <Hinh g={g.long} m={vl("tron", new THREE.Color("#3b1210"), 0.7)} shadow={false} />
        <Hinh g={g.luoi} m={vl("da", new THREE.Color("#b9564f"), 0.42)} shadow={false} />
        {g.rang && <Hinh g={g.rang} m={vl("tron", new THREE.Color("#e9e2d2"), 0.35)} shadow={false} />}
        <Hinh g={g.moi} m={moi} shadow={false} />
      </>
    );
  };
  return (
    <group>
      {([-1, 1] as const).map((s) => {
        const x = 128 + 42 * s;
        return (
          <group key={s}>
            {cong ? net3(`cong${s}`, [-20, -11, 0, 11, 20].map((d) => [x + d, 111 - 17 * (1 - (d / 20) ** 2)])) : face === "sleep" ? net3(`ngu${s}`, [-19, -10, 0, 10, 19].map((d) => [x + d, 108 + 10 * (1 - (d / 19) ** 2)])) : nham ? (
              net3(`nham${s}`, [-18, -9, 0, 9, 18].map((d) => [x + d, 110 + 5 * (1 - (d / 18) ** 2)]))
            ) : (
              <group position={[X(x), Y(108), 0]}>
                <Hinh g={nho(`mat${ry}`, () => trang(new THREE.SphereGeometry(1, 28, 20).scale(15.5 * PX, ry * 1.04 * PX, 0.032)))} m={den} shadow={false} />
                <Hinh g={nho("dom", () => trang(new THREE.SphereGeometry(0.017, 12, 8).scale(1, 1, 0.4)))} pos={[-0.019, ry * PX * 0.42, 0.029]} m={vl("tron", new THREE.Color("#ffffff"), 0.4)} shadow={false} />
              </group>
            )}
            <Hinh
              g={net(`may${face}${s}`, face === "stern" ? [[x - 24, y0 + (s > 0 ? 9 : -11)], [x, y0], [x + 24, y0 + (s > 0 ? -11 : 9)]] : [[x - 22, y0 + (s < 0 ? 5 : 1)], [x - 8, y0 - (s < 0 ? 0.5 : 1)], [x + 8, y0 - (s < 0 ? 1 : 0.5)], [x + 22, y0 + (s < 0 ? 1 : 5)]], 0.034, 0.5)}
              m={chan} shadow={false}
            />
          </group>
        );
      })}
      {face === "happy" ? M("cuoi", 40, mouth ? 14 + mouth * 9 : 27, 158) : face === "laugh" ? M("cuoi", 46, mouth ? 24 + mouth * 7 : 40, 154) : face === "surprised" || face === "shock" ? (
        M("tron", face === "shock" ? 23 : 19, (face === "shock" ? 28 : 23) * (mouth ? 0.55 + mouth * 0.15 : 1), 178)
      ) : mouth ? M("cuoi", 26 + mouth * 3, 8 + mouth * 8, 160) : face === "stern" ? net3("mim", [[101, 175], [128, 172], [155, 174]], 0.018) : face === "sleep" ? net3("nguM", [[110, 172], [128, 169], [146, 172]], 0.016) : (
        net3("cuoiM", [[95, 163], [110, 175], [128, 179], [146, 175], [161, 163]], 0.018)
      )}
    </group>
  );
};

// ---------- tóc: khối nền tối + từng sợi ----------
type Manh = { g: THREE.BufferGeometry; m: THREE.Matrix4; huong: (p: THREE.Vector3, n: THREE.Vector3) => THREE.Vector3; so: number; dai: [number, number]; ngon?: (p: THREE.Vector3) => number; trong?: (p: THREE.Vector3) => boolean };
const dat = (p: V3, r: V3 = [0, 0, 0]) => new THREE.Matrix4().compose(new THREE.Vector3(...p), new THREE.Quaternion().setFromEuler(new THREE.Euler(...r)), new THREE.Vector3(1, 1, 1));
const v3 = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const xuong = () => v3(0, -1, 0);
/** Từ xoáy tóc trên đỉnh toả ra, qua mép thì rủ xuống. */
const toa = (cx: number, cz: number) => (p: THREE.Vector3, n: THREE.Vector3) => v3(p.x - cx, 0, p.z - cz).normalize().multiplyScalar(Math.max(0.15, n.y)).add(v3(0, -1.1 * (1 - Math.max(0, n.y)) - 0.1, 0));
const manhToc = (kieu: string): Manh[] => {
  const khoi = (w: number, h: number, d: number, r: number, p: V3, huong: Manh["huong"], so: number, dai: [number, number], rot?: V3): Manh => ({ g: hop(w, h, d, { r, n: [10, 6, 10], day: (q) => 0.025 * (nhieu(q[0] * 4, q[1] * 4 + 2, q[2] * 4) - 0.5) }), m: dat(p, rot), huong, so, dai });
  const mu = (sau: number, ben = true): Manh[] => [
    khoi(1.38, 0.4, 1.36, 0.19, [0, 0.58, -0.02], toa(0.1, -0.22), 6200, [0.2, 0.36]),
    khoi(1.36, sau + 0.34, 0.24, 0.11, [0, 0.5 - sau / 2, -0.57], xuong, 2600, [0.2, 0.34]),
    ...(ben ? [-1, 1].map((s) => khoi(0.17, 0.5, 1.02, 0.08, [s * 0.625, 0.36, -0.12], (_p, _n) => v3(0, -1, -0.25), 1200, [0.16, 0.26])) : []),
  ];
  switch (kieu) {
    case "spiky": {
      const gai: [V3, number, number, number, number][] = [[[-0.36, 0.6, 0.3], 34, 26, 0.24, 0.5], [[0, 0.64, 0.34], 38, 0, 0.26, 0.56], [[0.36, 0.6, 0.3], 34, -26, 0.24, 0.5], [[-0.32, 0.66, -0.04], -4, 28, 0.27, 0.7], [[0, 0.7, -0.02], -2, 0, 0.29, 0.8], [[0.32, 0.66, -0.04], -4, -28, 0.27, 0.7], [[-0.24, 0.6, -0.38], -46, 16, 0.26, 0.62], [[0.24, 0.6, -0.38], -46, -16, 0.26, 0.62], [[-0.54, 0.5, 0], 0, 68, 0.21, 0.42], [[0.54, 0.5, 0], 0, -68, 0.21, 0.42]];
      return [
        khoi(1.34, 0.32, 1.32, 0.15, [0, 0.55, 0], (p, n) => v3(p.x * 0.4, 0.8, p.z * 0.4).addScaledVector(n, 0.4), 3200, [0.14, 0.26]),
        khoi(1.32, 0.72, 0.28, 0.12, [0, 0.27, -0.53], xuong, 2000, [0.18, 0.3]),
        ...gai.map(([p, rx, rz, r, h]): Manh => {
          const e = new THREE.Euler(R(rx), 0, R(rz)), truc = v3(0, 1, 0).applyEuler(e), g0 = v3(...p), tip = g0.clone().addScaledVector(truc, h * 1.04);
          return { g: trang(new THREE.ConeGeometry(r, h, 12, 5).translate(0, h / 2, 0)), m: new THREE.Matrix4().makeRotationFromEuler(e).setPosition(g0), huong: (q) => tip.clone().sub(q), so: 900, dai: [0.16, 0.34], ngon: (q) => muot(0.35, 0.95, q.clone().sub(g0).dot(truc) / h) };
        }),
      ];
    }
    case "bob":
      return [
        khoi(1.44, 0.46, 1.42, 0.22, [0, 0.56, -0.02], toa(0.12, -0.05), 5600, [0.24, 0.42]),
        ...[-1, 1].map((s) => khoi(0.22, 1.08, 1.24, 0.1, [s * 0.655, 0.06, -0.08], (p) => v3(-s * 0.25 * muot(-0.1, -0.5, p.y), -1, 0.05), 2600, [0.26, 0.44])),
        khoi(1.42, 1.12, 0.26, 0.12, [0, 0.06, -0.6], xuong, 3000, [0.26, 0.44]),
        khoi(1.16, 0.22, 0.16, 0.075, [0.02, 0.42, 0.61], (p) => v3(p.x > 0.15 ? 0.7 : -0.7, -0.75, 0), 1700, [0.18, 0.3], [0, 0, R(-4)]),
      ];
    case "pigtails":
      return [...mu(0.5), ...[-1, 1].map((s): Manh => {
        const m = new THREE.Matrix4().makeRotationZ(s * R(-28)).setPosition(s * 0.78, 0.25, -0.15), truc = v3(0, -1, 0).applyAxisAngle(v3(0, 0, 1), s * R(-28));
        return { g: trang(new THREE.CylinderGeometry(0.21, 0.11, 0.92, 16, 6).translate(0, -0.35, 0)), m, huong: () => truc.clone(), so: 1900, dai: [0.24, 0.42] };
      })];
    case "gray":
      return [...mu(0.86), khoi(1.14, 0.2, 0.26, 0.09, [0, 0.68, 0.5], (_p, n) => v3(0.9, -0.1, 0.35).addScaledVector(n, 0.1), 1300, [0.24, 0.4], [R(-10), 0, 0])];
    default:
      return mu(0.56);
  }
};
const DAM = [0.42, 0.78, 1.04, 1.22], BE = [1, 0.95, 0.7, 0];
const toc = (look: Look) => {
  const key = `${look.hair}|${look.hairColor}|${look.hairLight ?? ""}`;
  const goc = diu(look.hairColor, 0.8, 0.1), sang = look.hair === "spiky" ? diu(look.hairLight ?? "#fff1a8", 0.8, 0.1) : goc;
  const ds = () => manhToc(look.hair);
  const nen = nho(`tocN|${key}`, () => {
    const g = gop(ds().map((k) => k.g.clone().applyMatrix4(k.m)));
    const c = g.attributes.color;
    for (let i = 0; i < c.count; i++) c.setXYZ(i, goc.r * 0.5, goc.g * 0.5, goc.b * 0.5);
    return g;
  });
  const soi = nho(`tocS|${key}`, () => {
    const pos: number[] = [], nor: number[] = [], col: number[] = [], ix: number[] = [], rd = rng(41), manh = ds();
    const nguoc = manh.map((k) => k.m.clone().invert()), hopM = manh.map((k) => (k.g.computeBoundingBox(), k.g.boundingBox!.clone().expandByScalar(-0.03)));
    const a = v3(0, 0, 0), b = v3(0, 0, 0), c = v3(0, 0, 0), q = v3(0, 0, 0);
    manh.forEach((k, mi) => {
      const g = (k.g.index ? k.g.toNonIndexed() : k.g).clone().applyMatrix4(k.m), P = g.attributes.position, tong: number[] = [];
      let S = 0;
      for (let i = 0; i < P.count; i += 3) {
        a.fromBufferAttribute(P, i), b.fromBufferAttribute(P, i + 1).sub(a), c.fromBufferAttribute(P, i + 2).sub(a);
        tong.push((S += b.cross(c).length()));
      }
      for (let i = 0; i < k.so * 1.45; i++) {
        const x = rd() * S;
        let lo = 0, hi = tong.length - 1;
        while (lo < hi) tong[(lo + hi) >> 1] < x ? (lo = ((lo + hi) >> 1) + 1) : (hi = (lo + hi) >> 1);
        let u = rd(), w = rd();
        if (u + w > 1) u = 1 - u, w = 1 - w;
        a.fromBufferAttribute(P, lo * 3), b.fromBufferAttribute(P, lo * 3 + 1).sub(a), c.fromBufferAttribute(P, lo * 3 + 2).sub(a);
        const p = a.clone().addScaledVector(b, u).addScaledVector(c, w), n = b.clone().cross(c).normalize();
        // sợi mọc ở mặt trong (sát đầu, hoặc lọt trong mảnh khác) không ai thấy
        const l = rd(), l2 = rd(), l3 = rd(), l4 = rd(), l5 = rd();
        if (Math.abs(p.x) < 0.6 && Math.abs(p.y) < 0.575 && Math.abs(p.z) < 0.58) continue;
        if (nguoc.some((m, j) => j !== mi && hopM[j].containsPoint(q.copy(p).applyMatrix4(m)) && look.hair !== "spiky")) continue;
        const t = k.huong(p, n);
        t.addScaledVector(n, -t.dot(n));
        if (t.lengthSq() < 1e-5) t.copy(xuong()).addScaledVector(n, n.y);
        t.normalize();
        const ben = n.clone().cross(t).normalize(), lon = (nhieu(p.x * 6 + 3, p.y * 3, p.z * 6) - 0.5) * 1.1 + (l2 - 0.5) * 0.35; // sợi gom thành lọn
        t.addScaledVector(ben, lon).normalize();
        const L = k.dai[0] + (k.dai[1] - k.dai[0]) * l, no = 0.018 + 0.03 * l3, w0 = 0.0062 + 0.0045 * l4;
        const dd = [p.clone().addScaledVector(n, -0.01), p.clone().addScaledVector(t, L * 0.33).addScaledVector(n, no), p.clone().addScaledVector(t, L * 0.67).addScaledVector(n, no * 1.15), p.clone().addScaledVector(t, L).addScaledVector(n, no * 0.6)];
        const z = v3(0, -1, 0);
        dd[2].addScaledVector(z, 0.012), dd[3].addScaledVector(z, 0.035);
        const goc2 = (l5 - 0.5) * 1.8, be = t.clone().cross(n).normalize().multiplyScalar(Math.cos(goc2)).addScaledVector(n, Math.sin(goc2));
        const nn = n.clone().addScaledVector(ben, (l4 - 0.5) * 0.9).normalize(), sg = 0.78 + 0.44 * l2, f = k.ngon?.(p) ?? 0, v0 = pos.length / 3;
        for (let e = 0; e < 4; e++)
          for (const s of e < 3 ? [-1, 1] : [0]) {
            const r = s * w0 * BE[e];
            pos.push(dd[e].x + be.x * r, dd[e].y + be.y * r, dd[e].z + be.z * r);
            nor.push(nn.x, nn.y, nn.z);
            const h = DAM[e] * sg;
            col.push((goc.r + (sang.r - goc.r) * f) * h, (goc.g + (sang.g - goc.g) * f) * h, (goc.b + (sang.b - goc.b) * f) * h);
          }
        for (const e of [0, 1, 2, 2, 1, 3, 2, 3, 4, 4, 3, 5, 4, 5, 6]) ix.push(v0 + e);
      }
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
    g.setIndex(ix);
    return g;
  });
  return { nen, soi };
};
const TOC_NEN = new THREE.MeshPhysicalMaterial({ roughness: 0.9, clearcoat: 0, vertexColors: true });
TOC_NEN.userData.surface = "tron";
const TOC_SOI = new THREE.MeshPhysicalMaterial({ roughness: 0.46, clearcoat: 0, side: THREE.DoubleSide, vertexColors: true });
TOC_SOI.userData.nhanVat = { fur: true };
TOC_SOI.userData.surface = "toc";
const Toc = ({ look }: { look: Look }) => {
  if (look.hair === "cap") {
    const m = vl("cheo", diu(look.hairColor), 0.9);
    const vom = nho("muLuoi", () => {
      const g = trang(new THREE.SphereGeometry(0.72, 48, 20, 0, Math.PI * 2, 0, Math.PI / 2)), p = g.attributes.position, c = g.attributes.color;
      for (let i = 0; i < p.count; i++) {
        const a = Math.atan2(p.getZ(i), p.getX(i)) * 3, k = chuong(Math.sin(a), 0.12);
        p.setXYZ(i, p.getX(i) * (1 - 0.012 * k), p.getY(i), p.getZ(i) * (1 - 0.012 * k)), c.setXYZ(i, 1 - 0.35 * k, 1 - 0.35 * k, 1 - 0.35 * k);
      }
      g.computeVertexNormals();
      return g;
    });
    const luoi = nho("luoiTrai", () => hop(1.02, 0.06, 0.62, { r: 0.028, n: [18, 1, 12], keo: (p) => [0, -0.16 * (p[0] / 0.5) ** 2 * 0.6 - 0.05 * muot(-0.3, 0.3, p[2]), -0.16 * (p[0] / 0.5) ** 2 * muot(-0.1, 0.3, p[2])] }));
    return (
      <group>
        <Hinh g={vom} m={m} pos={[0, 0.5, 0]} />
        <Hinh g={luoi} m={m} pos={[0, 0.54, 0.82]} />
        <Hinh g={nho("nutMu", () => trang(new THREE.SphereGeometry(0.05, 12, 8).scale(1, 0.6, 1)))} m={m} pos={[0, 1.22, 0]} />
      </group>
    );
  }
  if (!["spiky", "bob", "short", "gray", "pigtails"].includes(look.hair)) return null;
  const { nen, soi } = toc(look);
  return (
    <group>
      <Hinh g={nen} m={TOC_NEN} />
      <mesh geometry={soi} material={TOC_SOI} castShadow raycast={() => null} />
      {look.hair === "pigtails" && [-1, 1].map((s) => <Hinh key={s} g={nho("buoc", () => trang(new THREE.TorusGeometry(0.17, 0.055, 10, 24).rotateX(Math.PI / 2)))} m={vl("vai", diu("#ff4d8b"), 0.85)} pos={[s * 0.75, 0.31, -0.15]} rot={[0, 0, s * R(-28)]} />)}
    </group>
  );
};

/** Thân thể: cùng khớp, cùng chỗ gắn đạo cụ với RobloxChar. */
export const NguoiPhim = ({ look, pose = {}, face, blink, mouth, head, body, hip, handR, handL }: CharProps) => {
  const da = mauDa(look.skin), ao = diu(look.shirt), tayA = diu(look.sleeve ?? look.shirt), quan = diu(look.pants), giay = diu(look.shoes);
  const mDa = vl("da", da, 0.56), mAo = vl("vai", ao, 0.9), mTay = vl("vai", tayA, 0.9), mQuan = vl("cheo", quan, 0.92), mGiay = vl("giay", giay, 0.6);
  const chi = (c: THREE.Color) => vl("tron", c.clone().lerp(new THREE.Color("#e9dfc8"), c.getHSL({ h: 0, s: 0, l: 0 }).l > 0.55 ? 0 : 0.45), 0.8, { k: c.getHSL({ h: 0, s: 0, l: 0 }).l > 0.55 ? 0.7 : 1 });
  const nga = vl("tron", new THREE.Color("#cfc6b2"), 0.75), hs = look.headScale ?? 1;
  const tay = (s: 1 | -1, rot: V3 = [0, 0, 0], cam?: ReactNode) => (
    <group position={[s * 1.5, 3.95, 0]} rotation={rot}>
      <Hinh g={tayAo()} m={mTay} pos={[0, -0.36, 0]} />
      <Hinh g={chiTay()} m={chi(tayA)} pos={[0, -0.36, 0]} shadow={false} />
      <Hinh g={canhTay()} m={mDa} pos={[0, -1.33, 0]} />
      {cam && <group position={[0, -2, 0]}>{cam}</group>}
    </group>
  );
  const chan = (s: 1 | -1, rot: V3 = [0, 0, 0]) => (
    <group position={[s * 0.5, 2, 0]} rotation={rot}>
      <group scale={[s, 1, 1]}>
        <Hinh g={ongQuan()} m={mQuan} pos={[0, -0.82, 0]} />
        <Hinh g={chiQuan()} m={chi(quan)} pos={[0, -0.82, 0]} shadow={false} />
      </group>
      <Hinh g={thanGiay()} m={mGiay} pos={[0, -1.78, 0.04]} />
      <Hinh g={deGiay()} m={nga} pos={[0, -1.935, 0.04]} />
    </group>
  );
  return (
    <>
      {chan(1, pose.legL)}
      {chan(-1, pose.legR)}
      <group userData={{ nguoiMac: "vai" }}>{hip}</group>
      <group position={[0, 2, 0]} rotation={pose.torso ?? [0, 0, 0]}>
        <group position={[0, -2, 0]}>
          <Hinh g={than()} m={mAo} pos={[0, 3, 0]} />
          <Hinh g={chiThan()} m={chi(ao)} pos={[0, 3, 0]} shadow={false} />
          {look.belt && (
            <>
              <Hinh g={nho("that", () => hop(2.07, 0.2, 1.07, { r: 0.07, n: [20, 2, 10], day: (p) => -0.008 * chuong(Math.abs(p[1]) - 0.07, 0.01) }))} m={vl("giay", diu(look.belt), 0.5)} pos={[0, 2.12, 0]} />
              <Hinh g={nho("khoa", () => gop([trang(new THREE.TorusGeometry(0.13, 0.024, 8, 4).rotateZ(Math.PI / 4).scale(1.15, 0.95, 1)), trang(new THREE.CylinderGeometry(0.016, 0.016, 0.2, 8).rotateZ(Math.PI / 2))]))} m={vl("tron", new THREE.Color("#b08a3e"), 0.34, { metal: 1 })} pos={[0, 2.12, 0.56]} />
            </>
          )}
          <Hinh g={coAo()} m={look.trim ? vl("vai", diu(look.trim), 0.9) : vl("vai", ao, 0.9, { k: 0.86 })} pos={[0, 4.002, 0]} /* không đặt đúng (0,4,0): bước kiểm nhận khớp cổ bằng toạ độ đó */ />
          {look.trim && (
            <>
              {[-1, 1].map((s) => <Hinh key={s} g={veCo()} m={vl("vai", diu(look.trim!), 0.9)} pos={[s * 0.24, 3.86, 0.49]} rot={[R(78), 0, R(s * 32)]} />)}
              {[3.55, 3.2, 2.85].map((y) => <Hinh key={y} g={nho("cuc", () => trang(new THREE.CylinderGeometry(0.038, 0.042, 0.022, 16).rotateX(Math.PI / 2)))} m={vl("tron", diu(look.trim!), 0.35, { coat: 0.4 })} pos={[0, y, 0.512]} shadow={false} />)}
            </>
          )}
          {look.badge && <Hinh g={nho("huyHieu", () => trang(new THREE.CylinderGeometry(0.15, 0.15, 0.05, 5).rotateX(Math.PI / 2)))} m={vl("tron", new THREE.Color("#b8923f"), 0.34, { metal: 1 })} pos={[0.5, 3.4, 0.53]} />}
          <group userData={{ nguoiMac: "vai" }}>{body}</group>
          {tay(1, pose.armL, handL)}
          {tay(-1, pose.armR, handR)}
          <group position={[0, 4, 0]} rotation={pose.head ?? [0, 0, 0]}>
            <group scale={hs}>
              <Hinh g={nho("co", () => hop(0.52, 0.26, 0.5, { r: 0.1, n: [6, 3, 6] }))} m={mDa} pos={[0, 0.06, 0]} />
              <group position={[0, 0.66, 0]}>
                <Hinh g={dauNguoi(!!look.bags)} m={mDa} />
                <group position={[0, -0.04, 0.589]}>
                  <Mat face={face ?? look.face} blink={blink} mouth={mouth ?? 0} da={da} may={diu(["cap", "none"].includes(look.hair) ? "#2a1c14" : look.hairColor, 0.8, 0.09)} />
                </group>
                <Toc look={look} />
                <group userData={{ nguoiMac: "do" }}>{head}</group>
              </group>
            </group>
          </group>
        </group>
      </group>
    </>
  );
};
