// Bờ hồ buổi sáng sớm (look "cine", WebGPU): mặt hồ CineWater (phản chiếu + khúc xạ + hấp thụ), đáy hồ dựng theo cùng hàm
// độ sâu (cát ven bờ → sỏi → bùn xanh, vân caustics), đá dưới nước + trên bờ, lau sậy + cỏ ven bờ lay gió, lá súng, cầu gỗ,
// 3 cây nghiêng ra mặt nước (lá lay), hàng cây xa, trời SkyDome nắng thấp, sương sớm sát mặt nước (fogNode theo độ cao,
// vá theo nhiễu trôi), tia nắng xuyên tán lá. Mọi thứ thủ tục (không tải asset). Chuyển động chỉ từ t.
// Toạ độ Blender (x phải, y sâu, z lên; người lớn cao ≈ 4.9). Mặt nước z = 0. Code tự viết.
import { useEffect, useMemo } from "react";
import { useThree } from "@react-three/fiber";
import * as THREE from "three/webgpu";
import {
  attribute, cameraPosition, color, cos, exp, float, fog, length, mix, mx_noise_float, normalWorld, positionGeometry,
  positionLocal, positionWorld, smoothstep, uniform, uv, vec3,
} from "three/tsl";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, rng, type V3 } from "../kit";
import { SkyDome, sunDir } from "../gpu";
import { shade, useCineLook, windNode, WIND } from "./style";
import { leafSwayNode } from "./fx";
import { causticsNode, cineShoreDist, cineWaterDepth, CineWater, waveSlopeNode, type CineWaterShape } from "./water";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;
const noRaycast = () => {};

// =====================================================================================================================
// bố cục
// =====================================================================================================================
const LAKE: CineWaterShape = { at: [0, 12, 0], size: [56, 38], shape: "ellipse", depth: 3.2, bank: 6, wobble: 0.07 };
const DECK_Z = 1.25;
const PIER = { x0: -30, x1: -7, y: 8, w: 3.0 };
const SUN = { elev: 11, az: 148, color: "#ffcf96", power: 6.0 };
const TREES = [
  { at: [-21, 15] as [number, number], h: 17, lean: [0.42, 0.1] as [number, number], seed: 4, leaf: "#5b8c36" },
  { at: [-14, 26] as [number, number], h: 19, lean: [0.2, -0.32] as [number, number], seed: 9, leaf: "#4f8034" },
  { at: [17, 25] as [number, number], h: 16, lean: [-0.35, -0.3] as [number, number], seed: 15, leaf: "#6a9438" },
];

/** Hằng số đặt nhân vật/camera trong CineLakeside (Blender). */
export const CINE_LAKE = {
  /** hình hồ (truyền thẳng cho cineWaterDepth / CineWater) */
  lake: LAKE,
  /** cầu gỗ chạy dọc x (x0 trên bờ trái → x1 đầu cầu), trục y, rộng w; mặt sàn z = deck */
  pier: { ...PIER, deck: DECK_Z },
  /** chỗ ngồi mép đầu cầu, chân thả xuống nước phía −y (ngồi rotz ≈ 0 nhìn về camera; sit = z) */
  pierEnd: [PIER.x1 - 1.0, PIER.y - PIER.w / 2 + 0.35, DECK_Z] as const,
  /** điểm trên mặt nước trước đầu cầu (thả câu) */
  bobber: [PIER.x1 + 2.6, PIER.y - 4.2] as const,
  /** chỗ đứng trên bờ cát gần (y thấp) và bờ trái cạnh chân cầu */
  shore: { near: [-6, -8.4] as const, left: [-27.5, 4] as const },
  trees: TREES.map((t) => t.at),
  sun: SUN,
  /** camera toàn cảnh mặc định: thấp sát mặt nước phía gần, nhìn qua hồ */
  cam: { p: [2, -5, 1.5] as V3, g: [-6, 10, 3] as V3, lens: 30 },
};

// =====================================================================================================================
// thời gian chung + tiện ích
// =====================================================================================================================
const lT = uniform(0);
const lW = uniform(1);
const once = <T,>(f: () => T) => {
  let v: T | undefined;
  return () => (v ??= f());
};
const bxN: N = positionWorld.x;
const byN: N = positionWorld.z.negate();

/** cao độ mặt đất (Blender z) tại (x, y): trong hồ = −độ sâu; ngoài bờ dâng dần lên ~1.6 + gò nhẹ */
const groundZ = (x: number, y: number) => {
  const e = cineShoreDist(LAKE, x, y);
  if (e > 0) return -cineWaterDepth(LAKE, x, y) - 0.05;
  const o = -e;
  const rise = 1.7 * (1 - Math.exp(-o / 5));
  const bump = 0.35 * Math.sin(x * 0.21 + 1.3) * Math.sin(y * 0.17 + 0.4) * Math.min(1, o / 6);
  return rise + bump - 0.05;
};

// =====================================================================================================================
// đất + đáy hồ
// =====================================================================================================================
const groundMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.92 });
  const z0: N = positionWorld.y; // cao độ thật
  // khúc xạ giả: dưới mặt nước, lệch toạ độ tra cứu theo độ dốc sóng (cùng bộ sóng với CineWater) × độ sâu
  const dep0: N = z0.negate().max(0);
  const sl: N = waveSlopeNode(lT, lW, bxN, byN);
  const kR: N = dep0.mul(0.9).min(1.6);
  const bxR: N = bxN.add(sl.x.mul(kR)), byR: N = byN.add(sl.y.mul(kR));
  const z: N = z0.add(sl.x.add(sl.y).mul(kR).mul(0.25).mul(smoothstep(0.02, 0.3, dep0)));
  const n1: N = mx_noise_float(vec3(bxR.mul(0.35), byR.mul(0.35), float(2))).mul(0.5).add(0.5);
  const n2: N = mx_noise_float(vec3(bxR.mul(2.6), byR.mul(2.6), float(7))).mul(0.5).add(0.5);
  const peb: N = smoothstep(0.55, 0.75, mx_noise_float(vec3(bxR.mul(5.5), byR.mul(5.5), float(3))).mul(0.5).add(0.5));
  const sand = mix(color("#cbb48a"), color("#b59b72"), n2.mul(0.7));
  const wet = color("#7d6a4e");
  const gravel = mix(color("#8a8070"), color("#5d564c"), peb);
  const mud = mix(color("#4f5a3c"), color("#3a4632"), n1);
  const grass = mix(mix(color("#4f7c2c"), color("#7ba23e"), n1), color("#9aa74c"), smoothstep(0.65, 0.9, n2).mul(0.4));
  // theo cao độ: bùn sâu → sỏi → cát ướt → cát khô → cỏ
  let c: N = mix(mud, gravel, smoothstep(-2.6, -1.3, z));
  c = mix(c, sand.mul(0.85), smoothstep(-1.1, -0.35, z));
  c = mix(c, wet, smoothstep(-0.35, -0.05, z).mul(smoothstep(0.25, 0.02, z)));
  c = mix(c, sand, smoothstep(0.05, 0.25, z));
  c = mix(c, grass, smoothstep(0.55 + 0.0, 1.0, z.add(n1.sub(0.5).mul(0.5))));
  // caustics dưới nước: nhân vào màu (vật liệu vẫn chịu bóng → không sáng trong bóng), yếu dần theo độ sâu
  const under: N = smoothstep(-0.02, -0.25, z);
  // mạnh nhất ở dải nông ven bờ (0.15…1.2 m), tắt dần xuống sâu; tra theo toạ độ đã khúc xạ → vệt sáng cũng lượn theo sóng
  const shoreK: N = smoothstep(0.03, 0.3, dep0).mul(exp(dep0.mul(-0.75)));
  const ca: N = causticsNode(lT, bxR, byR, 1.1).mul(under).mul(shoreK).mul(3.2);
  // nhuộm theo độ sâu (Beer–Lambert một chiều, đỏ mất trước): đáy sâu xanh lạnh + tối, ven bờ gần như nguyên màu
  const tint: N = exp(vec3(0.55, 0.22, 0.14).mul(dep0).negate());
  m.colorNode = c.mul(ca.add(1)).mul(tint);
  // cát ướt ven bờ bóng hơn
  m.roughnessNode = mix(float(0.92), float(0.45), smoothstep(-0.35, -0.05, z).mul(smoothstep(0.3, 0.02, z)));
  return m;
});

const Terrain = () => {
  const geo = useMemo(() => {
    const g = new THREE.PlaneGeometry(200, 200, 260, 260).rotateX(-Math.PI / 2);
    g.translate(0, 0, -20); // tâm Blender y = 20
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = -p.getZ(i);
      p.setY(i, groundZ(x, y));
    }
    g.computeVertexNormals();
    return g;
  }, []);
  return <mesh geometry={geo} material={groundMat()} receiveShadow raycast={noRaycast} />;
};

// =====================================================================================================================
// đá (instanced): dưới nước + ven bờ
// =====================================================================================================================
const rockGeo = once(() => {
  const g = mergeVertices(new THREE.IcosahedronGeometry(1, 2).deleteAttribute("normal").deleteAttribute("uv"));
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const k = 0.8 + 0.25 * Math.sin(x * 3.1 + z * 2.3) * Math.cos(y * 2.7) + 0.08 * Math.sin(x * 9 + y * 7);
    p.setXYZ(i, x * k, Math.max(-0.35, y * k * 0.62), z * k);
  }
  g.computeVertexNormals();
  return g;
});
const rockMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
  const n: N = mx_noise_float(positionWorld.mul(1.7)).mul(0.5).add(0.5);
  const moss: N = smoothstep(0.35, 0.9, normalWorld.y).mul(smoothstep(0.45, 0.7, mx_noise_float(positionWorld.mul(0.9)).mul(0.5).add(0.5)));
  const z: N = positionWorld.y;
  const ca: N = causticsNode(lT, bxN, byN, 1.1).mul(smoothstep(-0.02, -0.25, z)).mul(normalWorld.y.max(0)).mul(1.2);
  const base: N = mix(color("#ffffff").mul(n.mul(0.3).add(0.7)), color("#5f7a3a"), moss.mul(0.7));
  m.colorNode = base.mul(ca.add(1));
  return m;
});
const Rocks = () => {
  const mesh = useMemo(() => {
    const r = rng(77);
    const list: { x: number; y: number; s: number; c: string }[] = [];
    const tones = ["#8f8a80", "#a39a8a", "#7c7a74", "#9a8e7a", "#6f6c66"];
    // dưới nước: rải dọc dải nông → sâu, tập trung phía trước camera và quanh cầu
    for (let i = 0; i < 150; i++) {
      const x = -24 + r() * 40, y = -7 + r() * 22;
      const d = cineWaterDepth(LAKE, x, y);
      if (d <= 0.15 || d > 2.6) continue;
      list.push({ x, y, s: 0.25 + r() * r() * 1.1, c: tones[Math.floor(r() * tones.length)] });
    }
    // ven bờ (khô / chạm nước)
    for (let i = 0; i < 90; i++) {
      const a = r() * Math.PI * 2;
      const x = LAKE.at[0] + Math.cos(a) * (LAKE.size[0] / 2) * (0.96 + r() * 0.12);
      const y = LAKE.at[1] + Math.sin(a) * (LAKE.size[1] / 2) * (0.96 + r() * 0.12);
      list.push({ x, y, s: 0.3 + r() * r() * 1.4, c: tones[Math.floor(r() * tones.length)] });
    }
    const m = new THREE.InstancedMesh(rockGeo(), rockMat(), list.length);
    const o = new THREE.Object3D();
    const col = new THREE.Color();
    list.forEach((k, i) => {
      o.position.set(...B(k.x, k.y, groundZ(k.x, k.y) + k.s * 0.12));
      o.rotation.set(r() * 0.4, r() * Math.PI * 2, r() * 0.4);
      o.scale.set(k.s * (0.8 + r() * 0.5), k.s, k.s * (0.8 + r() * 0.5));
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, col.set(k.c));
    });
    m.castShadow = true;
    m.receiveShadow = true;
    m.raycast = noRaycast;
    return m;
  }, []);
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// lau sậy + cỏ ven bờ (instanced, gió chung)
// =====================================================================================================================
const reedMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 0.7 });
  const h: N = uv().y;
  const ip: N = attribute("ipos", "vec3");
  const sw: N = windNode(lT, ip, lW).mul(0.35).add(windNode(lT.mul(1.9), ip.mul(2.3), lW).mul(0.08));
  const lean: N = sw.mul(h.mul(h));
  m.positionNode = positionLocal.add(vec3(lean.mul(WIND.dir[0]), lean.abs().mul(-0.15), lean.mul(-WIND.dir[1])));
  const tone: N = attribute("itone", "float");
  const base: N = mix(color("#4d6e2a"), color("#8a8f3c"), tone);
  m.colorNode = mix(base.mul(0.5), mix(base, color("#d9cf86"), 0.35), h);
  return m;
});
const Reeds = () => {
  const mesh = useMemo(() => {
    const H = 1;
    const blade = new THREE.PlaneGeometry(0.09, H, 1, 4);
    blade.translate(0, H / 2, 0);
    const pos = blade.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const k = pos.getY(i) / H;
      pos.setX(i, pos.getX(i) * (1 - k * 0.92));
      pos.setZ(i, k * k * 0.12);
    }
    blade.computeVertexNormals();
    const r = rng(19);
    const pts: number[] = [];
    // khóm lau ven nước (độ sâu 0…0.6) + cỏ thấp trên bờ
    const clumps = [[-17, -1.5], [-23, 4], [9, -6.3], [16, -3.5], [22, 8], [-10, -6.5], [4, 29], [-6, 29.5], [24, 18]];
    for (const [cx, cy] of clumps) {
      for (let i = 0; i < 260; i++) {
        const a = r() * Math.PI * 2, rr = Math.sqrt(r()) * 2.6;
        const x = cx + Math.cos(a) * rr, y = cy + Math.sin(a) * rr * 0.7;
        const d = cineWaterDepth(LAKE, x, y);
        if (d > 0.7) continue;
        pts.push(x, y, 1.6 + r() * 2.2 * (1 - rr / 3), r(), r());
      }
    }
    for (let i = 0; i < 9000; i++) {
      const x = -45 + r() * 90, y = -20 + r() * 60;
      const e = cineShoreDist(LAKE, x, y);
      if (e > -1.2 || e < -16) continue;
      if (x < PIER.x0 + 30 && x > -32 && Math.abs(y - PIER.y) < 2.2) continue;
      pts.push(x, y, 0.35 + r() * 0.45, r() * 0.8, r());
    }
    const n = pts.length / 5;
    const m = new THREE.InstancedMesh(blade, reedMat(), n);
    const o = new THREE.Object3D();
    const ipos = new Float32Array(n * 3);
    const itone = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const [x, y, h, tone, a] = pts.slice(i * 5, i * 5 + 5);
      o.position.set(...B(x, y, Math.max(groundZ(x, y), -0.8)));
      ipos.set([o.position.x, o.position.y, o.position.z], i * 3);
      itone[i] = tone;
      o.rotation.set((a - 0.5) * 0.2, a * Math.PI * 2, (tone - 0.5) * 0.25);
      o.scale.set(1 + h * 0.15, h, 1);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    }
    blade.setAttribute("ipos", new THREE.InstancedBufferAttribute(ipos, 3));
    blade.setAttribute("itone", new THREE.InstancedBufferAttribute(itone, 1));
    m.castShadow = true;
    m.receiveShadow = true;
    m.frustumCulled = false;
    m.raycast = noRaycast;
    return m;
  }, []);
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// lá súng (instanced, trôi nhẹ) + vài bông
// =====================================================================================================================
const padMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.38 });
  const u: N = uv().sub(0.5);
  const r: N = length(u);
  const ang: N = u.y.atan(u.x);
  const vein: N = smoothstep(0.9, 1, cos(ang.mul(14)).mul(0.5).add(0.5)).mul(smoothstep(0.08, 0.3, r));
  const tone: N = mx_noise_float(positionWorld.mul(0.8)).mul(0.5).add(0.5);
  m.colorNode = mix(color("#3e6e2a"), color("#6f9a3a"), tone).mul(float(1).add(vein.mul(0.25))).mul(smoothstep(0.5, 0.42, r).mul(0.25).add(0.8));
  return m;
});
const LilyPads = ({ t }: { t: number }) => {
  const { mesh, pads } = useMemo(() => {
    // đĩa có khía chữ V
    const sh = new THREE.Shape();
    const notch = 0.35;
    sh.moveTo(0, 0);
    for (let i = 0; i <= 40; i++) {
      const a = notch / 2 + (i / 40) * (Math.PI * 2 - notch);
      sh.lineTo(Math.cos(a), Math.sin(a));
    }
    sh.lineTo(0, 0);
    const g = new THREE.ShapeGeometry(sh, 1).rotateX(-Math.PI / 2);
    // uv từ toạ độ đĩa
    const p = g.attributes.position;
    const uvA = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++) uvA.set([p.getX(i) * 0.5 + 0.5, -p.getZ(i) * 0.5 + 0.5], i * 2);
    g.setAttribute("uv", new THREE.BufferAttribute(uvA, 2));
    const r = rng(5);
    const pads: { x: number; y: number; s: number; a: number; ph: number }[] = [];
    const groups = [[3, -2.5], [10, 1], [-14, 1.5], [6, 12], [14, -1]];
    for (const [cx, cy] of groups) for (let i = 0; i < 9; i++) pads.push({ x: cx + (r() - 0.5) * 4.2, y: cy + (r() - 0.5) * 3, s: 0.35 + r() * 0.4, a: r() * 6.28, ph: r() * 6.28 });
    const m = new THREE.InstancedMesh(g, padMat(), pads.length);
    m.receiveShadow = true;
    m.castShadow = false;
    m.raycast = noRaycast;
    return { mesh: m, pads };
  }, []);
  const o = new THREE.Object3D();
  pads.forEach((k, i) => {
    const dx = 0.06 * Math.sin(t * 0.4 + k.ph), dy = 0.05 * Math.cos(t * 0.33 + k.ph);
    o.position.set(...B(k.x + dx, k.y + dy, 0.035));
    o.rotation.set(0, k.a + 0.05 * Math.sin(t * 0.3 + k.ph), 0);
    o.scale.setScalar(k.s);
    o.updateMatrix();
    mesh.setMatrixAt(i, o.matrix);
  });
  mesh.instanceMatrix.needsUpdate = true;
  return <primitive object={mesh} />;
};
const Lotus = ({ at }: { at: [number, number] }) => (
  <group position={B(at[0], at[1], 0.06)}>
    {[0, 1, 2, 3, 4, 5].map((i) => (
      <mesh key={i} rotation={[0, (i / 6) * Math.PI * 2, 0]} position={[0, 0.08, 0]} raycast={noRaycast}>
        <group rotation={[0.55, 0, 0]}>
          <mesh position={[0, 0.1, 0.06]} scale={[0.07, 0.17, 0.035]}>
            <sphereGeometry args={[1, 10, 8]} />
            <meshStandardMaterial color="#f6d2dc" roughness={0.5} />
          </mesh>
        </group>
      </mesh>
    ))}
    <mesh position={[0, 0.1, 0]}>
      <sphereGeometry args={[0.06, 10, 8]} />
      <meshStandardMaterial color="#f2c640" roughness={0.6} />
    </mesh>
  </group>
);

// =====================================================================================================================
// cầu gỗ
// =====================================================================================================================
const plankMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.82 });
  const g: N = mx_noise_float(vec3(positionWorld.x.mul(9), positionWorld.y.mul(2), positionWorld.z.mul(0.6))).mul(0.5).add(0.5);
  const n: N = mx_noise_float(positionWorld.mul(0.6)).mul(0.5).add(0.5);
  // gỗ bạc màu nắng mưa: xám nâu, chân cột sẫm + ướt dưới mép nước
  const wet: N = smoothstep(0.35, -0.1, positionWorld.y);
  // vệt sáng hắt từ mặt nước lên chân cột (0…0.7 m trên mặt nước) + dưới nước; tra theo (x+z, cao độ) → lượn dọc thân cột
  const hy: N = positionWorld.y;
  const band: N = smoothstep(-0.6, -0.05, hy).mul(smoothstep(0.75, 0.05, hy));
  const caP: N = causticsNode(lT, positionWorld.x.add(positionWorld.z).mul(0.8), hy.mul(2.2).sub(lT.mul(0.4)), 1.3).mul(band).mul(1.6);
  m.colorNode = mix(color("#8a7258"), color("#a8957a"), n).mul(g.mul(0.22).add(0.86)).mul(float(1).sub(wet.mul(0.45))).mul(vec3(attribute("itone", "float").mul(0.18).add(0.88))).mul(caP.add(1));
  m.roughnessNode = mix(float(0.82), float(0.4), wet);
  return m;
});
const Pier = () => {
  const mesh = useMemo(() => {
    const r = rng(33);
    const boxes: { p: V3; s: V3; rot?: V3 }[] = [];
    const STEP = 0.58;
    for (let x = PIER.x0; x < PIER.x1; x += STEP) boxes.push({ p: [x + STEP / 2, PIER.y, DECK_Z - 0.06], s: [STEP - 0.06, PIER.w + (r() - 0.5) * 0.12, 0.12], rot: [0, 0, (r() - 0.5) * 0.04] });
    for (const side of [-1, 1]) {
      boxes.push({ p: [(PIER.x0 + PIER.x1) / 2, PIER.y + side * (PIER.w / 2 - 0.25), DECK_Z - 0.28], s: [PIER.x1 - PIER.x0, 0.18, 0.3] });
      for (let x = PIER.x1 - 0.2; x > PIER.x0; x -= 3.2) {
        const zb = groundZ(x, PIER.y + side * (PIER.w / 2 - 0.15)) - 0.3;
        const top = DECK_Z + (x > PIER.x1 - 1 ? 0.45 : 0);
        boxes.push({ p: [x, PIER.y + side * (PIER.w / 2 - 0.15), (zb + top) / 2], s: [0.3, 0.3, top - zb] });
      }
    }
    const geo = new THREE.BoxGeometry(1, 1, 1);
    const m = new THREE.InstancedMesh(geo, plankMat(), boxes.length);
    const o = new THREE.Object3D();
    const tone = new Float32Array(boxes.length);
    boxes.forEach((b, i) => {
      o.position.set(...B(...b.p));
      o.rotation.set(b.rot?.[1] ?? 0, b.rot?.[2] ?? 0, b.rot?.[0] ?? 0);
      o.scale.set(b.s[0], b.s[2], b.s[1]);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      tone[i] = r();
    });
    geo.setAttribute("itone", new THREE.InstancedBufferAttribute(tone, 1));
    m.castShadow = true;
    m.receiveShadow = true;
    m.raycast = noRaycast;
    return m;
  }, []);
  return (
    <group userData={{ robo: { kind: "solid", name: "cầu gỗ" } }}>
      <primitive object={mesh} />
    </group>
  );
};

// =====================================================================================================================
// cây nghiêng ra hồ + hàng cây xa
// =====================================================================================================================
const blobGeo = once(() => {
  const g = mergeVertices(new THREE.IcosahedronGeometry(1, 3).deleteAttribute("normal").deleteAttribute("uv"));
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const k = 0.84 + rng(i * 17 + 3)() * 0.3;
    p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * 0.8, p.getZ(i) * k);
  }
  g.computeVertexNormals();
  return g;
});
const canopyMat = (() => {
  const c = new Map<string, THREE.Material>();
  return (leaf: string, sway = 0.1) => {
    const key = `${leaf}|${sway}`;
    const hit = c.get(key);
    if (hit) return hit;
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
    const n: N = mx_noise_float(positionWorld.mul(0.5)).mul(0.5).add(0.5);
    const f: N = mx_noise_float(positionWorld.mul(3.4)).mul(0.5).add(0.5);
    m.colorNode = mix(color(shade(leaf, 0.62)), color(shade(leaf, 1.35, 1.1)), n).mul(f.mul(0.28).add(0.82));
    // xuyên sáng nhẹ (ngược nắng sáng)
    m.emissiveNode = color(shade(leaf, 1.1, 1.2)).mul(normalWorld.y.mul(0.5).add(0.5)).mul(0.09);
    if (sway > 0) m.positionNode = leafSwayNode(lT.mul(lW), sway, positionGeometry.y.mul(0.5).add(0.5));
    c.set(key, m);
    return m;
  };
})();
const barkMat = once(() => {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
  m.colorNode = mix(color("#3e2c1f"), color("#715238"), mx_noise_float(positionLocal.mul(vec3(6, 0.7, 6))).mul(0.5).add(0.5));
  return m;
});

const LakeTree = ({ at, h, lean, seed, leaf }: { at: [number, number]; h: number; lean: [number, number]; seed: number; leaf: string }) => {
  const parts = useMemo(() => {
    const r = rng(seed * 13 + 1);
    const puffs = Array.from({ length: 13 }, (_, i) => {
      const a = (i / 13) * Math.PI * 2 + r() * 0.7;
      const rr = i < 2 ? r() * h * 0.06 : h * (0.16 + r() * 0.14);
      const z = i < 2 ? h * (0.86 + r() * 0.05) : h * (0.6 + r() * 0.24);
      return { p: [Math.cos(a) * rr, z, Math.sin(a) * rr] as V3, s: h * (0.14 + r() * 0.07) };
    });
    return { puffs };
  }, [h, seed]);
  // nghiêng thân: xoay quanh gốc về phía lean (Blender dx, dy)
  const rotX = -lean[1] * 1.0; // three: nghiêng về −z (= +y Blender) quanh trục x
  const rotZ = -lean[0] * 1.0;
  return (
    <group position={B(at[0], at[1], groundZ(at[0], at[1]) - 0.1)} userData={{ robo: { kind: "solid", name: "cây" } }}>
      <group rotation={[rotX * -1, 0, rotZ]}>
        <mesh position={[0, h * 0.32, 0]} material={barkMat()} castShadow receiveShadow raycast={noRaycast}>
          <cylinderGeometry args={[h * 0.022, h * 0.045, h * 0.64, 12]} />
        </mesh>
        {parts.puffs.map((p, i) => (
          <mesh key={i} geometry={blobGeo()} material={canopyMat(leaf)} position={p.p} scale={p.s} castShadow receiveShadow raycast={noRaycast} />
        ))}
      </group>
    </group>
  );
};

const TreeLine = () => {
  const mesh = useMemo(() => {
    const r = rng(61);
    const list: { p: V3; s: number; c: string }[] = [];
    const tones = ["#3d6a33", "#4a7536", "#567f3a", "#35602f", "#5f8640"];
    for (let x = -70; x < 70; x += 2.6) {
      const y = 36 + r() * 6 + 3 * Math.sin(x * 0.07);
      const s = 3.2 + r() * 2.8;
      for (let k = 0; k < 2; k++) list.push({ p: B(x + r() * 1.5, y + k * 2.5, groundZ(x, y) + s * (1.1 + r() * 0.6) + k * 1.2), s, c: tones[Math.floor(r() * tones.length)] });
    }
    for (let y = -10; y < 36; y += 3) for (const sx of [-1, 1]) {
      const x = sx * (40 + r() * 6);
      const s = 3 + r() * 2.5;
      list.push({ p: B(x, y, groundZ(x, y) + s * 1.2), s, c: tones[Math.floor(r() * tones.length)] });
    }
    const m = new THREE.InstancedMesh(blobGeo(), canopyMat("#4f7a3a", 0.05), list.length);
    const o = new THREE.Object3D();
    const col = new THREE.Color();
    list.forEach((k, i) => {
      o.position.set(...k.p);
      o.scale.set(k.s, k.s * 1.35, k.s);
      o.rotation.set(0, r() * 6.28, 0);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, col.set(k.c).multiplyScalar(1.6));
    });
    m.castShadow = true;
    m.receiveShadow = true;
    m.raycast = noRaycast;
    return m;
  }, []);
  return <primitive object={mesh} />;
};

// =====================================================================================================================
// ánh sáng + sương + tia nắng
// =====================================================================================================================
const LakeLights = () => {
  const d = sunDir(SUN.elev, SUN.az);
  const tgt = B(-6, 10, 0);
  const span = 34;
  const br = useCineLook() === "bright";
  return (
    <>
      <directionalLight
        position={[tgt[0] + d.x * 60, d.y * 60, tgt[2] + d.z * 60]}
        intensity={br ? SUN.power * 0.75 : SUN.power}
        color={SUN.color}
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-span}
        shadow-camera-right={span}
        shadow-camera-top={span}
        shadow-camera-bottom={-span}
        shadow-camera-near={1}
        shadow-camera-far={140}
        shadow-bias={-0.0003}
        shadow-normalBias={0.05}
        shadow-radius={3}
        ref={(l: THREE.DirectionalLight | null) => {
          if (l) {
            l.target.position.set(...tgt);
            l.target.updateMatrixWorld();
          }
        }}
      />
      {/* film: trời hắt lạnh, yếu → bóng dưới cầu/tán cây đen sâu, nắng ấm tách rõ; bright: trời + nảy cỏ mạnh, bóng nhạt */}
      <hemisphereLight args={br ? ["#e6f0ff", "#b9c48a", 1.5] : ["#8fb4e8", "#3a4026", 0.42]} />
      {/* fill phía camera: mặt nhân vật ngược nắng không đen (lạnh nhẹ) */}
      <directionalLight position={B(10, -40, 12)} intensity={br ? 1.1 : 0.5} color={br ? "#fff4e6" : "#dfe8ff"} />
    </>
  );
};

/** trời buổi sáng tự dựng (thay SkyMesh: SkyMesh nắng thấp cho chân trời xám-be cháy → cả khung bạc). Dải màu theo độ cao
 *  hướng nhìn: đỉnh xanh đậm → giữa xanh nhạt → chân trời ấm phía nắng / lạnh phía ngược; quầng + đĩa nắng. HDR vừa phải. */
const LakeSky = () => {
  const mesh = useMemo(() => {
    const m = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false });
    const v: N = positionWorld.sub(cameraPosition).normalize();
    const h: N = v.y;
    const sd = sunDir(SUN.elev, SUN.az);
    const s: N = v.dot(vec3(sd.x, sd.y, sd.z)).max(0);
    const hor: N = mix(color("#a9c2dc"), color("#f0d9b6"), s.pow(3));
    const mid: N = color("#6f9fd8");
    const top: N = color("#2f62b4");
    let c: N = mix(hor, mid, smoothstep(0.0, 0.18, h));
    c = mix(c, top, smoothstep(0.18, 0.75, h));
    c = mix(c, hor.mul(0.8), smoothstep(0.0, -0.08, h)); // dưới chân trời (hiếm thấy, sau hàng cây)
    const glow: N = vec3(1.0, 0.78, 0.5).mul(s.pow(10).mul(0.35).add(s.pow(900).mul(12)));
    m.colorNode = c.mul(0.82).add(glow);
    m.fog = false;
    const g = new THREE.Mesh(new THREE.SphereGeometry(110, 48, 24), m);
    g.raycast = noRaycast;
    g.renderOrder = -1;
    g.frustumCulled = false;
    return g;
  }, []);
  return <primitive object={mesh} />;
};

/** sương sớm: fogNode của scene (mọi vật liệu node) — dày theo khoảng cách, tắt nhanh theo độ cao, loang theo nhiễu trôi */
const useMist = (mist: number) => {
  const scene = useThree((s) => s.scene);
  useEffect(() => {
    if (mist <= 0) return;
    const pw = positionWorld;
    const dist: N = length(pw.sub(cameraPosition));
    const n: N = mx_noise_float(vec3(pw.x.mul(0.06).add(lT.mul(0.05)), pw.y.mul(0.25), pw.z.mul(0.06).sub(lT.mul(0.03)))).mul(0.5).add(0.5);
    // dày nhất sát mặt nước (≈ 0.6 m), chỉ ở xa (> ~18 m): khung gần giữ đen sâu; khí quyển xa nhẹ, không phủ sữa
    const hgt: N = exp(pw.y.max(0).div(n.mul(0.5).add(0.35)).negate());
    const near: N = smoothstep(16, 40, dist);
    const veil: N = float(1).sub(exp(dist.mul(-0.006))).mul(smoothstep(25, 70, dist));
    const k: N = float(mist).mul(hgt.mul(near).mul(n.mul(0.8).add(0.2)).mul(0.5).add(veil.mul(0.22))).clamp(0, 0.55);
    const prev = (scene as unknown as { fogNode: N }).fogNode;
    (scene as unknown as { fogNode: N }).fogNode = fog(color("#cdd8e0"), k);
    return () => {
      (scene as unknown as { fogNode: N }).fogNode = prev ?? null;
    };
  }, [scene, mist]);
};

const shaftMat = once(() => {
  const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
  const v: N = uv();
  const across: N = smoothstep(0, 0.5, v.x).mul(smoothstep(1, 0.5, v.x));
  const along: N = smoothstep(0, 0.25, v.y).mul(smoothstep(1, 0.6, v.y));
  const flick: N = mx_noise_float(vec3(v.x.mul(3), v.y.mul(1.5), lT.mul(0.25))).mul(0.5).add(0.5);
  m.colorNode = color("#ffe0ae").mul(0.9);
  m.opacityNode = across.mul(along).mul(flick.mul(0.8).add(0.2)).mul(float(1).sub(exp(length(positionWorld.sub(cameraPosition)).mul(-0.08))));
  m.fog = false;
  return m;
});
const LightShaftsLeaves = ({ intensity }: { intensity: number }) => {
  const shafts = useMemo(() => {
    const d = sunDir(SUN.elev, SUN.az); // three
    const r = rng(8);
    const out: { pos: THREE.Vector3; q: THREE.Quaternion; w: number; l: number }[] = [];
    for (const tr of TREES) {
      for (let i = 0; i < 5; i++) {
        const top = new THREE.Vector3(...B(tr.at[0] + tr.lean[0] * tr.h * 0.55 + (r() - 0.5) * 6, tr.at[1] + tr.lean[1] * tr.h * 0.55 + (r() - 0.5) * 4, tr.h * (0.55 + r() * 0.2)));
        const len = top.y / Math.max(0.2, d.y) * 0.9;
        const dir = d.clone().negate();
        const mid = top.clone().addScaledVector(dir, len / 2);
        const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone());
        // plane quanh trục tia: xoay thêm quanh trục cho hai mặt chéo
        out.push({ pos: mid, q, w: 0.6 + r() * 1.4, l: len });
      }
    }
    return out;
  }, []);
  if (intensity <= 0) return null;
  return (
    <group>
      {shafts.map((s, i) => (
        <group key={i} position={s.pos} quaternion={s.q}>
          {[0, Math.PI / 2].map((a) => (
            <mesh key={a} rotation={[0, a + i, 0]} material={shaftMat()} raycast={noRaycast} renderOrder={3} scale={[1, 1, 1]}>
              <planeGeometry args={[s.w * intensity * 3, s.l]} />
            </mesh>
          ))}
        </group>
      ))}
    </group>
  );
};

// =====================================================================================================================
// cần câu (đạo cụ thế giới) — dây võng từ ngọn xuống điểm phao
// =====================================================================================================================
const lineMat = once(() => new THREE.MeshBasicNodeMaterial({ color: "#f2efe6", transparent: true, opacity: 0.7 }));
/** Cần câu: from = tay cầm (Blender), tip = ngọn, bob = điểm dây xuống mặt nước (x, y). Ngọn rung nhẹ theo t. */
export const FishingRod = ({ t, from, tip, bob }: { t: number; from: readonly [number, number, number]; tip: readonly [number, number, number]; bob: readonly [number, number] }) => {
  const wob = 0.06 * Math.sin(t * 2.3) + 0.03 * Math.sin(t * 5.1 + 1);
  const tp: [number, number, number] = [tip[0], tip[1], tip[2] + wob];
  const a = new THREE.Vector3(...B(...from));
  const b = new THREE.Vector3(...B(...tp));
  const rod = useMemo(() => new THREE.Vector3(), []);
  rod.subVectors(b, a);
  const len = rod.length();
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), rod.clone().normalize());
  // dây: đường cong võng (tham số hoá), ống rất mảnh
  const pts: THREE.Vector3[] = [];
  const w = new THREE.Vector3(...B(bob[0], bob[1], 0));
  for (let i = 0; i <= 16; i++) {
    const s = i / 16;
    const p = b.clone().lerp(w, s);
    p.y -= Math.sin(Math.PI * s) * 0.35;
    pts.push(p);
  }
  const curve = new THREE.CatmullRomCurve3(pts);
  return (
    <group>
      <mesh position={a.clone().lerp(b, 0.5)} quaternion={q} castShadow raycast={noRaycast}>
        <cylinderGeometry args={[0.025, 0.06, len, 8]} />
        <meshStandardMaterial color="#3b2a1e" roughness={0.45} />
      </mesh>
      <mesh position={a.clone().lerp(b, 0.12)} quaternion={q} raycast={noRaycast}>
        <cylinderGeometry args={[0.085, 0.085, len * 0.16, 10]} />
        <meshStandardMaterial color="#b0392f" roughness={0.6} />
      </mesh>
      <mesh material={lineMat()} raycast={noRaycast}>
        <tubeGeometry args={[curve, 24, 0.008, 3, false]} />
      </mesh>
      {/* phao */}
      <mesh position={B(bob[0], bob[1], 0.05 + 0.025 * Math.sin(t * 3.1))} raycast={noRaycast}>
        <sphereGeometry args={[0.09, 12, 8]} />
        <meshStandardMaterial color="#e8432e" roughness={0.4} />
      </mesh>
    </group>
  );
};

// =====================================================================================================================
// set
// =====================================================================================================================
/** Bờ hồ sáng sớm (chỉ look "cine"): hồ CineWater + đáy/đá/lau/lá súng/cầu gỗ/cây/hàng cây/trời/sương/tia nắng.
 *  mist 0…1.5 (sương sát mặt nước, 0 = tắt), shafts = độ mạnh tia nắng qua lá (0 = tắt), wind = gió chung,
 *  rings = điểm vòng gợn trên mặt nước (Blender x, y — vd CINE_LAKE.bobber), reflect/quality truyền cho CineWater. */
export const CineLakeside = ({ t, wind = 0.6, mist = 1, shafts = 1, rings, reflect = 1, quality = 0.5, lotus = true }: {
  t: number; wind?: number; mist?: number; shafts?: number; rings?: [number, number][]; reflect?: number; quality?: number; lotus?: boolean;
}) => {
  lT.value = t;
  lW.value = wind;
  // look "bright": không sương/tia nắng (khung sạch, trong)
  const br = useCineLook() === "bright";
  if (br) shafts = 0;
  useMist(br ? 0 : mist);
  const sun = useMemo(() => ({ dir: sunDir(SUN.elev, SUN.az), color: SUN.color, power: 1.4 }), []);
  return (
    <>
      <LakeSky />
      <LakeLights />
      <Terrain />
      <Rocks />
      <Reeds />
      <LilyPads t={t} />
      {lotus && <Lotus at={[4.2, -2.2]} />}
      {lotus && <Lotus at={[9.2, 1.6]} />}
      <Pier />
      {TREES.map((tr, i) => <LakeTree key={i} {...tr} />)}
      <TreeLine />
      <LightShaftsLeaves intensity={shafts} />
      <CineWater {...LAKE} t={t} wind={wind} reflect={reflect} quality={quality} sun={sun} rings={rings} shallow="#6fa890" deep="#1f4b55" clarity={1.3} />
    </>
  );
};

