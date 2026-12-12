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
import { clamp, cos, diffuseColor, fract, perspectiveDepthToViewZ, rtt, sin, dot, float, hash, length, luminance, materialColor, materialEmissive, materialRoughness, mix, mrt, mx_fractal_noise_float, mx_noise_float, normalView, output, pass, positionLocal, positionWorld, pow, renderOutput, screenCoordinate, screenUV, select, smoothstep, toneMapping, uniform, vec2, vec3, vec4 } from "three/tsl";
import { ao } from "three/examples/jsm/tsl/display/GTAONode.js";
import { bloom } from "three/examples/jsm/tsl/display/BloomNode.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { AbsoluteFill, useCurrentFrame, useDelayRender, useVideoConfig } from "remotion";
import { Scene, type NamedShot } from "./Engine";
import { GpuContext, type Surface } from "./lib/kit";
import { CineLookContext, type CineLook } from "./lib/cine/style";

/** Tham số hình — chỉnh ở đây, agent không đụng. */
export const GPU_LOOK = {
  exposure: 1.1,
  env: 0.3, // ánh sáng môi trường (RoomEnvironment) — như engine WebGL
  shadowRadius: 4,
  aoRadius: 0.6,
  aoMix: 0.85, // 0 = tắt AO, 1 = AO đủ
  bloom: { strength: 0.06, radius: 0.3, threshold: 1.4 },
};

/** Look "cine" (story.json "renderer": "cine"): hình phim hoạt hình — AO đậm hơn, bloom mềm rộng, AgX, chỉnh màu
 *  lift/gamma/gain + tách tông nhẹ, vignette, hạt phim theo số khung (tất định). Không đụng GPU_LOOK. */
export const CINE_LOOK = {
  exposure: 1.0,
  env: 0.18,
  shadowRadius: 3,
  aoRadius: 0.9,
  aoMix: 0.9,
  // bloom hẹp, ngưỡng cao: chỉ vùng nắng/kính toả, không phủ sương xám cả khung
  bloom: { strength: 0.07, radius: 0.35, threshold: 1.15 },
  lift: [0.004, 0.004, 0.012] as const, // đen sâu hơn, hơi lạnh
  gamma: [0.97, 0.98, 1.03] as const, // trung tông đậm hơn (bớt bạc); xanh lam nhích → bóng lạnh
  gain: [1.05, 1.0, 0.93] as const, // trắng ấm
  split: 0.06, // tách tông: bóng lạnh / sáng ấm
  saturation: 1.2,
  vignette: 0.32,
  grain: 0.018,
  tone: THREE.AgXToneMapping as THREE.ToneMapping,
  contrast: 0,
};
/** Look "bright" của renderer "cine" (story.json "cine_look": "bright"): ban ngày high-key kiểu quảng cáo đồ chơi —
 *  phơi sáng cao, AO nhẹ, Neutral tone map (giữ màu đậm, trắng sạch), không tách tông/vignette/hạt; S-curve nhẹ cho khỏi xám. */
type V3n = readonly [number, number, number];
export type CineLookParams = Omit<typeof CINE_LOOK, "lift" | "gamma" | "gain"> & { lift: V3n; gamma: V3n; gain: V3n; wb?: V3n };
export const BRIGHT_LOOK: CineLookParams = {
  exposure: 1.08,
  env: 0.38,
  shadowRadius: 6,
  aoRadius: 0.55,
  aoMix: 0.55,
  bloom: { strength: 0.05, radius: 0.4, threshold: 1.3 },
  lift: [0, 0, 0] as const,
  gamma: [1, 1, 1] as const,
  gain: [1.0, 1.0, 0.99] as const,
  split: 0,
  saturation: 1.18,
  vignette: 0.06,
  grain: 0,
  tone: THREE.NeutralToneMapping,
  contrast: 0.12,
  wb: [0.87, 0.96, 1.13] as const,
};
export type GpuLookName = "cine" | undefined;
export type CineLookName = CineLook;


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

// ---------- hậu kỳ "cine" ----------
// Thứ tự theo skill exposure-color-grading: HDR (AO, bloom) → MỘT lần tone map (AgX: giữ sắc cam/vàng của nắng ấm
// trong phòng thay vì bạc sang vàng-trắng như ACES) → chỉnh màu trong miền hiển thị → vignette → hạt phim. Code tự viết.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;
/** Uniform DOF của look "cine" (đặt mỗi khung từ camera.userData.roboDof). */
type DofU = { dist: N; k: N; maxPx: N; texel: N };
const cinePipeline = (r: THREE.WebGPURenderer, scene: THREE.Scene, camera: THREE.Camera, bgFlag: N, frameU: N, dofU?: DofU, L: CineLookParams = CINE_LOOK) => {
  r.shadowMap.enabled = true;
  r.shadowMap.type = THREE.PCFShadowMap;
  r.toneMappingExposure = L.exposure;
  const sp = pass(scene, camera, { samples: 4 });
  sp.setMRT(mrt({ output, normal: normalView, untoned: float(0) }));
  const col = sp.getTextureNode("output");
  const depth = sp.getTextureNode("depth");
  const aoN = ao(depth, sp.getTextureNode("normal"), camera);
  aoN.radius.value = L.aoRadius;
  aoN.thickness.value = 1.5;
  aoN.distanceExponent.value = 1.4;
  aoN.scale.value = 1.15;
  const aoT = aoN.getTextureNode();
  const lit = vec4(vec3(col.rgb).mul(mix(float(1), aoT.r, float(L.aoMix))), float(1));
  // DOF (chỉ khi shot có focus) trên màu HDR TRƯỚC bloom/tone map. Không dùng DepthOfFieldNode của three: nó lấy kích
  // thước từ RTT đầu vào (khung đầu tab = 1×1) → cả khung một màu. Ba bước:
  //   1) prep (nửa phân giải): màu HDR + CoC có dấu (thin-lens: k·(1 − f/z), âm = gần hơn mặt nét), đơn vị điểm ảnh nửa;
  //   2) gather (nửa phân giải): đĩa Vogel 64 mẫu, xoay theo nhiễu interleaved-gradient của toạ độ điểm ảnh (tất định,
  //      không nhấp nháy giữa các khung); mẫu chỉ góp khi đĩa CoC của chính nó phủ tới tâm, mẫu nằm SAU tâm bị giới
  //      hạn bởi CoC của tâm → vật nét không loang lên nền, nền không loang lên vật nét;
  //   3) ghép (đủ phân giải): nâng cỡ tent 4 mẫu có trọng số theo độ gần CoC (bilateral), trộn với màu nét theo CoC.
  let lit2: N = lit;
  if (dofU) {
    // near/far của camera cảnh (cameraNear/cameraFar trong pass hậu kỳ là của camera quad toàn màn → z sai)
    const pc = camera as THREE.PerspectiveCamera;
    const zAt = (uv: N): N => perspectiveDepthToViewZ(depth.sample(uv).r, float(pc.near), float(pc.far)).negate();
    // vùng nét ±15% quanh khoảng lấy nét (cả nhân vật nét, không chỉ mặt phẳng đầu), ra ngoài mới nhoè dần
    const cocAt = (z: N): N => {
      const e: N = float(1).sub(dofU.dist.div(z));
      return clamp(e.abs().sub(0.15).max(0).mul(e.sign()).mul(dofU.k), -1, 1).mul(dofU.maxPx);
    };
    const litAt = (uv: N): N => vec3(col.sample(uv).rgb).mul(mix(float(1), aoT.sample(uv).r, float(L.aoMix)));
    const prep: N = rtt(vec4(litAt(screenUV), cocAt(zAt(screenUV))), null, null, { resolutionScale: 0.5 });
    // gather
    const p0: N = prep.sample(screenUV);
    const cc: N = p0.a;
    const R: N = cc.abs();
    const px: N = screenCoordinate.xy.floor();
    const ign: N = fract(fract(dot(px, vec2(0.06711056, 0.00583715))).mul(52.9829189)).mul(6.2831853);
    const cs: N = cos(ign), sn: N = sin(ign);
    let acc: N = vec3(p0.rgb);
    let ws: N = float(1);
    const TAPS = 64;
    for (let i = 0; i < TAPS; i++) {
      const a = i * 2.39996323, rr = Math.sqrt((i + 0.5) / TAPS);
      const x = Math.cos(a) * rr, y = Math.sin(a) * rr;
      const off: N = vec2(cs.mul(x).sub(sn.mul(y)), sn.mul(x).add(cs.mul(y))).mul(R);
      const s: N = prep.sample(screenUV.add(off.mul(dofU.texel)));
      const cv: N = select(s.a.greaterThan(cc), s.a.abs().min(R), s.a.abs());
      // điểm sáng (HDR > 1.5) nặng hơn chút → đốm bokeh rõ, không làm loá cả vùng
      const boost: N = luminance(s.rgb).sub(1.5).max(0).mul(0.4).min(2).add(1);
      const w: N = clamp(cv.sub(R.mul(rr)).add(1), 0, 1).mul(boost);
      acc = acc.add(s.rgb.mul(w));
      ws = ws.add(w);
    }
    const blurT: N = rtt(vec4(acc.div(ws), cc), null, null, { resolutionScale: 0.5 });
    // ghép đủ phân giải
    const cF: N = cocAt(zAt(screenUV));
    let bAcc: N = vec3(0);
    let bW: N = float(0);
    for (const [ox, oy] of [[-0.5, -0.5], [0.5, -0.5], [-0.5, 0.5], [0.5, 0.5]]) {
      const b: N = blurT.sample(screenUV.add(dofU.texel.mul(vec2(ox, oy))));
      const w: N = float(1).div(b.a.sub(cF).abs().add(0.3));
      bAcc = bAcc.add(b.rgb.mul(w));
      bW = bW.add(w);
    }
    const t: N = smoothstep(0.4, 1.4, cF.abs());
    lit2 = vec4(mix(vec3(lit.rgb), bAcc.div(bW), t), float(1));
  }
  const hdr0: N = lit2.add(bloom(lit2, L.bloom.strength, L.bloom.radius, L.bloom.threshold));
  // cân bằng trắng tuyến tính (chỉ look có wb; film không có → shader y hệt cũ)
  const hdr: N = L.wb ? hdr0.mul(vec3(...L.wb)) : hdr0;
  // tone map + chuyển sRGB một lần (renderOutput), rồi chỉnh màu trên giá trị hiển thị 0…1
  const disp0: N = renderOutput(vec4(hdr.rgb, float(1)), L.tone, THREE.SRGBColorSpace).rgb;
  // S-curve nhẹ quanh trung tông (chỉ look có contrast > 0; film = 0 → shader y hệt cũ): khỏi xám khi phơi sáng cao
  const disp: N = L.contrast > 0 ? mix(disp0, smoothstep(0, 1, disp0), float(L.contrast)) : disp0;
  // lift/gamma/gain kiểu ASC: c' = (gain·c + lift·(1−c))^(1/gamma)
  const lift = vec3(...L.lift);
  const gain = vec3(...L.gain);
  const lgg = pow(clamp(disp.mul(gain).add(lift.mul(float(1).sub(disp))), 0, 1), vec3(1 / L.gamma[0], 1 / L.gamma[1], 1 / L.gamma[2]));
  // tách tông rất nhẹ: theo độ sáng, bóng hơi xanh lam, vùng sáng hơi hổ phách (biên độ nhỏ, không đè màu ánh sáng)
  const y = luminance(lgg);
  const split = mix(vec3(-0.6, 0.0, 0.8), vec3(0.7, 0.25, -0.7), smoothstep(0.15, 0.75, y)).mul(L.split).mul(y.mul(float(1).sub(y)).mul(4));
  const graded = lgg.add(split);
  // bão hoà có giới hạn: hệ số lớn nhất mà không kênh nào ra ngoài 0…1
  const yy = luminance(graded);
  const d = graded.sub(vec3(yy));
  const up = vec3(1).sub(vec3(yy)).div(d.max(vec3(1e-5)));
  const dn = vec3(yy).div(d.negate().max(vec3(1e-5)));
  const lim = up.x.min(up.y).min(up.z).min(dn.x.min(dn.y).min(dn.z));
  const sat = vec3(yy).add(d.mul(float(L.saturation).min(lim.max(1))));
  // vignette elip mềm (theo tỉ lệ khung)
  const c = screenUV.sub(0.5).mul(vec2(1, 1.25));
  const vig = float(1).sub(smoothstep(0.25, 0.85, length(c)).mul(L.vignette));
  // hạt phim tất định: băm (toạ độ điểm ảnh, số khung); mạnh hơn ở vùng tối, gần như không có ở vùng sáng
  const px = screenCoordinate.xy.floor();
  const seed = px.x.add(px.y.mul(4099)).add(frameU.mul(7919.0)).toUint();
  const g = hash(seed).sub(0.5).add(hash(seed.add(1013904223)).sub(0.5));
  const grainAmt = float(L.grain).mul(float(1).sub(dot(sat, vec3(0.33)).mul(0.7)));
  const fin0 = sat.mul(vig).add(g.mul(grainAmt));
  // vật toneMapped=false và màu nền: giữ màu gốc (sRGB của màu tuyến tính chưa tone-map)
  const raw: N = renderOutput(vec4(vec3(col.rgb), float(1)), THREE.NoToneMapping, THREE.SRGBColorSpace).rgb;
  const mask = select(depth.r.lessThan(0.999999), sp.getTextureNode("untoned").r, bgFlag);
  const fin = mix(fin0, raw, mask.clamp(0, 1));
  const p = new THREE.RenderPipeline(r);
  p.outputColorTransform = false;
  p.outputNode = vec4(clamp(fin, 0, 1), float(1));
  return p;
};

const PostGPU = ({ look, cineLook = "film" }: { look?: GpuLookName; cineLook?: CineLook }) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  const r = gl as unknown as THREE.WebGPURenderer;
  const bgFlag = useMemo(() => uniform(0), []);
  const frameU = useMemo(() => uniform(0), []);
  const frame = useCurrentFrame();
  frameU.value = frame;
  const dofU = useMemo<DofU>(() => ({ dist: uniform(5), k: uniform(1), maxPx: uniform(8), texel: uniform(new THREE.Vector2(1 / 960, 1 / 540)) }), []);
  // pipeline có DOF chỉ dựng khi shot đầu tiên có focus cần tới (shot không focus dùng đúng pipeline cũ → điểm ảnh y hệt)
  const dofPipe = useRef<THREE.RenderPipeline | null>(null);
  // look "bright": pipeline riêng, dựng khi shot đầu tiên cần tới (look "film" giữ đúng pipeline cũ)
  const brightPipe = useRef<{ plain?: THREE.RenderPipeline; dof?: THREE.RenderPipeline }>({});
  useEffect(() => () => {
    dofPipe.current?.dispose();
    dofPipe.current = null;
    brightPipe.current.plain?.dispose();
    brightPipe.current.dof?.dispose();
    brightPipe.current = {};
  }, [r, scene, camera, look]);
  const bright = look === "cine" && cineLook === "bright";
  const L = bright ? BRIGHT_LOOK : CINE_LOOK;
  const pipeline = useMemo(() => {
    if (look === "cine") return cinePipeline(r, scene, camera, bgFlag, frameU);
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
  }, [r, scene, camera, bgFlag, frameU, look]);
  useEffect(() => {
    const pm = new THREE.PMREMGenerator(r);
    const env = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = env;
    scene.environmentIntensity = look === "cine" ? CINE_LOOK.env : GPU_LOOK.env;
    return () => {
      scene.environment = null;
      env.dispose();
      pm.dispose();
    };
  }, [r, scene, look]);
  useEffect(() => () => pipeline.dispose(), [pipeline]);
  const shadowR = look === "cine" ? L.shadowRadius : GPU_LOOK.shadowRadius;
  useFrame(() => {
    scene.traverse((o) => {
      const mat = (o as THREE.Mesh).material;
      if (mat) for (const m of Array.isArray(mat) ? mat : [mat]) prepMaterial(m);
      const l = o as THREE.DirectionalLight;
      if (l.isLight && l.castShadow && l.shadow && l.shadow.radius < shadowR) l.shadow.radius = shadowR;
    });
    if (look === "cine") {
      // look theo shot (shot ghi đè được) → môi trường + phơi sáng đặt mỗi khung
      if (scene.environment) scene.environmentIntensity = L.env;
      r.toneMappingExposure = L.exposure;
    }
    bgFlag.value = (scene.background as THREE.Color | null)?.isColor ? 1 : 0;
    const fd = look === "cine" ? (camera.userData.roboDof as { p: [number, number, number]; aperture: number } | null | undefined) : null;
    if (fd) {
      camera.updateMatrixWorld();
      const v = new THREE.Vector3(...fd.p).applyMatrix4(camera.matrixWorldInverse);
      const dist = Math.max(0.3, -v.z);
      const ap = Math.max(0.05, fd.aperture);
      dofU.dist.value = dist;
      // CoC thin-lens: k·(1 − f/z), nhoè hẳn khi |1 − f/z| ≥ 1/k (ap = 1 → nền ở 2× khoảng nét đã nhoè hết)
      dofU.k.value = 2 * ap;
      // bán kính đĩa lớn nhất: 1.6% chiều cao khung, đổi ra điểm ảnh nửa phân giải
      const sz = r.getDrawingBufferSize(new THREE.Vector2());
      const hw = Math.max(1, Math.floor(sz.x / 2)), hh = Math.max(1, Math.floor(sz.y / 2));
      dofU.maxPx.value = Math.min(24, 0.016 * Math.sqrt(ap) * hh);
      (dofU.texel.value as THREE.Vector2).set(1 / hw, 1 / hh);
      if (bright) {
        brightPipe.current.dof ??= cinePipeline(r, scene, camera, bgFlag, frameU, dofU, BRIGHT_LOOK);
        brightPipe.current.dof.render();
      } else {
        dofPipe.current ??= cinePipeline(r, scene, camera, bgFlag, frameU, dofU);
        dofPipe.current.render();
      }
    } else if (bright) {
      brightPipe.current.plain ??= cinePipeline(r, scene, camera, bgFlag, frameU, undefined, BRIGHT_LOOK);
      brightPipe.current.plain.render();
    } else pipeline.render();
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

export const EngineGPU = ({ shots, check, look, cineLook }: { shots: NamedShot[]; check?: boolean; look?: GpuLookName; cineLook?: CineLook }) => {
  const { width, height, fps } = useVideoConfig();
  const frame = useCurrentFrame();
  // look của shot đang chạy: shot ghi đè bằng export default { …, look: "bright" | "film" }, không thì theo story.json
  const t = frame / fps;
  const cur = shots.find((s) => t < s.b) ?? shots[shots.length - 1];
  const shotLook = (cur as unknown as { look?: CineLook } | undefined)?.look;
  const cl: CineLook = look === "cine" ? (shotLook === "bright" || shotLook === "film" ? shotLook : cineLook ?? "film") : "film";
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeWebGPUCanvas width={width} height={height} shadows camera={{ fov: 50, near: 0.05, far: 150, position: [0, 4, 10] }}>
        <GpuContext.Provider value={true}>
          <CineLookContext.Provider value={cl}>
            <Scene shots={shots} check={check} />
          </CineLookContext.Provider>
        </GpuContext.Provider>
        <PostGPU look={look} cineLook={cl} />
        <GpuErrors shots={shots} check={check} />
      </ThreeWebGPUCanvas>
    </AbsoluteFill>
  );
};
