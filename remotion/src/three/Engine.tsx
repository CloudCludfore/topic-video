// Bộ chạy shot three.js: MỘT ThreeCanvas cho cả video, chọn shot theo khung, camera theo shot (quy ước Blender),
// mỗi shot bọc error boundary (shot lỗi → nền đỏ + log "!!! FAILED sNN", các shot khác vẫn render).
import { ThreeCanvas } from "@remotion/three";
import { useFrame, useThree } from "@react-three/fiber";
import { Component, type ReactNode, useEffect, useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { GTAOPass } from "three/examples/jsm/postprocessing/GTAOPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { B, R, lerp, smooth } from "./lib/kit";
import { seenInMirror } from "./lib/film";
import type { Cam, Shot } from "./lib/shot";
import { camPose, isCine, toThree } from "./lib/cine/camera";

const add3 = (a: [number, number, number], b: [number, number, number]): [number, number, number] => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];

export type NamedShot = Shot & { id: string };

const ease = (u: number) => lerp(u, smooth(u), 0.6);

/** fov dọc khớp Blender (sensor 36 mm, fit AUTO) — đã đo trên cả khung dọc lẫn ngang: 2·atan(18·H/W / lens). */
export const fovFor = (lens: number, w: number, h: number) => (2 * Math.atan((18 * h) / w / lens) * 180) / Math.PI;

const CameraRig = ({ cam, u, t, jitter }: { cam: Cam; u: number; t: number; jitter: [number, number, number] }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const { width, height } = useVideoConfig();
  useLayoutEffect(() => {
    // DOF (chỉ look "cine" đọc): điểm lấy nét (three) + độ mở; thiếu focus → null, hậu kỳ giữ nguyên như cũ
    const fp = typeof cam.focus === "function" ? cam.focus(t) : cam.focus;
    camera.userData.roboDof = fp ? { p: toThree(fp), aperture: cam.aperture ?? 0.8 } : null;
    if (cam.path || isCine(cam)) {
      // trường mới (path / ease / lens1 / roll / handheld / follow): tính trong lib/cine/camera.ts
      const c = camPose(cam, u, t);
      const p = toThree(add3(c.p, c.shake.off));
      const g = toThree(c.g);
      camera.position.set(p[0] + jitter[0], p[1] + jitter[1], p[2] + jitter[2]);
      camera.fov = fovFor(c.lens, width, height);
      camera.near = 0.05;
      camera.far = 150;
      camera.up.set(0, 1, 0);
      camera.lookAt(g[0], g[1], g[2]);
      camera.userData.roboLook = g; // renderer "film": khoảng nét khi trong khung không có người
      camera.rotateY(c.shake.yaw);
      camera.rotateX(c.shake.pitch);
      camera.rotateZ(R(c.roll) + c.shake.roll);
      camera.updateProjectionMatrix();
      return;
    }
    const e = ease(u);
    let p: [number, number, number];
    if (cam.orbit) {
      const o = cam.orbit;
      const a = R(lerp(o.a0, o.a1, e));
      p = B(o.c[0] + Math.sin(a) * o.r, o.c[1] - Math.cos(a) * o.r, lerp(o.z0, o.z1, e));
    } else {
      p = B(lerp(cam.p0[0], cam.p1[0], e), lerp(cam.p0[1], cam.p1[1], e), lerp(cam.p0[2], cam.p1[2], e));
    }
    const g = B(lerp(cam.g0[0], cam.g1[0], e), lerp(cam.g0[1], cam.g1[1], e), lerp(cam.g0[2], cam.g1[2], e));
    camera.position.set(p[0] + jitter[0], p[1] + jitter[1], p[2] + jitter[2]);
    camera.fov = fovFor(cam.lens ?? 35, width, height);
    camera.near = 0.05;
    camera.far = 150;
    camera.lookAt(g[0], g[1], g[2]);
    camera.userData.roboLook = g;
    camera.updateProjectionMatrix();
  }, [cam, u, t, jitter, camera, width, height]);
  return null;
};

// Lỗi đã được ShotBoundary bắt vẫn bị reconciler của R3F báo ra window (reportError) → Remotion coi là lỗi trang và
// dừng render. Đánh dấu lỗi đã bắt rồi chặn sự kiện "error" của chính lỗi đó (đăng ký ở pha capture).
const CAUGHT = "__roboShotCaught";
const mark = (e: unknown) => {
  if (e && typeof e === "object") (e as Record<string, unknown>)[CAUGHT] = true;
};
if (typeof window !== "undefined") {
  window.addEventListener(
    "error",
    (ev) => {
      if (ev.error && typeof ev.error === "object" && (ev.error as Record<string, unknown>)[CAUGHT]) {
        ev.preventDefault();
        ev.stopImmediatePropagation();
      }
    },
    true,
  );
}

const logged = new Set<string>();
const report = (id: string, e: unknown) => {
  if (logged.has(id)) return; // mỗi tab chỉ log một lần cho mỗi shot
  logged.add(id);
  console.error(`!!! FAILED ${id}: ${errText(e)}`);
};
const errText = (e: unknown) => (e instanceof Error ? `${e.message}\n${e.stack ?? ""}` : String(e));
const Failed = () => (
  <>
    <color attach="background" args={["#b00020"]} />
    <ambientLight intensity={1} />
  </>
);

class ShotBoundary extends Component<{ id: string; children: ReactNode }, { err: string | null }> {
  state = { err: null as string | null };
  static getDerivedStateFromError(e: unknown) {
    mark(e);
    return { err: errText(e) };
  }
  componentDidCatch(e: unknown) {
    report(this.props.id, e);
  }
  render() {
    return this.state.err ? <Failed /> : this.props.children;
  }
}

/** Gọi render(t) của shot; lỗi ngay trong hàm render của shot → bắt tại chỗ (không qua reconciler). */
const ShotBody = ({ shot, t }: { shot: NamedShot; t: number }) => {
  try {
    return <>{shot.render(t)}</>;
  } catch (e) {
    report(shot.id, e);
    return <Failed />;
  }
};

// ---------- chất lượng hình: ánh sáng môi trường + bóng mềm + AO (GTAO) ----------
// ROBO_LOOK=flat (env của bundle) tắt hết để so sánh. Khử răng cưa: render target MSAA 4 mẫu.
const LOOK = { env: 0.32, shadowRadius: 5, ao: true };

// Qua composer, OutputPass tone-map (ACES) TẤT CẢ — kể cả vật toneMapped=false (chữ, biển, đồ phát sáng) và màu nền,
// vốn trước đây không bị tone-map. Bù lại: các thứ đó xuất màu "nghịch đảo ACES" để sau OutputPass ra đúng màu cũ.
const ACES_IN = new THREE.Matrix3().set(0.59719, 0.35458, 0.04823, 0.076, 0.90834, 0.01566, 0.0284, 0.13383, 0.83777);
const ACES_OUT = new THREE.Matrix3().set(1.60475, -0.53108, -0.07367, -0.10208, 1.10813, -0.00605, -0.00327, -0.07276, 1.07602);
const glslMat = (m: THREE.Matrix3) => `mat3(${m.elements.map((x) => x.toFixed(6)).join(", ")})`; // elements: cột trước, như GLSL
const INV_GLSL = (exposure: number) => `
vec3 roboInvAces(vec3 c) {
  vec3 y = clamp(inverse(${glslMat(ACES_OUT)}) * clamp(c, 0.0, 1.0), 0.0, 1.0);
  vec3 a = 1.0 - 0.983729 * y;
  vec3 b = 0.0245786 - 0.432951 * y;
  vec3 k = -0.000090537 - 0.238081 * y;
  vec3 v = (-b + sqrt(max(b * b - 4.0 * a * k, 0.0))) / (2.0 * a);
  return max(inverse(${glslMat(ACES_IN)}) * v, 0.0) * 0.6 / ${exposure.toFixed(4)};
}
`;
const invAcesColor = (c: THREE.Color, exposure: number) => {
  const outInv = ACES_OUT.clone().invert();
  const inInv = ACES_IN.clone().invert();
  const y = new THREE.Vector3(Math.min(1, c.r), Math.min(1, c.g), Math.min(1, c.b)).applyMatrix3(outInv);
  const solve = (yy: number) => {
    yy = Math.min(1, Math.max(0, yy));
    const a = 1 - 0.983729 * yy, b = 0.0245786 - 0.432951 * yy, k = -0.000090537 - 0.238081 * yy;
    return (-b + Math.sqrt(Math.max(b * b - 4 * a * k, 0))) / (2 * a);
  };
  const x = new THREE.Vector3(solve(y.x), solve(y.y), solve(y.z)).applyMatrix3(inInv).multiplyScalar(0.6 / exposure);
  return new THREE.Color(Math.max(0, x.x), Math.max(0, x.y), Math.max(0, x.z));
};
const patchUntoned = (m: THREE.Material, exposure: number) => {
  if (m.toneMapped !== false || m.userData.roboInv) return;
  m.userData.roboInv = true;
  const prev = m.onBeforeCompile;
  m.onBeforeCompile = (sh, r) => {
    prev?.call(m, sh, r);
    sh.fragmentShader = sh.fragmentShader
      .replace("void main()", `${INV_GLSL(exposure)}\nvoid main()`)
      .replace(/}\s*$/, "  gl_FragColor.rgb = roboInvAces(gl_FragColor.rgb);\n}");
  };
  const key = m.customProgramCacheKey.bind(m);
  m.customProgramCacheKey = () => `${key()}|roboInv`;
  m.needsUpdate = true;
};
const Quality = () => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  useEffect(() => {
    const pm = new THREE.PMREMGenerator(gl);
    const env = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = env;
    scene.environmentIntensity = LOOK.env;
    return () => {
      scene.environment = null;
      env.dispose();
      pm.dispose();
    };
  }, [gl, scene]);
  const composer = useMemo(() => {
    const dpr = gl.getPixelRatio();
    const rt = new THREE.WebGLRenderTarget(size.width * dpr, size.height * dpr, { type: THREE.HalfFloatType, samples: 4 });
    const c = new EffectComposer(gl, rt);
    c.setPixelRatio(dpr);
    c.setSize(size.width, size.height);
    c.addPass(new RenderPass(scene, camera));
    if (LOOK.ao) {
      const ao = new GTAOPass(scene, camera, size.width * dpr, size.height * dpr);
      ao.updateGtaoMaterial({ radius: 2.2, distanceExponent: 1.2, thickness: 2.0, scale: 1.3, samples: 16 });
      ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16 });
      ao.blendIntensity = 1.0;
      c.addPass(ao);
    }
    c.addPass(new OutputPass());
    return c;
  }, [gl, scene, camera, size.width, size.height]);
  useEffect(() => () => composer.dispose(), [composer]);
  useFrame(() => {
    const exposure = gl.toneMappingExposure;
    scene.traverse((o) => {
      const mat = (o as THREE.Mesh).material;
      if (mat) for (const m of Array.isArray(mat) ? mat : [mat]) patchUntoned(m, exposure);
      const l = o as THREE.DirectionalLight;
      if (l.isLight && l.castShadow && l.shadow && l.shadow.radius < LOOK.shadowRadius) {
        l.shadow.radius = LOOK.shadowRadius;
        l.shadow.blurSamples = 12;
      }
    });
    const bg = scene.background;
    if (bg instanceof THREE.Color) scene.background = invAcesColor(bg, exposure);
    composer.render();
    scene.background = bg;
  }, 1);
  return null;
};

// ---------- kiểm chồng hình (chỉ khi render thử: inputProps.check) ----------
// Người = trụ đứng (bán kính thân), đồ vật rắn (userData.robo.kind "solid") = hộp bao. In "ROBO_CHECK sNN t=…: …"
// cho renderer gom lại. Toạ độ in ra theo Blender (x, y).
/** Phần khung (0–1) chỉ có trần trơn / sàn trơn: lưới 12 × 20 tia, tia nào tới trần hay sàn của bối cảnh nướng sẵn mà không gặp người, đồ vật. */
const bare = (scene: THREE.Scene, camera: THREE.Camera): [number, number] | null => {
  const film = (window as unknown as { __roboFilm?: { sets: Record<string, { bounds: [number[], number[]]; unit: number }> } }).__roboFilm;
  let set = "";
  scene.traverse((o) => void (set ||= o.userData?.filmSet ?? ""));
  const c = film?.sets[set];
  if (!c) return null;
  const [lo, hi] = c.bounds.map((b) => new THREE.Vector3(b[0] * c.unit, b[2] * c.unit, -b[1] * c.unit));
  const room = { x: [lo.x, hi.x], y: [lo.y, hi.y], z: [hi.z, lo.z] };
  const rc = new THREE.Raycaster();
  const N = [12, 20];
  let tran = 0, san = 0;
  for (let i = 0; i < N[0]; i++)
    for (let j = 0; j < N[1]; j++) {
      rc.setFromCamera(new THREE.Vector2(((i + 0.5) / N[0]) * 2 - 1, ((j + 0.5) / N[1]) * 2 - 1), camera);
      const { origin: o, direction: d } = rc.ray;
      const to = (k: "x" | "y" | "z") => (d[k] === 0 ? Infinity : (room[k][d[k] > 0 ? 1 : 0] - o[k]) / d[k]);
      const flat = to("y");
      if (flat <= 0 || flat > Math.min(to("x"), to("z"))) continue; // tia gặp tường hoặc ra cửa
      rc.near = 0.01;
      rc.far = flat - 0.06;
      if (rc.intersectObjects(scene.children, true).some(opaqueHit)) continue;
      if (d.y > 0) tran++;
      else san++;
    }
  return [tran / (N[0] * N[1]), san / (N[0] * N[1])];
};
type ActorBox = { name: string; sit: boolean; x: number; z: number; y0: number; y1: number; r: number };
const fmt = (n: number) => n.toFixed(2);
const Checker = ({ id, t, wide }: { id: string; t: number; wide?: boolean }) => {
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  useLayoutEffect(() => {
    scene.updateMatrixWorld(true);
    const actors: ActorBox[] = [];
    const solids: { name: string; boxes: THREE.Box3[]; box: THREE.Box3 }[] = [];
    scene.traverse((o) => {
      const r = o.userData?.robo;
      if (!r) return;
      if (r.kind === "actor") {
        const p = new THREE.Vector3();
        const sc = new THREE.Vector3();
        o.getWorldPosition(p);
        o.getWorldScale(sc);
        const s = sc.y;
        const y0 = p.y + (r.lift ?? 0) * s;
        actors.push({ name: r.name, sit: !!r.sit, x: p.x, z: p.z, y0, y1: y0 + 5.3 * s, r: 0.8 * s });
      } else if (r.kind === "solid") {
        // từng khối của đồ vật (đệm, tựa, chân bàn…), không phải một hộp bao cả cái: đứng trên đệm sofa không bị báo
        const boxes: THREE.Box3[] = [];
        o.traverse((m) => {
          if ((m as THREE.Mesh).isMesh) {
            const b = new THREE.Box3().setFromObject(m, true);
            if (!b.isEmpty()) boxes.push(b);
          }
        });
        const box = new THREE.Box3().setFromObject(o);
        if (boxes.length) solids.push({ name: r.name, boxes, box });
      }
    });
    const out: string[] = [];
    const at = (a: ActorBox) => `(${fmt(a.x)}, ${fmt(-a.z)})`;
    for (let i = 0; i < actors.length; i++) {
      for (let j = i + 1; j < actors.length; j++) {
        const a = actors[i];
        const b = actors[j];
        if (a.y1 <= b.y0 || b.y1 <= a.y0) continue;
        const d = Math.hypot(a.x - b.x, a.z - b.z);
        const depth = a.r + b.r - d;
        if (depth > 0.12) out.push(`${a.name} ${at(a)} chồng lên ${b.name} ${at(b)} — sâu ${fmt(depth)}, cần cách nhau ≥ ${fmt(a.r + b.r)}`);
      }
      const a = actors[i];
      if (a.sit) continue;
      const body = a.r * 0.6;
      for (const { name, boxes, box } of solids) {
        let depth = 0;
        for (const k of boxes) {
          if (a.y0 >= k.max.y - 0.2 || a.y1 <= k.min.y) continue; // đứng trên khối này / khối ở trên đầu
          const cx = Math.min(Math.max(a.x, k.min.x), k.max.x);
          const cz = Math.min(Math.max(a.z, k.min.z), k.max.z);
          const inside = cx === a.x && cz === a.z;
          depth = Math.max(depth, inside ? body + Math.min(a.x - k.min.x, k.max.x - a.x, a.z - k.min.z, k.max.z - a.z) : body - Math.hypot(a.x - cx, a.z - cz));
        }
        if (depth > 0.2) out.push(`${a.name} ${at(a)} đứng xuyên vào ${name} (hộp x ${fmt(box.min.x)}…${fmt(box.max.x)}, y ${fmt(-box.max.z)}…${fmt(-box.min.z)}) — sâu ${fmt(depth)}`);
      }
    }
    out.push(...pierced(scene));
    const c = camera.position;
    for (const a of actors) {
      if (Math.hypot(c.x - a.x, c.z - a.z) < a.r && c.y > a.y0 && c.y < a.y1) out.push(`camera nằm trong người ${a.name}`);
    }
    for (const { name, boxes } of solids) if (boxes.some((k) => k.containsPoint(c))) out.push(`camera nằm trong ${name}`);
    // khung bị che: bắn lưới 7×7 tia từ camera; nhiều tia trúng vật rất gần camera = vật che kín khung
    const rc = new THREE.Raycaster();
    rc.far = 1.6; // chỉ vật rất gần camera mới tính là che (bỏ qua sớm mọi mesh xa hơn: nhanh hơn nhiều)
    const near: Record<string, number> = {};
    let blocked = 0;
    const N = 7;
    for (let i = 0; i < N; i++) {
      for (let j = 0; j < N; j++) {
        rc.setFromCamera(new THREE.Vector2(-0.9 + (1.8 * i) / (N - 1), -0.9 + (1.8 * j) / (N - 1)), camera);
        const hit = rc.intersectObjects(scene.children, true).find((h) => (h.object as THREE.Mesh).isMesh && h.object.visible);
        if (!hit || hit.distance > 1.6) continue;
        // chỉ tính vật cỡ người / đồ đạc: tường, sàn, bảng lớn (bán kính bao > 2.5) là phông nền, không phải "che"
        const mesh = hit.object as THREE.Mesh;
        if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
        const ws = new THREE.Vector3();
        mesh.getWorldScale(ws);
        if ((mesh.geometry.boundingSphere?.radius ?? 0) * Math.max(ws.x, ws.y, ws.z) > 2.5) continue;
        blocked++;
        let o: THREE.Object3D | null = hit.object;
        let label = "một vật";
        while (o) {
          const r = o.userData?.robo;
          if (r?.name) {
            label = r.kind === "actor" ? `người ${r.name}` : r.name;
            break;
          }
          o = o.parent;
        }
        near[label] = (near[label] ?? 0) + 1;
      }
    }
    if (blocked >= N * N * 0.3) {
      const who = Object.entries(near).sort((x, y) => y[1] - x[1]).map(([k]) => k).slice(0, 2).join(", ");
      out.push(`khung bị che ${Math.round((100 * blocked) / (N * N))}%: ${who} cách camera < 1.6 — lùi / đổi góc camera`);
    }
    for (const m of out) console.log(`ROBO_CHECK ${id} t=${t.toFixed(2)}: ${m}`);
    try {
      const b = bare(scene, camera);
      if (b) console.log(`ROBO_BARE ${id} t=${t.toFixed(2)}: ${b.map((x) => x.toFixed(3)).join(" ")}${wide ? " wide" : ""}`);
      const mat = (a: number, n: number, h: number) => console.log(`ROBO_FACE ${id} t=${t.toFixed(2)}: ${a} ${n} ${h.toFixed(2)}`);
      for (const m of framing(scene, camera, t, mat)) console.log(`ROBO_FRAME ${id} t=${t.toFixed(2)}: ${m}`);
    } catch {
      // kiểm bố cục chỉ là gợi ý: lỗi ở đây không được làm hỏng render thử
    }
  });
  return null;
};

// ---------- người ngồi bị đồ đạc đâm xuyên, tay chân lòi khỏi áo khoác/khăn choàng ----------
// Tính trong hệ của nhân vật (hông y=2, vai ±1.5 y=3.95, cổ y=4; xem lib/Roblox.tsx) bằng tia bắn vào hình thật.
const segHits = (rc: THREE.Raycaster, a: THREE.Vector3, b: THREE.Vector3, m: THREE.Object3D[]) => {
  const d = b.clone().sub(a);
  rc.near = 0;
  rc.far = d.length();
  rc.set(a, d.normalize());
  return rc.intersectObjects(m, false).filter((h) => (h.object as THREE.Mesh).isMesh);
};
const twoSided = <T,>(m: THREE.Mesh, f: () => T): T => {
  // vải một mặt vẫn phải trúng tia từ cả hai phía
  const mats = (Array.isArray(m.material) ? m.material : [m.material]).filter(Boolean);
  const old = mats.map((x) => x.side);
  mats.forEach((x) => (x.side = THREE.DoubleSide));
  try {
    return f();
  } finally {
    mats.forEach((x, i) => (x.side = old[i]));
  }
};
function pierced(scene: THREE.Scene): string[] {
  const out: string[] = [];
  const rc = new THREE.Raycaster();
  const actors: THREE.Object3D[] = [];
  const solids: { name: string; meshes: THREE.Mesh[] }[] = [];
  const loose: THREE.Mesh[] = []; // đạo cụ, quần áo tự dựng: không thuộc thân nhân vật, không phải đồ đạc
  const walk = (o: THREE.Object3D, inActor: boolean, solid: { name: string; meshes: THREE.Mesh[] } | null) => {
    if (!o.visible) return;
    const r = o.userData?.robo;
    if (r?.kind === "actor") actors.push(o), (inActor = true);
    if (r?.kind === "solid") solids.push((solid = { name: r.name, meshes: [] }));
    const m = o as THREE.Mesh;
    if (m.isMesh && m.geometry?.attributes?.position && !(m as unknown as THREE.InstancedMesh).isInstancedMesh) {
      if (solid) solid.meshes.push(m);
      else if (!inActor) loose.push(m);
    }
    for (const c of o.children) walk(c, inActor, solid);
  };
  walk(scene, false, null);
  for (const A of actors) {
    const r = A.userData.robo;
    const root = A.children[0] ?? A; // nhóm nâng/nhún
    const at = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z).applyMatrix4(root.matrixWorld);
    // người ngồi: đường ngang qua ngực, lùi vào trong thân, không được chạm món đồ nào
    if (r.sit) {
      for (const s of solids) {
        let n = 0;
        for (const y of [2.6, 3.0, 3.4])
          for (const z of [-0.12, 0.1, 0.3]) {
            const L = segHits(rc, at(-0.8, y, z), at(0.8, y, z), s.meshes).length;
            const D = Math.abs(z - 0.1) < 0.01 ? 0 : segHits(rc, at(z * 2, y, -0.25), at(z * 2, y, 0.4), s.meshes).length;
            if (L || D) n++;
          }
        if (n >= 3) out.push(`${r.name} đang ngồi mà ${s.name} đâm xuyên qua người → ghế và người phải cùng hướng: đồ cử động thì truyền cùng một góc cho cả hai (<FilmSet move={{ … rotz: deg }} /> và rotz={deg}); đồ cố định thì người giữ đúng rotz của chỗ ngồi`);
      }
    }
    // khối bọc quanh thân (áo choàng, khăn, chăn quấn…) = từ giữa ngực bắn ra 8 hướng ngang, ≥ 5 hướng trúng cùng một khối
    const mid = at(0, 3, 0);
    const wrap = loose.filter((m) => {
      if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere();
      const sc = new THREE.Vector3().setFromMatrixScale(m.matrixWorld);
      const rad = (m.geometry.boundingSphere?.radius ?? 0) * Math.max(sc.x, sc.y, sc.z);
      const S = new THREE.Vector3().setFromMatrixScale(root.matrixWorld).y;
      if (rad > 6 * S || rad < 0.8 * S) return false; // tường, sàn / phụ kiện nhỏ
      return twoSided(m, () => Array.from({ length: 8 }, (_, i) => (i * Math.PI) / 4).filter((a) => segHits(rc, mid, at(3.2 * Math.sin(a), 3, 3.2 * Math.cos(a)), [m]).length % 2 === 1).length) >= 5;
    });
    if (!wrap.length) continue;
    // chi = 4 cạnh + trục giữa của khối tay/chân (cạnh lùi vào 0.06); đoạn từ gốc chi tới ngón mà cắt mặt vải = lòi ra ngoài
    const limbs = root.children.flatMap((g) => [g, ...g.children.flatMap((x) => [x, ...x.children])]).filter((g) => {
      const [x, y] = [Math.abs(g.position.x), g.position.y];
      return (x === 1.5 && y === 3.95) || (x === 0.5 && y === 2);
    });
    for (const m of wrap) {
      const bad: string[] = [];
      for (const g of limbs) {
        const arm = g.position.y > 3;
        const e = 0.43;
        const n = [[0, 0], [e, e], [-e, e], [e, -e], [-e, -e]].filter(([x, z]) =>
          twoSided(m, () => segHits(rc, new THREE.Vector3(x * 0.6, -0.4, z * 0.6).applyMatrix4(g.matrixWorld), new THREE.Vector3(x, -1.92, z).applyMatrix4(g.matrixWorld), [m]).length % 2 === 1)).length;
        if (n >= 2) bad.push(`${arm ? "tay" : "chân"} ${g.position.x > 0 ? "trái" : "phải"}`);
      }
      if (bad.length) out.push(`${r.name}: ${bad.join(", ")} lòi xuyên qua lớp vải/khối đang quấn quanh người → khăn choàng khi ngồi: dùng acc={{ barberCape: {} }} của Actor; áo/khăn tự dựng: đổi tư thế tay chân cho nằm trong, hoặc nới khối ra`);
    }
  }
  return out;
}

// ---------- kiểm bố cục khung (render thử): đầu bị cắt, người bị che, hai người chồng nhau trên màn hình, cỡ, mép ----------
// Tính trong không gian màn hình (NDC −1…1) từ hộp đầu thật (mesh dưới khớp cổ, group đặt ở (0,4,0) của mọi loại Actor)
// và hộp thân (trục đứng chân → đỉnh đầu, rộng ±1·scale theo trục phải camera). Che khuất: bắn tia camera → điểm mẫu
// trên đầu + thân; trúng người khác / đồ vật trước khi tới điểm = bị che. In "ROBO_FRAME sNN t=…: <vấn đề> → <cách sửa>".
type Fig = {
  name: string; obj: THREE.Object3D; s: number; sit: boolean; talk: boolean; x: number; z: number; y0: number; top: number; head: THREE.Box3;
  body: Rect; headR: Rect; camD: number;
  fwd: THREE.Vector3; // hướng mặt trong thế giới
};
type Rect = { x0: number; x1: number; y0: number; y1: number };
const clipR = (r: Rect): Rect => ({ x0: Math.max(-1, r.x0), x1: Math.min(1, r.x1), y0: Math.max(-1, r.y0), y1: Math.min(1, r.y1) });
const areaR = (r: Rect) => Math.max(0, r.x1 - r.x0) * Math.max(0, r.y1 - r.y0);
const shownIn = (o: THREE.Object3D | null) => {
  for (; o; o = o.parent) if (!o.visible) return false;
  return true;
};
const pct = (x: number) => `${Math.round(x * 100)}%`;
const opaqueHit = (h: THREE.Intersection) => {
  const m = h.object as THREE.Mesh;
  if (!m.isMesh || !m.visible) return false;
  const mats = Array.isArray(m.material) ? m.material : [m.material];
  return mats.some((x) => x && x.visible !== false && !(x.transparent && x.opacity < 0.5));
};
const ownerOf = (o: THREE.Object3D | null) => {
  for (; o; o = o.parent) if (o.userData?.robo?.name) return o;
  return null;
};
// Mở đầu video: trong HOOK_SEC giây đầu người xem phải thấy ngay sự kiện chính → nhân vật chính đủ lớn.
const HOOK_SEC = 3;
const HOOK_MIN_H = 0.25; // nửa chiều cao khung (NDC) — tức nhân vật chính cao ≥ 25 % khung
/** mat: nhận số người thấy được mặt (thấy thẳng hoặc trong gương), số người trong khung, người lớn nhất cao mấy phần khung; chỉ trong bối cảnh nướng sẵn. */
function framing(scene: THREE.Scene, camera: THREE.Camera, t = 99, mat?: (thay: number, nguoi: number, cao: number) => void): string[] {
  camera.updateMatrixWorld();
  const cam = camera as THREE.PerspectiveCamera;
  const cp = new THREE.Vector3().setFromMatrixPosition(camera.matrixWorld);
  const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0).normalize();
  const inFront = (v: THREE.Vector3) => v.clone().applyMatrix4(camera.matrixWorldInverse).z < -(cam.near ?? 0.05);
  const rectOf = (pts: THREE.Vector3[]): Rect | null => {
    if (!pts.every(inFront)) return null;
    const r = { x0: Infinity, x1: -Infinity, y0: Infinity, y1: -Infinity };
    for (const v of pts) {
      const n = v.clone().project(camera);
      r.x0 = Math.min(r.x0, n.x); r.x1 = Math.max(r.x1, n.x); r.y0 = Math.min(r.y0, n.y); r.y1 = Math.max(r.y1, n.y);
    }
    return r;
  };
  const figs: Fig[] = [];
  scene.traverse((o) => {
    const r = o.userData?.robo;
    if (r?.kind !== "actor" || !shownIn(o)) return;
    const p = new THREE.Vector3();
    const sc = new THREE.Vector3();
    o.getWorldPosition(p);
    o.getWorldScale(sc);
    const s = sc.y;
    const y0 = p.y + (r.lift ?? 0) * s;
    let neck: THREE.Object3D | null = null;
    o.traverse((c) => {
      if (!neck && c !== o && c.position.x === 0 && c.position.y === 4 && c.position.z === 0) neck = c;
    });
    const head = new THREE.Box3();
    if (neck) {
      const nk = new THREE.Vector3();
      (neck as THREE.Object3D).getWorldPosition(nk);
      (neck as THREE.Object3D).traverse((m) => {
        if (!(m as THREE.Mesh).isMesh || !m.visible) return;
        const b = new THREE.Box3().setFromObject(m);
        if (b.isEmpty()) return;
        const c = b.getCenter(new THREE.Vector3());
        // bỏ tóc dài / áo choàng thả xuống dưới cổ: chỉ lấy khối quanh đầu
        if (c.y < nk.y - 0.1 * s || Math.hypot(c.x - nk.x, c.z - nk.z) > 1.0 * s) return;
        const sz = b.getSize(new THREE.Vector3());
        if (Math.max(sz.x, sz.y, sz.z) > 2.0 * s) return;
        // cắt hộp vào khối quanh đầu (tóc dài, nơ, mũ to không kéo hộp ra xa)
        b.min.max(new THREE.Vector3(nk.x - 1.0 * s, nk.y - 0.2 * s, nk.z - 1.0 * s));
        b.max.min(new THREE.Vector3(nk.x + 1.0 * s, nk.y + 2.4 * s, nk.z + 1.0 * s));
        if (!b.isEmpty()) head.union(b);
      });
    }
    if (head.isEmpty()) head.set(new THREE.Vector3(p.x - 0.7 * s, y0 + 4.1 * s, p.z - 0.7 * s), new THREE.Vector3(p.x + 0.7 * s, y0 + 5.5 * s, p.z + 0.7 * s));
    const top = head.max.y;
    // thân + hai tay (vai ±1.5, cánh tay rộng ~1): nửa bề ngang ≈ 1.6·scale theo trục phải camera
    const hw = right.clone().multiplyScalar(1.6 * s);
    const foot = new THREE.Vector3(p.x, y0, p.z);
    const crown = new THREE.Vector3(p.x, top, p.z);
    const col = rectOf([foot.clone().add(hw), foot.clone().sub(hw), crown.clone().add(hw), crown.clone().sub(hw)]);
    const hb: THREE.Vector3[] = [];
    for (let i = 0; i < 8; i++) hb.push(new THREE.Vector3(i & 1 ? head.max.x : head.min.x, i & 2 ? head.max.y : head.min.y, i & 4 ? head.max.z : head.min.z));
    const headR = rectOf(hb);
    if (!col || !headR) return; // camera ở giữa / sau người: phần kiểm chồng hình đã báo
    const body: Rect = { x0: Math.min(col.x0, headR.x0), x1: Math.max(col.x1, headR.x1), y0: col.y0, y1: Math.max(col.y1, headR.y1) };
    const fwd = new THREE.Vector3(0, 0, 1).applyQuaternion(((neck ?? o) as THREE.Object3D).getWorldQuaternion(new THREE.Quaternion()));
    figs.push({ name: r.name, fwd, obj: o, s, sit: !!r.sit, talk: !!r.talk, x: p.x, z: p.z, y0, top, head, body, headR, camD: cp.distanceTo(head.getCenter(new THREE.Vector3())) });
  });
  let set = ""; // bối cảnh nướng sẵn (renderer film)
  scene.traverse((o) => void (set ||= o.userData?.filmSet ?? ""));
  const vis = figs.filter((f) => areaR(clipR(f.body)) > 0);
  if (!vis.length) {
    return figs.length && t < HOOK_SEC
      ? [`mở đầu (${HOOK_SEC} giây đầu): không thấy nhân vật nào trong khung → shot đầu phải cho thấy ngay ai đang làm gì (sự kiện chính), camera hướng vào nhân vật`]
      : [];
  }
  const out: string[] = [];
  const at = (f: Fig) => `[${fmt(f.x)}, ${fmt(-f.z)}]`;
  const hOf = (f: Fig) => (4.9 * f.s).toFixed(1);
  // ---- đầu bị cắt ----
  for (const f of vis) {
    const H = f.headR;
    const headFrac = (H.y1 - H.y0) / 2;
    if (headFrac > 0.35) {
      // cận mặt cố ý: được cắt chút đỉnh tóc, không được cắt vào trán/mắt (> 30 % chiều cao đầu)
      const lost = (Math.max(0, H.y1 - 1) + Math.max(0, -1 - H.y0)) / Math.max(1e-6, H.y1 - H.y0);
      if (lost > 0.3) out.push(`cận mặt ${f.name} cắt mất ${pct(lost)} đầu (quá chặt, mất trán/mắt) → lùi camera một chút hoặc pushInFace(${at(f)}, {h: ${hOf(f)}}) để đầu nằm trọn trong khung`);
      continue;
    }
    const cutTop = H.y1 > 1.0 && H.y0 < 1.0;
    const outTop = H.y0 >= 1.0 && f.body.y0 < 0.9;
    const cutSide = (H.x1 > 1.0 && H.x0 < 1.0) || (H.x0 < -1.0 && H.x1 > -1.0);
    if (cutTop || outTop) {
      const k = H.y1 > 0 ? H.y1 / 0.8 : 1.3;
      const back = Math.max(0.5, f.camD * (k - 1));
      out.push(`đầu ${f.name} ${outTop ? "nằm ngoài" : "bị cắt ở"} mép trên khung (đầu chỉ cao ${pct(headFrac)} khung, không phải cận mặt) → chừa khoảng trên đầu: frame(${at(f)}, ${hOf(f)}, {fill: 0.6}) / pushInFace(${at(f)}, {h: ${hOf(f)}}) nếu muốn cận, hoặc lùi camera ~${back.toFixed(1)} / hạ điểm nhìn g`);
    } else if (cutSide) {
      out.push(`đầu ${f.name} bị cắt ở mép ${H.x1 > 1 ? "phải" : "trái"} khung → đưa vào trong: frame(${at(f)}, ${hOf(f)}, {fill: 0.6, third: ${H.x1 > 1 ? 1 : -1}}) hoặc frameGroup([...các người]) nếu nhiều người`);
    }
  }
  // ---- bị che (điểm mẫu đầu + thân) ----
  const rc = new THREE.Raycaster();
  let thay = 0;
  const soi = new Set<Fig>(); // thấy mặt trong gương: đầu thật ở mép khung hay khuất sau người khác đều không sao
  for (const f of vis) {
    const hc = f.head.getCenter(new THREE.Vector3());
    const hh = f.head.max.y - f.head.min.y;
    const side = right.clone().multiplyScalar(0.6 * f.s);
    // đầu: 5 điểm (giữa, trên, trái, phải, dưới); thân: lưới 3 cột × 4 hàng từ đùi lên vai (ngồi: bỏ hàng đùi)
    const pts: [THREE.Vector3, boolean][] = [
      [hc, true], [hc.clone().setY(hc.y + hh * 0.25), true], [hc.clone().setY(hc.y - hh * 0.25), true],
      [hc.clone().add(side.clone().multiplyScalar(0.7)), true], [hc.clone().sub(side.clone().multiplyScalar(0.7)), true],
    ];
    for (const yk of f.sit ? [2.6, 3.2, 3.7] : [1.4, 2.3, 3.0, 3.7])
      for (const xk of [-1, 0, 1]) pts.push([new THREE.Vector3(f.x, f.y0 + yk * f.s, f.z).add(side.clone().multiplyScalar(xk)), false]);
    let n = 0;
    let hidden = 0;
    let headHidden = 0;
    const by: Record<string, number> = {};
    for (const [v, isHead] of pts) {
      if (!inFront(v)) continue;
      const nd = v.clone().project(camera);
      if (Math.abs(nd.x) > 1 || Math.abs(nd.y) > 1) continue;
      n++;
      const dir = v.clone().sub(cp);
      const dist = dir.length();
      rc.set(cp, dir.normalize());
      rc.near = 0;
      rc.far = Math.max(0, dist - 0.05);
      const hit = rc.intersectObjects(scene.children, true).find(opaqueHit);
      if (!hit) continue;
      const own = ownerOf(hit.object);
      if (own === f.obj) continue; // tay / tóc của chính mình
      hidden++;
      if (isHead) headHidden++;
      const r = own?.userData?.robo;
      const label = r ? (r.kind === "actor" ? `người ${r.name}` : r.name) : "vật không tên (tường/đồ đạc)";
      by[label] = (by[label] ?? 0) + 1;
    }
    const huong = f.fwd.dot(cp.clone().sub(hc).normalize()), trongKhung = Math.abs(f.headR.x0 + f.headR.x1) < 2 && Math.abs(f.headR.y0 + f.headR.y1) < 2;
    if (trongKhung && huong > 0.12 && headHidden < 3) thay++;
    // mặt thấy trong gương của bối cảnh: tính là thấy rõ (máy quay sau lưng người đang soi gương)
    else if (set) {
      const bl = (v: THREE.Vector3): [number, number, number] => [v.x, -v.z, v.y];
      const face = bl(hc);
      const blocked = (a: [number, number, number], b: [number, number, number]) => {
        const p = B(...a), d = new THREE.Vector3(...B(...b)).sub(new THREE.Vector3(...p));
        if (b !== face) {
          const n = new THREE.Vector3(...B(...b)).project(camera); // ảnh phải nằm trong khung
          if (Math.abs(n.x) > 0.95 || Math.abs(n.y) > 0.95) return true;
        }
        rc.set(new THREE.Vector3(...p), d.clone().normalize());
        rc.near = b === face ? 0.4 : 0.02; // khung gương nhô ra trước mặt kính vài cm: không tính là chắn
        rc.far = d.length() - 0.4;
        return rc.intersectObjects(scene.children, true).some((h) => opaqueHit(h) && (b !== face || ownerOf(h.object) !== f.obj)); // đầu mình chắn máy quay thì vẫn là chắn
      };
      if (seenInMirror(set, bl(cp), face, bl(f.fwd), blocked)) {
        thay++;
        soi.add(f);
        continue;
      }
    }
    // người đang nói: ngưỡng chặt hơn — người xem phải thấy mặt người đang nói
    if (n >= 3 && (hidden / n > (f.talk ? 0.2 : 0.4) || headHidden >= (f.talk ? 2 : 3))) {
      const who = Object.entries(by).sort((a, b) => b[1] - a[1])[0][0];
      const isActor = who.startsWith("người ");
      const fix = isActor
        ? `cho hai người đứng cạnh nhau theo bề ngang khung: frameGroup([${at(f)}, …]) / twoShot(A, B) tự chọn góc không chồng; hoặc dời ${who.slice(6)} sang bên ≥ 2`
        : `nâng camera (camZ) / đổi góc from, hoặc dời ${who} khỏi đường nhìn tới mặt`;
      out.push(`${f.name}${f.talk ? " (đang nói)" : ""} chỉ thấy ${pct(1 - hidden / n)} (bị ${who} che${headHidden ? ", che cả mặt" : ""}) → ${fix}`);
    }
  }
  for (const f of soi) for (let i = out.length - 1; i >= 0; i--) if (out[i].startsWith(`đầu ${f.name} `) || out[i].startsWith(`cận mặt ${f.name} `)) out.splice(i, 1);
  // ---- hai người chồng nhau trên màn hình ----
  for (let i = 0; i < vis.length; i++) {
    for (let j = i + 1; j < vis.length; j++) {
      const a = clipR(vis[i].body);
      const b = clipR(vis[j].body);
      const inter = areaR({ x0: Math.max(a.x0, b.x0), x1: Math.min(a.x1, b.x1), y0: Math.max(a.y0, b.y0), y1: Math.min(a.y1, b.y1) });
      const k = inter / Math.max(1e-6, Math.min(areaR(a), areaR(b)));
      // khung dọc trong phòng thật: hai người đứng lệch lớp trước–sau là bố cục đúng, miễn thấy đủ mặt (đã kiểm ở trên)
      if (k > (set ? 0.6 : 0.3) && !soi.has(vis[i]) && !soi.has(vis[j])) {
        const [fr, bk] = vis[i].camD < vis[j].camD ? [vis[i], vis[j]] : [vis[j], vis[i]];
        out.push(`${fr.name} (trước) và ${bk.name} (sau) chồng nhau ${pct(k)} trên màn hình → frameGroup([${at(fr)}, ${at(bk)}]) / twoShot(${at(fr)}, ${at(bk)}) cho hai người cạnh nhau, hoặc dời một người sang ngang khung ≥ ${(2.2 * Math.max(fr.s, bk.s)).toFixed(1)}`);
      }
    }
  }
  // ---- cỡ nhân vật chính (người chiếm khung cao nhất) ----
  const main = [...vis].sort((a, b) => clipR(b.body).y1 - clipR(b.body).y0 - (clipR(a.body).y1 - clipR(a.body).y0))[0];
  const mh = (main.body.y1 - main.body.y0) / 2;
  const full = main.body.y0 >= -1 && main.body.y1 <= 1;
  if (set) mat?.(thay, vis.length, mh);
  if (t < HOOK_SEC && mh < HOOK_MIN_H)
    out.push(`mở đầu (${HOOK_SEC} giây đầu): nhân vật chính ${main.name} chỉ cao ${pct(mh)} khung, người xem chưa thấy rõ sự kiện → cảnh đầu là trung cảnh/cận: frame(${at(main)}, ${hOf(main)}, {fill: 0.6}) / frameGroup([...]) với người đang làm sự kiện chính, không mở bằng toàn cảnh xa`);
  else if (mh < 0.12)
    out.push(`nhân vật chính ${main.name} chỉ cao ${pct(mh)} khung (quá nhỏ) → tiến lại: frame(${at(main)}, ${hOf(main)}, {fill: 0.6}) / dollyIn(${at(main)}, {h: ${hOf(main)}}), nhiều người: frameGroup([...])`);
  else if (full && mh > 0.95)
    out.push(`${main.name} cao ${pct(mh)} khung, chân và đầu sát mép → lùi: frame(${at(main)}, ${hOf(main)}, {fill: 0.75}), hoặc cắt hẳn thành trung cảnh/cận: pushInFace(${at(main)}, {h: ${hOf(main)}})`);
  // ---- người nằm sát mép trái/phải ----
  for (const f of vis) {
    const cx = (f.body.x0 + f.body.x1) / 2;
    if (Math.abs(cx) > 0.84 && Math.abs(cx) < 1.2 && !soi.has(f))
      out.push(`${f.name} nằm sát mép ${cx > 0 ? "phải" : "trái"} (tâm ở ${pct((cx + 1) / 2)} bề ngang) → đưa về đường 1/3: frame(${at(f)}, ${hOf(f)}, {third: ${cx > 0 ? 1 : -1}}) / frameGroup([...]), hoặc bỏ hẳn khỏi khung`);
  }
  return out;
}

/** dt (chỉ renderer "film"): dịch thời gian vài phần nghìn giây trong lúc mở màn trập, vẫn thuộc shot của khung này. */
export const Scene = ({ shots, check, dt = 0 }: { shots: NamedShot[]; check?: boolean; dt?: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const shot = shots.find((s) => frame / fps < s.b) ?? shots[shots.length - 1];
  if (!shot) return null;
  const t = Math.max(0, frame / fps + dt);
  const u = Math.min(1, Math.max(0, (t - shot.a) / Math.max(1e-3, shot.b - shot.a)));
  let jitter: [number, number, number] = [0, 0, 0];
  try {
    if (shot.shake) jitter = shot.shake(t);
  } catch {
    jitter = [0, 0, 0];
  }
  return (
    <>
      <CameraRig cam={shot.cam} u={u} t={t} jitter={jitter} />
      <ShotBoundary key={shot.id} id={shot.id}>
        <ShotBody shot={shot} t={t} />
      </ShotBoundary>
      {check && <Checker id={shot.id} t={t} wide={shot.wide} />}
    </>
  );
};

export const Engine = ({ shots, check, flat }: { shots: NamedShot[]; check?: boolean; flat?: boolean }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows={{ type: THREE.PCFShadowMap, enabled: true }}
        camera={{ fov: 50, near: 0.05, far: 150, position: [0, 4, 10] }}
        gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05, preserveDrawingBuffer: true }}
      >
        <Scene shots={shots} check={check} />
        {!flat && <Quality />}
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
