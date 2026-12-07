// BẢN THỬ "Roblox trau chuốt kiểu AAA" (spike, chưa dùng trong pipeline).
// Cùng một cảnh sân sau nhà, hai cách render để so sánh:
//   Before — engine hiện tại (WebGL, ánh sáng DayLights, cây/đất low-poly);
//   After  — WebGPU: bầu trời khí quyển (SkyMesh), một mặt trời khớp hướng với trời, nắng/trời theo tỉ lệ vật lý,
//            đèn viền tách nhân vật, cỏ instanced có gió, cây thủ tục nhiều tán, vật liệu nhựa có clearcoat,
//            hậu kỳ GTAO + bloom + AgX. Ý tưởng theo skill pack scottstts (lighting-and-gi, camera-direction,
//            procedural-vegetation, image-pipeline) — code tự viết, không chép mã GPL.
// Mọi chuyển động chỉ phụ thuộc t (khung Remotion) — không dùng đồng hồ thật.
import { ThreeWebGPUCanvas } from "@remotion/three/webgpu";
import { useFrame, useThree } from "@react-three/fiber";
import { useLayoutEffect, useMemo } from "react";
import * as THREE from "three/webgpu";
import { attribute, vec4, color, float, mix, mrt, normalView, output, pass, positionLocal, positionWorld, sin, uniform, uv, vec3, mx_noise_float } from "three/tsl";
import { SkyMesh } from "three/examples/jsm/objects/SkyMesh.js";
import { ao } from "three/examples/jsm/tsl/display/GTAONode.js";
import { bloom } from "three/examples/jsm/tsl/display/BloomNode.js";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Actor } from "../lib/actor";
import type { Look } from "../lib/Roblox";
import { B, rng } from "../lib/kit";
import { DayLights, Ground, Sky, Table, Tree } from "../lib/sets";
import { Engine, fovFor } from "../Engine";
import type { Shot } from "../lib/shot";

const TUN: Look = {
  skin: "#f7d21e", shirt: "#1f3a5f", pants: "#34509e", shoes: "#e84a3c",
  trim: "#eef2f8", belt: "#6b4022", badge: true,
  hair: "spiky", hairColor: "#e8a91a", hairLight: "#ffe066", headScale: 1.28, face: "happy",
};
const BO: Look = {
  skin: "#f7d21e", shirt: "#22222a", pants: "#22222a", shoes: "#111114",
  hair: "gray", hairColor: "#dcdce6", face: "smile",
};

export const DUR = 4; // giây
const CAM = { p0: [-1.2, -13.5, 3.4], p1: [0.6, -11.8, 3.1], g0: [0, 0.5, 2.3], g1: [0.3, 0.5, 2.2], lens: 40 } as const;

/** Phần diễn: giống hệt nhau ở cả hai bản. */
const Cast = ({ t }: { t: number }) => (
  <>
    <Actor look={BO} name="Bố" t={t} at={[-1.6, 0.4]} rotz={-25} face="smile"
      act={[{ do: "talk", from: 0.2, to: 1.8 }, { do: "laugh", from: 2.2, to: 3.6 }]} />
    <Actor look={TUN} name="Tũn" scale={0.72} t={t} at={[1.5, -0.2]} rotz={20} face="happy"
      act={[{ do: "jump", from: 0.6, to: 1.5, height: 1.2 }, { do: "cheer", from: 1.6, to: 3.2 }]} />
  </>
);

// ---------------------------------------------------------------- Before (engine hiện tại)
const beforeShot: Shot & { id: string } = {
  id: "s01", a: 0, b: DUR, cam: { ...CAM, p0: [...CAM.p0], p1: [...CAM.p1], g0: [...CAM.g0], g1: [...CAM.g1] },
  render: (t) => (
    <>
      <Sky />
      <DayLights />
      <Ground w={80} l={80} />
      <Table at={[4.2, 2.6]} rotz={15} />
      <Tree at={[-6, 6]} h={7} />
      <Tree at={[6.5, 8]} h={6} />
      <Tree at={[-11, 12]} h={8} />
      <Cast t={t} />
    </>
  ),
};
export const BackyardBefore = () => <Engine shots={[beforeShot]} />;

// ---------------------------------------------------------------- After (WebGPU)
const SUN_ELEV = 38; // độ — nắng chiều sớm, bóng đổ dài vừa phải
const SUN_AZ = -48;  // độ, 0 = hướng -Y (phía camera); âm = bên trái camera → ánh sáng chéo, không phẳng
const sunDir = (() => {
  const e = (SUN_ELEV * Math.PI) / 180, a = (SUN_AZ * Math.PI) / 180;
  return new THREE.Vector3(...B(Math.sin(a) * Math.cos(e), -Math.cos(a) * Math.cos(e), Math.sin(e))).normalize();
})();

/** Bầu trời khí quyển; mặt trời của trời = hướng đèn nắng (skill lighting-and-gi: "one sun"). */
const Atmosphere = () => {
  const sky = useMemo(() => {
    const s = new SkyMesh();
    s.scale.setScalar(4000);
    s.turbidity.value = 3.2;
    s.rayleigh.value = 1.4;
    s.mieCoefficient.value = 0.004;
    s.mieDirectionalG.value = 0.82;
    s.sunPosition.value.copy(sunDir);
    (s as any).cloudSpeed.value = 0; // mây đứng yên: SkyMesh dùng đồng hồ thật cho mây, Remotion cần tất định
    return s;
  }, []);
  return <primitive object={sky} />;
};

/** Ánh sáng: nắng (key, đổ bóng mềm) + trời (fill ~18% theo tỉ lệ trời quang) + viền từ phía sau. */
const Lights = () => (
  <>
    <directionalLight
      position={sunDir.clone().multiplyScalar(30).toArray()}
      intensity={3.8}
      color="#fff0dc"
      castShadow
      shadow-mapSize={[4096, 4096]}
      shadow-camera-left={-16}
      shadow-camera-right={16}
      shadow-camera-top={16}
      shadow-camera-bottom={-16}
      shadow-camera-far={80}
      shadow-bias={-0.0004}
      shadow-normalBias={0.03}
      shadow-radius={4}
    />
    <hemisphereLight args={["#9cc4ff", "#6b7a3a", 0.6]} />
    {/* viền: sau-trên nhân vật, lệch ~140° so với trục camera, không đổ bóng */}
    <directionalLight position={B(5, 14, 7)} intensity={1.6} color="#ffe2b8" />
  </>
);

/** Cỏ: nhiều lá cỏ instanced, uốn theo gió (TSL), gió chạy theo uniform thời gian = t của Remotion. */
const Grass = ({ tU }: { tU: any }) => {
  const mesh = useMemo(() => {
    const blade = new THREE.PlaneGeometry(0.06, 0.3, 1, 4);
    blade.translate(0, 0.15, 0);
    const pos = blade.attributes.position;
    for (let i = 0; i < pos.count; i++) { // thon nhọn về ngọn
      const y = pos.getY(i) / 0.3;
      pos.setX(i, pos.getX(i) * (1 - y * 0.85));
    }
    const mat = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 0.75 });
    const h = uv().y;
    const wp = attribute("ipos", "vec3"); // vị trí gốc của lá cỏ (toạ độ three), gắn theo instance
    const gust = mx_noise_float(vec3(wp.x.mul(0.25).add(tU.mul(0.9)), wp.z.mul(0.25), float(0))).mul(0.5).add(0.5);
    const sway = sin(tU.mul(2.3).add(wp.x.mul(0.7)).add(wp.z.mul(0.5))).mul(0.06).add(gust.mul(0.16));
    mat.positionNode = positionLocal.add(vec3(sway.mul(h.mul(h)), float(0), sway.mul(0.4).mul(h.mul(h))));
    const patch = mx_noise_float(vec3(positionWorld.x.mul(0.15), positionWorld.z.mul(0.15), float(3))).mul(0.5).add(0.5);
    const base = mix(color("#3f7a26"), color("#69a838"), patch);
    mat.colorNode = mix(base.mul(0.7), mix(base, color("#c8dc72"), float(0.35)), h);
    const N = 60000;
    const m = new THREE.InstancedMesh(blade, mat, N);
    const r = rng(11);
    const o = new THREE.Object3D();
    const ipos = new Float32Array(N * 3);
    for (let i = 0; i < N; i++) {
      const x = (r() - 0.5) * 36, y = (r() - 0.5) * 30 + 4;
      o.position.set(...B(x, y, 0));
      ipos.set([o.position.x, o.position.y, o.position.z], i * 3);
      o.rotation.set(0, r() * Math.PI * 2, (r() - 0.5) * 0.25);
      o.scale.setScalar(0.6 + r() * 0.7);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    }
    blade.setAttribute("ipos", new THREE.InstancedBufferAttribute(ipos, 3));
    m.receiveShadow = true;
    m.frustumCulled = false;
    return m;
  }, [tU]);
  return <primitive object={mesh} />;
};

/** Đất dưới cỏ: màu có biến thiên nhẹ (không phẳng một màu). */
const Soil = () => {
  const mat = useMemo(() => {
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.95 });
    const n = mx_noise_float(positionWorld.mul(0.35)).mul(0.5).add(0.5);
    m.colorNode = mix(color("#4a7028"), color("#6e9238"), n);
    return m;
  }, []);
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow material={mat}>
      <planeGeometry args={[200, 200]} />
    </mesh>
  );
};

/** Cây thủ tục: thân thon + vài cành + cụm tán (nhiều khối cầu biến dạng, màu lệch nhau), gió lay nhẹ theo t. */
const ProcTree = ({ at, h = 7, seed = 1, t }: { at: [number, number]; h?: number; seed?: number; t: number }) => {
  const parts = useMemo(() => {
    const r = rng(seed);
    const bark = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    bark.colorNode = mix(color("#4a3222"), color("#6b4a32"), mx_noise_float(positionLocal.mul(vec3(6, 1.2, 6))).mul(0.5).add(0.5));
    const leafMats = ["#3f7d2c", "#4d8f34", "#5aa03a", "#36702a"].map((c) => {
      const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
      m.colorNode = color(c).mul(mx_noise_float(positionLocal.mul(2.5)).mul(0.18).add(0.92));
      return m;
    });
    const trunk = new THREE.CylinderGeometry(0.18 * h / 7, 0.38 * h / 7, h * 0.62, 10, 4);
    trunk.translate(0, h * 0.31, 0);
    const branches: { p: THREE.Vector3; rot: THREE.Euler; len: number }[] = [];
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2 + r() * 0.8;
      branches.push({ p: new THREE.Vector3(0, h * (0.42 + r() * 0.15), 0), rot: new THREE.Euler(Math.cos(a) * 0.9, a, Math.sin(a) * 0.9), len: h * 0.3 });
    }
    const blobs: { p: THREE.Vector3; s: number; m: number }[] = [];
    for (let i = 0; i < 26; i++) {
      const a = r() * Math.PI * 2, rr = Math.sqrt(r()) * h * 0.3, y = h * (0.62 + r() * 0.3);
      blobs.push({ p: new THREE.Vector3(Math.cos(a) * rr, y, Math.sin(a) * rr), s: h * (0.11 + r() * 0.09), m: Math.floor(r() * 4) });
    }
    const blob = new THREE.IcosahedronGeometry(1, 3);
    const bp = blob.attributes.position;
    for (let i = 0; i < bp.count; i++) { // tán không tròn đều
      const k = 0.85 + rng(i * 7 + seed)() * 0.3;
      bp.setXYZ(i, bp.getX(i) * k, bp.getY(i) * k * 0.85, bp.getZ(i) * k);
    }
    blob.computeVertexNormals();
    const branch = new THREE.CylinderGeometry(0.05 * h / 7, 0.12 * h / 7, 1, 6);
    branch.translate(0, 0.5, 0);
    return { bark, leafMats, trunk, branches, blobs, blob, branch };
  }, [h, seed]);
  const sway = Math.sin(t * 1.3 + seed) * 0.012;
  return (
    <group position={B(at[0], at[1], 0)} rotation={[sway, 0, sway * 0.6]}>
      <mesh geometry={parts.trunk} material={parts.bark} castShadow receiveShadow />
      {parts.branches.map((b, i) => (
        <mesh key={i} geometry={parts.branch} material={parts.bark} position={b.p} rotation={b.rot} scale={[1, b.len, 1]} castShadow />
      ))}
      {parts.blobs.map((b, i) => (
        <mesh key={i} geometry={parts.blob} material={parts.leafMats[b.m]} position={b.p} scale={b.s} castShadow receiveShadow />
      ))}
    </group>
  );
};

/** Nâng vật liệu: nhựa Roblox → MeshPhysical có lớp phủ bóng (clearcoat) và vi nhám, vải (quần áo) nhám hơn có sheen. */
const physCache = new Map<THREE.Material, THREE.Material>();
const upgrade = (m: THREE.Material): THREE.Material => {
  if (!(m as any).isMeshStandardMaterial || (m as any).isNodeMaterial) return m;
  let p = physCache.get(m);
  if (!p) {
    const s = m as THREE.MeshStandardMaterial;
    const ph = new THREE.MeshPhysicalNodeMaterial({
      color: s.color, map: s.map, transparent: s.transparent, flatShading: s.flatShading,
      roughness: s.roughness, metalness: s.metalness,
      clearcoat: 0.18, clearcoatRoughness: 0.35,
    });
    ph.roughnessNode = float(s.roughness).add(mx_noise_float(positionLocal.mul(9)).mul(0.06));
    ph.polygonOffset = s.polygonOffset; ph.polygonOffsetFactor = s.polygonOffsetFactor;
    p = ph;
    physCache.set(m, p);
  }
  return p;
};
const Upgrade = ({ frame }: { frame: number }) => {
  const scene = useThree((s) => s.scene);
  useLayoutEffect(() => {
    scene.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh || (o as any).userData?.keep) return;
      if (Array.isArray(mesh.material)) mesh.material = mesh.material.map(upgrade);
      else if (mesh.material) mesh.material = upgrade(mesh.material);
    });
  });
  return null;
};

/** Camera theo quy ước Blender (giống Engine): p0→p1, nhìn g0→g1, lens mm. */
const Camera = ({ u }: { u: number }) => {
  const { camera, size } = useThree();
  useLayoutEffect(() => {
    const e = u * u * (3 - 2 * u);
    const L = (a: readonly number[], b: readonly number[]) => B(a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e, a[2] + (b[2] - a[2]) * e);
    const cam = camera as THREE.PerspectiveCamera;
    cam.position.set(...L(CAM.p0, CAM.p1));
    cam.up.set(0, 1, 0);
    cam.lookAt(new THREE.Vector3(...L(CAM.g0, CAM.g1)));
    cam.fov = fovFor(CAM.lens, size.width, size.height);
    cam.near = 0.1; cam.far = 6000;
    cam.updateProjectionMatrix();
  });
  return null;
};

/** Hậu kỳ WebGPU: scene pass (màu + pháp tuyến) → GTAO (chỉ nhân vào phần gián tiếp/không phải trời) → bloom → AgX. */
const Post = () => {
  const { gl, scene, camera } = useThree();
  const pipeline = useMemo(() => {
    const r = gl as unknown as THREE.WebGPURenderer;
    r.toneMapping = THREE.NeutralToneMapping; // giữ độ bão hoà màu Roblox (AgX làm nhạt màu)
    r.toneMappingExposure = 1.15;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    const sp = pass(scene, camera, { samples: 4 }); // MSAA 4×
    sp.setMRT(mrt({ output, normal: normalView }));
    const col = sp.getTextureNode("output");
    const aoN = ao(sp.getTextureNode("depth"), sp.getTextureNode("normal"), camera);
    aoN.radius.value = 0.6;
    aoN.thickness.value = 1.2;
    aoN.distanceExponent.value = 1.2;
    aoN.scale.value = 1.0;
    const aoV = aoN.getTextureNode().r;
    const lit = vec4(vec3(col.rgb).mul(mix(float(1), aoV, float(0.85))), float(1));
    const glow = bloom(lit, 0.06, 0.3, 1.4); // chỉ chỗ thật sáng (nắng, đèn) mới loé; không phủ mờ cả hình
    const p = new THREE.RenderPipeline(r);
    p.outputNode = lit.add(glow);
    return p;
  }, [gl, scene, camera]);
  useFrame(() => pipeline.render(), 1);
  return null;
};

export const BackyardAfter = () => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const t = frame / fps;
  const tU = useMemo(() => uniform(0) as any, []);
  tU.value = t;
  return (
    <AbsoluteFill>
      <ThreeWebGPUCanvas width={width} height={height} shadows camera={{ fov: 30 }}>
        <Camera u={frame / Math.max(1, durationInFrames - 1)} />
        <Atmosphere />
        <Lights />
        <Soil />
        <Grass tU={tU} />
        <Table at={[4.2, 2.6]} rotz={15} />
        <ProcTree at={[-6, 6]} h={7} seed={3} t={t} />
        <ProcTree at={[6.5, 8]} h={6} seed={8} t={t} />
        <ProcTree at={[-11, 12]} h={8} seed={5} t={t} />
        <ProcTree at={[13, 18]} h={9} seed={12} t={t} />
        <Cast t={t} />
        <Upgrade frame={frame} />
        <Post />
      </ThreeWebGPUCanvas>
    </AbsoluteFill>
  );
};
