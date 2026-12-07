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
import { useEffect, useMemo } from "react";
import * as THREE from "three/webgpu";
import { float, materialRoughness, mix, mrt, mx_noise_float, normalView, output, pass, positionLocal, renderOutput, select, toneMapping, uniform, vec3, vec4 } from "three/tsl";
import { ao } from "three/examples/jsm/tsl/display/GTAONode.js";
import { bloom } from "three/examples/jsm/tsl/display/BloomNode.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { Scene, type NamedShot } from "./Engine";

/** Tham số hình — chỉnh ở đây, agent không đụng. */
export const GPU_LOOK = {
  exposure: 1.1,
  env: 0.3, // ánh sáng môi trường (RoomEnvironment) — như engine WebGL
  shadowRadius: 4,
  aoRadius: 0.6,
  aoMix: 0.85, // 0 = tắt AO, 1 = AO đủ
  bloom: { strength: 0.06, radius: 0.3, threshold: 1.4 },
};

const UNTONED = mrt({ untoned: float(1) });
// MỘT node dùng chung cho mọi vật liệu (đọc độ nhám của chính vật liệu đó): node riêng từng vật liệu làm mỗi vật liệu
// một shader → mỗi tab render biên dịch hàng trăm pipeline, render full chậm hẳn
const ROUGH = materialRoughness.add(mx_noise_float(positionLocal.mul(9)).mul(0.05));

/** Sửa vật liệu một lần trước khi WebGPU dựng shader: đánh dấu vật không tone-map, thêm vi nhám cho nhựa.
 *  Không thay vật liệu (R3F vẫn cập nhật màu/độ trong của chính vật liệu gốc mỗi khung). */
const prepMaterial = (m: THREE.Material) => {
  const u = m.userData as Record<string, unknown>;
  if (u.roboGpu) return;
  u.roboGpu = true;
  const a = m as unknown as Record<string, unknown>;
  const standard = (m as THREE.MeshStandardMaterial).isMeshStandardMaterial && !(m as unknown as { isNodeMaterial?: boolean }).isNodeMaterial;
  if (standard && m.toneMapped !== false) {
    a.roughnessNode = ROUGH; // vi nhám: highlight không trơn như nhựa phẳng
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

export const EngineGPU = ({ shots, check }: { shots: NamedShot[]; check?: boolean }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeWebGPUCanvas width={width} height={height} shadows camera={{ fov: 50, near: 0.05, far: 150, position: [0, 4, 10] }}>
        <Scene shots={shots} check={check} />
        <PostGPU />
      </ThreeWebGPUCanvas>
    </AbsoluteFill>
  );
};
