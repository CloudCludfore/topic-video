// Thêm bối cảnh dựng sẵn cho look "cine" (cùng chuẩn CineLivingRoom): phòng ngủ, lớp học, bếp, sân trước nhà.
// Toạ độ Blender (x phải, y vào sâu, z lên; người lớn cao ≈ 4.9). Phòng: ô cửa sổ thật khoét trên tường trái (x = x0)
// → nắng in bóng khung lên sàn. Mỗi set xuất hằng số CINE_<SET> để đặt nhân vật / đồ / camera.
// Mọi chuyển động chỉ tính từ t; vật ngẫu nhiên dùng rng có seed; vật liệu: một bộ dùng chung mỗi loại (cineMaterial).
import { useMemo } from "react";
import type { Obstacle } from "../motion";
import * as THREE from "three/webgpu";
import { color, float, mix, mx_noise_float, positionWorld, sin, smoothstep, uniform, uv, vec3 } from "three/tsl";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, R, rng, textTexture, type V3 } from "../kit";
import { SkyDome, sunDir } from "../gpu";
import { CINE_PALETTE as P, CINE_SUN, GLOW, pick, shade, useCineLook, wind as windAt, type CineHour } from "./style";
import { cineMaterial, type CineMatKind } from "./materials";
import { Cushion, Lathe, LeafCluster, RoundedBox, RoundedCylinder } from "./shapes";
import { CineSteam, Curtain, leafSwayNode } from "./fx";
import { Clutter } from "./rooms";

/** Giờ của các set: như CineHour + "evening" (hoàng hôn, nắng thấp cam). */
export type CineSetHour = CineHour | "evening";
type Sun = { elev: number; az: number; color: string; power: number; sky: string; fill: number };
/** Nắng theo giờ cho các set (morning/afternoon/night = CINE_SUN; evening thêm ở đây). */
export const CINE_SET_SUN: Record<CineSetHour, Sun> = {
  ...CINE_SUN,
  evening: { elev: 11, az: -72, color: "#ffad6a", power: 4.2, sky: "#d9b4a8", fill: 0.24 },
};
/** Giờ để truyền cho fx (Curtain/LightShafts/Dust chỉ biết CineHour): evening → afternoon. */
export const fxHour = (h: CineSetHour): CineHour => (h === "evening" ? "afternoon" : h);

const S = (x: number, y: number, z: number): V3 => [x, z, y];
const noRaycast = () => {};
type Win = { y0: number; y1: number; z0: number; z1: number };
type Bounds = { x0: number; x1: number; y0: number; y1: number; h: number };

const Slab = ({ c, s, kind = "plaster", col = P.plaster, shadow = true, name }: {
  c: V3; s: V3; kind?: CineMatKind; col?: string; shadow?: boolean; name?: string;
}) => (
  <mesh position={B(...c)} material={cineMaterial(kind, col)} castShadow={shadow} receiveShadow userData={name ? { robo: { kind: "solid", name } } : undefined}>
    <boxGeometry args={S(...s)} />
  </mesh>
);
const Box = ({ c, s, kind = "varnish", col = P.oak, bevel = 0.03 }: { c: V3; s: V3; kind?: CineMatKind; col?: string; bevel?: number }) => (
  <RoundedBox size={S(...s)} pos={B(...c)} bevel={bevel} kind={kind} color={col} />
);

// =====================================================================================================================
// vỏ phòng chung: sàn, trần, 4 tường (tường trái khoét các ô cửa), len chân tường, phào trần, khung cửa sổ + bậu
// =====================================================================================================================
const T = 0.4;
const Shell = ({ b, wins, wall, floor = P.oak, floorKind = "floor", trim = P.cream, rod = true }: {
  b: Bounds; wins: Win[]; wall: string; floor?: string; floorKind?: CineMatKind; trim?: string; rod?: boolean;
}) => {
  const { x0, x1, y0, y1, h } = b;
  const wl = x0 - T / 2;
  const sorted = [...wins].sort((p, q) => p.y0 - q.y0);
  const left: { c: V3; s: V3 }[] = [];
  let y = y0;
  for (const w of sorted) {
    if (w.y0 > y) left.push({ c: [wl, (y + w.y0) / 2, h / 2], s: [T, w.y0 - y, h] });
    const wy = w.y1 - w.y0, cy = (w.y0 + w.y1) / 2;
    left.push({ c: [wl, cy, w.z0 / 2], s: [T, wy, w.z0] });
    left.push({ c: [wl, cy, (w.z1 + h) / 2], s: [T, wy, h - w.z1] });
    y = w.y1;
  }
  if (y < y1) left.push({ c: [wl, (y + y1) / 2, h / 2], s: [T, y1 - y, h] });
  // len chân tường + phào trần hai bậc
  const runs: { c: V3; s: V3 }[] = [];
  for (const [z, hh, d] of [[0.19, 0.38, 0.09], [h - 0.14, 0.28, 0.16], [h - 0.34, 0.12, 0.08]] as const) {
    runs.push({ c: [(x0 + x1) / 2, y1 - d / 2, z], s: [x1 - x0, d, hh] });
    runs.push({ c: [x1 - d / 2, (y0 + y1) / 2, z], s: [d, y1 - y0, hh] });
    if (z < 1) {
      let yy = y0;
      for (const w of sorted) {
        if (w.z0 > 0.4) continue; // cửa sổ cao hơn len → len chạy liền
        runs.push({ c: [x0 + d / 2, (yy + w.y0) / 2, z], s: [d, w.y0 - yy, hh] });
        yy = w.y1;
      }
      runs.push({ c: [x0 + d / 2, (yy + y1) / 2, z], s: [d, y1 - yy, hh] });
    } else runs.push({ c: [x0 + d / 2, (y0 + y1) / 2, z], s: [d, y1 - y0, hh] });
  }
  return (
    <>
      <Slab c={[(x0 + x1) / 2, (y0 + y1) / 2, -0.1]} s={[x1 - x0 + 2 * T, y1 - y0 + 2 * T, 0.2]} kind={floorKind} col={floor} />
      <Slab c={[(x0 + x1) / 2, (y0 + y1) / 2, h + 0.15]} s={[x1 - x0 + 2 * T, y1 - y0 + 2 * T, 0.3]} col={P.cream} />
      <Slab c={[(x0 + x1) / 2, y1 + T / 2, h / 2]} s={[x1 - x0 + 2 * T, T, h]} col={wall} name="tường" />
      <Slab c={[(x0 + x1) / 2, y0 - T / 2, h / 2]} s={[x1 - x0 + 2 * T, T, h]} col={wall} />
      <Slab c={[x1 + T / 2, (y0 + y1) / 2, h / 2]} s={[T, y1 - y0, h]} col={wall} name="tường" />
      {left.map((p, i) => <Slab key={i} c={p.c} s={p.s} col={wall} name="tường" />)}
      {runs.filter((r) => r.s[0] > 0.01 && r.s[1] > 0.01).map((r, i) => (
        <RoundedBox key={i} size={S(...r.s)} pos={B(...r.c)} bevel={0.025} kind="varnish" color={trim} />
      ))}
      {sorted.map((w, i) => <WindowFrame key={i} x0={x0} w={w} rod={rod} />)}
    </>
  );
};

/** Thanh treo rèm của một ô cửa trên tường trái (giống CINE_LIVING.curtainRod). */
const rodOf = (x0: number, w: Win) => ({
  x: x0 + 0.32, y: (w.y0 + w.y1) / 2, z: w.z1 + 0.42, len: w.y1 - w.y0 + 2.0, r: 0.045,
  hangZ: w.z1 + 0.36, y0: w.y0 - 0.9, y1: w.y1 + 0.9,
});

const WindowFrame = ({ x0, w, rod }: { x0: number; w: Win; rod: boolean }) => {
  const x = x0 - T / 2;
  const cy = (w.y0 + w.y1) / 2, cz = (w.z0 + w.z1) / 2;
  const wy = w.y1 - w.y0, wz = w.z1 - w.z0;
  const f = 0.16, d = 0.2;
  const bars: { c: V3; s: V3 }[] = [
    { c: [x, cy, w.z0 + f / 2], s: [d, wy, f] },
    { c: [x, cy, w.z1 - f / 2], s: [d, wy, f] },
    { c: [x, w.y0 + f / 2, cz], s: [d, f, wz] },
    { c: [x, w.y1 - f / 2, cz], s: [d, f, wz] },
    { c: [x, cy, w.z0 + wz * 0.62], s: [d * 0.8, wy, 0.1] },
    { c: [x, cy, cz], s: [d * 0.8, 0.1, wz] },
  ];
  const r = rodOf(x0, w);
  return (
    <group userData={{ robo: { kind: "solid", name: "cửa sổ" } }}>
      {bars.map((b, i) => <RoundedBox key={i} size={S(...b.s)} pos={B(...b.c)} bevel={0.02} kind="varnish" color={P.cream} />)}
      <mesh position={B(x - 0.03, cy, cz)} rotation={[0, Math.PI / 2, 0]} material={cineMaterial("glass", "#dfeeff")} raycast={noRaycast}>
        <planeGeometry args={[wy, wz]} />
      </mesh>
      <RoundedBox size={S(0.6, wy + 0.5, 0.12)} pos={B(x0 + 0.1, cy, w.z0 - 0.04)} bevel={0.03} kind="varnish" color={P.cream} />
      <RoundedBox size={S(0.08, wy + 0.3, 0.3)} pos={B(x0 + 0.04, cy, w.z0 - 0.25)} bevel={0.02} kind="varnish" color={P.cream} />
      {rod && (
        <>
          <mesh position={B(r.x, r.y, r.z)} rotation={[Math.PI / 2, 0, 0]} material={cineMaterial("varnish", P.walnut)} castShadow receiveShadow>
            <cylinderGeometry args={[r.r, r.r, r.len, 14]} />
          </mesh>
          {[-1, 1].map((sg) => (
            <mesh key={sg} position={B(r.x, r.y + (sg * r.len) / 2, r.z)} material={cineMaterial("varnish", P.walnut)} castShadow>
              <sphereGeometry args={[0.1, 16, 12]} />
            </mesh>
          ))}
        </>
      )}
    </group>
  );
};

// =====================================================================================================================
// ánh sáng phòng: nắng qua cửa (bóng khung), nảy ấm từ vệt nắng, trời hắt qua cửa; đêm: đèn thực tế ấm
// =====================================================================================================================
const RoomLights = (p: { hour: CineSetHour; b: Bounds; wins: Win[]; lamps?: V3[] }) =>
  useCineLook() === "bright" && p.hour !== "night" ? <BrightRoomLights {...p} /> : <FilmRoomLights {...p} />;

/** Look "bright" (ban ngày high-key): nắng chỉ còn vệt dịu, trời + nảy ấm từ sàn mạnh (cảm giác GI), key lớn mềm từ phía
 *  cửa sổ, fill trắng từ phía camera → bóng nhạt, mặt nhân vật sáng đều. Không đổ bóng ngoài nắng. */
const BrightRoomLights = ({ hour, b, wins }: { hour: CineSetHour; b: Bounds; wins: Win[]; lamps?: V3[] }) => {
  const s = CINE_SET_SUN[hour];
  const d = sunDir(s.elev, s.az);
  const span = Math.max(b.x1 - b.x0, b.y1 - b.y0) * 0.8;
  const cx = (b.x0 + b.x1) / 2, cy = (b.y0 + b.y1) / 2;
  const tgt = B(cx, cy, 0);
  return (
    <>
      <directionalLight
        position={[tgt[0] + d.x * 30, d.y * 30, tgt[2] + d.z * 30]}
        intensity={s.power * 1.5}
        color="#fff4e4"
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-span}
        shadow-camera-right={span}
        shadow-camera-top={span}
        shadow-camera-bottom={-span}
        shadow-camera-near={1}
        shadow-camera-far={80}
        shadow-bias={-0.0003}
        shadow-normalBias={0.025}
        shadow-radius={6}
        ref={(l: THREE.DirectionalLight | null) => {
          if (l) {
            l.target.position.set(...tgt);
            l.target.updateMatrixWorld();
          }
        }}
      />
      {/* trời trắng-xanh trên, nảy gỗ ấm dưới: nâng mọi bóng */}
      <hemisphereLight args={["#e8f0ff", "#cfc4b6", 1.25]} />
      {/* key lớn mềm từ phía cửa sổ (không bóng) */}
      <directionalLight position={B(b.x0 - 12, cy - 6, b.h + 4)} intensity={1.4} color="#f6f8ff" />
      {wins.map((ww, i) => (
        <pointLight key={i} position={B(b.x0 + 1.4, (ww.y0 + ww.y1) / 2, (ww.z0 + ww.z1) / 2)} color="#eef4ff" intensity={14} distance={18} decay={1.3} />
      ))}
      {/* fill trắng từ phía camera + nảy ấm từ sàn lên mặt */}
      <directionalLight position={B(cx + 6, b.y0 - 10, b.h)} intensity={1.0} color="#ffffff" />
      <pointLight position={B(cx, cy - 2, 0.6)} color="#ffe2c2" intensity={3} distance={9} decay={1.4} />
    </>
  );
};

const FilmRoomLights = ({ hour, b, wins, lamps = [] }: { hour: CineSetHour; b: Bounds; wins: Win[]; lamps?: V3[] }) => {
  const s = CINE_SET_SUN[hour];
  const d = sunDir(s.elev, s.az);
  const night = hour === "night";
  const w = wins[0];
  const wc = new THREE.Vector3(...B(b.x0, (w.y0 + w.y1) / 2, (w.z0 + w.z1) / 2));
  const k = Math.min(wc.y / Math.max(0.05, d.y), 14);
  const hit = wc.clone().sub(d.clone().multiplyScalar(k));
  const span = Math.max(b.x1 - b.x0, b.y1 - b.y0) * 0.8;
  const cx = (b.x0 + b.x1) / 2, cy = (b.y0 + b.y1) / 2;
  const tgt = B(cx, cy, 0);
  return (
    <>
      <object3D name="sunTarget" position={tgt} />
      <directionalLight
        position={[tgt[0] + d.x * 30, d.y * 30, tgt[2] + d.z * 30]}
        intensity={s.power * (night ? 1 : 3.4)}
        color={s.color}
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-span}
        shadow-camera-right={span}
        shadow-camera-top={span}
        shadow-camera-bottom={-span}
        shadow-camera-near={1}
        shadow-camera-far={80}
        shadow-bias={-0.0003}
        shadow-normalBias={0.025}
        shadow-radius={2}
        ref={(l: THREE.DirectionalLight | null) => {
          if (l) {
            l.target.position.set(...tgt);
            l.target.updateMatrixWorld();
          }
        }}
      />
      <hemisphereLight args={[s.sky, "#c08a58", s.fill * (night ? 0.6 : 0.45)]} />
      <pointLight position={[hit.x, 2.6, hit.z]} color={night ? "#6f7fb0" : "#ffc690"} intensity={night ? 1.2 : 9 * (s.power / 5)} distance={0} decay={1.2} />
      {wins.map((ww, i) => (
        <pointLight key={i} position={B(b.x0 + 1.0, (ww.y0 + ww.y1) / 2, 4.0)} color={s.sky} intensity={night ? 1.2 : 9} distance={14} decay={1.5} />
      ))}
      {/* fill dịu từ phía camera thường đứng (−y), không đổ bóng → mặt nhân vật không tối hẳn */}
      <pointLight position={B(cx + 2, b.y0 + 2, b.h - 1.2)} color={night ? "#ffcf9a" : "#fff2e0"} intensity={night ? 3 : 6} distance={0} decay={1.3} />
      {night && lamps.map((p, i) => <pointLight key={`l${i}`} position={B(...p)} color={P.lamp} intensity={22} distance={16} decay={2} />)}
    </>
  );
};

// =====================================================================================================================
// cảnh ngoài cửa sổ: bãi cỏ, bụi cây, rặng cây, phông trời (MeshBasic → không cháy qua ô cửa)
// =====================================================================================================================
const blobGeo = (() => {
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

type OutMats = { ground: THREE.Material; hedge: THREE.Material; canopy: THREE.Material; far: THREE.Material; day: THREE.Material; dusk: THREE.Material; night: THREE.Material };
const outMats = (() => {
  let m: OutMats | null = null;
  return () => {
    if (m) return m;
    const ground = new THREE.MeshStandardNodeMaterial({ roughness: 0.95 });
    ground.colorNode = mix(color("#4c7a2c"), color("#79a044"), mx_noise_float(positionWorld.mul(0.3)).mul(0.5).add(0.5));
    const hedge = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
    hedge.colorNode = mix(color("#2f5a24"), color("#5f8f3a"), mx_noise_float(positionWorld.mul(2.2)).mul(0.5).add(0.5));
    const canopy = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    canopy.colorNode = mix(color("#4f8a30"), color("#9cc456"), mx_noise_float(positionWorld.mul(0.9)).mul(0.5).add(0.5));
    canopy.emissiveNode = color("#5d8f3c").mul(0.22);
    const far = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    far.colorNode = mix(color("#6d9a5a"), color("#a9c98a"), mx_noise_float(positionWorld.mul(0.6)).mul(0.5).add(0.5));
    far.emissiveNode = color("#8fb5a0").mul(0.3);
    const v = uv().y, u = uv().x;
    const ridge = smoothstep(0.0, 0.015, sin(u.mul(40)).mul(0.015).add(mx_noise_float(vec3(u.mul(14), 0, 0)).mul(0.03)).add(0.36).sub(v));
    const back = (lo: string, hi: string, hill: string, k: number) => {
      const mm = new THREE.MeshBasicNodeMaterial();
      mm.colorNode = mix(mix(color(lo), color(hi), smoothstep(0.32, 0.85, v)), color(hill), ridge).mul(k);
      return mm;
    };
    m = {
      ground, hedge, canopy, far,
      day: back("#f4ead2", "#8fbbe6", "#93b48c", 1.25),
      dusk: back("#ffc58a", "#8f86b8", "#7a6e70", 1.1),
      night: back("#2a3358", "#0d1230", "#141a2e", 1),
    };
    return m;
  };
})();
const backdropOf = (h: CineSetHour) => (h === "night" ? outMats().night : h === "evening" ? outMats().dusk : outMats().day);

/** Cây tròn mềm (thân + 7 khối tán phồng), lay theo gió. */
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
      <mesh position={[0, h * 0.3, 0]} material={cineMaterial("varnish", "#6b4a32")} castShadow receiveShadow>
        <cylinderGeometry args={[h * 0.025, h * 0.04, h * 0.6, 10]} />
      </mesh>
      {puffs.map((p, i) => (
        <mesh key={i} geometry={blobGeo()} material={mat} position={p.p} scale={p.s} castShadow receiveShadow raycast={noRaycast} />
      ))}
    </group>
  );
};

/** Vườn ngoài cửa sổ tường trái (x0): cỏ, hàng rào bụi, 3 cây, phông trời theo giờ. */
const Outside = ({ t, wind, x0, cy, hour }: { t: number; wind: number; x0: number; cy: number; hour: CineSetHour }) => {
  const m = outMats();
  const blobs = useMemo(() => {
    const r = rng(77 + Math.round(cy));
    return Array.from({ length: 14 }, (_, i) => ({ p: B(x0 - 4 - r() * 1.5, cy - 11 + i * 1.6 + r() * 0.6, 0.6), s: 1.1 + r() * 0.6 }));
  }, [x0, cy]);
  const w = windAt(t, [x0 - 10, cy], wind);
  return (
    <group raycast={noRaycast}>
      <mesh position={B(x0 - 32, cy, -0.02)} rotation={[-Math.PI / 2, 0, 0]} material={m.ground} receiveShadow raycast={noRaycast}>
        <planeGeometry args={[64, 120]} />
      </mesh>
      {blobs.map((b, i) => <mesh key={i} geometry={blobGeo()} material={m.hedge} position={b.p} scale={b.s} castShadow receiveShadow raycast={noRaycast} />)}
      <SoftTree at={[x0 - 11, cy + 4.5]} h={8.5} seed={3} sway={w.sway} mat={m.canopy} />
      <SoftTree at={[x0 - 18, cy - 6]} h={10} seed={8} sway={w.sway * 0.8} mat={m.far} />
      <SoftTree at={[x0 - 22, cy + 9]} h={11} seed={12} sway={w.sway * 0.7} mat={m.far} />
      <mesh position={B(x0 - 28, cy, 12)} rotation={[0, Math.PI / 2, 0]} material={backdropOf(hour)} raycast={noRaycast}>
        <planeGeometry args={[120, 34]} />
      </mesh>
    </group>
  );
};

/** Nắng/trời chung của một phòng: SkyDome theo giờ (đêm: mặt trời dưới chân trời). */
const Sky = ({ hour }: { hour: CineSetHour }) => {
  const s = CINE_SET_SUN[hour];
  return <SkyDome elev={hour === "night" ? -4 : s.elev} az={s.az} haze={hour === "morning" ? 2.6 : 3.6} />;
};

// =====================================================================================================================
// đồ dùng chung
// =====================================================================================================================
const shadeMat = (() => {
  let m: THREE.MeshStandardNodeMaterial | null = null;
  return () => {
    if (m) return m;
    m = new THREE.MeshStandardNodeMaterial({ color: P.linen, roughness: 0.9, side: THREE.DoubleSide });
    m.emissive = new THREE.Color(P.lamp);
    return m;
  };
})();
// chụp đèn sáng/tắt: hai bản (một shader mỗi trạng thái, không đổi uniform giữa các set)
const shadeOn = (() => {
  let m: THREE.Material | null = null;
  return () => {
    if (m) return m;
    const mm = shadeMat().clone();
    mm.emissiveIntensity = GLOW.lamp;
    m = mm;
    return m;
  };
})();
const shadeOff = () => {
  const m = shadeMat();
  m.emissiveIntensity = 0.04;
  return m;
};

/** Đèn bàn: đế + cần + chụp vải; on = sáng (không tự thêm pointLight — RoomLights lo ở đêm). */
const DeskLamp = ({ at, on }: { at: V3; on: boolean }) => (
  <group position={B(...at)} userData={{ robo: { kind: "solid", name: "đèn bàn" } }}>
    <RoundedCylinder rTop={0.22} h={0.06} pos={[0, 0.03, 0]} kind="ceramic" color={P.mustard} bevel={0.02} />
    <RoundedCylinder rTop={0.03} h={1.0} pos={[0, 0.55, 0]} kind="varnish" color={P.ink} bevel={0.01} seg={10} />
    <mesh position={[0, 1.15, 0]} material={on ? shadeOn() : shadeOff()} castShadow={false}>
      <cylinderGeometry args={[0.2, 0.36, 0.42, 24, 1, true]} />
    </mesh>
  </group>
);

/** Đèn trần tròn (chụp kem, phát sáng ở đêm). */
const CeilingLamp = ({ at, on }: { at: V3; on: boolean }) => (
  <group position={B(...at)}>
    <RoundedCylinder rTop={0.03} h={0.6} pos={[0, -0.3, 0]} kind="varnish" color={P.ink} bevel={0.01} seg={8} />
    <mesh position={[0, -0.75, 0]} material={on ? shadeOn() : shadeOff()} castShadow={false}>
      <sphereGeometry args={[0.45, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
    </mesh>
  </group>
);

/** Ảnh phẳng (poster, tranh, giấy ghim) từ node màu UV; một material mỗi seed (cache). */
const posterCache = new Map<number, THREE.Material>();
const posterMat = (seed: number) => {
  const hit = posterCache.get(seed);
  if (hit) return hit;
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.7 });
  const u = uv().x, v = uv().y;
  const cols = [P.mustard, P.teal, P.berry, P.navy, P.terracotta, P.sage, P.sky];
  const a = pick(seed, cols), b2 = pick(seed + 3, cols), c = pick(seed + 7, cols);
  const kind = seed % 3;
  let n;
  if (kind === 0) {
    // hành tinh + vành + sao
    const d = vec3(u.sub(0.5), v.sub(0.55).mul(1.4), 0).length();
    const ring = smoothstep(0.02, 0.0, vec3(u.sub(0.5), v.sub(0.55).mul(5), 0).length().sub(0.36).abs()).mul(smoothstep(0.17, 0.2, d));
    n = mix(mix(color(P.navy), color(a), smoothstep(0.2, 0.19, d)), color(P.cream), ring);
  } else if (kind === 1) {
    // núi + mặt trời
    const sky = mix(color(P.sun), color(b2), v);
    const hill = smoothstep(0.0, 0.01, sin(u.mul(7)).mul(0.08).add(0.4).sub(v));
    const sun = smoothstep(0.13, 0.12, vec3(u.sub(0.35), v.sub(0.68), 0).length());
    n = mix(mix(sky, color(P.cream), sun), color(c), hill);
  } else {
    // sọc chéo + vòng tròn kiểu đồ hoạ
    const st = smoothstep(0.48, 0.52, sin(u.add(v).mul(18)).mul(0.5).add(0.5));
    const ci = smoothstep(0.26, 0.25, vec3(u.sub(0.5), v.sub(0.5), 0).length());
    n = mix(mix(color(a), color(b2), st), color(c), ci);
  }
  const border = smoothstep(0.03, 0.035, u.min(v).min(float(1).sub(u)).min(float(1).sub(v)));
  m.colorNode = mix(color(P.cream), n, border).mul(mx_noise_float(positionWorld.mul(40)).mul(0.04).add(1));
  posterCache.set(seed, m);
  return m;
};
/** Poster/tờ giấy dán tường: at = tâm (Blender), size = [rộng, cao], ry = quay quanh trục đứng (rad, three). */
const Poster = ({ at, size, ry = 0, seed, tilt = 0 }: { at: V3; size: [number, number]; ry?: number; seed: number; tilt?: number }) => (
  <mesh position={B(...at)} rotation={[0, ry, tilt]} material={posterMat(seed)} receiveShadow>
    <planeGeometry args={size} />
  </mesh>
);

/** Rèm của một ô cửa tường trái (dùng Curtain của fx, thanh treo kèm theo). */
const WinCurtain = ({ t, x0, w, hour, wind, color: col = P.linen, open = 0.75 }: {
  t: number; x0: number; w: Win; hour: CineSetHour; wind: number; color?: string; open?: number;
}) => {
  const r = rodOf(x0, w);
  return <Curtain t={t} at={[r.x, r.y, r.z]} width={r.len} height={r.z - 0.35} color={col} wind={wind} open={open} hour={fxHour(hour)} />;
};

// =====================================================================================================================
// 1. PHÒNG NGỦ
// =====================================================================================================================
const BR: Bounds = { x0: -7, x1: 7, y0: -8, y1: 7, h: 7.2 };
const BR_WIN: Win = { y0: -2.2, y1: 2.6, z0: 1.9, z1: 5.7 };
const BED = { x: 3.7, y: 4.0, w: 3.8, l: 5.8, top: 1.62 };
const DESK = { x: -4.2, y: 6.2, top: 2.4 };

/** Hằng số đặt nhân vật/camera trong CineBedroom (Blender). */
export const CINE_BEDROOM = {
  bounds: BR,
  window: { x: BR.x0, ...BR_WIN },
  windowCenter: [BR.x0, (BR_WIN.y0 + BR_WIN.y1) / 2, (BR_WIN.z0 + BR_WIN.z1) / 2] as const,
  curtainRod: rodOf(BR.x0, BR_WIN),
  /** giường: tâm, rộng (x), dài (y), z mặt nệm */
  bed: BED,
  /** ngồi mép giường (nhìn ra −x / phía cửa sổ): dùng rotz 90, sit = z */
  bedEdge: [BED.x - BED.w / 2 + 0.35, 2.6, BED.top] as const,
  /** nằm trên giường: đầu ở gối */
  pillow: [BED.x, BED.y + BED.l / 2 - 0.9, BED.top + 0.3] as const,
  desk: [DESK.x, DESK.y, DESK.top] as const,
  /** ghế bàn học: ngồi quay mặt vào bàn (+y, rotz 0), z mặt ghế */
  deskChair: [DESK.x, 4.9, 1.5] as const,
  /** chỗ đứng/chơi giữa phòng (trên thảm) */
  floor: [0.2, 1.6] as const,
  door: [2.0, -7.6] as const,
  cam: { p: [5.2, -7.2, 4.6] as V3, g: [-0.8, 3.2, 2.2] as V3, lens: 22 },
  /** vật cản trên sàn (giường, bàn học, tủ quần áo) cho walk {avoid} / route() */
  solids: [
    { box: [BED.x - BED.w / 2 - 0.25, BED.y - BED.l / 2 - 0.2, BED.x + BED.w / 2 + 0.25, BED.y + BED.l / 2 + 0.2] },
    { box: [DESK.x - 1.7, DESK.y - 0.75, DESK.x + 1.7, DESK.y + 0.75] },
    { box: [BR.x1 - 1.5, -2.3 - 1.9, BR.x1, -2.3 + 1.9] },
  ] as Obstacle[],
};

const BedFrame = () => {
  const { x, y, w, l, top } = BED;
  return (
    <group userData={{ robo: { kind: "solid", name: "giường" } }}>
      <Box c={[x, y, 0.55]} s={[w + 0.2, l + 0.1, 0.62]} col={P.walnut} bevel={0.06} />
      {[[-1, -1], [1, -1]].map(([a, c], i) => <Box key={i} c={[x + a * (w / 2 - 0.1), y + c * (l / 2 - 0.05), 0.15]} s={[0.24, 0.24, 0.3]} col={P.walnut} />)}
      <Box c={[x, y + l / 2 + 0.05, 1.95]} s={[w + 0.5, 0.28, 3.1]} col={P.walnut} bevel={0.1} />
      <Box c={[x, y - l / 2 - 0.06, 1.0]} s={[w + 0.3, 0.22, 1.6]} col={P.walnut} bevel={0.08} />
      {/* nệm, chăn phồng, gối */}
      <Box c={[x, y + 0.02, top - 0.32]} s={[w - 0.05, l - 0.1, 0.62]} kind="fabric" col={P.linen} bevel={0.18} />
      <Cushion size={S(w + 0.12, l * 0.66, 0.34)} pos={B(x, y - l * 0.16, top + 0.08)} puff={0.16} color={P.teal} />
      <Cushion size={S(w + 0.14, 0.9, 0.36)} pos={B(x, y + l * 0.16 + 0.2, top + 0.1)} rot={[0, 0, 0]} puff={0.2} color={shade(P.teal, 1.25, 0.9)} />
      {[-1, 1].map((sg) => (
        <Cushion key={sg} size={S(1.5, 0.95, 0.42)} pos={B(x + sg * 0.92, y + l / 2 - 0.75, top + 0.2)} rot={[R(-14), 0, 0]} puff={0.28} color={sg < 0 ? P.cream : P.mustard} />
      ))}
    </group>
  );
};

const Wardrobe = () => {
  const x = BR.x1 - 0.75, y = -2.3, h = 6.0;
  return (
    <group userData={{ robo: { kind: "solid", name: "tủ quần áo" } }}>
      <Box c={[x, y, h / 2 + 0.15]} s={[1.5, 3.8, h]} col={P.oak} bevel={0.06} />
      <Box c={[x, y, 0.1]} s={[1.4, 3.6, 0.2]} col={P.walnut} />
      {[-1, 1].map((sg) => (
        <group key={sg}>
          <Box c={[x - 0.76, y + sg * 0.93, h / 2 + 0.15]} s={[0.07, 1.78, h - 0.3]} col={shade(P.oak, 1.08)} bevel={0.025} />
          <mesh position={B(x - 0.84, y + sg * 0.16, 3.2)} material={cineMaterial("varnish", P.mustard)} castShadow>
            <sphereGeometry args={[0.07, 12, 8]} />
          </mesh>
        </group>
      ))}
      {/* hộp trên nóc tủ */}
      <Box c={[x - 0.05, y - 0.8, h + 0.45]} s={[1.1, 1.3, 0.6]} kind="paper" col={P.terracotta} bevel={0.02} />
    </group>
  );
};

const Desk = ({ on }: { on: boolean }) => {
  const { x, y, top } = DESK;
  return (
    <group userData={{ robo: { kind: "solid", name: "bàn học" } }}>
      <Box c={[x, y, top - 0.06]} s={[3.4, 1.5, 0.12]} col={P.oak} />
      {[[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, c], i) => <Box key={i} c={[x + a * 1.55, y + c * 0.6, (top - 0.12) / 2]} s={[0.13, 0.13, top - 0.12]} col={P.oak} />)}
      <Box c={[x + 1.0, y, (top - 0.12) / 2 + 0.05]} s={[1.0, 1.35, top - 0.3]} col={shade(P.oak, 0.92)} />
      {[0.5, 1.3].map((z, i) => <Box key={i} c={[x + 1.0, y - 0.69, z + 0.1]} s={[0.85, 0.04, 0.6]} col={shade(P.oak, 1.1)} bevel={0.015} />)}
      <DeskLamp at={[x - 1.2, y + 0.3, top]} on={on} />
      <Box c={[x + 0.2, y - 0.1, top + 0.02]} s={[1.0, 0.75, 0.04]} kind="paper" col={P.cream} bevel={0.005} />
      <Clutter seed={4} at={[x + 1.0, y + 0.3, top]} area={[0.8, 0.4]} n={2} />
      {/* ghế */}
      <Box c={[x, 4.9, 1.42]} s={[1.25, 1.2, 0.14]} col={P.sage} kind="ceramic" bevel={0.05} />
      {[[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, c], i) => <Box key={`c${i}`} c={[x + a * 0.5, 4.9 + c * 0.48, 0.68]} s={[0.1, 0.1, 1.36]} col={P.ink} />)}
      <Box c={[x, 4.34, 2.35]} s={[1.25, 0.12, 1.1]} col={P.sage} kind="ceramic" bevel={0.05} />
    </group>
  );
};

/** Đồ chơi rơi vãi trên sàn: khối gỗ, bóng, ô tô đồ chơi, gấu bông đơn giản. */
const Toys = ({ seed = 3, at, area = [3, 2] }: { seed?: number; at: [number, number]; area?: [number, number] }) => {
  const items = useMemo(() => {
    const r = rng(seed * 17 + 3);
    const cols = [P.berry, P.mustard, P.teal, P.terracotta, P.navy, P.sage];
    return Array.from({ length: 7 }, (_, i) => ({
      x: at[0] + (r() - 0.5) * area[0], y: at[1] + (r() - 0.5) * area[1], rz: r() * 360, s: 0.3 + r() * 0.15, col: pick(i + seed, cols),
      stack: i < 2 ? i : 0,
    }));
  }, [seed, at[0], at[1], area[0], area[1]]);
  return (
    <group userData={{ robo: { kind: "solid", name: "đồ chơi" } }}>
      {items.slice(0, 5).map((it, i) => (
        <RoundedBox key={i} size={S(it.s, it.s, it.s)} pos={B(it.stack ? items[0].x : it.x, it.stack ? items[0].y : it.y, it.s / 2 + it.stack * items[0].s)} rot={[0, R(it.rz), 0]} bevel={0.04} kind="ceramic" color={it.col} />
      ))}
      <mesh position={B(items[5].x, items[5].y, 0.34)} material={cineMaterial("ceramic", P.berry)} castShadow receiveShadow>
        <sphereGeometry args={[0.34, 24, 16]} />
      </mesh>
      <group position={B(items[6].x, items[6].y, 0)} rotation={[0, R(items[6].rz), 0]}>
        <RoundedBox size={S(1.0, 0.5, 0.3)} pos={[0, 0.26, 0]} bevel={0.08} kind="ceramic" color={P.navy} />
        <RoundedBox size={S(0.5, 0.45, 0.25)} pos={[-0.08, 0.5, 0]} bevel={0.08} kind="ceramic" color={P.sky} />
        {[[-0.32, -0.27], [0.32, -0.27], [-0.32, 0.27], [0.32, 0.27]].map(([a, c], i) => (
          <mesh key={i} position={[a, 0.12, c]} rotation={[Math.PI / 2, 0, 0]} material={cineMaterial("varnish", P.ink)} castShadow>
            <cylinderGeometry args={[0.12, 0.12, 0.08, 14]} />
          </mesh>
        ))}
      </group>
    </group>
  );
};

/** Phòng ngủ trẻ con: giường chăn gối phồng, bàn học + đèn bàn, tủ quần áo, cửa sổ có rèm trên thanh treo, poster,
 *  thảm tròn, đồ chơi vãi trên sàn, vườn ngoài cửa. Đã gồm ánh sáng; đêm: đèn bàn + đèn trần sáng ấm. */
export const CineBedroom = ({ t, hour = "morning", wind = 1, curtain = true }: { t: number; hour?: CineSetHour; wind?: number; curtain?: boolean }) => {
  const night = hour === "night";
  const wins = [BR_WIN];
  const cy = (BR_WIN.y0 + BR_WIN.y1) / 2;
  return (
    <>
      <Sky hour={hour} />
      <RoomLights hour={hour} b={BR} wins={wins} lamps={[[DESK.x - 1.2, DESK.y + 0.1, DESK.top + 1.4], [0, 1.0, BR.h - 1.4]]} />
      <Shell b={BR} wins={wins} wall={shade(P.sky, 1.12, 0.55)} rod={!curtain} />
      <Outside t={t} wind={wind} x0={BR.x0} cy={cy} hour={hour} />
      {curtain && <WinCurtain t={t} x0={BR.x0} w={BR_WIN} hour={hour} wind={wind} color={P.mustard} />}
      <mesh position={B(0.2, 1.8, 0.02)} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("rug", P.berry)} receiveShadow userData={{ robo: { kind: "solid", name: "thảm" } }}>
        <circleGeometry args={[2.7, 48]} />
      </mesh>
      <BedFrame />
      <Box c={[BED.x - BED.w / 2 - 0.9, 6.3, 0.7]} s={[1.1, 1.0, 1.4]} col={P.oak} />
      <Wardrobe />
      <Desk on={night} />
      <CeilingLamp at={[0, 1.0, BR.h]} on={night} />
      <Toys at={[0.6, 0.6]} />
      <Poster at={[-4.9, BR.y1 - 0.02, 4.5]} size={[1.4, 1.9]} seed={1} />
      <Poster at={[-3.25, BR.y1 - 0.02, 4.7]} size={[1.1, 1.5]} seed={2} tilt={0.04} />
      <Poster at={[BED.x, BR.y1 - 0.02, 4.9]} size={[2.1, 1.35]} seed={4} />
      <Poster at={[BR.x1 - 0.02, 3.0, 4.3]} size={[1.3, 1.8]} ry={-Math.PI / 2} seed={6} tilt={-0.03} />
    </>
  );
};

// =====================================================================================================================
// 2. LỚP HỌC
// =====================================================================================================================
const CL: Bounds = { x0: -9, x1: 9, y0: -9, y1: 9, h: 7.6 };
const CL_WINS: Win[] = [
  { y0: -7.4, y1: -3.8, z0: 2.2, z1: 6.0 },
  { y0: -2.0, y1: 1.6, z0: 2.2, z1: 6.0 },
  { y0: 3.4, y1: 7.0, z0: 2.2, z1: 6.0 },
];
const ROWS = 3, COLS = 3;
const deskXY = (r: number, c: number): [number, number] => [-4.6 + c * 4.0, -4.2 + r * 3.4];
const DESK_TOP = 2.35, SEAT_Z = 1.45;
const BOARD = { x: 0.6, z: 4.1, w: 8.4, hh: 3.0 };

/** Hằng số đặt nhân vật/camera trong CineClassroom (Blender). Học sinh nhìn về +y (bảng). */
export const CINE_CLASSROOM = {
  bounds: CL,
  windows: CL_WINS.map((w) => ({ x: CL.x0, ...w })),
  /** chỗ ngồi học sinh [hàng][cột] = [x, y, z mặt ghế] (rotz 180 = nhìn bảng ở +y); hàng 0 = cuối lớp */
  seats: Array.from({ length: ROWS }, (_, r) => Array.from({ length: COLS }, (_, c) => {
    const [x, y] = deskXY(r, c);
    return [x, y - 1.15, SEAT_Z] as const;
  })),
  deskTop: DESK_TOP,
  /** bảng đen: tâm (mặt bảng), rộng, cao */
  board: { c: [BOARD.x, CL.y1 - 0.12, BOARD.z] as const, w: BOARD.w, h: BOARD.hh },
  /** chỗ thầy cô đứng giảng (quay mặt xuống lớp: rotz 0) */
  teacher: [BOARD.x - 3.2, 6.6] as const,
  teacherDesk: [5.6, 5.8, 2.6] as const,
  aisle: [-2.6, -1.0] as const,
  cam: { p: [6.8, -8.2, 5.2] as V3, g: [-0.6, 4.0, 2.8] as V3, lens: 20 },
  /** vật cản trên sàn (bàn học sinh, bàn giáo viên) cho walk {avoid} / route(); lối giữa các dãy bàn vẫn đi được */
  solids: [
    ...Array.from({ length: ROWS * COLS }, (_, i) => {
      const [x, y] = deskXY(Math.floor(i / COLS), i % COLS);
      return { box: [x - 1.45, y - 0.63, x + 1.45, y + 0.63] } as Obstacle;
    }),
    { box: [5.6 - 1.8, 5.8 - 0.85, 5.6 + 1.8, 5.8 + 0.85] },
  ] as Obstacle[],
};

const textMat = new Map<string, THREE.Material>();
const chalkMat = (lines: string[]) => {
  const key = lines.join("\n");
  const hit = textMat.get(key);
  if (hit) return hit;
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.95, transparent: true });
  m.map = textTexture(lines, { w: 1024, h: 384, bg: "rgba(0,0,0,0)", color: "#f4f1e4", font: `700 76px "Comic Sans MS", "Segoe Print", sans-serif`, size: 76, align: "center", lineH: 104 });
  m.emissive = new THREE.Color("#ffffff");
  m.emissiveMap = m.map;
  m.emissiveIntensity = 0.12;
  m.depthWrite = false;
  textMat.set(key, m);
  return m;
};

const Blackboard = ({ chalk }: { chalk: string[] }) => {
  const y = CL.y1 - 0.06;
  return (
    <group userData={{ robo: { kind: "solid", name: "bảng đen" } }}>
      <Box c={[BOARD.x, y - 0.06, BOARD.z]} s={[BOARD.w + 0.4, 0.12, BOARD.hh + 0.4]} col={P.oak} bevel={0.04} />
      <mesh position={B(BOARD.x, y - 0.13, BOARD.z)} material={cineMaterial("paper", "#2f4a3a")} receiveShadow>
        <boxGeometry args={[BOARD.w, BOARD.hh, 0.02]} />
      </mesh>
      {chalk.length > 0 && (
        <mesh position={B(BOARD.x - 0.2, y - 0.15, BOARD.z + 0.1)} material={chalkMat(chalk)} raycast={noRaycast}>
          <planeGeometry args={[BOARD.w - 0.8, (BOARD.w - 0.8) * 0.375]} />
        </mesh>
      )}
      {/* máng phấn + phấn + giẻ lau */}
      <Box c={[BOARD.x, y - 0.25, BOARD.z - BOARD.hh / 2 - 0.15]} s={[BOARD.w, 0.3, 0.08]} col={P.oak} bevel={0.02} />
      {[-1.5, -1.2, 2.4].map((dx, i) => (
        <mesh key={i} position={B(BOARD.x + dx, y - 0.28, BOARD.z - BOARD.hh / 2 - 0.08)} rotation={[0, 0, Math.PI / 2]} material={cineMaterial("ceramic", i === 1 ? P.sun : P.cream)}>
          <cylinderGeometry args={[0.035, 0.035, 0.32, 8]} />
        </mesh>
      ))}
      <Box c={[BOARD.x + 3.0, y - 0.3, BOARD.z - BOARD.hh / 2 - 0.04]} s={[0.55, 0.22, 0.12]} kind="fabric" col={P.navy} bevel={0.03} />
    </group>
  );
};

/** Bàn + ghế học sinh (bàn đôi, mặt gỗ, chân sắt sơn). */
const StudentDesk = ({ x, y, seed }: { x: number; y: number; seed: number }) => {
  const r = rng(seed * 7 + 1);
  const leg = P.navy, top = P.oak;
  const sy = y - 1.15;
  return (
    <group userData={{ robo: { kind: "solid", name: "bàn học sinh" } }}>
      <Box c={[x, y, DESK_TOP - 0.06]} s={[2.9, 1.25, 0.12]} col={top} />
      <Box c={[x, y + 0.3, DESK_TOP - 0.42]} s={[2.7, 0.6, 0.06]} col={shade(top, 0.85)} bevel={0.015} />
      {[[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, c], i) => (
        <Box key={i} c={[x + a * 1.3, y + c * 0.5, (DESK_TOP - 0.12) / 2]} s={[0.09, 0.09, DESK_TOP - 0.12]} kind="ceramic" col={leg} bevel={0.02} />
      ))}
      {/* sách vở trên bàn */}
      <Box c={[x - 0.5 + r() * 0.3, y + (r() - 0.5) * 0.3, DESK_TOP + 0.03]} s={[0.75, 0.55, 0.06]} kind="paper" col={pick(seed, [P.teal, P.berry, P.mustard, P.sage])} bevel={0.01} />
      {r() > 0.4 && <Box c={[x + 0.6, y - 0.1, DESK_TOP + 0.02]} s={[0.9, 0.62, 0.03]} kind="paper" col={P.cream} bevel={0.004} />}
      {/* ghế dài */}
      <Box c={[x, sy, SEAT_Z - 0.06]} s={[2.6, 0.75, 0.12]} col={top} />
      {[-1, 1].map((a) => (
        <Box key={a} c={[x + a * 1.15, sy, (SEAT_Z - 0.12) / 2]} s={[0.09, 0.6, SEAT_Z - 0.12]} kind="ceramic" col={leg} bevel={0.02} />
      ))}
      <Box c={[x, sy - 0.36, SEAT_Z + 0.55]} s={[2.6, 0.08, 0.5]} col={top} bevel={0.02} />
      {[-1, 1].map((a) => (
        <Box key={`b${a}`} c={[x + a * 1.15, sy - 0.36, SEAT_Z + 0.25]} s={[0.08, 0.08, 0.6]} kind="ceramic" col={leg} bevel={0.02} />
      ))}
    </group>
  );
};

const TeacherDesk = ({ on }: { on: boolean }) => {
  const [x, y, top] = CINE_CLASSROOM.teacherDesk;
  return (
    <group userData={{ robo: { kind: "solid", name: "bàn giáo viên" } }}>
      <Box c={[x, y, top - 0.07]} s={[3.6, 1.7, 0.14]} col={P.walnut} />
      <Box c={[x, y - 0.8, (top - 0.14) / 2]} s={[3.4, 0.1, top - 0.14]} col={shade(P.walnut, 1.1)} />
      {[-1, 1].map((a) => <Box key={a} c={[x + a * 1.65, y, (top - 0.14) / 2]} s={[0.16, 1.5, top - 0.14]} col={P.walnut} />)}
      <Clutter seed={11} at={[x + 0.6, y + 0.2, top]} area={[1.2, 0.6]} n={3} />
      <Lathe profile={[[0, 0], [0.22, 0], [0.26, 0.5], [0.24, 0.52]]} pos={B(x - 1.1, y + 0.2, top)} kind="ceramic" color={P.terracotta} />
      <LeafCluster leaves={Array.from({ length: 8 }, (_, i) => ({ p: [Math.cos(i * 0.8) * 0.1, 0.5 + (i % 3) * 0.08, Math.sin(i * 0.8) * 0.1] as V3, r: [R(-30 - (i % 3) * 15), i * 0.8, 0] as V3, s: 0.9 }))}
        color={P.leaf} len={0.5} wid={0.16} curl={0.3} />
      <DeskLamp at={[x + 1.3, y + 0.45, top]} on={on} />
    </group>
  );
};

/** Bảng tin: nền bần + giấy ghim lệch. */
const Bulletin = () => {
  const x = CL.x1 - 0.06, y = 0.4, z = 4.2;
  const notes = useMemo(() => {
    const r = rng(41);
    return Array.from({ length: 7 }, (_, i) => ({ y: y - 2.2 + (i % 4) * 1.25 + (r() - 0.5) * 0.3, z: z + (i < 4 ? 0.55 : -0.75) + (r() - 0.5) * 0.25, w: 0.8 + r() * 0.4, h: 0.9 + r() * 0.3, tilt: (r() - 0.5) * 0.14 }));
  }, []);
  return (
    <group userData={{ robo: { kind: "solid", name: "bảng tin" } }}>
      <Box c={[x - 0.05, y, z]} s={[0.1, 5.6, 2.9]} col={P.walnut} bevel={0.03} />
      <mesh position={B(x - 0.11, y, z)} rotation={[0, -Math.PI / 2, 0]} material={cineMaterial("rug", "#b88a5a")} receiveShadow>
        <planeGeometry args={[5.3, 2.6]} />
      </mesh>
      {notes.map((n, i) => <Poster key={i} at={[x - 0.13, n.y, n.z]} size={[n.w, n.h]} ry={-Math.PI / 2} seed={20 + i} tilt={n.tilt} />)}
    </group>
  );
};

/** Lớp học: 3×3 bàn ghế đôi nhìn về bảng đen (+y), bảng có chữ phấn (prop chalk), bàn giáo viên, 3 cửa sổ dọc tường trái
 *  đón nắng, bảng tin tường phải, đồng hồ, tủ thấp cuối lớp. Đêm: đèn trần ấm. */
export const CineClassroom = ({ t, hour = "morning", wind = 1, chalk = ["Bài 5: Phép cộng", "3 + 4 = 7", "12 + 8 = ?"] }: {
  t: number; hour?: CineSetHour; wind?: number; chalk?: string[];
}) => {
  const night = hour === "night";
  const lamps: V3[] = [[-3, -3, CL.h - 1.4], [3, -3, CL.h - 1.4], [-3, 4, CL.h - 1.4], [3, 4, CL.h - 1.4]];
  return (
    <>
      <Sky hour={hour} />
      <RoomLights hour={hour} b={CL} wins={CL_WINS} lamps={night ? lamps : []} />
      <Shell b={CL} wins={CL_WINS} wall={shade(P.cream, 0.98, 0.8)} floor={shade(P.oak, 0.92)} rod={false} />
      {/* ốp chân tường màu sage tới ngang bậu */}
      <Slab c={[0, CL.y1 - 0.03, 1.0]} s={[CL.x1 - CL.x0, 0.06, 2.0]} kind="varnish" col={P.sage} shadow={false} />
      <Slab c={[CL.x1 - 0.03, 0, 1.0]} s={[0.06, CL.y1 - CL.y0, 2.0]} kind="varnish" col={P.sage} shadow={false} />
      <Outside t={t} wind={wind} x0={CL.x0} cy={0} hour={hour} />
      <Blackboard chalk={chalk} />
      {Array.from({ length: ROWS * COLS }, (_, i) => {
        const [x, y] = deskXY(Math.floor(i / COLS), i % COLS);
        return <StudentDesk key={i} x={x} y={y} seed={i + 1} />;
      })}
      <TeacherDesk on={night} />
      <Bulletin />
      {/* đồng hồ trên bảng */}
      <group position={B(BOARD.x, CL.y1 - 0.08, 6.5)} rotation={[Math.PI / 2, 0, 0]}>
        <RoundedCylinder rTop={0.42} h={0.08} kind="ceramic" color={P.cream} bevel={0.03} />
      </group>
      {[0, 1].map((k) => (
        <mesh key={k} position={B(BOARD.x, CL.y1 - 0.14, 6.5)} rotation={[0, 0, k ? R(-60) : R(30)]} material={cineMaterial("varnish", P.ink)}>
          <boxGeometry args={[0.04, k ? 0.28 : 0.2, 0.02]} />
        </mesh>
      ))}
      {/* tủ thấp cuối lớp + cặp sách */}
      <Box c={[2.5, CL.y0 + 0.6, 1.1]} s={[7.0, 1.1, 2.2]} col={P.oak} />
      <Clutter seed={13} at={[2.5, CL.y0 + 0.6, 2.2]} area={[6, 0.6]} n={4} />
      <Poster at={[-4.5, CL.y1 - 0.03, 4.4]} size={[1.5, 2.0]} seed={7} />
      <Poster at={[6.6, CL.y1 - 0.03, 4.8]} size={[1.6, 1.2]} seed={9} />
      {lamps.map((p, i) => <CeilingLamp key={i} at={[p[0], p[1], CL.h]} on={night} />)}
    </>
  );
};

// =====================================================================================================================
// 3. BẾP
// =====================================================================================================================
const KT: Bounds = { x0: -7, x1: 7, y0: -8, y1: 7, h: 7.2 };
const KT_WIN: Win = { y0: 0.2, y1: 4.0, z0: 3.4, z1: 6.0 };
const CT = { top: 2.9, d: 1.5 };
const STOVE = { x: -2.2, y: KT.y1 - CT.d / 2 };
const SINK = { x: KT.x0 + CT.d / 2, y: (KT_WIN.y0 + KT_WIN.y1) / 2 };
const DT = { x: 1.8, y: -1.6, top: 2.5, w: 3.8, l: 2.4 };

/** Hằng số đặt nhân vật/camera trong CineKitchen (Blender). */
export const CINE_KITCHEN = {
  bounds: KT,
  window: { x: KT.x0, ...KT_WIN },
  counterTop: CT.top,
  /** bếp nấu: tâm mặt bếp; pot = đáy nồi; steam = miệng nồi (đặt CineSteam ở đây) */
  stove: [STOVE.x, STOVE.y, CT.top] as const,
  pot: [STOVE.x - 0.35, STOVE.y - 0.1, CT.top + 0.06] as const,
  steam: [STOVE.x - 0.35, STOVE.y - 0.1, CT.top + 0.75] as const,
  /** chỗ đứng nấu (quay mặt vào bếp: rotz 180) */
  cook: [STOVE.x, STOVE.y - 1.9] as const,
  sink: [SINK.x, SINK.y, CT.top] as const,
  /** đứng rửa bát (quay mặt ra cửa sổ: rotz -90) */
  washer: [SINK.x + 1.8, SINK.y] as const,
  fridge: [4.7, KT.y1 - 0.95] as const,
  /** bàn ăn: tâm, z mặt bàn, kích thước */
  table: DT,
  /** ghế bàn ăn [x, y, z mặt ghế, rotz quay vào bàn] */
  seats: {
    N: [DT.x, DT.y + DT.l / 2 + 0.75, 1.5, 0] as const,
    S: [DT.x, DT.y - DT.l / 2 - 0.75, 1.5, 180] as const,
    E: [DT.x + DT.w / 2 + 0.75, DT.y, 1.5, -90] as const,
    W: [DT.x - DT.w / 2 - 0.75, DT.y, 1.5, 90] as const,
  },
  cam: { p: [6.2, -7.4, 4.8] as V3, g: [-1.6, 3.2, 2.6] as V3, lens: 21 },
  /** vật cản trên sàn (tủ bếp tường sau + tường trái, tủ lạnh, bàn ăn) cho walk {avoid} / route() */
  solids: [
    { box: [KT.x0, KT.y1 - CT.d, 3.5, KT.y1] },
    { box: [KT.x0, -2.6, KT.x0 + CT.d, KT.y1] },
    { box: [4.7 - 1.0, KT.y1 - 1.9, 4.7 + 1.0, KT.y1] },
    { box: [DT.x - DT.w / 2, DT.y - DT.l / 2, DT.x + DT.w / 2, DT.y + DT.l / 2] },
  ] as Obstacle[],
};

/** Một dãy tủ bếp chạy dọc trục: from..to theo x (axis "x", tựa tường sau) hoặc theo y (axis "y", tựa tường trái). */
const CounterRun = ({ axis, a0, a1, c, skip = [] }: { axis: "x" | "y"; a0: number; a1: number; c: number; skip?: [number, number][] }) => {
  const L = a1 - a0, m = (a0 + a1) / 2;
  const at = (u: number, v: number, z: number): V3 => (axis === "x" ? [u, v, z] : [v, u, z]);
  const sz = (u: number, v: number, z: number): V3 => (axis === "x" ? [u, v, z] : [v, u, z]);
  const front = axis === "x" ? c - CT.d / 2 : c + CT.d / 2; // mặt trước tủ (phía trong phòng)
  const fs = axis === "x" ? -1 : 1;
  const n = Math.max(1, Math.round(L / 1.3));
  const dw = L / n;
  return (
    <group userData={{ robo: { kind: "solid", name: "tủ bếp" } }}>
      <Box c={at(m, c, (CT.top - 0.12) / 2 + 0.12)} s={sz(L, CT.d - 0.1, CT.top - 0.24)} col={P.sage} kind="varnish" bevel={0.03} />
      <Box c={at(m, c + fs * 0.12, 0.08)} s={sz(L, CT.d - 0.34, 0.16)} col={P.ink} kind="varnish" bevel={0.01} />
      <Box c={at(m, c, CT.top - 0.06)} s={sz(L + 0.06, CT.d + 0.06, 0.12)} col={shade(P.cream, 0.98)} kind="ceramic" bevel={0.03} />
      {Array.from({ length: n }, (_, i) => {
        const u = a0 + dw * (i + 0.5);
        if (skip.some(([s0, s1]) => u > s0 && u < s1)) return null;
        return (
          <group key={i}>
            <Box c={at(u, front + fs * 0.03, 1.5)} s={sz(dw - 0.1, 0.06, 2.3)} col={shade(P.sage, 1.08)} kind="varnish" bevel={0.025} />
            <Box c={at(u, front + fs * 0.08, 2.3)} s={sz(0.42, 0.05, 0.06)} col={P.mustard} kind="varnish" bevel={0.015} />
          </group>
        );
      })}
    </group>
  );
};

const Pot = ({ at }: { at: V3 }) => (
  <group position={B(...at)} userData={{ robo: { kind: "solid", name: "nồi" } }}>
    <Lathe profile={[[0, 0], [0.5, 0], [0.54, 0.05], [0.54, 0.56], [0.59, 0.6], [0.5, 0.6], [0.49, 0.1], [0, 0.1]]} kind="ceramic" color={P.terracotta} seg={32} />
    {[-1, 1].map((sg) => (
      <RoundedBox key={sg} size={[0.22, 0.06, 0.12]} pos={[sg * 0.62, 0.48, 0]} bevel={0.025} kind="varnish" color={P.ink} />
    ))}
  </group>
);

const Stove = () => {
  const { x, y } = STOVE;
  return (
    <group userData={{ robo: { kind: "solid", name: "bếp nấu" } }}>
      <Box c={[x, y - 0.05, CT.top + 0.02]} s={[2.0, 1.25, 0.06]} kind="varnish" col={P.ink} bevel={0.015} />
      {[[-0.35, -0.1], [0.45, -0.1], [-0.35, 0.35], [0.45, 0.35]].map(([dx, dy], i) => (
        <mesh key={i} position={B(x + dx, y + dy, CT.top + 0.06)} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("varnish", "#3b3b42")}>
          <ringGeometry args={[0.14, 0.24, 24]} />
        </mesh>
      ))}
      {/* lò dưới + núm vặn */}
      <Box c={[x, y - CT.d / 2 - 0.02, 1.45]} s={[1.9, 0.06, 2.2]} kind="varnish" col={shade(P.ink, 1.4)} bevel={0.03} />
      <mesh position={B(x, y - CT.d / 2 - 0.06, 1.35)} material={cineMaterial("glass", "#2a2a30")}>
        <boxGeometry args={[1.3, 0.8, 0.02]} />
      </mesh>
      {[-0.6, -0.2, 0.2, 0.6].map((dx, i) => (
        <mesh key={i} position={B(x + dx, y - CT.d / 2 - 0.08, 2.4)} rotation={[Math.PI / 2, 0, 0]} material={cineMaterial("varnish", P.cream)} castShadow>
          <cylinderGeometry args={[0.07, 0.07, 0.08, 14]} />
        </mesh>
      ))}
      {/* chụp hút mùi */}
      <Box c={[x, KT.y1 - 0.6, 5.3]} s={[2.2, 1.2, 0.35]} kind="varnish" col={P.cream} bevel={0.06} />
      <Box c={[x, KT.y1 - 0.25, 6.3]} s={[0.8, 0.5, 1.8]} kind="varnish" col={P.cream} bevel={0.04} />
      <Pot at={[STOVE.x - 0.35, STOVE.y - 0.1, CT.top + 0.06]} />
      <RoundedCylinder rTop={0.3} h={0.08} pos={B(x + 0.45, y + 0.35, CT.top + 0.1)} kind="varnish" color={P.ink} bevel={0.02} />
    </group>
  );
};

const Fridge = () => {
  const [x, y] = CINE_KITCHEN.fridge;
  return (
    <group userData={{ robo: { kind: "solid", name: "tủ lạnh" } }}>
      <Box c={[x, y, 3.0]} s={[2.0, 1.8, 6.0]} kind="ceramic" col={shade(P.cream, 1.02)} bevel={0.14} />
      <mesh position={B(x, y - 0.91, 4.2)} material={cineMaterial("varnish", shade(P.cream, 0.8))}>
        <boxGeometry args={[1.98, 0.03, 0.03]} />
      </mesh>
      {[[5.0, 1.0], [3.0, 1.4]].map(([z, hh], i) => (
        <Box key={i} c={[x - 0.7, y - 0.96, z]} s={[0.1, 0.1, hh]} kind="varnish" col={P.ink} bevel={0.04} />
      ))}
      <Poster at={[x + 0.25, y - 0.915, 5.2]} size={[0.5, 0.6]} seed={8} tilt={0.06} />
      <Poster at={[x + 0.3, y - 0.915, 3.1]} size={[0.45, 0.35]} seed={10} tilt={-0.05} />
    </group>
  );
};

const DiningTable = () => {
  const { x, y, top, w, l } = DT;
  const chairs = Object.values(CINE_KITCHEN.seats);
  return (
    <group userData={{ robo: { kind: "solid", name: "bàn ăn" } }}>
      <Box c={[x, y, top - 0.08]} s={[w, l, 0.16]} col={P.oak} bevel={0.05} />
      {[[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, c], i) => (
        <Box key={i} c={[x + a * (w / 2 - 0.25), y + c * (l / 2 - 0.25), (top - 0.16) / 2]} s={[0.16, 0.16, top - 0.16]} col={P.oak} />
      ))}
      <mesh position={B(x, y, top + 0.01)} material={cineMaterial("rug", P.berry)} receiveShadow>
        <boxGeometry args={S(w * 0.5, l + 0.04, 0.01)} />
      </mesh>
      {/* bát hoa quả */}
      <group position={B(x - 0.4, y + 0.1, top)}>
        <Lathe profile={[[0, 0], [0.25, 0], [0.5, 0.25], [0.46, 0.27], [0.22, 0.05], [0, 0.05]]} kind="ceramic" color={P.cream} />
        {[[0, 0.22, 0, P.terracotta], [0.2, 0.2, 0.1, P.mustard], [-0.18, 0.2, 0.08, P.berry], [0.05, 0.38, -0.05, P.sage]].map(([a, b2, c, col], i) => (
          <mesh key={i} position={[a as number, b2 as number, c as number]} material={cineMaterial("ceramic", col as string)} castShadow>
            <sphereGeometry args={[0.16, 18, 12]} />
          </mesh>
        ))}
      </group>
      {chairs.map(([cx, cy, cz, rz], i) => (
        <group key={i} position={B(cx, cy, 0)} rotation={[0, R(rz), 0]}>
          <RoundedBox size={[1.15, 0.12, 1.1]} pos={[0, cz - 0.06, 0]} bevel={0.04} kind="varnish" color={P.walnut} />
          {[[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, c], j) => (
            <RoundedBox key={j} size={[0.1, cz - 0.12, 0.1]} pos={[a * 0.48, (cz - 0.12) / 2, c * 0.46]} bevel={0.02} kind="varnish" color={P.walnut} />
          ))}
          <RoundedBox size={[1.15, 1.2, 0.1]} pos={[0, cz + 0.75, -0.5]} bevel={0.04} kind="varnish" color={P.walnut} />
        </group>
      ))}
    </group>
  );
};

/** Bếp ấm: tủ bếp chữ L (sage, mặt đá kem), bếp nấu + nồi bốc hơi + chụp hút mùi, bồn rửa dưới cửa sổ, tủ treo,
 *  gạch ốp, tủ lạnh dán giấy, bàn ăn 4 ghế + bát hoa quả, đèn thả. Đã gồm ánh sáng; đêm: đèn thả + đèn hút mùi ấm. */
export const CineKitchen = ({ t, hour = "morning", wind = 1, steam = true }: { t: number; hour?: CineSetHour; wind?: number; steam?: boolean }) => {
  const night = hour === "night";
  const wins = [KT_WIN];
  const backC = KT.y1 - CT.d / 2;
  return (
    <>
      <Sky hour={hour} />
      <RoomLights hour={hour} b={KT} wins={wins} lamps={[[DT.x, DT.y, KT.h - 1.6], [STOVE.x, KT.y1 - 0.8, 4.7]]} />
      <Shell b={KT} wins={wins} wall={shade(P.mustard, 1.35, 0.45)} floor={shade(P.terracotta, 1.05, 0.7)} floorKind="ceramic" rod={false} />
      <Outside t={t} wind={wind} x0={KT.x0} cy={SINK.y} hour={hour} />
      {/* gạch ốp sau dãy tủ */}
      <Slab c={[(KT.x0 + 3.6) / 2, KT.y1 - 0.04, (CT.top + 4.7) / 2]} s={[3.6 - KT.x0, 0.08, 4.7 - CT.top]} kind="ceramic" col={shade(P.teal, 1.5, 0.45)} shadow={false} />
      <Slab c={[KT.x0 + 0.04, (KT.y0 + 3) / 2 + 1.0, (CT.top + 3.4) / 2]} s={[0.08, KT.y1 - 1.5, 3.4 - CT.top]} kind="ceramic" col={shade(P.teal, 1.5, 0.45)} shadow={false} />
      <CounterRun axis="x" a0={KT.x0 + CT.d} a1={3.5} c={backC} skip={[[STOVE.x - 1, STOVE.x + 1]]} />
      <CounterRun axis="y" a0={-2.6} a1={KT.y1} c={KT.x0 + CT.d / 2} />
      {/* tủ treo */}
      {[[-5.6, -3.6], [-0.9, 3.4]].map(([a, b2], i) => (
        <group key={i}>
          <Box c={[(a + b2) / 2, KT.y1 - 0.5, 5.6]} s={[b2 - a, 1.0, 1.8]} col={P.cream} bevel={0.04} />
          {Array.from({ length: Math.round(b2 - a) }, (_, j) => {
            const dw = (b2 - a) / Math.round(b2 - a);
            return <Box key={j} c={[a + dw * (j + 0.5), KT.y1 - 1.02, 5.6]} s={[dw - 0.08, 0.05, 1.7]} col={shade(P.cream, 1.04)} bevel={0.02} />;
          })}
        </group>
      ))}
      {/* bồn rửa + vòi */}
      <mesh position={B(SINK.x + 0.1, SINK.y, CT.top + 0.005)} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("varnish", "#9aa3ad")}>
        <planeGeometry args={[0.9, 1.6]} />
      </mesh>
      <group position={B(KT.x0 + 0.3, SINK.y, CT.top)}>
        <RoundedCylinder rTop={0.05} h={0.8} pos={[0, 0.4, 0]} kind="varnish" color="#b8c0c8" bevel={0.01} seg={10} />
        <RoundedBox size={[0.5, 0.07, 0.07]} pos={[0.25, 0.8, 0]} bevel={0.03} kind="varnish" color="#b8c0c8" />
      </group>
      <Stove />
      {steam && <CineSteam t={t} at={CINE_KITCHEN.steam} height={1.6} width={0.45} opacity={0.6} wind={wind * 0.6} />}
      <Fridge />
      <DiningTable />
      <CeilingLamp at={[DT.x, DT.y, KT.h]} on={night} />
      <Clutter seed={6} at={[-5.0, backC - 0.1, CT.top]} area={[1.6, 0.5]} n={3} />
      <Clutter seed={11} at={[1.6, backC - 0.1, CT.top]} area={[1.6, 0.5]} n={2} />
      <Poster at={[KT.x1 - 0.02, -1.6, 4.6]} size={[1.6, 1.2]} ry={-Math.PI / 2} seed={7} />
    </>
  );
};

// @@NEXT
