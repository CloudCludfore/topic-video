// Hiệu ứng động cho look "cine": rèm cửa lay gió, bụi trong nắng, tia nắng thể tích, hơi trà bốc, lá lay, mặt nước.
// Mọi chuyển động là hàm THUẦN của t (uniform thời gian đặt mỗi khung) — không mô phỏng, không trạng thái, không random
// không seed → khung render độc lập/song song luôn giống nhau. Gió, nhiễu, bảng màu lấy từ style.ts (cùng gió với cây, lá).
// Mỗi hiệu ứng 1 draw call (rèm: 2 tấm + thanh treo). Ý tưởng theo các skill shaders / procedural-vfx / vegetation /
// water-optics / temporal-stability; code tự viết. Toạ độ props theo Blender (x phải, y sâu, z lên), như rooms.tsx.
import { useMemo } from "react";
import * as THREE from "three/webgpu";
import {
  abs, attribute, cameraFar, cameraNear, cameraPosition, cameraProjectionMatrix, clamp, screenCoordinate, screenSize, perspectiveDepthToViewZ, positionView, viewportDepthTexture, exp, faceDirection, float, fract, hash, instanceIndex, materialColor, max, min, mix,
  modelWorldMatrix, normalize, positionGeometry, positionWorld, pow, sin, smoothstep, transformNormalToView, uniform, uv,
  varying, vec2, vec3, vec4, mrt,
} from "three/tsl";
/** Hiệu ứng cộng sáng (khối nắng, bụi) KHÔNG được ghi đè MRT "normal" của pass cine: SSAO đọc normal đó → pháp tuyến mặt
 *  sau của hộp khối nắng tạo dải hạt AO xiên trên nhân vật/bàn (thủ phạm của "dải mờ trước mặt"). three r187 lấy chế độ
 *  blend theo MRT của PASS (không theo mrtNode của vật liệu) → đặt normal của pass sang MaterialBlending: vật đục (không
 *  blend) và vật trong suốt ghi normal alpha 1 vẫn ghi đè như cũ; hiệu ứng ghi vec4(0) (alpha 0, SrcAlpha·0 + dst) → giữ nguyên. */
const FX_MRT = mrt({ normal: vec4(0) });
const MAT_BLEND = new THREE.BlendMode(THREE.MaterialBlending);
const fxMrt = (m: THREE.NodeMaterial) => {
  const base = m.setup.bind(m);
  (m as unknown as { setup: (b: N) => unknown }).setup = (b: N) => {
    const pm = b.renderer.getMRT();
    const has = !!pm && pm.has("normal");
    if (has && pm.getBlendMode("normal").blending !== THREE.MaterialBlending) pm.setBlendMode("normal", MAT_BLEND);
    m.mrtNode = has ? FX_MRT : null;
    return base(b);
  };
};
import { B, rng, type V3 } from "../kit";
import { sunDir } from "../gpu";
import { CINE_PALETTE as P, CINE_SUN, WIND, fbmNode, noiseNode, windGustNode, windNode, type CineHour } from "./style";
import { cineMaterial } from "./materials";
import { CINE_LIVING } from "./rooms";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type N = any;
type Win = { x: number; y0: number; y1: number; z0: number; z1: number };

/** Uniform thời gian riêng của một component: đặt lại giá trị mỗi lần render (Remotion render từng khung). */
const useTime = (t: number) => {
  const u = useMemo(() => uniform(0), []);
  u.value = t;
  return u;
};
const noRaycast = () => {};
/** Hướng gió chung trong toạ độ three (Blender (x, y) → three (x, −z)). */
const WIND3 = vec3(WIND.dir[0], 0, -WIND.dir[1]);

// =====================================================================================================================
// 1. RÈM CỬA
// =====================================================================================================================
const geoCache = new Map<string, THREE.BufferGeometry>();
/** Tấm rèm: mặt phẳng rộng w cao h, mép trên ở y = 0, rủ xuống −y; nếp gấp (pleat) nướng vào hình học theo +z,
 *  sâu dần về gấu (rèm loe nhẹ). Pháp tuyến gốc tính sẵn; gió cộng thêm trong vertex shader. */
const curtainGeo = (w: number, h: number, depth: number, seed: number) => {
  const key = `${w.toFixed(3)}|${h}|${depth.toFixed(3)}|${seed}`;
  let g = geoCache.get(key);
  if (g) return g;
  const period = 0.3;
  const pleats = Math.max(2, Math.round(w / period));
  g = new THREE.PlaneGeometry(w, h, pleats * 8, 48);
  g.translate(0, -h / 2, 0);
  const p = g.attributes.position;
  const ph = hash1s(seed) * 6.28;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i);
    const down = -y / h; // 0 đỉnh … 1 gấu
    const a = ((x + w / 2) / w) * pleats * Math.PI * 2 + 0.35 * Math.sin(x * 1.7 + ph); // nếp không đều tay
    const d = depth * (0.55 + 0.45 * down) * (0.92 + 0.08 * Math.sin(x * 3.1 + ph * 2));
    p.setZ(i, d * (0.5 + 0.5 * Math.sin(a)) + 0.012 * Math.sin(y * 9 + x * 4)); // +nhăn nhỏ
  }
  g.computeVertexNormals();
  geoCache.set(key, g);
  return g;
};
const hash1s = (n: number) => rng(n * 7919 + 13)();

/** Độ phồng do gió của rèm (đơn vị cục bộ, theo +z = vào phòng) tại điểm (x, y) của tấm: sóng chạy dọc xuống và
 *  ngang tấm, biên độ tăng về gấu (đỉnh treo cố định), nhân cơn gió chung (windGustNode) tại vị trí rèm. */
const billow = (x: N, y: N, tU: N, gust: N, amp: N, h: number) => {
  const down = clamp(y.negate().div(h), 0, 1);
  const hang = pow(down, 1.4);
  const wave = float(0.55)
    .add(sin(y.mul(1.7).add(tU.mul(2.2)).add(x.mul(0.8))).mul(0.25)) // sóng chạy xuống
    .add(sin(x.mul(2.4).sub(tU.mul(1.5)).add(y.mul(0.6))).mul(0.14)) // sóng chạy ngang
    .add(noiseNode(vec3(x.mul(0.7), y.mul(0.5).add(tU.mul(0.9)), tU.mul(0.25)), 2).mul(0.12)); // rung vải
  return wave.mul(hang).mul(gust).mul(amp);
};

const useCurtainMat = (tU: N, col: string, strength: number, hour: CineHour, h: number, glow: number) =>
  useMemo(() => {
    const m = new THREE.MeshPhysicalNodeMaterial({ side: THREE.DoubleSide, roughness: 0.9 });
    m.color = new THREE.Color(col);
    m.sheen = 1;
    m.sheenColor = new THREE.Color(col).lerp(new THREE.Color("#ffffff"), 0.5);
    m.sheenRoughness = 0.5;
    const pg = positionGeometry;
    const wc = modelWorldMatrix.mul(vec4(0, 0, 0, 1)).xyz; // tâm treo của tấm (gió lấy theo đó → hai tấm hơi lệch pha)
    const wp = modelWorldMatrix.mul(vec4(pg, 1)).xyz;
    const gust = windGustNode(tU, wc).mul(0.75).add(windNode(tU, wp).mul(0.25)).add(0.15);
    const amp = float(0.32 * strength);
    const d0 = billow(pg.x, pg.y, tU, gust, amp, h);
    const e = 0.05;
    const dx = billow(pg.x.add(e), pg.y, tU, gust, amp, h).sub(d0).div(e);
    const dy = billow(pg.x, pg.y.add(e), tU, gust, amp, h).sub(d0).div(e);
    const hang = pow(clamp(pg.y.negate().div(h), 0, 1), 1.6);
    const side: N = windNode(tU, wp).mul(0.08 * strength).mul(hang); // đung đưa ngang nhẹ
    m.positionNode = pg.add(vec3(side, float(0), d0 as N));
    const n0: N = attribute("normal", "vec3");
    const nl: N = varying(normalize(n0.add(vec3((dx as N).negate(), (dy as N).negate(), 0).mul(n0.z))) as N);
    m.normalNode = transformNormalToView(nl).mul(faceDirection);
    // sợi dệt + xuyên sáng khi nắng sau lưng: phát xạ ấm nhẹ, mạnh hơn ở chỗ vải mỏng (sườn nếp) và khi rèm phồng
    const weave = noiseNode(positionWorld, 60).mul(0.5).add(0.5);
    m.colorNode = materialColor.mul(weave.mul(0.08).add(0.96));
    const thin = float(1).sub(abs(nl.z).mul(0.5));
    const sunC = new THREE.Color(CINE_SUN[hour].color);
    m.emissiveNode = materialColor.mul(vec3(sunC.r, sunC.g, sunC.b))
      .mul(thin.mul(float(glow)).mul(d0.mul(1.5).add(0.7)));
    return m;
  }, [tU, col, strength, hour, h, glow]);

/** Rèm hai tấm trên thanh treo (thanh cố định, vải phồng/lay theo gió chung, nếp gấp thật, xuyên sáng nhẹ khi ngược nắng).
 *  at = tâm thanh treo (Blender x, y, z), width = dài thanh, height = cao rèm, open 0 (kéo kín) … 1 (gom hết sang hai bên),
 *  wind = sức gió (0…2), rotY = quay quanh trục đứng (mặc định π/2: rèm trên tường trái, mặt quay vào phòng +x). */
export const Curtain = ({ t, at, width = 6, height = 5.8, color = P.linen, wind = 1, open = 0.7, hour = "morning", rotY = Math.PI / 2, glow = 0.35 }: {
  t: number; at: readonly [number, number, number]; width?: number; height?: number; color?: string; wind?: number; open?: number;
  hour?: CineHour; rotY?: number; glow?: number;
}) => {
  const tU = useTime(t);
  const mat = useCurtainMat(tU, color, wind, hour, height, glow);
  const o = Math.min(1, Math.max(0, open));
  const pw = (width / 2) * (1 - 0.68 * o) + 0.05;
  const depth = 0.07 + 0.16 * o;
  return (
    <group position={B(...at)} rotation={[0, rotY, 0]}>
      {[-1, 1].map((s) => (
        <mesh key={s} geometry={curtainGeo(pw, height, depth, s + 2)} material={mat} position={[s * (width / 2 - pw / 2), -0.06, 0.04]}
          castShadow receiveShadow frustumCulled={false} raycast={noRaycast} />
      ))}
      <mesh rotation={[0, 0, Math.PI / 2]} material={cineMaterial("varnish", P.walnut)} castShadow>
        <cylinderGeometry args={[0.035, 0.035, width + 0.5, 10]} />
      </mesh>
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * (width / 2 + 0.28), 0, 0]} material={cineMaterial("varnish", P.walnut)}>
          <sphereGeometry args={[0.07, 12, 8]} />
        </mesh>
      ))}
    </group>
  );
};

// =====================================================================================================================
// 2–3. KHỐI NẮNG (dùng chung cho LightShafts và Dust)
// =====================================================================================================================
/** Khối nắng qua ô cửa sổ: lăng trụ xiên từ ô cửa theo hướng tia nắng. Toạ độ khối q = (u ngang ô cửa, v đứng, s dọc tia)
 *  ∈ [0,1]³; world = o + M·q. inset = [u0, u1] phần ô cửa thực sự có nắng (rèm che bớt hai mép). */
const beamFrame = (hour: CineHour, win: Win, inset: readonly [number, number]) => {
  const s = CINE_SUN[hour];
  const L = sunDir(s.elev, s.az).negate(); // hướng tia đi (three)
  const wy = win.y1 - win.y0, wz = win.z1 - win.z0;
  const len = win.z1 / Math.max(0.05, -L.y); // mép trên của khối chạm sàn
  const o = new THREE.Vector3(...B(win.x, win.y0 + wy * inset[0], win.z0));
  const eu = new THREE.Vector3(...B(0, wy * (inset[1] - inset[0]), 0));
  const ev = new THREE.Vector3(...B(0, 0, wz));
  const es = L.clone().multiplyScalar(len);
  const M = new THREE.Matrix3().set(eu.x, ev.x, es.x, eu.y, ev.y, es.y, eu.z, ev.z, es.z);
  const Minv = M.clone().invert();
  const m4 = new THREE.Matrix4().set(eu.x, ev.x, es.x, o.x, eu.y, ev.y, es.y, o.y, eu.z, ev.z, es.z, o.z, 0, 0, 0, 1);
  // khung cửa (rooms.tsx): viền 0.16, chữ thập rộng 0.1, thanh ngang ở 62% chiều cao — đổi sang phân số của khối
  const du = wy * (inset[1] - inset[0]);
  const fr = { u0: inset[0] > 0.01 ? 0 : 0.16 / du, u1: inset[1] < 0.99 ? 0 : 0.16 / du, v: 0.16 / wz, uBar: (wy * (0.5 - inset[0])) / du, barU: 0.05 / du, vBar: 0.62, barV: 0.05 / wz };
  return { o, M, Minv, m4, fr, color: s.color, power: s.power };
};
type Beam = ReturnType<typeof beamFrame>;

/** Mặt nạ ánh nắng trong mặt cắt ô cửa (u, v): viền khung + bóng chữ thập, mép mềm. */
const beamMask = (u: N, v: N, fr: Beam["fr"], soft = 0.035) => {
  const edge = smoothstep(fr.u0, fr.u0 + soft, u).mul(smoothstep(fr.u1, fr.u1 + soft, float(1).sub(u)))
    .mul(smoothstep(fr.v, fr.v + soft, v)).mul(smoothstep(fr.v, fr.v + soft, float(1).sub(v)));
  const bars = smoothstep(fr.barU, fr.barU + soft * 0.7, abs(u.sub(fr.uBar))).mul(smoothstep(fr.barV, fr.barV + soft * 0.7, abs(v.sub(fr.vBar))));
  return edge.mul(bars);
};

/** Đoạn [vào, ra] của tia (c + d·t) trong hộp AABB [lo, hi] (three). */
const slab = (c: N, d: N, lo: N, hi: N) => {
  const inv = vec3(1).div(d);
  const ta = lo.sub(c).mul(inv);
  const tb = hi.sub(c).mul(inv);
  const tn: N = min(ta, tb);
  const tf: N = max(ta, tb);
  return { near: max(max(tn.x, tn.y), tn.z), far: min(min(tf.x, tf.y), tf.z) };
};

const useBeam = (hour: CineHour, win: Win, inset: readonly [number, number]) =>
  useMemo(() => beamFrame(hour, win, inset), [hour, win, inset[0], inset[1]]); // eslint-disable-line react-hooks/exhaustive-deps

/** Nhiễu interleaved-gradient theo toạ độ điểm ảnh (tất định, không nhấp nháy giữa các khung). */
const ignNode = () => {
  const px = screenCoordinate.xy.floor();
  return fract(fract(px.x.mul(0.06711056).add(px.y.mul(0.00583715))).mul(52.9829189));
};

/** Tia nắng thể tích qua ô cửa sổ: lăng trụ cộng sáng, 12 mẫu dọc tia (lệch theo nhiễu điểm ảnh → không sọc) trong đoạn
 *  giao hộp giải tích, cắt theo độ sâu cảnh (vật trước/trong khối che đúng). Không cắt theo hộp phòng: tường/sàn đã có
 *  trong độ sâu cảnh, còn hộp phòng gán cứng theo một set thì sai với set khác (mặt cắt thẳng giữa phòng). Mọi biên mềm:
 *  mép ô cửa (mặt nạ rộng), sát cửa sổ, gần camera, dưới sàn. intensity ~0.2…0.6; inset = phần ô cửa có nắng. */
export const LightShafts = ({ t, hour = "morning", window: win = CINE_LIVING.window, intensity = 0.35, inset = [0, 1] }: {
  t: number; hour?: CineHour; window?: Win; intensity?: number; inset?: readonly [number, number];
}) => {
  const tU = useTime(t);
  const beam = useBeam(hour, win, inset);
  const mesh = useMemo(() => {
    const g = new THREE.BoxGeometry(1, 1, 1).translate(0.5, 0.5, 0.5);
    // mặt sau + không depthTest: vẽ được cả khi camera đứng trong khối; cắt theo độ sâu cảnh làm trong shader (tScene)
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, side: THREE.BackSide, blending: THREE.AdditiveBlending });
    const Minv = uniform(beam.Minv);
    const o = uniform(beam.o);
    const cam = cameraPosition;
    const dir = normalize(positionWorld.sub(cam));
    const qc = Minv.mul(cam.sub(o));
    const qd = Minv.mul(dir);
    const inBeam = slab(qc, qd, vec3(0), vec3(1));
    // khoảng cách tới bề mặt cảnh dọc tia (độ sâu khung hiện tại → viewZ → theo tỉ lệ dọc tia)
    const sceneZ = perspectiveDepthToViewZ(viewportDepthTexture().x, cameraNear, cameraFar);
    const tScene = positionWorld.sub(cam).length().mul(sceneZ.div(positionView.z));
    const t0 = max(inBeam.near, 0);
    const t1 = min(inBeam.far, tScene);
    const len = max(t1.sub(t0), 0);
    const STEPS = 12;
    const jit = ignNode();
    let acc: N = float(0);
    for (let i = 0; i < STEPS; i++) {
      const tt = t0.add(len.mul(jit.add(i).div(STEPS)));
      const q = qc.add(qd.mul(tt));
      const wp = cam.add(dir.mul(tt));
      const drift = wp.sub(WIND3.mul(tU.mul(0.12)));
      const n = fbmNode(drift, 1.3, 3).mul(0.5).add(0.5);
      const dens = beamMask(q.x, q.y, beam.fr, 0.16)
        .mul(smoothstep(0, 0.06, q.z)) // sát ô cửa: hiện dần, không có mặt phẳng ở khung cửa
        .mul(smoothstep(0.98, 0.7, q.z)) // cuối khối
        .mul(mix(float(1), float(0.3), q.z))
        .mul(smoothstep(0.25, 1.6, tt)) // sát camera: không có lớp sương dán vào ống kính
        .mul(smoothstep(-0.05, 0.25, wp.y)) // dưới sàn
        // sát bề mặt cảnh (mặt/người/bàn đứng trong khối): lớp không khí mỏng ngay trước bề mặt không cộng sáng →
        // mép khối cắt ngang nhân vật không còn thành dải mờ trước mặt; sàn xa vẫn giữ quầng (đoạn tia dài)
        .mul(smoothstep(0.05, 0.9, tScene.sub(tt)))
        .mul(n.mul(0.6).add(0.4));
      acc = acc.add(dens);
    }
    // bề mặt nằm GIỮA khối (người/bàn đứng trong nắng: bản thân đã được nắng chiếu) → gần như không cộng quầng không khí,
    // chỉ tia đi hết khối (tới sàn cuối khối / xuyên qua) mới thấy cột nắng → mặt nhân vật không bao giờ bị phủ dải mờ
    const frac = t1.sub(inBeam.near).div(max(inBeam.far.sub(inBeam.near), 1e-3)).clamp(0, 1);
    const through = mix(float(0.12), float(1), smoothstep(0.4, 0.92, frac));
    const amt = acc.mul(len.div(STEPS)).mul(through).mul(intensity * 0.26);
    const sun = new THREE.Color(beam.color);
    // bão hoà mềm và có trần: không bao giờ thành lớp sữa phẳng che mặt nhân vật
    m.colorNode = vec3(sun.r, sun.g, sun.b).mul(float(1).sub(exp(amt.negate())).mul(0.9));
    fxMrt(m);
    const mesh = new THREE.Mesh(g, m);
    mesh.matrixAutoUpdate = false;
    mesh.matrix.copy(beam.m4);
    mesh.matrixWorldNeedsUpdate = true;
    mesh.frustumCulled = false;
    mesh.renderOrder = 10;
    mesh.raycast = noRaycast;
    return mesh;
  }, [beam, intensity, tU]);
  return <primitive object={mesh} />;
};

/** Bụi lơ lửng chỉ thấy trong khối nắng: count hạt (một draw call sprite instanced), trôi theo gió chung + lắc Brown
 *  chậm (tổng sin có seed), quấn vòng trong khối và mờ dần ở mép → không bao giờ "bật" ra. size = cỡ hạt (Blender);
 *  cỡ trên màn hình kẹp trong [minPx, maxPx] điểm ảnh (hạt xa không thành 1 ô vuông; phóng to thì giảm sáng theo diện
 *  tích → năng lượng giữ nguyên), sprite tròn mờ dần theo bán kính. */
export const Dust = ({ t, hour = "morning", window: win = CINE_LIVING.window, count = 200, size = 0.035, brightness = 1, inset = [0, 1], seed = 1,
  minPx = 3, maxPx = 7 }: {
  t: number; hour?: CineHour; window?: Win; count?: number; size?: number; brightness?: number; inset?: readonly [number, number]; seed?: number;
  minPx?: number; maxPx?: number;
}) => {
  const tU = useTime(t);
  const beam = useBeam(hour, win, inset);
  const sprite = useMemo(() => {
    const m = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const M = uniform(beam.M);
    const Minv = uniform(beam.Minv);
    const o = uniform(beam.o);
    const id = float(instanceIndex).add(seed * 1000);
    const h = (k: number) => hash(id.add(k * 97.13));
    const base = vec3(h(1), h(2), h(3));
    // trôi: gió chung (nhẹ, theo cơn) + Brown chậm (2 tầng sin, tần số/pha riêng từng hạt) + chìm rất chậm
    const f = (k: number) => h(k).mul(0.35).add(0.15);
    const ph = (k: number) => h(k).mul(6.283);
    const brown = vec3(
      sin(tU.mul(f(4)).add(ph(5))).mul(0.18).add(sin(tU.mul(f(6).mul(2.7)).add(ph(7))).mul(0.06)),
      sin(tU.mul(f(8)).add(ph(9))).mul(0.12).add(sin(tU.mul(f(10).mul(2.3)).add(ph(11))).mul(0.05)),
      sin(tU.mul(f(12)).add(ph(13))).mul(0.18).add(sin(tU.mul(f(14).mul(2.9)).add(ph(15))).mul(0.06)),
    );
    const gust = windGustNode(tU, vec3(0, 0, 0));
    const wdrift = WIND3.mul(tU.mul(0.05).add(gust.mul(0.15))).add(vec3(0, tU.mul(-0.012), 0));
    const q = fract(base.add(Minv.mul(brown.add(wdrift))));
    const wp = o.add(M.mul(q));
    m.positionNode = wp;
    // cỡ trên màn hình (điểm ảnh) = s·P11·H / (2d); kẹp rồi đổi lại ra cỡ thế giới
    const d = wp.sub(cameraPosition).length().max(0.05);
    const p11: N = (cameraProjectionMatrix as N).element(1).y;
    const toPx: N = p11.mul(screenSize.y).div(d.mul(2));
    const s0 = h(18).mul(0.8).add(0.6).mul(size);
    const px0: N = s0.mul(toPx);
    const px: N = clamp(px0, minPx, maxPx);
    m.scaleNode = vec2(px.div(toPx));
    const energy = px0.div(px).pow(2).min(1); // hạt nhỏ hơn minPx: to ra nhưng tối đi theo diện tích
    const inside = smoothstep(0.05, 0.3, wp.y);
    const wrapFade = smoothstep(0, 0.08, q.z).mul(smoothstep(0, 0.08, float(1).sub(q.z)));
    const twinkle = sin(tU.mul(f(16).mul(4)).add(ph(17))).mul(0.5).add(0.5);
    const near = smoothstep(0.4, 1.5, d); // hạt sát ống kính: không thành đốm to
    const vis = varying(beamMask(q.x, q.y, beam.fr, 0.12).mul(inside).mul(wrapFade).mul(near).mul(energy)
      .mul(mix(float(1), float(0.5), q.z)).mul(twinkle.mul(0.7).add(0.3)));
    // đốm tròn: gauss theo bán kính, về 0 trước mép quad (không thấy cạnh vuông)
    const c2: N = uv().sub(0.5).mul(2);
    const r2: N = c2.dot(c2);
    const spot = exp(r2.mul(-4.5)).sub(0.011).max(0).mul(1.012);
    const sun = new THREE.Color(beam.color);
    m.colorNode = vec3(sun.r, sun.g, sun.b).mul(1.4 * brightness);
    m.opacityNode = spot.mul(vis);
    fxMrt(m);
    const s = new THREE.Sprite(m);
    s.count = count;
    s.frustumCulled = false;
    s.renderOrder = 11;
    s.raycast = noRaycast;
    return s;
  }, [beam, count, size, brightness, seed, tU, minPx, maxPx]);
  return <primitive object={sprite} />;
};

// =====================================================================================================================
// 4. HƠI NƯỚC
// =====================================================================================================================
const steamGeo = (() => {
  let g: THREE.BufferGeometry | null = null;
  return () => {
    if (g) return g;
    const parts: THREE.BufferGeometry[] = [];
    for (let l = 0; l < 3; l++) {
      const p = new THREE.PlaneGeometry(1, 1, 1, 20).translate(0, 0.5, 0);
      p.setAttribute("layer", new THREE.Float32BufferAttribute(new Array(p.attributes.position.count).fill(l), 1));
      parts.push(p);
    }
    // gộp tay (3 tấm, cùng thuộc tính) → một draw call
    const pos: number[] = [], uvs: number[] = [], lay: number[] = [], idx: number[] = [];
    let off = 0;
    for (const p of parts) {
      pos.push(...(p.attributes.position.array as Float32Array));
      uvs.push(...(p.attributes.uv.array as Float32Array));
      lay.push(...(p.attributes.layer.array as Float32Array));
      idx.push(...Array.from(p.index!.array as Uint16Array, (i) => i + off));
      off += p.attributes.position.count;
    }
    g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
    g.setAttribute("layer", new THREE.Float32BufferAttribute(lay, 1));
    g.setIndex(idx);
    return g;
  };
})();

/** Hơi nước bốc lên từ tách trà: 3 lớp tấm luôn quay về camera (quanh trục đứng), uốn cong theo gió + xoắn, vân fbm
 *  trôi lên, mỏng dần và tan ở đỉnh. at = tâm mặt nước trà (Blender), height/width = kích thước cột hơi, opacity 0…1. */
export const CineSteam = ({ t, at, height = 1.1, width = 0.36, opacity = 0.55, wind = 1, color = P.cream }: {
  t: number; at: readonly [number, number, number]; height?: number; width?: number; opacity?: number; wind?: number; color?: string;
}) => {
  const tU = useTime(t);
  const mesh = useMemo(() => {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const pg = positionGeometry;
    const layer = attribute("layer", "float");
    const qy = pg.y; // 0 đáy … 1 đỉnh
    const wc = modelWorldMatrix.mul(vec4(0, 0, 0, 1)).xyz;
    const toCam = cameraPosition.sub(wc);
    const right = normalize(vec3(toCam.z, 0, toCam.x.negate()));
    const fwd = normalize(vec3(toCam.x, 0, toCam.z));
    const wdt = float(width).mul(qy.mul(0.9).add(0.35));
    // uốn: gió chung đẩy ngọn (bậc 2 theo độ cao) + xoắn sin chạy lên, mỗi lớp lệch pha
    const sway = windNode(tU, wc, 0.25 * wind).add(windGustNode(tU, wc).mul(0.12 * wind));
    const curl = sin(qy.mul(5.5).sub(tU.mul(1.3)).add(layer.mul(2.1))).mul(0.06).mul(qy);
    const lat = pg.x.mul(wdt).add(layer.sub(1).mul(width * 0.18)).add(curl).add(sway.mul(qy.mul(qy)).mul(height * 0.5));
    const dep = sin(qy.mul(4.0).sub(tU.mul(1.1)).add(layer.mul(1.3))).mul(0.04).mul(qy).add(layer.sub(1).mul(0.03));
    m.positionNode = right.mul(lat).add(fwd.mul(dep)).add(vec3(0, qy.mul(height), 0))
      .add(WIND3.mul(sway.mul(qy.mul(qy)).mul(height * 0.3)));
    const u = uv().x, v = uv().y;
    const x = u.sub(0.5).mul(2);
    const np = vec3(x.mul(width * 1.2).add(sin(v.mul(3.0).sub(tU.mul(0.9)).add(layer)).mul(0.05)), v.mul(height).sub(tU.mul(0.28)), layer.mul(3.7).add(tU.mul(0.06)));
    const n = fbmNode(np, 7.5, 3).mul(0.5).add(0.5);
    const wisps = smoothstep(0.32, 0.72, n);
    const core = exp(x.mul(x).negate().div(float(0.18).add(v.mul(0.25))));
    const vert = smoothstep(0.0, 0.12, v).mul(float(1).sub(smoothstep(0.35, 1.0, v)));
    m.colorNode = vec3(...(new THREE.Color(color).toArray() as [number, number, number])).mul(0.95);
    m.opacityNode = wisps.mul(core).mul(vert).mul(opacity).mul(float(1).sub(layer.mul(0.2)));
    const me = new THREE.Mesh(steamGeo(), m);
    me.frustumCulled = false;
    me.renderOrder = 12;
    me.raycast = noRaycast;
    return me;
  }, [tU, height, width, opacity, wind, color]);
  return <primitive object={mesh} position={B(...at)} />;
};

/** Vị trí mặt nước trà của tách trên bàn CineLivingRoom (Blender) — đặt <CineSteam at={CINE_TEA} />. */
export const CINE_TEA = [CINE_LIVING.table[0] - 0.5, CINE_LIVING.table[1] - 0.15, CINE_LIVING.table[2] + 0.22] as const;

// =====================================================================================================================
// 5. LÁ LAY (helper) + MẶT NƯỚC
// =====================================================================================================================
/** Node vertex lay lá theo gió chung: trả vị trí cục bộ mới (gán vào material.positionNode). tU = uniform thời gian,
 *  amount = biên độ (đơn vị cục bộ ở ngọn), hAxis = toạ độ "dọc lá" 0…1 (mặc định uv().y: gốc 0 → ngọn 1). */
export const leafSwayNode = (tU: N, amount = 0.08, hAxis: N = uv().y) => {
  const wp = modelWorldMatrix.mul(vec4(positionGeometry, 1)).xyz;
  const k: N = hAxis.mul(hAxis);
  const sway: N = windNode(tU, wp).mul(amount);
  const flutter: N = sin(tU.mul(7.3).add(wp.x.mul(9)).add(wp.z.mul(7))).mul(amount * 0.25).mul(windGustNode(tU, wp));
  return positionGeometry.add(vec3(sway.mul(k).mul(WIND.dir[0]), flutter.mul(k), sway.mul(k).mul(-WIND.dir[1])).add(vec3(0, 0, flutter.mul(k).mul(0.5))));
};

/** Mặt nước nhỏ (bể cá, bát): đĩa tròn bán kính r, sóng Gerstner (4 sóng nhỏ, tất định theo t, mạnh thêm khi có gió),
 *  màu theo fresnel (nhìn xiên phản trời, nhìn thẳng thấy màu nước), đỉnh sóng loá nhẹ. at = tâm mặt nước (Blender). */
export const WaterSurface = ({ t, at, r = 0.6, color = P.teal, chop = 1, wind = 0.3 }: {
  t: number; at: readonly [number, number, number]; r?: number; color?: string; chop?: number; wind?: number;
}) => {
  const tU = useTime(t);
  const mesh = useMemo(() => {
    const m = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.06, metalness: 0, transparent: true });
    const pg = positionGeometry; // đĩa nằm trên mặt xz cục bộ
    const waves: [number, number, number, number][] = [ // [hướng (rad), bước sóng, biên độ, pha]
      [0.3, 0.55, 0.012, 0], [1.9, 0.37, 0.008, 1.3], [3.6, 0.23, 0.005, 2.1], [5.1, 0.17, 0.0035, 4.0],
    ];
    let off: N = vec3(0);
    let nx: N = float(0), nz: N = float(0);
    const gain = windGustNode(tU, vec3(0)).mul(wind).add(1).mul(chop);
    for (const [a, lam, A, ph] of waves) {
      const k = (Math.PI * 2) / lam;
      const c = Math.sqrt(9.8 / k) * 0.5; // tốc độ pha (thu nhỏ cho cảnh)
      const d = [Math.cos(a), Math.sin(a)];
      const th = pg.x.mul(d[0]).add(pg.z.mul(d[1])).mul(k).sub(tU.mul(k * c)).add(ph);
      const amp = gain.mul(A);
      const q = 0.5; // độ nhọn
      off = off.add(vec3(sin(th.add(Math.PI / 2)).mul(amp.mul(q * d[0])), sin(th).mul(amp), sin(th.add(Math.PI / 2)).mul(amp.mul(q * d[1]))));
      const dh = sin(th.add(Math.PI / 2)).mul(amp.mul(k));
      nx = nx.add(dh.mul(d[0]));
      nz = nz.add(dh.mul(d[1]));
    }
    m.positionNode = pg.add(off);
    const nl = varying(normalize(vec3(nx.negate(), 1, nz.negate())));
    m.normalNode = transformNormalToView(nl);
    const view = normalize(cameraPosition.sub(positionWorld));
    const nw = normalize(modelWorldMatrix.mul(vec4(nl, 0)).xyz);
    const fres = pow(float(1).sub(clamp(view.dot(nw), 0, 1)), 5).mul(0.96).add(0.04);
    const deep = new THREE.Color(color).multiplyScalar(0.55);
    const sky = new THREE.Color(P.sky);
    m.colorNode = mix(vec3(deep.r, deep.g, deep.b), vec3(sky.r, sky.g, sky.b), fres);
    m.opacityNode = mix(float(0.55), float(0.95), fres);
    const g = new THREE.CircleGeometry(r, 48).rotateX(-Math.PI / 2);
    const me = new THREE.Mesh(g, m);
    me.receiveShadow = true;
    me.raycast = noRaycast;
    return me;
  }, [tU, r, color, chop, wind]);
  return <primitive object={mesh} position={B(...at)} />;
};
