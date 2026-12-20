// Phòng dựng sẵn cho look "cine". Toạ độ Blender (x phải, y vào sâu, z lên; người lớn cao ≈ 4.9).
// Phòng kín (nắng chỉ vào qua ô cửa sổ thật khoét trên tường trái → bóng khung cửa in lên sàn/tường/sofa).
// Mọi chuyển động chỉ tính từ t; vật ngẫu nhiên dùng rng có seed.
import { useMemo } from "react";
import * as THREE from "three/webgpu";
import { color, float, mix, mx_noise_float, positionWorld, sin, smoothstep, uv, vec3 } from "three/tsl";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, rng, type V3 } from "../kit";
import type { Obstacle } from "../motion";
import { LeafyTree, SkyDome, sunDir } from "../gpu";
import { CINE_PALETTE as P, CINE_SUN, GLOW, pick, shade, useCineLook, wind as windAt, type CineHour } from "./style";
import { cineMaterial, type CineMatKind } from "./materials";
import { Cushion, Lathe, LeafCluster, RoundedBox, RoundedCylinder } from "./shapes";

/** Kích thước Blender (x, y, z) → kích thước three (x, z, y). */
const S = (x: number, y: number, z: number): V3 => [x, z, y];
const noRaycast = () => {};

/** Hộp phẳng (tường, sàn…) theo Blender: tâm c, kích thước s. */
const Slab = ({ c, s, kind = "plaster", col = P.plaster, shadow = true, name }: {
  c: V3; s: V3; kind?: CineMatKind; col?: string; shadow?: boolean; name?: string;
}) => (
  <mesh position={B(...c)} material={cineMaterial(kind, col)} castShadow={shadow} receiveShadow userData={name ? { robo: { kind: "solid", name } } : undefined}>
    <boxGeometry args={S(...s)} />
  </mesh>
);

// ---------------- kích thước phòng ----------------
const X0 = -8, X1 = 8, Y0 = -9, Y1 = 8, H = 7.5, T = 0.4; // mặt trong tường; T = bề dày
const WIN = { y0: -3.0, y1: 2.0, z0: 1.5, z1: 6.0 }; // ô cửa sổ trên tường trái (x = X0)
const SOFA = { x: -0.5, y: 6.65, w: 6.4, d: 2.4 };

/** Thanh treo rèm (Blender): tâm, dài theo y, bán kính. Rèm (Curtain, agent khác) treo dưới thanh này, phía trong phòng. */
export const CURTAIN_ROD = {
  x: X0 + 0.32,
  y: (WIN.y0 + WIN.y1) / 2,
  z: WIN.z1 + 0.42,
  len: WIN.y1 - WIN.y0 + 2.0,
  r: 0.045,
  /** mép trên rèm (ngay dưới khoen) */
  hangZ: WIN.z1 + 0.36,
  /** khoảng y rèm che khi kéo kín */
  y0: WIN.y0 - 0.9,
  y1: WIN.y1 + 0.9,
};

const sunMorning = sunDir(CINE_SUN.morning.elev, CINE_SUN.morning.az);
/** Hướng tia nắng buổi sáng (Blender x, y, z — chiều ánh sáng đi, đã chuẩn hoá). */
const SUNBEAM: V3 = [-sunMorning.x, sunMorning.z, -sunMorning.y]; // three (x, y, z) → Blender (x, −z, y), đảo chiều

/** Thông số phòng CineLivingRoom (Blender): chỗ ngồi sofa (seatL còn trống, nắng chiếu), mặt ngồi cao seatZ,
 *  ô cửa sổ, bàn trà, gợi ý camera. Dùng để đặt nhân vật / FX. */
export const CINE_LIVING = {
  seatL: [-1.9, 6.2] as const,
  seatR: [1.0, 6.2] as const,
  seatZ: 1.45,
  /** chỗ ngồi đầy đủ (x, y, z mặt đệm) */
  seats: { L: [-1.9, 6.2, 1.45] as const, R: [1.0, 6.2, 1.45] as const },
  /** tựa lưng sofa: y mặt trước đệm tựa, z giữa đệm tựa */
  backrest: { y: SOFA.y + SOFA.d / 2 - 0.85, z: 2.15 },
  window: { x: X0, ...WIN },
  /** tâm ô cửa (mặt tường trong), rộng (theo y), cao (theo z) */
  windowCenter: [X0, (WIN.y0 + WIN.y1) / 2, (WIN.z0 + WIN.z1) / 2] as const,
  windowSize: [WIN.y1 - WIN.y0, WIN.z1 - WIN.z0] as const,
  table: [-0.2, 3.4, 1.2] as const,
  /** mặt bàn trà: tâm (x, y, z mặt) + kích thước (x, y) */
  tableTop: { c: [-0.2, 3.4, 1.2] as const, size: [3.0, 1.6] as const },
  /** hướng tia nắng buổi sáng (Blender, chiều ánh sáng đi); sunPatch = tâm vệt nắng trên sàn */
  sunbeam: SUNBEAM,
  sunPatch: (() => {
    const c = [X0, (WIN.y0 + WIN.y1) / 2, (WIN.z0 + WIN.z1) / 2];
    const k = c[2] / -SUNBEAM[2];
    return [c[0] + SUNBEAM[0] * k, c[1] + SUNBEAM[1] * k, 0] as const;
  })(),
  curtainRod: CURTAIN_ROD,
  bounds: { x0: X0, x1: X1, y0: Y0, y1: Y1, h: H },
  cam: { p: [7.2, -8.4, 4.6] as V3, g: [-2.8, 1.3, 1.6] as V3, lens: 22 },
  /** vật cản trên sàn (sofa, bàn trà, giá sách, chậu cây) cho walk {avoid} / route(): đi vòng, không xuyên đồ */
  solids: [
    { box: [SOFA.x - SOFA.w / 2, SOFA.y - SOFA.d / 2, SOFA.x + SOFA.w / 2, SOFA.y + SOFA.d / 2] },
    { box: [-0.2 - 1.5, 3.4 - 0.8, -0.2 + 1.5, 3.4 + 0.8] },
    { box: [-5.3 - 1.4, 7.5 - 0.6, -5.3 + 1.4, Y1] },
    { at: [-6.7, 4.4], r: 0.8 },
  ] as Obstacle[],
};

// ---------------- vỏ phòng ----------------
const Shell = () => {
  const wy = WIN.y1 - WIN.y0;
  const wl = X0 - T / 2;
  return (
    <>
      <Slab c={[0, 0, -0.1]} s={[X1 - X0 + 2 * T, Y1 - Y0 + 2 * T, 0.2]} kind="floor" col={P.oak} />
      <Slab c={[0, 0, H + 0.15]} s={[X1 - X0 + 2 * T, Y1 - Y0 + 2 * T, 0.3]} col={P.cream} />
      <Slab c={[0, Y1 + T / 2, H / 2]} s={[X1 - X0 + 2 * T, T, H]} name="tường" />
      <Slab c={[0, Y0 - T / 2, H / 2]} s={[X1 - X0 + 2 * T, T, H]} />
      <Slab c={[X1 + T / 2, 0, H / 2]} s={[T, Y1 - Y0, H]} name="tường" />
      {/* tường trái có ô cửa thật: 4 mảng quanh lỗ */}
      <Slab c={[wl, (Y0 + WIN.y0) / 2, H / 2]} s={[T, WIN.y0 - Y0, H]} name="tường" />
      <Slab c={[wl, (WIN.y1 + Y1) / 2, H / 2]} s={[T, Y1 - WIN.y1, H]} name="tường" />
      <Slab c={[wl, (WIN.y0 + WIN.y1) / 2, WIN.z0 / 2]} s={[T, wy, WIN.z0]} name="tường" />
      <Slab c={[wl, (WIN.y0 + WIN.y1) / 2, (WIN.z1 + H) / 2]} s={[T, wy, H - WIN.z1]} name="tường" />
      <Trim />
      <WindowFrame />
    </>
  );
};

/** Len chân tường + phào trần (sơn kem bóng). */
const Trim = () => {
  const c = P.cream;
  const runs: { c: V3; s: V3 }[] = [];
  const along = (x0: number, x1: number, y: number, inward: number, z: number, h: number, d: number) =>
    runs.push({ c: [(x0 + x1) / 2, y + (inward * d) / 2, z], s: [x1 - x0, d, h] });
  const acrossY = (y0: number, y1: number, x: number, inward: number, z: number, h: number, d: number) =>
    runs.push({ c: [x + (inward * d) / 2, (y0 + y1) / 2, z], s: [d, y1 - y0, h] });
  // len chân tường (cao 0.38) và phào trần hai bậc
  for (const [z, h, d] of [[0.19, 0.38, 0.09], [H - 0.14, 0.28, 0.16], [H - 0.34, 0.12, 0.08]] as const) {
    along(X0, X1, Y1, -1, z, h, d);
    acrossY(Y0, Y1, X1, -1, z, h, d);
    if (z < 1) {
      acrossY(Y0, WIN.y0, X0, 1, z, h, d);
      acrossY(WIN.y1, Y1, X0, 1, z, h, d);
    } else acrossY(Y0, Y1, X0, 1, z, h, d);
  }
  return (
    <>
      {runs.map((r, i) => (
        <RoundedBox key={i} size={S(...r.s)} pos={B(...r.c)} bevel={0.025} kind="varnish" color={c} />
      ))}
    </>
  );
};

/** Khung cửa sổ (trắng kem) chữ thập + kính + bậu cửa trong phòng. */
const WindowFrame = () => {
  const x = X0 - T / 2;
  const cy = (WIN.y0 + WIN.y1) / 2, cz = (WIN.z0 + WIN.z1) / 2;
  const wy = WIN.y1 - WIN.y0, wz = WIN.z1 - WIN.z0;
  const f = 0.16, d = 0.2;
  const bars: { c: V3; s: V3 }[] = [
    { c: [x, cy, WIN.z0 + f / 2], s: [d, wy, f] },
    { c: [x, cy, WIN.z1 - f / 2], s: [d, wy, f] },
    { c: [x, WIN.y0 + f / 2, cz], s: [d, f, wz] },
    { c: [x, WIN.y1 - f / 2, cz], s: [d, f, wz] },
    { c: [x, cy, WIN.z0 + wz * 0.62], s: [d * 0.8, wy, 0.1] }, // thanh ngang
    { c: [x, cy, cz], s: [d * 0.8, 0.1, wz] }, // thanh dọc
  ];
  return (
    <group userData={{ robo: { kind: "solid", name: "cửa sổ" } }}>
      {bars.map((b, i) => (
        <RoundedBox key={i} size={S(...b.s)} pos={B(...b.c)} bevel={0.02} kind="varnish" color={P.cream} />
      ))}
      <mesh position={B(x - 0.03, cy, cz)} rotation={[0, Math.PI / 2, 0]} material={cineMaterial("glass", "#dfeeff")} raycast={noRaycast}>
        <planeGeometry args={[wy, wz]} />
      </mesh>
      {/* bậu cửa nhô vào phòng */}
      <RoundedBox size={S(0.6, wy + 0.5, 0.12)} pos={B(X0 + 0.1, cy, WIN.z0 - 0.04)} bevel={0.03} kind="varnish" color={P.cream} />
      <RoundedBox size={S(0.08, wy + 0.3, 0.3)} pos={B(X0 + 0.04, cy, WIN.z0 - 0.25)} bevel={0.02} kind="varnish" color={P.cream} />
      {/* thanh treo rèm + 2 giá đỡ + 2 núm đầu */}
      <mesh position={B(CURTAIN_ROD.x, CURTAIN_ROD.y, CURTAIN_ROD.z)} rotation={[Math.PI / 2, 0, 0]} material={cineMaterial("varnish", P.walnut)} castShadow receiveShadow>
        <cylinderGeometry args={[CURTAIN_ROD.r, CURTAIN_ROD.r, CURTAIN_ROD.len, 14]} />
      </mesh>
      {[-1, 1].map((sg) => (
        <group key={sg}>
          <mesh position={B(CURTAIN_ROD.x, CURTAIN_ROD.y + (sg * CURTAIN_ROD.len) / 2, CURTAIN_ROD.z)} material={cineMaterial("varnish", P.walnut)} castShadow>
            <sphereGeometry args={[0.1, 16, 12]} />
          </mesh>
          <RoundedBox size={S(0.34, 0.06, 0.08)} pos={B(X0 + 0.17, CURTAIN_ROD.y + sg * (CURTAIN_ROD.len / 2 - 0.4), CURTAIN_ROD.z)} bevel={0.02} kind="varnish" color={P.walnut} />
        </group>
      ))}
    </group>
  );
};

// ---------------- vườn ngoài cửa ----------------
const hedgeGeo = (() => {
  let g: THREE.BufferGeometry | null = null;
  return () => {
    if (g) return g;
    g = mergeVertices(new THREE.IcosahedronGeometry(1, 3).deleteAttribute("normal").deleteAttribute("uv"));
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const k = 0.85 + rng(i * 13 + 5)() * 0.3;
      p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * 0.8, p.getZ(i) * k);
    }
    g.computeVertexNormals();
    return g;
  };
})();
const gardenMats = (() => {
  let m: { ground: THREE.Material; hedge: THREE.Material; canopy: THREE.Material; canopyFar: THREE.Material; backdrop: THREE.Material } | null = null;
  return () => {
    if (m) return m;
    const ground = new THREE.MeshStandardNodeMaterial({ roughness: 0.95 });
    ground.colorNode = mix(color("#4c7a2c"), color("#79a044"), mx_noise_float(positionWorld.mul(0.3)).mul(0.5).add(0.5));
    const hedge = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
    hedge.colorNode = mix(color("#2f5a24"), color("#5f8f3a"), mx_noise_float(positionWorld.mul(2.2)).mul(0.5).add(0.5));
    // tán cây: xanh vàng sáng, tự phát sáng nhẹ (trời hắt) → không sẫm thành mảng đen khi ngược sáng
    const canopy = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    canopy.colorNode = mix(color("#4f8a30"), color("#9cc456"), mx_noise_float(positionWorld.mul(0.9)).mul(0.5).add(0.5));
    canopy.emissiveNode = color("#5d8f3c").mul(0.25);
    const canopyFar = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    canopyFar.colorNode = mix(color("#6d9a5a"), color("#a9c98a"), mx_noise_float(positionWorld.mul(0.6)).mul(0.5).add(0.5));
    canopyFar.emissiveNode = color("#8fb5a0").mul(0.35); // phối cảnh khí quyển: xa → nhạt, ngả xanh trời
    // phông trời: dải màu dọc (chân trời kem ấm → xanh trời), rặng cây xa mờ ở dưới; không nhận đèn → kiểm soát độ sáng
    const backdrop = new THREE.MeshBasicNodeMaterial();
    const v = uv().y, u = uv().x;
    const sky = mix(color("#f4ead2"), color("#8fbbe6"), smoothstep(0.32, 0.85, v));
    const ridge = smoothstep(0.0, 0.015, sin(u.mul(40)).mul(0.015).add(mx_noise_float(vec3(u.mul(14), 0, 0)).mul(0.03)).add(0.36).sub(v));
    backdrop.colorNode = mix(sky, color("#93b48c"), ridge).mul(1.25);
    m = { ground, hedge, canopy, canopyFar, backdrop };
    return m;
  };
})();

const Garden = ({ t, wind }: { t: number; wind: number }) => {
  const m = gardenMats();
  const blobs = useMemo(() => {
    const r = rng(77);
    return Array.from({ length: 14 }, (_, i) => ({ p: B(-12 - r() * 1.5, -8 + i * 1.6 + r() * 0.6, 0.6), s: 1.1 + r() * 0.6 }));
  }, []);
  const w = windAt(t, [-18, 4], wind);
  return (
    <group raycast={noRaycast}>
      <mesh position={B(-40, 0, -0.02)} rotation={[-Math.PI / 2, 0, 0]} material={m.ground} receiveShadow raycast={noRaycast}>
        <planeGeometry args={[64, 120]} />
      </mesh>
      {blobs.map((b, i) => (
        <mesh key={i} geometry={hedgeGeo()} material={m.hedge} position={b.p} scale={b.s} castShadow receiveShadow raycast={noRaycast} />
      ))}
      <SoftTree at={[-19, 4.5]} h={8.5} seed={3} sway={w.sway} mat={m.canopy} />
      <SoftTree at={[-26, -6]} h={10} seed={8} sway={w.sway * 0.8} mat={m.canopyFar} />
      <SoftTree at={[-30, 9]} h={11} seed={12} sway={w.sway * 0.7} mat={m.canopyFar} />
      {/* phông trời + rặng cây xa: dải sáng mềm, không cháy (thay cho SkyDome HDR bị trắng xoá qua ô cửa) */}
      <mesh position={B(-36, 0, 12)} rotation={[0, Math.PI / 2, 0]} material={m.backdrop} raycast={noRaycast}>
        <planeGeometry args={[120, 34]} />
      </mesh>
    </group>
  );
};

/** Cây vườn tròn mềm: thân + tán gồm vài khối lá phồng (không tách lá → không thành mảng rách tối khi nhìn ngược nắng). */
const SoftTree = ({ at, h, seed, sway, mat }: { at: [number, number]; h: number; seed: number; sway: number; mat: THREE.Material }) => {
  const puffs = useMemo(() => {
    const r = rng(seed * 11 + 1);
    return Array.from({ length: 7 }, (_, i) => {
      const a = (i / 7) * Math.PI * 2 + r();
      const rad = i === 0 ? 0 : h * (0.16 + r() * 0.1);
      return { p: [Math.cos(a) * rad, h * (0.62 + r() * 0.22) + (i === 0 ? h * 0.12 : 0), Math.sin(a) * rad] as V3, s: h * (0.2 + r() * 0.08) };
    });
  }, [h, seed]);
  return (
    <group position={B(at[0], at[1], 0)} rotation={[sway * 0.02, 0, sway * 0.025]}>
      <mesh position={[0, h * 0.3, 0]} material={cineMaterial("varnish", "#6b4a32")} castShadow>
        <cylinderGeometry args={[h * 0.025, h * 0.04, h * 0.6, 10]} />
      </mesh>
      {puffs.map((p, i) => (
        <mesh key={i} geometry={hedgeGeo()} material={mat} position={p.p} scale={p.s} castShadow receiveShadow raycast={noRaycast} />
      ))}
    </group>
  );
};

// ---------------- đồ đạc ----------------
const Sofa = () => {
  const { x, y, w, d } = SOFA;
  const col = P.teal;
  const arm = 0.75;
  const inner = w - 2 * arm;
  const back = y + d / 2 - 0.35;
  return (
    <group userData={{ robo: { kind: "solid", name: "sofa" } }}>
      {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([sx, sy], i) => (
        <RoundedCylinder key={i} rTop={0.11} rBottom={0.07} h={0.26} pos={B(x + sx * (w / 2 - 0.3), y + sy * (d / 2 - 0.3), 0.13)} kind="varnish" color={P.walnut} bevel={0.02} seg={12} />
      ))}
      <RoundedBox size={S(w, d, 0.7)} pos={B(x, y, 0.26 + 0.35)} bevel={0.18} kind="fabric" color={shade(col, 0.85)} />
      {[-1, 1].map((s) => (
        <RoundedBox key={s} size={S(arm, d, 1.25)} pos={B(x + s * (w / 2 - arm / 2), y, 0.26 + 0.62 + 0.2)} bevel={0.3} kind="fabric" color={col} />
      ))}
      <RoundedBox size={S(inner, 0.6, 1.55)} pos={B(x, back, 0.96 + 0.75)} bevel={0.25} kind="fabric" color={shade(col, 0.9)} />
      {/* đệm ngồi + đệm tựa (2 chỗ) */}
      {[-1, 1].map((s) => (
        <group key={s}>
          <Cushion size={[inner / 2 - 0.04, 0.5, d - 0.55]} pos={B(x + (s * inner) / 4, y - 0.22, 1.18)} puff={0.45} color={col} />
          <Cushion size={[inner / 2 - 0.08, 1.45, 0.55]} pos={B(x + (s * inner) / 4, back - 0.5, 2.15)} rot={[-0.16, 0, 0]} puff={0.7} color={col} />
        </group>
      ))}
      {/* gối ôm chỉ ở đầu phải — chỗ bên trái để trống cho nhân vật */}
      <Cushion size={[1.05, 1.05, 0.34]} pos={B(x + inner / 2 - 0.45, back - 1.05, 1.95)} rot={[-0.3, 0.35, 0.12]} puff={0.9} color={P.mustard} />
      <Cushion size={[0.9, 0.9, 0.3]} pos={B(x + inner / 2 - 1.15, back - 1.0, 1.85)} rot={[-0.25, -0.15, -0.1]} puff={0.9} color={P.berry} />
    </group>
  );
};

const CoffeeTable = () => {
  const [tx, ty, tz] = CINE_LIVING.table;
  const legs: [number, number][] = [[-1, -1], [1, -1], [-1, 1], [1, 1]];
  return (
    <group userData={{ robo: { kind: "solid", name: "bàn trà" } }}>
      <RoundedBox size={S(3.0, 1.6, 0.16)} pos={B(tx, ty, tz - 0.08)} bevel={0.06} kind="varnish" color={P.walnut} />
      <RoundedBox size={S(2.6, 1.3, 0.08)} pos={B(tx, ty, 0.35)} bevel={0.03} kind="varnish" color={P.walnut} />
      {legs.map(([sx, sy], i) => (
        <RoundedCylinder key={i} rTop={0.08} rBottom={0.055} h={tz - 0.16} pos={B(tx + sx * 1.3, ty + sy * 0.65, (tz - 0.16) / 2)} kind="varnish" color={P.walnut} bevel={0.015} seg={12} />
      ))}
      {/* tách trà + đĩa */}
      <group position={B(tx - 0.5, ty - 0.15, tz)}>
        <Lathe profile={[[0, 0], [0.26, 0.005], [0.3, 0.03], [0.29, 0.045], [0.18, 0.03], [0, 0.03]]} kind="ceramic" color={P.cream} />
        <Lathe profile={[[0, 0.03], [0.1, 0.035], [0.15, 0.08], [0.17, 0.24], [0.155, 0.245], [0.145, 0.1], [0.09, 0.07], [0, 0.07]]} kind="ceramic" color={P.cream} />
        <mesh position={[0.18, 0.15, 0]} material={cineMaterial("ceramic", P.cream)} castShadow>
          <torusGeometry args={[0.055, 0.016, 8, 16, Math.PI * 1.3]} />
        </mesh>
        <mesh position={[0, 0.215, 0]} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("ceramic", "#7a4a22")}>
          <circleGeometry args={[0.145, 20]} />
        </mesh>
      </group>
      <RoundedBox size={S(0.75, 1.0, 0.12)} pos={B(tx + 0.6, ty + 0.1, tz + 0.06)} rot={[0, 0.25, 0]} bevel={0.02} kind="paper" color={P.navy} />
      <RoundedBox size={S(0.65, 0.9, 0.08)} pos={B(tx + 0.62, ty + 0.12, tz + 0.16)} rot={[0, 0.4, 0]} bevel={0.015} kind="paper" color={P.terracotta} />
    </group>
  );
};

const Books = ({ shelves, x0, x1, y, depth, seed }: { shelves: number[]; x0: number; x1: number; y: number; depth: number; seed: number }) => {
  const mesh = useMemo(() => {
    const r = rng(seed);
    const items: { p: V3; s: V3; ry: number; rz: number; c: string }[] = [];
    const cols = [P.berry, P.navy, P.mustard, P.sage, P.terracotta, P.linen, P.teal, P.ink, P.cream];
    for (const z of shelves) {
      let x = x0 + 0.05;
      while (x < x1 - 0.2) {
        if (r() < 0.12) {
          x += 0.25 + r() * 0.3; // khoảng trống
          continue;
        }
        const w = 0.1 + r() * 0.12;
        const h = 0.75 + r() * 0.35;
        const dd = depth * (0.7 + r() * 0.2);
        const lean = x > x1 - 0.6 && r() < 0.5 ? 0.18 : 0;
        items.push({ p: B(x + w / 2, y, z + h / 2), s: S(w, dd, h), ry: 0, rz: lean, c: pick(Math.floor(r() * 1e6), cols) });
        x += w + 0.01;
      }
    }
    const m = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), cineMaterial("paper", "#ffffff"), items.length);
    const o = new THREE.Object3D();
    const c = new THREE.Color();
    items.forEach((it, i) => {
      o.position.set(...it.p);
      o.rotation.set(0, it.ry, it.rz);
      o.scale.set(...it.s);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, c.set(it.c));
    });
    m.castShadow = true;
    m.receiveShadow = true;
    return m;
  }, [shelves, x0, x1, y, depth, seed]);
  return <primitive object={mesh} />;
};

const SHELF = { x: -5.3, y: 7.5, w: 2.8, d: 0.95, h: 6.0 };
const SHELF_Z = [0.25, 1.65, 3.0, 4.35];
const Bookshelf = () => {
  const { x, y, w, d, h } = SHELF;
  const c = P.walnut;
  const th = 0.1;
  return (
    <group userData={{ robo: { kind: "solid", name: "giá sách" } }}>
      {[-1, 1].map((s) => (
        <RoundedBox key={s} size={S(th, d, h)} pos={B(x + s * (w / 2 - th / 2), y, h / 2)} bevel={0.02} kind="varnish" color={c} />
      ))}
      <RoundedBox size={S(w, d + 0.06, th * 1.2)} pos={B(x, y - 0.03, h - th * 0.6)} bevel={0.03} kind="varnish" color={c} />
      <RoundedBox size={S(w - 0.1, 0.05, h)} pos={B(x, y + d / 2 - 0.03, h / 2)} bevel={0.01} kind="varnish" color={shade(c, 0.8)} />
      {SHELF_Z.map((z) => (
        <RoundedBox key={z} size={S(w - 2 * th, d - 0.06, 0.09)} pos={B(x, y - 0.02, z - 0.045)} bevel={0.02} kind="varnish" color={c} />
      ))}
      <Books shelves={SHELF_Z.slice(0, 3).map((z) => z + 0.001)} x0={x - w / 2 + th} x1={x + w / 2 - th} y={y - 0.04} depth={d} seed={21} />
      <Clutter seed={5} at={[x, y - 0.1, SHELF_Z[3]]} area={[w - 0.5, 0.5]} n={3} />
      <Clutter seed={9} at={[x, y - 0.1, h]} area={[w - 0.6, 0.4]} n={2} />
    </group>
  );
};

/** Vài đồ lặt vặt đặt ngẫu nhiên có seed trên một mặt phẳng: at = tâm mặt (Blender x, y, z mặt đặt),
 *  area = [rộng x, sâu y], n = số món (bình gốm, chồng sách, nến, quả cầu, hộp nhỏ). */
export const Clutter = ({ seed, at, area = [1, 1], n = 3 }: { seed: number; at: readonly [number, number, number]; area?: readonly [number, number]; n?: number }) => {
  const items = useMemo(() => {
    const r = rng(seed * 31 + 7);
    return Array.from({ length: n }, (_, i) => ({
      x: at[0] + (n === 1 ? 0 : ((i + 0.5) / n - 0.5) * area[0]) + (r() - 0.5) * 0.15,
      y: at[1] + (r() - 0.5) * area[1],
      kind: Math.floor(r() * 5),
      c: pick(Math.floor(r() * 1e6), [P.terracotta, P.sage, P.cream, P.mustard, P.navy, P.berry]),
      s: 0.8 + r() * 0.4,
      a: r() * Math.PI * 2,
    }));
  }, [seed, at, area, n]);
  return (
    <>
      {items.map((it, i) => {
        const p = B(it.x, it.y, at[2]);
        const s = it.s;
        switch (it.kind) {
          case 0:
            return <Lathe key={i} pos={p} profile={[[0, 0], [0.14 * s, 0], [0.2 * s, 0.18 * s], [0.12 * s, 0.42 * s], [0.08 * s, 0.5 * s], [0.07 * s, 0.48 * s]]} kind="ceramic" color={it.c} />;
          case 1:
            return (
              <group key={i} position={p} rotation={[0, it.a, 0]}>
                <RoundedBox size={[0.7 * s, 0.1, 0.5 * s]} pos={[0, 0.05, 0]} bevel={0.015} kind="paper" color={it.c} />
                <RoundedBox size={[0.6 * s, 0.09, 0.45 * s]} pos={[0.03, 0.145, 0]} rot={[0, 0.2, 0]} bevel={0.015} kind="paper" color={shade(it.c, 0.7, 0.8)} />
              </group>
            );
          case 2:
            return <RoundedCylinder key={i} rTop={0.08 * s} h={0.3 * s} pos={[p[0], p[1] + 0.15 * s, p[2]]} kind="paper" color={P.cream} bevel={0.01} seg={14} />;
          case 3:
            return (
              <mesh key={i} position={[p[0], p[1] + 0.13 * s, p[2]]} material={cineMaterial("ceramic", it.c)} castShadow receiveShadow>
                <sphereGeometry args={[0.13 * s, 20, 14]} />
              </mesh>
            );
          default:
            return <RoundedBox key={i} size={[0.35 * s, 0.25 * s, 0.3 * s]} pos={[p[0], p[1] + 0.125 * s, p[2]]} rot={[0, it.a, 0]} bevel={0.03} kind="varnish" color={it.c} />;
        }
      })}
    </>
  );
};

const PLANT = { x: -6.7, y: 4.4 };
const Plant = ({ t, wind }: { t: number; wind: number }) => {
  const leaves = useMemo(() => {
    const r = rng(42);
    return Array.from({ length: 34 }, (_, i) => {
      const a = (i / 34) * Math.PI * 2 * 3.1 + r() * 0.6;
      const tilt = 0.25 + r() * 0.95;
      return { p: [Math.cos(a) * 0.08, 0.1 + r() * 0.5, Math.sin(a) * 0.08] as V3, r: [tilt, a, (r() - 0.5) * 0.4] as V3, s: 0.75 + r() * 0.55 };
    });
  }, []);
  const w = windAt(t, [PLANT.x, PLANT.y], wind * 0.25); // trong nhà: gió lọt qua khe cửa, rất nhẹ
  return (
    <group position={B(PLANT.x, PLANT.y, 0)} userData={{ robo: { kind: "solid", name: "chậu cây" } }}>
      <Lathe profile={[[0, 0], [0.42, 0], [0.48, 0.08], [0.6, 1.0], [0.66, 1.05], [0.66, 1.12], [0.56, 1.12], [0.5, 1.0], [0, 0.98]]} kind="ceramic" color={P.terracotta} />
      <mesh position={[0, 1.0, 0]} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("rug", "#3a2a1e")}>
        <circleGeometry args={[0.54, 20]} />
      </mesh>
      <group position={[0, 1.0, 0]} rotation={[w.sway * 0.03, 0, w.sway * 0.04]}>
        <LeafCluster leaves={leaves} color={P.leaf} len={1.25} wid={0.5} curl={0.3} />
      </group>
    </group>
  );
};

const paintingMat = (() => {
  let m: THREE.Material | null = null;
  return () => {
    if (m) return m;
    const mm = new THREE.MeshStandardNodeMaterial({ roughness: 0.75 });
    const u = uv().x, v = uv().y;
    const sky = mix(color(P.sun), color(P.sky), smoothstep(0.45, 1.0, v));
    const hill1 = smoothstep(0.0, 0.01, sin(u.mul(5.0)).mul(0.07).add(0.42).sub(v));
    const hill2 = smoothstep(0.0, 0.01, sin(u.mul(3.0).add(2.0)).mul(0.09).add(0.3).sub(v));
    const sun = float(1).sub(smoothstep(0.07, 0.08, vec3(u.sub(0.7), v.sub(0.66).mul(0.8), 0).length()));
    const c0 = mix(mix(mix(sky, color(P.mustard), sun), color(P.sage), hill1), color(P.teal), hill2);
    mm.colorNode = c0.mul(mx_noise_float(positionWorld.mul(60)).mul(0.05).add(1)); // vết cọ
    m = mm;
    return m;
  };
})();

const Painting = () => (
  <group position={B(SOFA.x, Y1 - 0.06, 4.6)} userData={{ robo: { kind: "solid", name: "tranh" } }}>
    <RoundedBox size={S(3.0, 0.1, 1.9)} bevel={0.03} kind="varnish" color={P.walnut} />
    <mesh position={[0, 0, 0.052]} material={paintingMat()} receiveShadow>
      <planeGeometry args={[2.75, 1.65]} />
    </mesh>
  </group>
);

const lampShade = (() => {
  let m: THREE.MeshStandardNodeMaterial | null = null;
  return () => {
    if (m) return m;
    m = new THREE.MeshStandardNodeMaterial({ color: P.linen, roughness: 0.9, side: THREE.DoubleSide });
    m.emissive = new THREE.Color(P.lamp);
    return m;
  };
})();

const FloorLamp = ({ on }: { on: boolean }) => {
  const m = lampShade();
  m.emissiveIntensity = on ? GLOW.lamp : 0.05;
  const p = B(3.65, 7.1, 0);
  return (
    <group position={p} userData={{ robo: { kind: "solid", name: "đèn cây" } }}>
      <RoundedCylinder rTop={0.36} h={0.08} pos={[0, 0.04, 0]} kind="varnish" color={P.ink} bevel={0.02} />
      <RoundedCylinder rTop={0.04} h={4.3} pos={[0, 2.2, 0]} kind="varnish" color={P.ink} bevel={0.01} seg={10} />
      <mesh position={[0, 4.45, 0]} material={m} castShadow={false}>
        <cylinderGeometry args={[0.38, 0.6, 0.75, 28, 1, true]} />
      </mesh>
      {on && <pointLight position={[0, 4.3, 0]} color={P.lamp} intensity={22} distance={16} decay={2} />}
    </group>
  );
};

// ---------------- ánh sáng ----------------
const RoomLights = ({ hour }: { hour: CineHour }) =>
  useCineLook() === "bright" && hour !== "night" ? <BrightLivingLights hour={hour} /> : <FilmLivingLights hour={hour} />;

/** Look "bright": nắng chỉ còn vệt dịu, trời + nảy gỗ ấm mạnh (cảm giác GI), key lớn mềm từ phía cửa sổ, fill từ camera. */
const BrightLivingLights = ({ hour }: { hour: CineHour }) => {
  const s = CINE_SUN[hour];
  const d = sunDir(s.elev, s.az);
  const wy = (WIN.y0 + WIN.y1) / 2;
  return (
    <>
      <directionalLight
        position={d.clone().multiplyScalar(30).toArray()}
        intensity={s.power * 1.5}
        color="#fff1dc"
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-14}
        shadow-camera-right={14}
        shadow-camera-top={14}
        shadow-camera-bottom={-14}
        shadow-camera-near={1}
        shadow-camera-far={70}
        shadow-bias={-0.0003}
        shadow-normalBias={0.025}
        shadow-radius={6}
      />
      <hemisphereLight args={["#eef4ff", "#e2a86e", 1.55]} />
      <directionalLight position={B(X0 - 12, wy - 6, 12)} intensity={1.5} color="#fff6ea" />
      <pointLight position={B(X0 + 1.4, wy, (WIN.z0 + WIN.z1) / 2)} color="#f4f8ff" intensity={14} distance={18} decay={1.3} />
      <directionalLight position={B(4, -18, 8)} intensity={0.9} color="#fff4e6" />
      <pointLight position={B(0, 0, 0.6)} color="#ffcf98" intensity={10} distance={0} decay={1.0} />
    </>
  );
};

const FilmLivingLights = ({ hour }: { hour: CineHour }) => {
  const s = CINE_SUN[hour];
  const d = sunDir(s.elev, s.az);
  const night = hour === "night";
  // điểm nắng rơi trên sàn (đi từ tâm cửa sổ theo hướng tia) → đặt đèn "nảy" ấm ở đó (thay cho GI)
  const wc = new THREE.Vector3(...B(X0, (WIN.y0 + WIN.y1) / 2, (WIN.z0 + WIN.z1) / 2));
  const k = Math.min(wc.y / Math.max(0.05, d.y), 14);
  const hit = wc.clone().sub(d.clone().multiplyScalar(k));
  hit.y = 0.9;
  return (
    <>
      <directionalLight
        position={d.clone().multiplyScalar(30).toArray()}
        intensity={s.power * (night ? 1 : 3.4)}
        color={s.color}
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-14}
        shadow-camera-right={14}
        shadow-camera-top={14}
        shadow-camera-bottom={-14}
        shadow-camera-near={1}
        shadow-camera-far={70}
        shadow-bias={-0.0003}
        shadow-normalBias={0.025}
        shadow-radius={2}
      />
      {/* trời hắt chung: lạnh ở trên, sàn gỗ hắt ấm ở dưới (thấp để bóng còn sâu) */}
      <hemisphereLight args={[s.sky, "#c08a58", s.fill * 0.4]} />
      {/* nắng nảy từ vệt sáng trên sàn: ấm, cao ~2.6 và tắt dần rộng → không thành đốm */}
      <pointLight position={[hit.x, 2.6, hit.z]} color={night ? "#6f7fb0" : "#ffc690"} intensity={night ? 2 : 9 * (s.power / 5)} distance={0} decay={1.2} />
      {/* trời hắt qua ô cửa: lạnh, sáng tường gần cửa */}
      <pointLight position={B(X0 + 1.0, (WIN.y0 + WIN.y1) / 2, 4.0)} color={s.sky} intensity={night ? 1.5 : 10} distance={14} decay={1.5} />
      <pointLight position={B(X0 + 3.2, (WIN.y0 + WIN.y1) / 2 - 2.5, 3.2)} color={s.sky} intensity={night ? 0.5 : 4} distance={16} decay={1.4} />
    </>
  );
};

/** Phòng khách cine dựng sẵn: tường có ô cửa sổ thật (khung, kính, bậu; nắng in bóng khung lên sàn/tường), len chân
 *  tường, phào trần, sofa phồng (chỗ trái để trống: CINE_LIVING.seatL), thảm, bàn trà + tách trà, giá sách, chậu cây,
 *  tranh, đèn cây, vườn + trời ngoài cửa. Đã gồm ánh sáng (không thêm DayLights). hour đổi nắng; wind = sức gió (0…2). */
export const CineLivingRoom = ({ t, hour = "morning", wind = 1 }: { t: number; hour?: CineHour; wind?: number }) => {
  const s = CINE_SUN[hour];
  const night = hour === "night";
  return (
    <>
      <SkyDome elev={night ? -4 : s.elev} az={s.az} haze={hour === "afternoon" ? 3.6 : 2.6} />
      <RoomLights hour={hour} />
      <Shell />
      <Garden t={t} wind={wind} />
      <mesh position={B(-0.5, 4.3, 0.02)} material={cineMaterial("rug", P.terracotta)} receiveShadow userData={{ robo: { kind: "solid", name: "thảm" } }}>
        <boxGeometry args={S(7.6, 5.4, 0.04)} />
      </mesh>
      <Sofa />
      <CoffeeTable />
      <Bookshelf />
      <Plant t={t} wind={wind} />
      <Painting />
      <FloorLamp on={night} />
      <Clutter seed={2} at={[-3.6, 7.3, 0]} area={[0.6, 0.4]} n={1} />
    </>
  );
};
