// Sân trước nhà (look "cine", cùng chuẩn CineBedroom/CineKitchen): mặt tiền nhà có hiên + bậc + cửa chính + cửa sổ
// (sáng ấm buổi tối/đêm), mái hiên/mái chính, bãi cỏ lay theo gió chung (style.ts), lối đá, hàng rào gỗ, 3 cây tán
// tròn lay lá, luống hoa, ghế băng, hòm thư, xe đạp, trời + mây + nắng; đêm có trăng, đèn hiên, đom đóm (fx2).
// Toạ độ Blender (x phải, y vào sâu, z lên; người lớn cao ≈ 4.9). Nhà ở phía +y, mặt tiền nhìn về −y (phía camera).
// Mọi chuyển động chỉ tính từ t; vật ngẫu nhiên dùng rng có seed; cỏ/hoa/đá/cọc rào là InstancedMesh (1 draw mỗi loại).
import { useMemo } from "react";
import * as THREE from "three/webgpu";
import {
  attribute, color, cos, float, mix, mx_noise_float, normalWorld, positionGeometry, positionLocal, positionWorld, sin,
  smoothstep, uniform, uv, vec3,
} from "three/tsl";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, R, rng, type V3 } from "../kit";
import type { Obstacle } from "../motion";
import { SkyDome, sunDir } from "../gpu";
import { CINE_PALETTE as P, GLOW, shade, useCineLook, wind as windAt, windNode, WIND } from "./style";
import { cineMaterial } from "./materials";
import { roundedBoxGeo, RoundedBox, RoundedCylinder } from "./shapes";
import { leafSwayNode } from "./fx";
import { CloudShadows, FallingLeaves, Fireflies } from "./fx2";
import type { CineSetHour } from "./sets";

const noRaycast = () => {};
const S = (x: number, y: number, z: number): V3 => [x, z, y]; // cỡ hộp Blender (x, y, z) → three (x, z, y)

/** Nắng/trăng theo giờ cho sân ngoài trời (afternoon = nắng vàng chiều thấp; night = trăng lạnh từ sau phải). */
export const CINE_YARD_SUN: Record<CineSetHour, { elev: number; az: number; color: string; power: number; sky: string; ground: string; fill: number }> = {
  morning: { elev: 22, az: -50, color: "#ffe2b6", power: 4.2, sky: "#bcd4ff", ground: "#7d8a4a", fill: 0.75 },
  afternoon: { elev: 27, az: -62, color: "#ffcf8e", power: 4.6, sky: "#c8d8f4", ground: "#8a7a44", fill: 0.7 },
  evening: { elev: 8, az: -74, color: "#ff9a58", power: 3.0, sky: "#b99ab4", ground: "#6a4a3a", fill: 0.5 },
  night: { elev: 38, az: 35, color: "#9fb6ff", power: 0.75, sky: "#3a4c86", ground: "#1c2230", fill: 0.32 },
};

// =====================================================================================================================
// bố cục (Blender)
// =====================================================================================================================
const HOUSE = { x0: -13, x1: 13, y0: 9, y1: 20, h: 9, pitch: 38, eave: 1.5 };
const RIDGE_Z = HOUSE.h + ((HOUSE.y1 - HOUSE.y0) / 2) * Math.tan(R(HOUSE.pitch));
const PORCH = { x0: -4.2, x1: 4.2, y0: 6, y1: HOUSE.y0, top: 1.2, roofZ: 8.0 };
const STEP = { n: 3, rise: 0.4, run: 0.65 };
const STEPS_Y0 = PORCH.y0 - STEP.n * STEP.run;
const DOOR = { x: 0, w: 2.8, z0: PORCH.top, z1: PORCH.top + 6.0 };
const WINS = [-8, 8].map((x) => ({ x, w: 3.8, z0: 2.6, z1: 6.8 }));
const FENCE = { y: -12, x0: -22, x1: 22, h: 2.8, gate: 1.9 };
const PATH = { w: 3.0, y0: FENCE.y, y1: STEPS_Y0 };
const LAWN = { x0: -23, x1: 23, y0: FENCE.y + 0.3, y1: HOUSE.y0 };
const TREES = [
  { at: [-11.5, -4.5] as [number, number], h: 16, seed: 3, leaf: "#5a8f34" },
  { at: [13, -1.5] as [number, number], h: 18, seed: 8, leaf: "#6f9a36" },
  { at: [-19, 4.5] as [number, number], h: 15, seed: 12, leaf: "#4c7f33" },
];
const BEDS = [
  { x0: -12.4, x1: -4.9, y0: 6.9, y1: 8.8 },
  { x0: 4.9, x1: 12.4, y0: 6.9, y1: 8.8 },
];
const BENCH = { at: [9, -5.5] as [number, number], rotz: -90, seatZ: 1.45 };
const MAILBOX = [3.4, -11.3] as const;
const BIKE = [-6.6, 3.2] as const;
const LAMP = [2.35, HOUSE.y0 - 0.18, 5.6] as const;

/** Hằng số đặt nhân vật/camera trong CineYard (Blender). */
export const CINE_YARD = {
  house: HOUSE,
  ridgeZ: RIDGE_Z,
  /** hiên: mặt sàn z = top; bậc thềm 3 bậc từ y = stepsY0 tới mép hiên */
  porch: PORCH,
  stepsY0: STEPS_Y0,
  door: [DOOR.x, HOUSE.y0, DOOR.z0] as const,
  /** đứng trước cửa trên hiên (z = sàn hiên → at[2]) */
  porchSpot: [0, 7.3, PORCH.top] as const,
  windows: WINS.map((w) => [w.x, HOUSE.y0, (w.z0 + w.z1) / 2] as const),
  /** lối đá: trục x = 0, rộng w, từ cổng (y0) tới chân bậc (y1) */
  path: PATH,
  fence: FENCE,
  gate: [0, FENCE.y] as const,
  /** hai chỗ đứng nói chuyện trên lối đi (mặt nhìn nhau: trái rotz −70, phải rotz 70) */
  talk: [[-1.35, -3.5], [1.35, -3.5]] as const,
  /** ghế băng nhìn về lối đi (−x): ngồi rotz −90, sit = z */
  benchSeat: [BENCH.at[0], BENCH.at[1], BENCH.seatZ] as const,
  mailbox: MAILBOX,
  bike: BIKE,
  trees: TREES.map((t) => t.at),
  porchLamp: LAMP,
  /** camera toàn cảnh mặc định (từ ngoài cổng, hơi cao) */
  cam: { p: [7, -27, 6.5] as V3, g: [0, 2, 4.2] as V3, lens: 22 },
  sun: CINE_YARD_SUN,
  /** vật cản trên sân (nhà, hàng rào trừ ô cổng, gốc cây, luống hoa, ghế băng, hòm thư, xe đạp) cho walk {avoid} / route() */
  solids: [
    { box: [HOUSE.x0, HOUSE.y0, HOUSE.x1, HOUSE.y1] },
    { box: [FENCE.x0, FENCE.y - 0.2, -FENCE.gate / 2, FENCE.y + 0.2] },
    { box: [FENCE.gate / 2, FENCE.y - 0.2, FENCE.x1, FENCE.y + 0.2] },
    ...TREES.map((t) => ({ at: t.at, r: 0.9 })),
    ...BEDS.map((b) => ({ box: [b.x0, b.y0, b.x1, b.y1] })),
    { box: [BENCH.at[0] - 0.65, BENCH.at[1] - 2.4, BENCH.at[0] + 0.65, BENCH.at[1] + 2.4] },
    { at: [MAILBOX[0], MAILBOX[1]], r: 0.45 },
    { box: [BIKE[0] - 1.6, BIKE[1] - 0.6, BIKE[0] + 1.6, BIKE[1] + 0.6] },
  ] as Obstacle[],
};

// =====================================================================================================================
// thời gian + vật liệu dùng chung (tạo một lần, uniform chung)
// =====================================================================================================================
const yT = uniform(0); // t
const yW = uniform(1); // cường độ gió
const WIND3 = vec3(WIND.dir[0], 0, -WIND.dir[1]);
const once = <T,>(f: () => T) => {
  let v: T | undefined;
  return () => (v ??= f());
};

const grassMats = once(() => {
  const patch = mx_noise_float(vec3(positionWorld.x.mul(0.09), positionWorld.z.mul(0.09), float(3))).mul(0.5).add(0.5);
  const fine = mx_noise_float(vec3(positionWorld.x.mul(0.7), positionWorld.z.mul(0.7), float(8))).mul(0.5).add(0.5);
  const base = mix(mix(color("#4a7d2a"), color("#78a83c"), patch), color("#9aa84a"), smoothstep(0.62, 0.9, fine).mul(0.35));
  // lá cỏ: uốn theo gió chung (windNode), ngọn sáng hơn gốc
  const blade = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 0.8 });
  const h = uv().y;
  const ip = attribute("ipos", "vec3");
  const ia = attribute("iang", "float");
  const sw = windNode(yT, ip, yW).mul(0.22).add(windNode(yT.mul(1.7), ip.mul(3.1), yW).mul(0.05));
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const lean: any = sw.mul(h.mul(h));
  // gió theo hướng thế giới → đổi về toạ độ riêng của lá (đã xoay iang quanh trục đứng)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const wx: any = WIND3.x.mul(lean), wz: any = WIND3.z.mul(lean);
  const lx = wx.mul(cos(ia)).sub(wz.mul(sin(ia)));
  const lz = wx.mul(sin(ia)).add(wz.mul(cos(ia)));
  blade.positionNode = positionLocal.add(vec3(lx, lean.abs().mul(-0.25), lz));
  blade.colorNode = mix(base.mul(0.55), mix(base, color("#d8e07a"), 0.32), h);
  const ground = new THREE.MeshStandardNodeMaterial({ roughness: 0.95 });
  ground.colorNode = base.mul(0.78);
  return { blade, ground };
});

const stoneMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.88 });
  const n = mx_noise_float(positionWorld.mul(2.2)).mul(0.5).add(0.5);
  const sp = smoothstep(0.55, 0.8, mx_noise_float(positionWorld.mul(9)).mul(0.5).add(0.5));
  m.colorNode = color("#ffffff").mul(n.mul(0.22).add(0.82)).sub(sp.mul(0.08));
  return m;
});

const concreteMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.92 });
  m.colorNode = color("#bdb3a4").mul(mx_noise_float(positionWorld.mul(1.3)).mul(0.08).add(1));
  return m;
});
const asphaltMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.95 });
  const line = smoothstep(0.12, 0.08, positionWorld.z.add(19.5).abs()).mul(smoothstep(0.0, 0.2, sin(positionWorld.x.mul(0.8))));
  m.colorNode = mix(color("#5d5a58").mul(mx_noise_float(positionWorld.mul(3)).mul(0.08).add(1)), color("#e9dfc6"), line);
  return m;
});

/** mái ngói: hàng ngói theo độ cao (three y), mỗi hàng lệch sắc nhẹ, rãnh tối giữa hàng */
const roofMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.78 });
  const row = positionWorld.y.mul(2.2);
  const groove = smoothstep(0.0, 0.18, row.fract());
  const tile = mx_noise_float(vec3(positionWorld.x.mul(1.4), row.floor(), float(1))).mul(0.5).add(0.5);
  m.colorNode = color("#9c4a34").mul(tile.mul(0.22).add(0.86)).mul(groove.mul(0.35).add(0.65));
  return m;
});
const brickMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
  const r = positionWorld.y.mul(3.2);
  const off = r.floor().mul(0.5);
  const cx = positionWorld.x.add(positionWorld.z).mul(1.6).add(off);
  const mortar = smoothstep(0.0, 0.08, r.fract()).mul(smoothstep(0.0, 0.05, cx.fract()));
  m.colorNode = mix(color("#d9c9b0"), color("#a85a3e").mul(mx_noise_float(vec3(cx.floor(), r.floor(), float(2))).mul(0.15).add(0.9)), mortar);
  return m;
});

/** kính cửa sổ: ngày = xanh tối phản trời; tối/đêm = đèn trong nhà ấm (tách bản theo giờ, không đổi uniform) */
const paneMat = (() => {
  const c = new Map<string, THREE.Material>();
  return (mode: "day" | "dusk" | "night") => {
    const hit = c.get(mode);
    if (hit) return hit;
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.12, metalness: 0.2 });
    const v = uv().y;
    if (mode === "day") {
      m.colorNode = mix(color("#2c3a4e"), color("#8fb0cf"), smoothstep(0.2, 1.0, v).mul(0.55));
    } else {
      m.colorNode = color("#3a2c22");
      const k = mode === "night" ? 1.5 : 0.9;
      // ấm hơn ở dưới (đèn bàn), sáng dần lên trần — trông như phòng có người
      m.emissiveNode = mix(color("#ffb36a"), color("#ffd9a0"), v).mul(k).mul(mx_noise_float(vec3(uv().mul(3), float(5))).mul(0.15).add(0.92));
    }
    c.set(mode, m);
    return m;
  };
})();
const lampGlass = (() => {
  const c = new Map<boolean, THREE.Material>();
  return (on: boolean) => {
    const hit = c.get(on);
    if (hit) return hit;
    const m = new THREE.MeshStandardNodeMaterial({ color: "#f5e6c8", roughness: 0.3 });
    m.emissive = new THREE.Color(P.lamp);
    m.emissiveIntensity = on ? GLOW.hot : 0.05;
    c.set(on, m);
    return m;
  };
})();

/** tán lá: màu lệch theo nhiễu + chút xuyên sáng; lá rung theo gió chung (leafSwayNode) */
const canopyMat = (() => {
  const c = new Map<string, THREE.Material>();
  return (leaf: string) => {
    const hit = c.get(leaf);
    if (hit) return hit;
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
    const n = mx_noise_float(positionWorld.mul(0.55)).mul(0.5).add(0.5);
    const f = mx_noise_float(positionWorld.mul(3.2)).mul(0.5).add(0.5);
    m.colorNode = mix(color(shade(leaf, 0.7)), color(shade(leaf, 1.3, 1.1)), n).mul(f.mul(0.25).add(0.85));
    m.emissiveNode = color(shade(leaf, 0.9)).mul(normalWorld.y.mul(0.5).add(0.5)).mul(0.1);
    m.positionNode = leafSwayNode(yT.mul(yW), 0.09, positionGeometry.y.mul(0.5).add(0.5));
    c.set(leaf, m);
    return m;
  };
})();
const barkMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
  m.colorNode = mix(color("#4a3222"), color("#7a563a"), mx_noise_float(positionLocal.mul(vec3(5, 0.8, 5))).mul(0.5).add(0.5));
  return m;
});

/** khối tán phồng (icosa méo, đã gộp đỉnh → không nứt) */
const blobGeo = once(() => {
  const g = mergeVertices(new THREE.IcosahedronGeometry(1, 3).deleteAttribute("normal").deleteAttribute("uv"));
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const k = 0.86 + rng(i * 17 + 3)() * 0.26;
    p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * 0.82, p.getZ(i) * k);
  }
  g.computeVertexNormals();
  return g;
});

// =====================================================================================================================
// bầu trời
// =====================================================================================================================
const nightSkyMat = once(() => {
  const m = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false, fog: false });
  const d = positionLocal.normalize();
  const up = d.y.max(0);
  const grad = mix(color("#2f3f72"), color("#0b1230"), smoothstep(0.0, 0.55, up));
  const st = smoothstep(0.93, 0.985, mx_noise_float(d.mul(170)).mul(0.5).add(0.5)).mul(smoothstep(0.08, 0.3, up));
  const haze = mx_noise_float(d.mul(vec3(3, 9, 3))).mul(0.5).add(0.5).mul(smoothstep(0.35, 0.0, up)).mul(0.12);
  m.colorNode = grad.add(vec3(st.mul(1.6))).add(color("#5a5f8a").mul(haze));
  return m;
});
const moonMat = once(() => {
  const m = new THREE.MeshBasicNodeMaterial({ fog: false });
  m.colorNode = color("#fff6dc").mul(mx_noise_float(positionLocal.mul(0.9)).mul(0.12).add(1.6));
  return m;
});

const Sky = ({ hour }: { hour: CineSetHour }) => {
  const s = CINE_YARD_SUN[hour];
  if (hour !== "night") return <SkyDome elev={s.elev} az={s.az} haze={hour === "evening" ? 6.5 : hour === "morning" ? 2.6 : 3.4} />;
  const d = sunDir(s.elev, s.az);
  return (
    <>
      <mesh material={nightSkyMat()} raycast={noRaycast} renderOrder={-1}>
        <sphereGeometry args={[110, 32, 16]} />
      </mesh>
      <mesh position={d.clone().multiplyScalar(100).toArray()} material={moonMat()} raycast={noRaycast}>
        <sphereGeometry args={[3.2, 24, 16]} />
      </mesh>
    </>
  );
};

// =====================================================================================================================
// ánh sáng
// =====================================================================================================================
const YardLights = ({ hour }: { hour: CineSetHour }) => {
  const s = CINE_YARD_SUN[hour];
  const d = sunDir(s.elev, s.az);
  const tgt = B(0, 0, 0);
  const span = 30;
  const lit = hour === "evening" || hour === "night";
  // look "bright" (ban ngày): nắng dịu hơn, bóng mềm; trời + fill mạnh → bóng nhạt, màu sạch
  const br = useCineLook() === "bright" && hour !== "night";
  return (
    <>
      <directionalLight
        position={[tgt[0] + d.x * 50, d.y * 50, tgt[2] + d.z * 50]}
        intensity={br ? s.power * 0.7 : s.power}
        color={s.color}
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-span}
        shadow-camera-right={span}
        shadow-camera-top={span}
        shadow-camera-bottom={-span}
        shadow-camera-near={1}
        shadow-camera-far={120}
        shadow-bias={-0.0003}
        shadow-normalBias={0.04}
        shadow-radius={br ? 6 : 3}
        ref={(l: THREE.DirectionalLight | null) => {
          if (l) {
            l.target.position.set(...tgt);
            l.target.updateMatrixWorld();
          }
        }}
      />
      <hemisphereLight args={br ? ["#e8f1ff", "#c9b48a", Math.max(1.4, s.fill * 2.2)] : [s.sky, s.ground, s.fill]} />
      {/* fill dịu phía camera (không bóng) → mặt nhân vật/mặt tiền ngược sáng không đen */}
      <directionalLight position={B(-20, -40, 14)} intensity={br ? 1.1 : hour === "night" ? 0.25 : 0.55} color={hour === "night" ? "#8fa4e0" : "#ffe9d0"} />
      {lit && (
        <>
          <pointLight position={B(LAMP[0], LAMP[1] - 0.9, LAMP[2])} color={P.lamp} intensity={hour === "night" ? 70 : 45} distance={30} decay={1.7} />
          {WINS.map((w, i) => (
            <pointLight key={i} position={B(w.x, HOUSE.y0 - 1.6, (w.z0 + w.z1) / 2)} color="#ffbe7a" intensity={hour === "night" ? 28 : 14} distance={18} decay={1.8} />
          ))}
        </>
      )}
    </>
  );
};

// =====================================================================================================================
// cỏ (instanced, gió chung)
// =====================================================================================================================
const inRect = (x: number, y: number, r: { x0: number; x1: number; y0: number; y1: number }, pad = 0) =>
  x > r.x0 - pad && x < r.x1 + pad && y > r.y0 - pad && y < r.y1 + pad;

const YardGrass = ({ density }: { density: number }) => {
  const mesh = useMemo(() => {
    const H = 0.26;
    const blade = new THREE.PlaneGeometry(0.07, H, 1, 3);
    blade.translate(0, H / 2, 0);
    const pos = blade.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const k = pos.getY(i) / H;
      pos.setX(i, pos.getX(i) * (1 - k * 0.9));
      pos.setZ(i, k * k * 0.06); // cong nhẹ
    }
    blade.computeVertexNormals();
    const r = rng(41);
    const want = Math.round((LAWN.x1 - LAWN.x0) * (LAWN.y1 - LAWN.y0) * density);
    const pts: number[] = [];
    const pathR = { x0: -PATH.w / 2, x1: PATH.w / 2, y0: PATH.y0, y1: PATH.y1 };
    const porchR = { x0: PORCH.x0, x1: PORCH.x1, y0: STEPS_Y0, y1: PORCH.y1 };
    for (let i = 0; i < want; i++) {
      const x = LAWN.x0 + r() * (LAWN.x1 - LAWN.x0);
      const y = LAWN.y0 + r() * (LAWN.y1 - LAWN.y0);
      const a = r(), s = r(), lean = r();
      if (inRect(x, y, pathR, 0.05) || inRect(x, y, porchR, 0.1) || BEDS.some((b) => inRect(x, y, b, 0.05))) continue;
      if (TREES.some((t) => (x - t.at[0]) ** 2 + (y - t.at[1]) ** 2 < 0.8)) continue;
      // cỏ thưa dần sát lối đi / chân nhà (vạt cỏ xén)
      pts.push(x, y, a, s, lean);
    }
    const n = pts.length / 5;
    const mats = grassMats();
    const m = new THREE.InstancedMesh(blade, mats.blade, n);
    const o = new THREE.Object3D();
    const ipos = new Float32Array(n * 3);
    const iang = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const [x, y, a, s, lean] = pts.slice(i * 5, i * 5 + 5);
      o.position.set(...B(x, y, 0));
      ipos.set([o.position.x, o.position.y, o.position.z], i * 3);
      iang[i] = a * Math.PI * 2;
      o.rotation.set(0, iang[i], (lean - 0.5) * 0.35);
      o.scale.set(1, 0.6 + s * 0.9, 1);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    }
    blade.setAttribute("ipos", new THREE.InstancedBufferAttribute(ipos, 3));
    blade.setAttribute("iang", new THREE.InstancedBufferAttribute(iang, 1));
    m.receiveShadow = true;
    m.frustumCulled = false;
    m.raycast = noRaycast;
    return m;
  }, [density]);
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// đá lối đi, hoa (instanced, màu từng cái qua instanceColor)
// =====================================================================================================================
const PathStones = () => {
  const mesh = useMemo(() => {
    const g = mergeVertices(new THREE.CylinderGeometry(1, 1, 1, 9, 1).deleteAttribute("normal").deleteAttribute("uv"));
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const a = Math.atan2(p.getZ(i), p.getX(i));
      const k = 1 + Math.sin(a * 3 + 1) * 0.08 + Math.sin(a * 5) * 0.05;
      p.setXYZ(i, p.getX(i) * k, p.getY(i) * (p.getY(i) > 0 ? 1 : 1), p.getZ(i) * k);
    }
    g.computeVertexNormals();
    const r = rng(19);
    const items: { x: number; y: number; sx: number; sy: number; a: number; c: number }[] = [];
    for (let y = PATH.y0 + 0.7; y < PATH.y1 - 0.4; y += 1.25 + r() * 0.15) {
      const two = r() < 0.6;
      if (two) {
        items.push({ x: -0.68 + (r() - 0.5) * 0.12, y, sx: 0.66, sy: 0.55, a: r(), c: r() });
        items.push({ x: 0.68 + (r() - 0.5) * 0.12, y: y + (r() - 0.5) * 0.2, sx: 0.66, sy: 0.55, a: r(), c: r() });
      } else items.push({ x: (r() - 0.5) * 0.3, y, sx: 1.25, sy: 0.56, a: r(), c: r() });
    }
    const m = new THREE.InstancedMesh(g, stoneMat(), items.length);
    const o = new THREE.Object3D();
    const col = new THREE.Color();
    const tones = ["#c9c0b0", "#b5ab9a", "#d6cdbb", "#a89d8c"];
    items.forEach((s, i) => {
      o.position.set(...B(s.x, s.y, 0.04));
      o.rotation.set(0, (s.a - 0.5) * 0.6, 0);
      o.scale.set(s.sx, 0.12, s.sy);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, col.set(tones[Math.floor(s.c * tones.length) % tones.length]));
    });
    m.castShadow = false;
    m.receiveShadow = true;
    m.raycast = noRaycast;
    return m;
  }, []);
  return <primitive object={mesh} />;
};

const flowerMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.6 });
  const ip = attribute("ipos", "vec3");
  const k = positionGeometry.y.add(1.2).max(0);
  const sw = windNode(yT, ip, yW).mul(0.07).mul(k);
  m.positionNode = positionLocal.add(WIND3.mul(sw).add(vec3(0, 0, sin(yT.mul(5.1).add(ip.x.mul(4))).mul(0.02).mul(k))));
  m.emissiveNode = color("#ffffff").mul(0.04);
  return m;
});

/** hoa: mỗi bông = một đầu tròn trên cuống (cuống là lá-mầm xanh chung geometry) */
const Flowers = ({ spots, seed, size = 1 }: { spots: [number, number, number][]; seed: number; size?: number }) => {
  const mesh = useMemo(() => {
    const head = new THREE.IcosahedronGeometry(0.2, 1);
    head.scale(1, 0.6, 1);
    head.translate(0, 0.0, 0);
    const r = rng(seed);
    const pal = ["#e85a6a", "#f2b632", "#f5f0e6", "#c46ad6", "#ff8a4c", "#ef7fa8"];
    const m = new THREE.InstancedMesh(head, flowerMat(), spots.length);
    const o = new THREE.Object3D();
    const col = new THREE.Color();
    const ipos = new Float32Array(spots.length * 3);
    spots.forEach(([x, y, z], i) => {
      o.position.set(...B(x, y, z));
      ipos.set([o.position.x, o.position.y, o.position.z], i * 3);
      o.rotation.set((r() - 0.5) * 0.5, r() * 6.28, (r() - 0.5) * 0.5);
      o.scale.setScalar(size * (0.75 + r() * 0.5));
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, col.set(pal[Math.floor(r() * pal.length)]));
    });
    head.setAttribute("ipos", new THREE.InstancedBufferAttribute(ipos, 3));
    m.castShadow = true;
    m.receiveShadow = true;
    m.raycast = noRaycast;
    return m;
  }, [spots, seed, size]);
  return <primitive object={mesh} />;
};

/** luống hoa: viền gạch thấp + đất + bụi lá + hoa */
const bushMat = once(() => canopyMat("#4f7f36"));
const FlowerBeds = () => {
  const data = useMemo(() => {
    const r = rng(73);
    const spots: [number, number, number][] = [];
    const bushes: { p: V3; s: number }[] = [];
    for (const b of BEDS) {
      const w = b.x1 - b.x0;
      for (let i = 0; i < Math.round(w * 1.1); i++) bushes.push({ p: B(b.x0 + 0.5 + r() * (w - 1), b.y0 + 0.6 + r() * (b.y1 - b.y0 - 1), 0.4), s: 0.6 + r() * 0.35 });
      for (let i = 0; i < Math.round(w * 9); i++) spots.push([b.x0 + 0.2 + r() * (w - 0.4), b.y0 + 0.25 + r() * (b.y1 - b.y0 - 0.5), 0.75 + r() * 0.55]);
    }
    // bồn hoa tròn quanh gốc cây trước
    const t = TREES[0].at;
    for (let i = 0; i < 46; i++) {
      const a = r() * Math.PI * 2, rr = 1.1 + r() * 0.9;
      spots.push([t[0] + Math.cos(a) * rr, t[1] + Math.sin(a) * rr, 0.35 + r() * 0.3]);
    }
    // hộp hoa dưới cửa sổ
    for (const w of WINS) for (let i = 0; i < 16; i++) spots.push([w.x - w.w / 2 + 0.2 + r() * (w.w - 0.4), HOUSE.y0 - 0.45 - r() * 0.3, w.z0 - 0.15 + r() * 0.25]);
    return { spots, bushes };
  }, []);
  const edge = shade(P.terracotta, 0.95, 0.8);
  return (
    <group>
      {BEDS.map((b, i) => (
        <group key={i}>
          <RoundedBox size={S(b.x1 - b.x0, b.y1 - b.y0, 0.32)} pos={B((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, 0.12)} bevel={0.06} kind="ceramic" color={edge} />
          <mesh position={B((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, 0.3)} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("plaster", "#5a3d2a")} receiveShadow>
            <planeGeometry args={[b.x1 - b.x0 - 0.3, b.y1 - b.y0 - 0.3]} />
          </mesh>
        </group>
      ))}
      <mesh position={B(TREES[0].at[0], TREES[0].at[1], 0.03)} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("plaster", "#5a3d2a")} receiveShadow>
        <ringGeometry args={[0.3, 2.1, 32]} />
      </mesh>
      {data.bushes.map((b, i) => <mesh key={i} geometry={blobGeo()} material={bushMat()} position={b.p} scale={b.s} castShadow receiveShadow raycast={noRaycast} />)}
      {/* hộp hoa dưới cửa sổ */}
      {WINS.map((w, i) => (
        <RoundedBox key={i} size={S(w.w + 0.3, 0.6, 0.5)} pos={B(w.x, HOUSE.y0 - 0.32, w.z0 - 0.35)} bevel={0.05} kind="varnish" color={P.walnut} />
      ))}
      <Flowers spots={data.spots} seed={5} />
    </group>
  );
};

// =====================================================================================================================
// nhà: thân, mái, cửa, cửa sổ, hiên, bậc, đèn hiên
// =====================================================================================================================
const Tri = ({ pts, mat }: { pts: [V3, V3, V3]; mat: THREE.Material }) => {
  const g = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pts.flatMap((p) => B(...p)), 3));
    geo.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, 1, 0, 0.5, 1], 2));
    geo.computeVertexNormals();
    return geo;
  }, [pts]);
  return <mesh geometry={g} material={mat} castShadow receiveShadow />;
};
const GABLES: [V3, V3, V3][] = [HOUSE.x0, HOUSE.x1].map((x) => [[x, HOUSE.y0, HOUSE.h], [x, HOUSE.y1, HOUSE.h], [x, (HOUSE.y0 + HOUSE.y1) / 2, RIDGE_Z]] as [V3, V3, V3]);

const Window = ({ x, w, z0, z1, mode }: { x: number; w: number; z0: number; z1: number; mode: "day" | "dusk" | "night" }) => {
  const y = HOUSE.y0;
  const cz = (z0 + z1) / 2, hh = z1 - z0;
  const f = 0.22;
  const trim = P.cream;
  const bars: { c: V3; s: V3 }[] = [
    { c: [x, y - 0.12, z0], s: [w + 0.5, 0.3, f] },
    { c: [x, y - 0.12, z1], s: [w + 0.4, 0.26, f * 1.3] },
    { c: [x - w / 2, y - 0.12, cz], s: [f, 0.26, hh] },
    { c: [x + w / 2, y - 0.12, cz], s: [f, 0.26, hh] },
    { c: [x, y - 0.1, cz], s: [0.1, 0.18, hh] },
    { c: [x, y - 0.1, z0 + hh * 0.58], s: [w, 0.18, 0.1] },
  ];
  const curtain = cineMaterial("fabric", mode === "day" ? P.linen : "#f0c896");
  return (
    <group userData={{ robo: { kind: "solid", name: "cửa sổ" } }}>
      <mesh position={B(x, y - 0.03, cz)} material={paneMat(mode)} raycast={noRaycast}>
        <planeGeometry args={[w, hh]} />
      </mesh>
      {/* rèm trong nhà thấy qua kính (hai vạt hai bên) */}
      {[-1, 1].map((sg) => (
        <mesh key={sg} position={B(x + sg * (w / 2 - 0.45), y - 0.05, cz + 0.2)} material={curtain} raycast={noRaycast}>
          <planeGeometry args={[0.7, hh - 0.5]} />
        </mesh>
      ))}
      {bars.map((b, i) => <RoundedBox key={i} size={S(...b.s)} pos={B(...b.c)} bevel={0.04} kind="varnish" color={trim} />)}
      {/* cánh chớp hai bên */}
      {[-1, 1].map((sg) => (
        <group key={`s${sg}`}>
          <RoundedBox size={S(1.15, 0.14, hh + 0.2)} pos={B(x + sg * (w / 2 + 0.78), y - 0.1, cz)} bevel={0.04} kind="varnish" color={P.teal} />
          {Array.from({ length: 7 }, (_, j) => (
            <RoundedBox key={j} size={S(0.95, 0.05, 0.08)} pos={B(x + sg * (w / 2 + 0.78), y - 0.19, z0 + 0.5 + (j * (hh - 1)) / 6)} bevel={0.02} kind="varnish" color={shade(P.teal, 0.85)} />
          ))}
        </group>
      ))}
    </group>
  );
};

const Door = () => {
  const y = HOUSE.y0;
  const { x, w, z0, z1 } = DOOR;
  const h = z1 - z0;
  return (
    <group userData={{ robo: { kind: "solid", name: "cửa chính" } }}>
      {/* khung */}
      <RoundedBox size={S(w + 0.7, 0.3, 0.35)} pos={B(x, y - 0.12, z1 + 0.12)} bevel={0.05} kind="varnish" color={P.cream} />
      {[-1, 1].map((sg) => <RoundedBox key={sg} size={S(0.32, 0.3, h + 0.1)} pos={B(x + sg * (w / 2 + 0.16), y - 0.12, z0 + h / 2)} bevel={0.04} kind="varnish" color={P.cream} />)}
      {/* cánh cửa + ô pa-nô + ô kính nhỏ */}
      <RoundedBox size={S(w, 0.22, h)} pos={B(x, y - 0.05, z0 + h / 2)} bevel={0.04} kind="varnish" color={P.berry} />
      {[[-0.6, 1.3], [0.6, 1.3], [-0.6, 3.1], [0.6, 3.1]].map(([dx, dz], i) => (
        <RoundedBox key={i} size={S(0.9, 0.06, 1.3)} pos={B(x + dx, y - 0.18, z0 + dz)} bevel={0.03} kind="varnish" color={shade(P.berry, 0.85)} />
      ))}
      <mesh position={B(x, y - 0.17, z0 + 4.8)} material={paneMat("day")} raycast={noRaycast}>
        <circleGeometry args={[0.55, 24]} />
      </mesh>
      <mesh position={B(x + 0.95, y - 0.32, z0 + 2.7)} material={cineMaterial("varnish", "#d8b04a")} castShadow>
        <sphereGeometry args={[0.11, 14, 10]} />
      </mesh>
      {/* thảm chùi chân */}
      <RoundedBox size={S(2.4, 1.2, 0.05)} pos={B(x, y - 1.0, z0 + 0.02)} bevel={0.02} kind="rug" color={P.mustard} />
    </group>
  );
};

const PorchLamp = ({ on }: { on: boolean }) => {
  const [x, y, z] = LAMP;
  return (
    <group position={B(x, y, z)} userData={{ robo: { kind: "solid", name: "đèn hiên" } }}>
      <RoundedBox size={S(0.16, 0.5, 0.16)} pos={B(0, -0.15, 0.55)} bevel={0.04} kind="varnish" color={P.ink} />
      <RoundedBox size={S(0.6, 0.6, 0.12)} pos={B(0, -0.45, 0.62)} bevel={0.04} kind="varnish" color={P.ink} />
      <mesh position={B(0, -0.45, 0.15)} material={lampGlass(on)} castShadow={false}>
        <boxGeometry args={S(0.44, 0.44, 0.8)} />
      </mesh>
      <RoundedBox size={S(0.56, 0.56, 0.1)} pos={B(0, -0.45, -0.28)} bevel={0.03} kind="varnish" color={P.ink} />
    </group>
  );
};

const House = ({ mode, lampOn }: { mode: "day" | "dusk" | "night"; lampOn: boolean }) => {
  const { x0, x1, y0, y1, h, pitch, eave } = HOUSE;
  const wall = "#ead8b8";
  const cy = (y0 + y1) / 2;
  const half = (y1 - y0) / 2 + eave;
  const slant = half / Math.cos(R(pitch));
  const tan = Math.tan(R(pitch));
  const zMid = h + ((half / 2) - eave) * tan + 0.25;
  const steps = Array.from({ length: STEP.n }, (_, i) => i);
  return (
    <group>
      {/* thân nhà */}
      <mesh position={B((x0 + x1) / 2, cy, h / 2)} material={cineMaterial("plaster", wall)} castShadow receiveShadow userData={{ robo: { kind: "solid", name: "nhà" } }}>
        <boxGeometry args={S(x1 - x0, y1 - y0, h)} />
      </mesh>
      {GABLES.map((g, i) => <Tri key={i} pts={g} mat={cineMaterial("plaster", wall)} />)}
      {/* chân tường đá + len ngang tầng */}
      <mesh position={B((x0 + x1) / 2, y0 - 0.06, 0.45)} material={stoneMat()} receiveShadow castShadow>
        <boxGeometry args={S(x1 - x0 + 0.2, 0.25, 0.9)} />
      </mesh>
      <RoundedBox size={S(x1 - x0 + 0.2, 0.25, 0.22)} pos={B((x0 + x1) / 2, y0 - 0.08, h - 0.2)} bevel={0.04} kind="varnish" color={P.cream} />
      {[x0, x1].map((x, i) => <RoundedBox key={i} size={S(0.35, 0.35, h)} pos={B(x, y0 - 0.05, h / 2)} bevel={0.05} kind="varnish" color={P.cream} />)}
      {/* mái hai mái (trước + sau) + diềm + máng nước */}
      {[1, -1].map((sg) => (
        <group key={sg} position={B((x0 + x1) / 2, cy - sg * half / 2, zMid)} rotation={[sg * R(pitch), 0, 0]}>
          <mesh material={roofMat()} castShadow receiveShadow>
            <boxGeometry args={[x1 - x0 + 2.4, 0.42, slant]} />
          </mesh>
        </group>
      ))}
      <RoundedBox size={S(x1 - x0 + 2.5, 0.25, 0.55)} pos={B((x0 + x1) / 2, y0 - eave - 0.05, h - eave * tan + 0.02)} bevel={0.05} kind="varnish" color={P.cream} />
      <RoundedCylinder rTop={0.16} h={x1 - x0 + 2.5} pos={B((x0 + x1) / 2, y0 - eave - 0.2, h - eave * tan - 0.25)} rot={[0, 0, Math.PI / 2]} kind="varnish" color="#9aa0a6" bevel={0.02} seg={12} />
      <RoundedBox size={S(1.2, 1.0, 0.5)} pos={B((x0 + x1) / 2, cy, RIDGE_Z + 0.25)} bevel={0.1} kind="ceramic" color="#7e3a2a" />
      {/* ống khói */}
      <mesh position={B(7, cy + 2, RIDGE_Z + 0.2)} material={brickMat()} castShadow receiveShadow>
        <boxGeometry args={S(1.8, 1.8, 5.2)} />
      </mesh>
      <RoundedBox size={S(2.1, 2.1, 0.35)} pos={B(7, cy + 2, RIDGE_Z + 2.9)} bevel={0.06} kind="ceramic" color="#6d5f56" />
      {/* cửa + cửa sổ + đèn hiên */}
      <Door />
      {WINS.map((w, i) => <Window key={i} {...w} mode={mode} />)}
      <PorchLamp on={lampOn} />
      {/* hiên: sàn gỗ, bậc thềm, cột, mái hiên, lan can thấp */}
      <RoundedBox size={S(PORCH.x1 - PORCH.x0, PORCH.y1 - PORCH.y0, PORCH.top)} pos={B(0, (PORCH.y0 + PORCH.y1) / 2, PORCH.top / 2)} bevel={0.05} kind="floor" color={P.oak} />
      <RoundedBox size={S(PORCH.x1 - PORCH.x0 + 0.1, 0.2, 0.3)} pos={B(0, PORCH.y0 + 0.05, PORCH.top - 0.15)} bevel={0.04} kind="varnish" color={P.cream} />
      {steps.map((i) => {
        const top = PORCH.top - (i + 1) * STEP.rise + STEP.rise;
        const yy = PORCH.y0 - (i + 0.5) * STEP.run;
        return <RoundedBox key={i} size={S(4.2 - i * 0.0, STEP.run + 0.05, top)} pos={B(0, yy, top / 2)} bevel={0.04} kind="ceramic" color={shade("#c9bca6", 1 - i * 0.03)} />;
      })}
      {[PORCH.x0 + 0.4, PORCH.x1 - 0.4].map((x, i) => (
        <group key={i}>
          <RoundedBox size={S(0.42, 0.42, PORCH.roofZ - PORCH.top)} pos={B(x, PORCH.y0 + 0.45, (PORCH.roofZ + PORCH.top) / 2)} bevel={0.05} kind="varnish" color={P.cream} />
          <RoundedBox size={S(0.6, 0.6, 0.3)} pos={B(x, PORCH.y0 + 0.45, PORCH.top + 0.15)} bevel={0.05} kind="varnish" color={P.cream} />
          {/* lan can bên hông hiên */}
          <RoundedBox size={S(0.12, PORCH.y1 - PORCH.y0 - 0.8, 0.14)} pos={B(x, (PORCH.y0 + PORCH.y1) / 2 + 0.4, PORCH.top + 2.2)} bevel={0.03} kind="varnish" color={P.cream} />
          {Array.from({ length: 6 }, (_, j) => (
            <RoundedBox key={j} size={S(0.1, 0.1, 2.2)} pos={B(x, PORCH.y0 + 0.9 + j * 0.4, PORCH.top + 1.1)} bevel={0.02} kind="varnish" color={P.cream} />
          ))}
        </group>
      ))}
      <group position={B(0, (PORCH.y0 + PORCH.y1) / 2 - 0.2, PORCH.roofZ + 0.35)} rotation={[R(14), 0, 0]}>
        <mesh material={roofMat()} castShadow receiveShadow>
          <boxGeometry args={[PORCH.x1 - PORCH.x0 + 1.4, 0.3, PORCH.y1 - PORCH.y0 + 1.4]} />
        </mesh>
      </group>
      <RoundedBox size={S(PORCH.x1 - PORCH.x0 + 1.4, 0.22, 0.45)} pos={B(0, PORCH.y0 - 0.9, PORCH.roofZ + 0.05)} bevel={0.05} kind="varnish" color={P.cream} />
      {/* chậu cây hai bên bậc */}
      {[-1, 1].map((sg) => (
        <group key={`p${sg}`}>
          <RoundedCylinder rTop={0.5} rBottom={0.38} h={0.9} pos={B(sg * 2.9, STEPS_Y0 + 0.2, 0.45)} kind="ceramic" color={P.terracotta} bevel={0.05} />
          <mesh geometry={blobGeo()} material={bushMat()} position={B(sg * 2.9, STEPS_Y0 + 0.2, 1.35)} scale={0.62} castShadow raycast={noRaycast} />
        </group>
      ))}
    </group>
  );
};

// =====================================================================================================================
// hàng rào, cây, ghế, hòm thư, xe đạp, đường phố
// =====================================================================================================================
const Fence = () => {
  const mesh = useMemo(() => {
    const geo = roundedBoxGeo([0.34, FENCE.h, 0.12], 0.05, 2).clone();
    const p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const y = p.getY(i);
      if (y > FENCE.h / 2 - 0.25) p.setY(i, y + (0.17 - Math.abs(p.getX(i))) * 1.4); // đầu cọc nhọn
    }
    geo.computeVertexNormals();
    const xs: number[] = [];
    for (let x = FENCE.x0; x <= FENCE.x1; x += 0.6) if (Math.abs(x) > FENCE.gate) xs.push(x);
    const m = new THREE.InstancedMesh(geo, cineMaterial("varnish", "#f2ead8"), xs.length);
    const o = new THREE.Object3D();
    xs.forEach((x, i) => {
      o.position.set(...B(x, FENCE.y, FENCE.h / 2));
      o.rotation.set(0, 0, (hashN(i) - 0.5) * 0.03);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    });
    m.castShadow = true;
    m.receiveShadow = true;
    return m;
  }, []);
  const rails: [number, number][] = [[FENCE.x0, -FENCE.gate], [FENCE.gate, FENCE.x1]];
  return (
    <group userData={{ robo: { kind: "solid", name: "hàng rào" } }}>
      <primitive object={mesh} />
      {rails.map(([a, b], i) => [0.7, 2.0].map((z) => (
        <RoundedBox key={`${i}${z}`} size={S(b - a, 0.14, 0.24)} pos={B((a + b) / 2, FENCE.y + 0.13, z)} bevel={0.04} kind="varnish" color="#e8dec8" />
      )))}
      {[-FENCE.gate - 0.2, FENCE.gate + 0.2].map((x, i) => (
        <group key={i}>
          <RoundedBox size={S(0.55, 0.55, FENCE.h + 0.7)} pos={B(x, FENCE.y, (FENCE.h + 0.7) / 2)} bevel={0.06} kind="varnish" color="#f4eddc" />
          <mesh position={B(x, FENCE.y, FENCE.h + 0.85)} material={cineMaterial("varnish", "#f4eddc")} castShadow>
            <sphereGeometry args={[0.32, 16, 12]} />
          </mesh>
        </group>
      ))}
      {/* cánh cổng mở hé vào trong */}
      <group position={B(FENCE.gate, FENCE.y, 0)} rotation={[0, R(-70), 0]}>
        {Array.from({ length: 5 }, (_, j) => (
          <RoundedBox key={j} size={S(0.3, 0.1, 2.3)} pos={B(-0.35 - j * 0.6, 0, 1.4)} bevel={0.04} kind="varnish" color="#f2ead8" />
        ))}
        {[0.8, 2.0].map((z) => <RoundedBox key={z} size={S(3.0, 0.1, 0.2)} pos={B(-1.55, 0.1, z)} bevel={0.04} kind="varnish" color="#e8dec8" />)}
      </group>
    </group>
  );
};
const hashN = (i: number) => rng(i * 31 + 7)();

const YardTree = ({ at, h, seed, leaf, t, wind }: { at: [number, number]; h: number; seed: number; leaf: string; t: number; wind: number }) => {
  const parts = useMemo(() => {
    const r = rng(seed * 13 + 1);
    const puffs = Array.from({ length: 11 }, (_, i) => {
      const a = (i / 11) * Math.PI * 2 + r() * 0.7;
      const rr = i < 2 ? r() * h * 0.06 : h * (0.17 + r() * 0.12);
      const z = i < 2 ? h * (0.83 + r() * 0.06) : h * (0.58 + r() * 0.24);
      return { p: [Math.cos(a) * rr, z, Math.sin(a) * rr] as V3, s: h * (0.15 + r() * 0.07) };
    });
    const branches = Array.from({ length: 3 }, (_, i) => {
      const a = (i / 3) * Math.PI * 2 + r();
      return { a, tilt: 0.6 + r() * 0.2, y: h * (0.5 + r() * 0.06), len: h * 0.2 };
    });
    return { puffs, branches };
  }, [h, seed]);
  const w = windAt(t, at, wind);
  const mat = canopyMat(leaf);
  return (
    <group position={B(at[0], at[1], 0)} userData={{ robo: { kind: "solid", name: "cây" } }}>
      <mesh position={[0, h * 0.3, 0]} material={barkMat()} castShadow receiveShadow>
        <cylinderGeometry args={[h * 0.022, h * 0.04, h * 0.6, 12]} />
      </mesh>
      <mesh position={[0, 0.12, 0]} material={barkMat()} castShadow receiveShadow>
        <cylinderGeometry args={[h * 0.04, h * 0.06, 0.3, 12]} />
      </mesh>
      <group rotation={[w.sway * 0.012, 0, w.sway * 0.016]}>
        {parts.branches.map((b, i) => (
          <group key={i} position={[0, b.y, 0]} rotation={[Math.sin(b.a) * b.tilt, 0, Math.cos(b.a) * b.tilt]}>
            <mesh position={[0, b.len / 2, 0]} material={barkMat()} castShadow>
              <cylinderGeometry args={[h * 0.008, h * 0.02, b.len, 7]} />
            </mesh>
          </group>
        ))}
        {parts.puffs.map((p, i) => (
          <mesh key={i} geometry={blobGeo()} material={mat} position={p.p} scale={p.s} castShadow receiveShadow raycast={noRaycast} />
        ))}
      </group>
    </group>
  );
};

const Bench = () => {
  const wood = "#9b6a3e";
  const iron = P.ink;
  const L = 4.6, Z = BENCH.seatZ;
  return (
    <group position={B(BENCH.at[0], BENCH.at[1], 0)} rotation={[0, R(BENCH.rotz), 0]} userData={{ robo: { kind: "solid", name: "ghế băng" } }}>
      {[0, 1, 2].map((i) => <RoundedBox key={i} size={S(L, 0.36, 0.12)} pos={B(0, -0.45 + i * 0.42, Z)} bevel={0.04} kind="varnish" color={shade(wood, 1 - i * 0.04)} />)}
      {[0, 1, 2].map((i) => <RoundedBox key={`b${i}`} size={S(L, 0.1, 0.34)} pos={B(0, 0.62 + i * 0.07, Z + 0.7 + i * 0.44)} rot={[R(-12), 0, 0]} bevel={0.04} kind="varnish" color={wood} />)}
      {[-1, 1].map((sg) => (
        <group key={sg}>
          <RoundedBox size={S(0.14, 0.14, Z)} pos={B(sg * (L / 2 - 0.3), -0.5, Z / 2)} bevel={0.03} kind="varnish" color={iron} />
          <RoundedBox size={S(0.14, 0.14, Z + 1.9)} pos={B(sg * (L / 2 - 0.3), 0.6, (Z + 1.9) / 2)} rot={[R(-6), 0, 0]} bevel={0.03} kind="varnish" color={iron} />
          <RoundedBox size={S(0.14, 1.3, 0.12)} pos={B(sg * (L / 2 - 0.3), 0.05, Z + 0.75)} bevel={0.03} kind="varnish" color={iron} />
        </group>
      ))}
    </group>
  );
};

const Mailbox = () => (
  <group position={B(MAILBOX[0], MAILBOX[1], 0)} userData={{ robo: { kind: "solid", name: "hòm thư" } }}>
    <RoundedBox size={S(0.3, 0.3, 3.0)} pos={B(0, 0, 1.5)} bevel={0.05} kind="varnish" color={P.walnut} />
    <RoundedBox size={S(0.7, 1.4, 0.55)} pos={B(0, 0, 3.25)} bevel={0.08} kind="varnish" color={P.navy} />
    <RoundedCylinder rTop={0.35} h={1.4} pos={B(0, 0, 3.5)} rot={[Math.PI / 2, 0, 0]} kind="varnish" color={P.navy} bevel={0.05} seg={20} />
    <RoundedBox size={S(0.06, 0.12, 0.8)} pos={B(0.4, 0.2, 3.7)} bevel={0.02} kind="varnish" color="#d9453a" />
    <RoundedBox size={S(0.06, 0.45, 0.25)} pos={B(0.4, 0.38, 4.0)} bevel={0.02} kind="varnish" color="#d9453a" />
  </group>
);

/** ống nối hai điểm (Blender) */
const Tube = ({ a, b, r, mat }: { a: V3; b: V3; r: number; mat: THREE.Material }) => {
  const A = new THREE.Vector3(...B(...a)), Bv = new THREE.Vector3(...B(...b));
  const d = Bv.clone().sub(A);
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize());
  return (
    <mesh position={A.add(Bv).multiplyScalar(0.5).toArray()} quaternion={q} material={mat} castShadow>
      <cylinderGeometry args={[r, r, d.length(), 8]} />
    </mesh>
  );
};
const Bicycle = () => {
  const frame = cineMaterial("varnish", "#d4503e");
  const dark = cineMaterial("varnish", "#2a2a30");
  const metal = cineMaterial("varnish", "#b8c0c8");
  const R0 = 0.95, wb = 1.3;
  const rear: V3 = [-wb, 0, R0], front: V3 = [wb, 0, R0];
  const crank: V3 = [-0.15, 0, R0 - 0.1], seat: V3 = [-0.55, 0, 2.35], head: V3 = [0.95, 0, 2.3];
  return (
    <group position={B(BIKE[0], BIKE[1], 0)} rotation={[0, R(15), R(-7)]} userData={{ robo: { kind: "solid", name: "xe đạp" } }}>
      {[rear, front].map((c, i) => (
        <group key={i}>
          <mesh position={B(...c)} material={dark} castShadow>
            <torusGeometry args={[R0, 0.09, 10, 36]} />
          </mesh>
          <mesh position={B(...c)} material={metal}>
            <torusGeometry args={[R0 - 0.1, 0.025, 6, 36]} />
          </mesh>
          {Array.from({ length: 6 }, (_, j) => {
            const a = (j / 6) * Math.PI;
            return <Tube key={j} a={[c[0] - Math.cos(a) * (R0 - 0.1), 0, c[2] - Math.sin(a) * (R0 - 0.1)]} b={[c[0] + Math.cos(a) * (R0 - 0.1), 0, c[2] + Math.sin(a) * (R0 - 0.1)]} r={0.012} mat={metal} />;
          })}
        </group>
      ))}
      <Tube a={rear} b={crank} r={0.05} mat={frame} />
      <Tube a={crank} b={seat} r={0.065} mat={frame} />
      <Tube a={crank} b={head} r={0.07} mat={frame} />
      <Tube a={[-0.6, 0, 2.2]} b={[0.95, 0, 2.15]} r={0.06} mat={frame} />
      <Tube a={rear} b={[-0.58, 0, 2.2]} r={0.045} mat={frame} />
      <Tube a={front} b={head} r={0.055} mat={metal} />
      <Tube a={head} b={[0.85, 0, 2.75]} r={0.05} mat={metal} />
      <Tube a={[0.8, -0.55, 2.8]} b={[0.8, 0.55, 2.8]} r={0.05} mat={dark} />
      <RoundedBox size={S(0.6, 0.28, 0.12)} pos={B(-0.62, 0, 2.48)} bevel={0.05} kind="fabric" color={P.ink} />
      {/* giỏ trước */}
      <RoundedBox size={S(0.6, 0.7, 0.45)} pos={B(1.35, 0, 2.45)} bevel={0.05} kind="varnish" color="#c8a46a" />
      <Tube a={[-0.15, 0, R0 - 0.1]} b={[-0.3, -0.2, 0.02]} r={0.025} mat={metal} />
    </group>
  );
};

/** ngoài hàng rào: vỉa hè, đường, hàng cây bụi phía xa; hai bên sân: hàng rào bụi cao */
const Surroundings = () => {
  const hedges = useMemo(() => {
    const r = rng(91);
    const out: { p: V3; s: number }[] = [];
    for (const sx of [-1, 1]) for (let y = -11; y < 22; y += 1.9) out.push({ p: B(sx * (24 + r() * 0.8), y + r() * 0.6, 1.2 + r() * 0.6), s: 2.0 + r() * 0.7 });
    for (let x = -30; x < 30; x += 2.2) out.push({ p: B(x + r(), -29 - r() * 1.5, 1.4 + r() * 0.5), s: 2.2 + r() * 0.8 });
    return out;
  }, []);
  const hedge = canopyMat("#466f30");
  const far = [
    { at: [-26, 18] as [number, number], h: 20, seed: 21, leaf: "#55803e" },
    { at: [25, 21] as [number, number], h: 22, seed: 23, leaf: "#628a3e" },
    { at: [-4, 27] as [number, number], h: 24, seed: 27, leaf: "#4f7a3a" },
    { at: [14, 28] as [number, number], h: 20, seed: 29, leaf: "#5b8a3a" },
  ];
  return (
    <group raycast={noRaycast}>
      <mesh position={B(0, FENCE.y - 1.6, 0.05)} rotation={[-Math.PI / 2, 0, 0]} material={concreteMat()} receiveShadow raycast={noRaycast}>
        <planeGeometry args={[90, 3.2]} />
      </mesh>
      <mesh position={B(0, FENCE.y - 0.25, 0.08)} material={concreteMat()} receiveShadow castShadow>
        <boxGeometry args={S(90, 0.5, 0.16)} />
      </mesh>
      <mesh position={B(0, -20, 0.02)} rotation={[-Math.PI / 2, 0, 0]} material={asphaltMat()} receiveShadow raycast={noRaycast}>
        <planeGeometry args={[120, 13]} />
      </mesh>
      {hedges.map((h, i) => <mesh key={i} geometry={blobGeo()} material={hedge} position={h.p} scale={h.s} castShadow receiveShadow raycast={noRaycast} />)}
      {far.map((tr, i) => <YardTree key={i} {...tr} t={0} wind={0.4} />)}
    </group>
  );
};

// =====================================================================================================================
// set
// =====================================================================================================================
/** Sân trước nhà ngoài trời. hour: morning | afternoon (mặc định, nắng vàng) | evening (hoàng hôn, đèn hiên + cửa sổ
 *  sáng) | night (trăng, đèn hiên, đom đóm). wind = cường độ gió chung (cỏ, hoa, lá, cây). clouds = bóng mây trôi
 *  (mặc định ban ngày), fireflies (mặc định đêm), leaves = lá rơi nhẹ. grass = mật độ cỏ (lá/m², 50; cảnh xa 30). */
export const CineYard = ({ t, hour = "afternoon", wind = 1, clouds, fireflies, leaves = false, grass = 50 }: {
  t: number; hour?: CineSetHour; wind?: number; clouds?: boolean; fireflies?: boolean; leaves?: boolean; grass?: number;
}) => {
  yT.value = t;
  yW.value = wind;
  const night = hour === "night";
  const mode = night ? "night" : hour === "evening" ? "dusk" : "day";
  const lampOn = night || hour === "evening";
  const gm = grassMats();
  return (
    <>
      <Sky hour={hour} />
      <YardLights hour={hour} />
      <mesh position={B(0, 0, 0)} rotation={[-Math.PI / 2, 0, 0]} material={gm.ground} receiveShadow raycast={noRaycast}>
        <planeGeometry args={[240, 240]} />
      </mesh>
      <YardGrass density={grass} />
      {/* lối đi: nền sỏi + đá lát */}
      <mesh position={B(0, (PATH.y0 + PATH.y1) / 2, 0.015)} rotation={[-Math.PI / 2, 0, 0]} material={cineMaterial("plaster", "#9c8f7c")} receiveShadow raycast={noRaycast}>
        <planeGeometry args={[PATH.w, PATH.y1 - PATH.y0]} />
      </mesh>
      <PathStones />
      <House mode={mode} lampOn={lampOn} />
      <FlowerBeds />
      <Fence />
      {TREES.map((tr, i) => <YardTree key={i} {...tr} t={t} wind={wind} />)}
      <Bench />
      <Mailbox />
      <Bicycle />
      <Surroundings />
      {(clouds ?? !night) && hour !== "evening" && <CloudShadows t={t} at={[0, 0]} area={[70, 70]} height={20} coverage={0.35} scale={1.4} strength={0.6} />}
      {(fireflies ?? night) && <Fireflies t={t} at={[0, -2, 0]} area={[30, 16]} height={[0.5, 3.5]} count={70} size={0.2} />}
      {leaves && <FallingLeaves t={t} at={[0, -3, 0]} area={[24, 14]} top={14} count={90} wind={wind} />}
    </>
  );
};
