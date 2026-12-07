// Khối dựng CHỈ cho engine WebGPU (story.json "renderer": "webgpu"): trời khí quyển, nắng khớp hướng trời, cỏ có gió,
// cây nhiều tán. Dùng trong project WebGL (renderer cũ) sẽ lỗi shader — API3D.md ghi rõ.
// Mọi chuyển động chỉ tính từ t (không đồng hồ thật). Toạ độ theo Blender như phần còn lại của @robo3d.
import { useMemo } from "react";
import * as THREE from "three/webgpu";
import { attribute, color, float, mix, mx_noise_float, positionLocal, positionWorld, sin, uniform, uv, vec3 } from "three/tsl";
import { SkyMesh } from "three/examples/jsm/objects/SkyMesh.js";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { B, rng } from "./kit";

/** Hướng mặt trời (toạ độ three) từ độ cao elev (độ trên chân trời) và phương az (độ; 0 = phía -Y tức phía camera
 *  thường đứng, âm = bên trái camera, 180 = sau lưng cảnh → ngược sáng). */
export const sunDir = (elev: number, az: number) => {
  const e = (elev * Math.PI) / 180;
  const a = (az * Math.PI) / 180;
  return new THREE.Vector3(...B(Math.sin(a) * Math.cos(e), -Math.cos(a) * Math.cos(e), Math.sin(e))).normalize();
};

const noRaycast = () => {};

/** Bầu trời khí quyển có mây (đứng yên). elev/az phải TRÙNG với <SunLight> của cùng shot. haze 2 (trong) … 8 (mù). */
export const SkyDome = ({ elev = 38, az = -48, haze = 3.2 }: { elev?: number; az?: number; haze?: number }) => {
  const sky = useMemo(() => {
    const s = new SkyMesh();
    s.scale.setScalar(120); // shader đẩy trời ra mặt phẳng xa; chỉ cần nằm trong camera.far
    s.mieCoefficient.value = 0.004;
    s.mieDirectionalG.value = 0.82;
    (s as unknown as { cloudSpeed: { value: number } }).cloudSpeed.value = 0; // SkyMesh lấy giờ thật cho mây: tắt
    s.raycast = noRaycast;
    return s;
  }, []);
  sky.turbidity.value = haze;
  sky.rayleigh.value = 1.4;
  sky.sunPosition.value.copy(sunDir(elev, az));
  return <primitive object={sky} />;
};

/** Một mặt trời (đổ bóng mềm) + trời hắt (hemisphere) + đèn viền phía sau nhân vật. Dùng thay DayLights khi ở ngoài trời
 *  có <SkyDome>. span = nửa cạnh vùng có bóng (m), tăng khi cảnh rộng. power nhân cường độ cả bộ (chiều tối ~0.5). */
export const SunLight = ({ elev = 38, az = -48, span = 16, power = 1, warm = "#fff0dc", rim = true }: {
  elev?: number; az?: number; span?: number; power?: number; warm?: string; rim?: boolean;
}) => {
  const d = sunDir(elev, az);
  const r = sunDir(Math.max(15, elev * 0.6), az + 150);
  return (
    <>
      <directionalLight
        position={d.clone().multiplyScalar(30).toArray()}
        intensity={3.8 * power}
        color={warm}
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-camera-left={-span}
        shadow-camera-right={span}
        shadow-camera-top={span}
        shadow-camera-bottom={-span}
        shadow-camera-far={80}
        shadow-bias={-0.0004}
        shadow-normalBias={0.03}
        shadow-radius={4}
      />
      <hemisphereLight args={["#9cc4ff", "#6b7a3a", 0.6 * power]} />
      {rim && <directionalLight position={r.clone().multiplyScalar(30).toArray()} intensity={1.4 * power} color="#ffe2b8" />}
    </>
  );
};

/** Bãi cỏ: mặt đất có vân + nhiều lá cỏ instanced lay theo gió. at = tâm (Blender x, y), w × l mét.
 *  density = lá / m² (mặc định 60; cảnh xa có thể 25). Cỏ thấp ~0.3 m — đứng trên cỏ vẫn thấy giày.
 *  clear = các vùng tròn KHÔNG mọc cỏ ([x, y, bán kính]) — lối đi, chỗ đặt bàn. */
export const Grass = ({ t, at = [0, 4], w = 36, l = 30, density = 60, wind = 1, clear = [], ground = true }: {
  t: number; at?: [number, number]; w?: number; l?: number; density?: number; wind?: number;
  clear?: [number, number, number][]; ground?: boolean;
}) => {
  const tU = useMemo(() => uniform(0), []);
  tU.value = t * wind;
  const key = `${at.join()}|${w}|${l}|${density}|${clear.flat().join()}`;
  const mesh = useMemo(() => {
    const blade = new THREE.PlaneGeometry(0.06, 0.3, 1, 4);
    blade.translate(0, 0.15, 0);
    const pos = blade.attributes.position;
    for (let i = 0; i < pos.count; i++) pos.setX(i, pos.getX(i) * (1 - (pos.getY(i) / 0.3) * 0.85)); // thon về ngọn
    const mat = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 0.75 });
    const h = uv().y;
    const wp = attribute("ipos", "vec3");
    const gust = mx_noise_float(vec3(wp.x.mul(0.25).add(tU.mul(0.9)), wp.z.mul(0.25), float(0))).mul(0.5).add(0.5);
    const sway = sin(tU.mul(2.3).add(wp.x.mul(0.7)).add(wp.z.mul(0.5))).mul(0.06).add(gust.mul(0.16));
    mat.positionNode = positionLocal.add(vec3(sway.mul(h.mul(h)), float(0), sway.mul(0.4).mul(h.mul(h))));
    const patch = mx_noise_float(vec3(positionWorld.x.mul(0.15), positionWorld.z.mul(0.15), float(3))).mul(0.5).add(0.5);
    const base = mix(color("#3f7a26"), color("#69a838"), patch);
    mat.colorNode = mix(base.mul(0.7), mix(base, color("#c8dc72"), float(0.35)), h);
    const r = rng(11);
    const want = Math.min(200000, Math.round(w * l * density));
    const pts: number[] = [];
    for (let i = 0; i < want; i++) {
      const x = at[0] + (r() - 0.5) * w;
      const y = at[1] + (r() - 0.5) * l;
      if (clear.some(([cx, cy, cr]) => (x - cx) ** 2 + (y - cy) ** 2 < cr * cr)) continue;
      pts.push(x, y, r(), r(), r());
    }
    const n = pts.length / 5;
    const m = new THREE.InstancedMesh(blade, mat, n);
    const o = new THREE.Object3D();
    const ipos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      o.position.set(...B(pts[i * 5], pts[i * 5 + 1], 0));
      ipos.set([o.position.x, o.position.y, o.position.z], i * 3);
      o.rotation.set(0, pts[i * 5 + 2] * Math.PI * 2, (pts[i * 5 + 3] - 0.5) * 0.25);
      o.scale.setScalar(0.6 + pts[i * 5 + 4] * 0.7);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    }
    blade.setAttribute("ipos", new THREE.InstancedBufferAttribute(ipos, 3));
    m.receiveShadow = true;
    m.frustumCulled = false;
    m.raycast = noRaycast; // Checker không tính cỏ là vật che
    return m;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, tU]);
  const soil = useMemo(() => {
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.95 });
    m.colorNode = mix(color("#4a7028"), color("#6e9238"), mx_noise_float(positionWorld.mul(0.35)).mul(0.5).add(0.5));
    return m;
  }, []);
  return (
    <>
      {ground && (
        <mesh position={B(at[0], at[1], 0)} rotation={[-Math.PI / 2, 0, 0]} receiveShadow material={soil} raycast={noRaycast}>
          <planeGeometry args={[Math.max(200, w * 2), Math.max(200, l * 2)]} />
        </mesh>
      )}
      <primitive object={mesh} />
    </>
  );
};

/** Cây nhiều tán: thân thon + 4 cành + ~26 cụm lá lệch màu, lay nhẹ theo t. Đặt xa người ≥ 3 m. seed đổi dáng cây. */
export const LeafyTree = ({ at, h = 7, seed = 1, t = 0, leaf = "#4d8f34" }: { at: [number, number]; h?: number; seed?: number; t?: number; leaf?: string }) => {
  const parts = useMemo(() => {
    const r = rng(seed);
    const bark = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    bark.colorNode = mix(color("#4a3222"), color("#6b4a32"), mx_noise_float(positionLocal.mul(vec3(6, 1.2, 6))).mul(0.5).add(0.5));
    const base = new THREE.Color(leaf);
    const leafMats = [0.82, 1, 1.15, 0.72].map((k) => {
      const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
      m.colorNode = color(base.clone().multiplyScalar(k)).mul(mx_noise_float(positionLocal.mul(2.5)).mul(0.18).add(0.92));
      return m;
    });
    const trunk = new THREE.CylinderGeometry((0.18 * h) / 7, (0.38 * h) / 7, h * 0.62, 10, 4);
    trunk.translate(0, h * 0.31, 0);
    const branches: { p: THREE.Vector3; rot: THREE.Euler; len: number }[] = [];
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2 + r() * 0.8;
      branches.push({ p: new THREE.Vector3(0, h * (0.42 + r() * 0.15), 0), rot: new THREE.Euler(Math.cos(a) * 0.9, a, Math.sin(a) * 0.9), len: h * 0.3 });
    }
    const blobs: { p: THREE.Vector3; s: number; m: number }[] = [];
    for (let i = 0; i < 26; i++) {
      const a = r() * Math.PI * 2;
      const rr = Math.sqrt(r()) * h * 0.3;
      blobs.push({ p: new THREE.Vector3(Math.cos(a) * rr, h * (0.62 + r() * 0.3), Math.sin(a) * rr), s: h * (0.11 + r() * 0.09), m: Math.floor(r() * 4) });
    }
    // gộp đỉnh trùng trước khi làm méo: icosahedron không có index, méo từng đỉnh rời sẽ nứt và ra mặt phẳng lởm chởm
    const blob = mergeVertices(new THREE.IcosahedronGeometry(1, 3).deleteAttribute("normal").deleteAttribute("uv"));
    const bp = blob.attributes.position;
    for (let i = 0; i < bp.count; i++) {
      const k = 0.85 + rng(i * 7 + seed)() * 0.3;
      bp.setXYZ(i, bp.getX(i) * k, bp.getY(i) * k * 0.85, bp.getZ(i) * k);
    }
    blob.computeVertexNormals();
    const branch = new THREE.CylinderGeometry((0.05 * h) / 7, (0.12 * h) / 7, 1, 6);
    branch.translate(0, 0.5, 0);
    return { bark, leafMats, trunk, branches, blobs, blob, branch };
  }, [h, seed, leaf]);
  const sway = Math.sin(t * 1.3 + seed) * 0.012;
  return (
    <group position={B(at[0], at[1], 0)} rotation={[sway, 0, sway * 0.6]} userData={{ robo: { kind: "solid", name: "cây" } }}>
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
