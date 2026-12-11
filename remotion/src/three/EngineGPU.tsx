// Bộ chạy shot three.js bản WebGPU (story.json "renderer": "webgpu"). Cùng định dạng shot, cùng camera, error boundary và
// Checker với Engine.tsx (WebGL); khác ở phần hình:
//   - WebGPURenderer (ThreeWebGPUCanvas) — chỉ chạy với Chrome cài trên máy (Chrome rút gọn của Remotion thiếu dxil.dll);
//   - vật liệu nhựa có vi nhám (một node dùng chung: mọi vật liệu chung một shader). Không nâng lên MeshPhysical có
//     clearcoat: shader vật lý đọc sheenColor… thẳng từ vật liệu MeshStandard gốc → render full lỗi "reading 'r'";
//   - hậu kỳ: MSAA 4× → GTAO (bóng tiếp xúc) → bloom chỉ chỗ rất sáng → Neutral tone mapping (giữ độ bão hoà Roblox);
//   - vật toneMapped=false (chữ, biển, màn hình, đèn) và màu nền (scene.background là Color) KHÔNG bị tone-map:
//     chúng ghi 1 vào kênh MRT "untoned", bước cuối trộn màu gốc vào đúng các điểm ảnh đó (thay cho bản vá nghịch đảo
//     ACES của engine WebGL).
// Ý tưởng hình theo bộ skill scottstts (lighting-and-gi, screen-space-ambient-occlusion, bloom, exposure-color-grading);
// code tự viết.
import { ThreeWebGPUCanvas } from "@remotion/three/webgpu";
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three/webgpu";
import { diffuseColor, float, materialColor, materialEmissive, materialRoughness, mix, mrt, mx_fractal_noise_float, mx_noise_float, normalView, output, pass, positionLocal, positionWorld, renderOutput, select, toneMapping, uniform, vec3, vec4 } from "three/tsl";
import { ao } from "three/examples/jsm/tsl/display/GTAONode.js";
import { bloom } from "three/examples/jsm/tsl/display/BloomNode.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { AbsoluteFill, useCurrentFrame, useDelayRender, useVideoConfig } from "remotion";
import { Scene, type NamedShot } from "./Engine";
import { GpuContext, type Surface } from "./lib/kit";

/** Tham số hình — chỉnh ở đây, agent không đụng. */
export const GPU_LOOK = {
  exposure: 1.1,
  env: 0.3, // ánh sáng môi trường (RoomEnvironment) — như engine WebGL
  shadowRadius: 4,
  aoRadius: 0.6,
  aoMix: 0.85, // 0 = tắt AO, 1 = AO đủ
  bloom: { strength: 0.06, radius: 0.3, threshold: 1.4 },
};


// ---------- vật liệu thủ tục theo loại bề mặt (userData.surface, xem surface() trong lib/kit.tsx) ----------
// Mỗi loại MỘT bộ node dùng chung (màu lấy từ chính vật liệu: materialColor đã nhân texture) → một shader mỗi loại.
// Ý tưởng theo skill procedural-materials/procedural-fields: nhiễu theo toạ độ thế giới, vân kéo dài theo thớ gỗ,
// độ nhám đổi theo vùng để ánh sáng cửa sổ phản chiếu có sắc độ. Code tự viết.
const pw = positionWorld;
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const nz = (scale: any) => mx_noise_float(pw.mul(scale)); // ~ -1…1
const grainFloor = nz(vec3(0.35, 2, 7));
const grainFurn = nz(vec3(0.6, 9, 9));
const plasterCol = materialColor
  .mul(mx_fractal_noise_float(pw.mul(0.9), 3, 2, 0.5, 1).mul(0.08).add(1))
  .mul(nz(22).mul(0.025).add(1));
type Nodes = { color?: unknown; rough?: unknown; emissive?: unknown };
const SURFACES: Record<Surface, Nodes> = {
  plaster: { color: plasterCol, rough: float(0.9).add(nz(3).mul(0.04)) },
  ceiling: { color: plasterCol, rough: float(0.92), emissive: materialEmissive.mul(0.5) },
  wood: {
    color: materialColor.mul(grainFloor.mul(0.12).add(1)),
    rough: float(0.4).add(nz(vec3(0.12, 1, 0.8)).mul(0.15)).add(grainFloor.mul(0.05)),
  },
  tile: { rough: float(0.22).add(nz(6).mul(0.04)) },
  fabric: { color: materialColor.mul(nz(55).mul(0.07).add(1)).mul(nz(2.5).mul(0.06).add(1)), rough: float(0.93) },
  rug: { color: materialColor.mul(nz(90).mul(0.14).add(1)).mul(nz(1.5).mul(0.07).add(1)), rough: float(0.98) },
  woodgrain: { color: materialColor.mul(grainFurn.mul(0.14).add(1)), rough: float(0.55).add(grainFurn.mul(0.06)) },
  metal: { rough: float(0.35).add(nz(12).mul(0.05)) },
};

// alpha = độ đục của chính điểm ảnh: phần trong suốt của chữ nổi (Label) không được đánh dấu, nếu không sẽ hiện
// thành ô sẫm sau chữ (blend của MRT dùng alpha của từng kênh ra)
const UNTONED = mrt({ untoned: vec4(float(1), float(1), float(1), diffuseColor.a) });
// MỘT node dùng chung cho mọi vật liệu (đọc độ nhám của chính vật liệu đó): node riêng từng vật liệu làm mỗi vật liệu
// một shader → mỗi tab render biên dịch hàng trăm pipeline, render full chậm hẳn
const ROUGH = materialRoughness.add(mx_noise_float(positionLocal.mul(9)).mul(0.05));

/** Sửa vật liệu một lần trước khi WebGPU dựng shader: đánh dấu vật không tone-map, bề mặt theo loại, vi nhám cho nhựa.
 *  Không thay vật liệu (R3F vẫn cập nhật màu/độ trong của chính vật liệu gốc mỗi khung). Đánh dấu bằng WeakSet:
 *  userData có thể là object dùng chung giữa nhiều vật liệu (SURF trong sets.tsx). */
const prepared = new WeakSet<THREE.Material>();
const prepMaterial = (m: THREE.Material) => {
  if (prepared.has(m)) return;
  prepared.add(m);
  const a = m as unknown as Record<string, unknown>;
  const standard = (m as THREE.MeshStandardMaterial).isMeshStandardMaterial && !(m as unknown as { isNodeMaterial?: boolean }).isNodeMaterial;
  if (standard && m.toneMapped !== false) {
    const surf = SURFACES[(m.userData?.surface as Surface) ?? ("" as Surface)];
    a.roughnessNode = surf?.rough ?? ROUGH; // vi nhám: highlight không trơn như nhựa phẳng
    if (surf?.color) a.colorNode = surf.color;
    if (surf?.emissive) a.emissiveNode = surf.emissive;
    m.needsUpdate = true;
  }
  if (m.toneMapped === false) {
    a.mrtNode = UNTONED;
    m.needsUpdate = true;
  }
};

const PostGPU = () => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  const r = gl as unknown as THREE.WebGPURenderer;
  const bgFlag = useMemo(() => uniform(0), []);
  const pipeline = useMemo(() => {
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    r.toneMappingExposure = GPU_LOOK.exposure;
    const sp = pass(scene, camera, { samples: 4 });
    sp.setMRT(mrt({ output, normal: normalView, untoned: float(0) }));
    const col = sp.getTextureNode("output");
    const depth = sp.getTextureNode("depth");
    const aoN = ao(depth, sp.getTextureNode("normal"), camera);
    aoN.radius.value = GPU_LOOK.aoRadius;
    aoN.thickness.value = 1.2;
    aoN.distanceExponent.value = 1.2;
    aoN.scale.value = 1.0;
    const lit = vec4(vec3(col.rgb).mul(mix(float(1), aoN.getTextureNode().r, float(GPU_LOOK.aoMix))), float(1));
    const hdr = lit.add(bloom(lit, GPU_LOOK.bloom.strength, GPU_LOOK.bloom.radius, GPU_LOOK.bloom.threshold));
    const toned = toneMapping(THREE.NeutralToneMapping, float(GPU_LOOK.exposure), hdr.rgb);
    // điểm ảnh nền (không có vật, depth = 1): giữ đúng màu nền khi scene.background là một màu
    const mask = select(depth.r.lessThan(0.999999), sp.getTextureNode("untoned").r, bgFlag);
    const fin = mix(toned, vec3(col.rgb), mask.clamp(0, 1));
    const p = new THREE.RenderPipeline(r);
    p.outputColorTransform = false;
    p.outputNode = renderOutput(vec4(vec3(fin.rgb), float(1)), THREE.NoToneMapping, THREE.SRGBColorSpace);
    return p;
  }, [r, scene, camera, bgFlag]);
  useEffect(() => {
    const pm = new THREE.PMREMGenerator(r);
    const env = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = env;
    scene.environmentIntensity = GPU_LOOK.env;
    return () => {
      scene.environment = null;
      env.dispose();
      pm.dispose();
    };
  }, [r, scene]);
  useEffect(() => () => pipeline.dispose(), [pipeline]);
  useFrame(() => {
    scene.traverse((o) => {
      const mat = (o as THREE.Mesh).material;
      if (mat) for (const m of Array.isArray(mat) ? mat : [mat]) prepMaterial(m);
      const l = o as THREE.DirectionalLight;
      if (l.isLight && l.castShadow && l.shadow && l.shadow.radius < GPU_LOOK.shadowRadius) l.shadow.radius = GPU_LOOK.shadowRadius;
    });
    bgFlag.value = (scene.background as THREE.Color | null)?.isColor ? 1 : 0;
    pipeline.render();
  }, 1);
  return null;
};

// ---------- bắt lỗi GPU theo shot ----------
// Trên WebGPU, shader TSL/WGSL hỏng, lỗi validation của pipeline hay mất thiết bị KHÔNG ném lỗi trong shot: vật chỉ ra
// đen/biến mất. three r187 đưa mọi lỗi đó qua hàm error() của nó (pipeline creation failed + dòng WGSL từ
// getCompilationInfo(), lỗi node TSL, device.onuncapturederror → renderer.onError, device.lost → renderer.onDeviceLost)
// → móc setConsoleFunction, gắn lỗi cho shot đang render (tính từ khung, như Scene), rồi log "!!! FAILED sNN: …"
// như lỗi JS của shot. Lỗi pipeline đến bất đồng bộ (popErrorScope): mỗi khung giữ delayRender tới khi GPU chạy xong
// lệnh của khung đó rồi mới log, để lỗi ra trước khi chụp.
/** Phần GPUDevice cần dùng (dự án không có @webgpu/types). */
type GpuDev = {
  lost: Promise<{ reason?: string; message?: string }>;
  queue: { onSubmittedWorkDone: () => Promise<void> };
};
const gpuErr = { shot: "", buf: new Map<string, string[]>() };
const pushGpuErr = (msg: string) => {
  const id = gpuErr.shot;
  if (!id) return;
  const a = gpuErr.buf.get(id) ?? [];
  const m = msg.length > 900 ? `${msg.slice(0, 900)}…` : msg;
  if (a.length < 8 && !a.includes(m)) a.push(m);
  gpuErr.buf.set(id, a);
};
const flushGpuErr = () => {
  for (const [id, a] of gpuErr.buf) if (a.length) console.error(`!!! FAILED ${id}: lỗi GPU/shader WebGPU (vật dùng shader này ra đen hoặc biến mất):\n${a.join("\n")}`);
  gpuErr.buf.clear();
};
let hooked = false;
const hookThreeConsole = () => {
  if (hooked) return;
  hooked = true;
  const prev = THREE.getConsoleFunction();
  THREE.setConsoleFunction((type, message, ...params) => {
    if (type === "error") {
      const extra = params.filter((x) => typeof x === "string" || typeof x === "number").join(" ");
      pushGpuErr(`${message}${extra ? ` ${extra}` : ""}`);
    }
    if (prev) prev(type, message, ...params);
    else {
      const st = params[0] as { isStackTrace?: boolean; getError?: (m: string) => unknown } | undefined;
      if (type === "error" && st?.isStackTrace && st.getError) console.error(st.getError(message));
      else console[type](message, ...params);
    }
  });
};

const GpuErrors = ({ shots, check }: { shots: NamedShot[]; check?: boolean }) => {
  const gl = useThree((s) => s.gl);
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { delayRender, continueRender } = useDelayRender();
  const t = frame / fps;
  gpuErr.shot = (shots.find((s) => t < s.b) ?? shots[shots.length - 1])?.id ?? "";
  hookThreeConsole();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const device = (gl as any)?.backend?.device as GpuDev | undefined;
  useEffect(() => {
    if (!device) return;
    let live = true;
    device.lost.then((info) => {
      if (live && info.reason !== "destroyed") pushGpuErr(`GPU Device Lost: ${info.message || "không rõ lý do"}`);
      flushGpuErr();
    });
    return () => {
      live = false;
    };
  }, [device]);
  const pending = useRef<(() => void) | null>(null);
  useLayoutEffect(() => {
    const h = delayRender(`robo: chờ lỗi GPU của khung ${frame}`);
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      clearTimeout(guard);
      flushGpuErr();
      continueRender(h);
    };
    const guard = setTimeout(finish, 10000);
    pending.current = finish;
    return finish;
  }, [frame, delayRender, continueRender]);
  useFrame(() => {
    const finish = pending.current;
    if (!finish) return;
    pending.current = null;
    // render thử: chờ thêm chút cho getCompilationInfo() (dòng WGSL lỗi) kịp về; render full chỉ chờ GPU xong
    const wait = () => setTimeout(finish, check ? 40 : 0);
    if (device) device.queue.onSubmittedWorkDone().then(wait, wait);
    else wait();
  }, 2);
  return null;
};

export const EngineGPU = ({ shots, check }: { shots: NamedShot[]; check?: boolean }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeWebGPUCanvas width={width} height={height} shadows camera={{ fov: 50, near: 0.05, far: 150, position: [0, 4, 10] }}>
        <GpuContext.Provider value={true}>
          <Scene shots={shots} check={check} />
        </GpuContext.Provider>
        <PostGPU />
        <GpuErrors shots={shots} check={check} />
      </ThreeWebGPUCanvas>
    </AbsoluteFill>
  );
};
