// Đạo cụ và hiệu ứng của tập: bút chì khổng lồ, tờ đề, sơ đồ cột, chữ bật, lấp lánh, zzz, mưa, sao, vụn tẩy...
// Tất cả nhận t (giây, theo cả tập) hoặc tham số đã tính sẵn — không có trạng thái theo thời gian thực.
import { useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { Box, Label, R, type V3, clamp01, rng, smooth } from "./kit";

/** Bật nảy: 0 → 1.2 → 1 trong d giây từ t0. */
export const pop = (t: number, t0: number, d = 0.3) => {
  const u = clamp01((t - t0) / d);
  if (u <= 0) return 0;
  return u < 0.6 ? (u / 0.6) * 1.2 : 1.2 - ((u - 0.6) / 0.4) * 0.2;
};

export const GiantPencil = ({ len = 6, parts = 3, cover = 1 }: { len?: number; parts?: number; cover?: number }) => (
  // nằm theo trục X, tâm ở gốc; parts: số cán chổi đã nối; cover: 0..1 vỏ bút bọc ngoài
  <group>
    {Array.from({ length: parts }, (_, i) => (
      <mesh key={i} position={[-len / 2 + len / 6 + (i * len) / 3, 0, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.09, 0.09, len / 3 - 0.04, 10]} />
        <meshStandardMaterial color="#a0682f" />
      </mesh>
    ))}
    {Array.from({ length: Math.max(0, parts - 1) }, (_, i) => (
      <mesh key={`t${i}`} position={[-len / 2 + ((i + 1) * len) / 3, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.13, 0.13, 0.22, 12]} />
        <meshStandardMaterial color="#c9ced6" metalness={0.7} roughness={0.3} />
      </mesh>
    ))}
    {cover > 0 && (
      <group scale={[1, cover, cover]}>
        <mesh rotation={[0, 0, Math.PI / 2]} castShadow>
          <cylinderGeometry args={[0.22, 0.22, len - 1.0, 6]} />
          <meshStandardMaterial color="#ffcf3a" roughness={0.45} />
        </mesh>
        <mesh position={[-(len - 1.0) / 2 - 0.25, 0, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
          <cylinderGeometry args={[0.22, 0.22, 0.5, 16]} />
          <meshStandardMaterial color="#ff8fc0" roughness={0.6} />
        </mesh>
        <mesh position={[-(len - 1.0) / 2 + 0.05, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.24, 0.24, 0.16, 16]} />
          <meshStandardMaterial color="#c9ced6" metalness={0.7} roughness={0.3} />
        </mesh>
        <mesh position={[(len - 1.0) / 2 + 0.3, 0, 0]} rotation={[0, 0, -Math.PI / 2]} castShadow>
          <coneGeometry args={[0.22, 0.6, 6]} />
          <meshStandardMaterial color="#f0c896" roughness={0.7} />
        </mesh>
        <mesh position={[(len - 1.0) / 2 + 0.54, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
          <coneGeometry args={[0.07, 0.15, 6]} />
          <meshStandardMaterial color="#1d1d22" />
        </mesh>
      </group>
    )}
  </group>
);

/** Đầu chổi rơm vàng. */
export const BroomHead = ({ pos, rot = [0, 0, 0] }: { pos: V3; rot?: V3 }) => (
  <group position={pos} rotation={rot}>
    <mesh castShadow>
      <coneGeometry args={[0.32, 0.7, 10]} />
      <meshStandardMaterial color="#e8c35a" roughness={0.9} />
    </mesh>
  </group>
);

type Sheet = "blank" | "de" | "chart" | "pole" | "ten" | "three" | "poles";
const sheetTex = new Map<string, THREE.CanvasTexture>();
/** Tờ giấy vẽ bằng canvas theo loại; n = số cột/cột điện đã hiện; erase = số vết tẩy. */
const sheetTexture = (kind: Sheet, n: number, erase: number) => {
  const key = `${kind}|${n}|${erase}`;
  const hit = sheetTex.get(key);
  if (hit) return hit;
  const W = 512;
  const H = 368;
  const cv = document.createElement("canvas");
  cv.width = W;
  cv.height = H;
  const c = cv.getContext("2d")!;
  c.fillStyle = "#fffdf6";
  c.fillRect(0, 0, W, H);
  const font = (s: number) => `900 ${s}px "Segoe UI Black", "Segoe UI", Arial`;
  c.textAlign = "center";
  c.textBaseline = "middle";
  const axes = () => {
    c.strokeStyle = "#1d1d22";
    c.lineWidth = 4;
    c.beginPath();
    c.moveTo(60, 90);
    c.lineTo(60, 320);
    c.lineTo(470, 320);
    c.stroke();
  };
  const pole = (x: number, base: number, h: number, w = 3) => {
    c.strokeStyle = "#1d1d22";
    c.lineWidth = w;
    c.beginPath();
    c.moveTo(x, base);
    c.lineTo(x, base - h);
    c.moveTo(x - h * 0.28, base - h * 0.82);
    c.lineTo(x + h * 0.28, base - h * 0.82);
    c.moveTo(x - h * 0.2, base - h * 0.62);
    c.lineTo(x + h * 0.2, base - h * 0.62);
    c.stroke();
    c.fillStyle = "#1d1d22";
    for (const dx of [-h * 0.28, h * 0.28]) {
      c.beginPath();
      c.arc(x + dx, base - h * 0.86, w + 2, 0, Math.PI * 2);
      c.fill();
    }
  };
  const rand = rng(5);
  for (let i = 0; i < erase; i++) {
    c.fillStyle = `rgba(120,120,130,${0.15 + rand() * 0.15})`;
    c.beginPath();
    c.ellipse(60 + rand() * 400, 70 + rand() * 260, 30 + rand() * 50, 14 + rand() * 20, rand() * 3, 0, Math.PI * 2);
    c.fill();
  }
  switch (kind) {
    case "de":
      c.fillStyle = "#e84a3c";
      c.fillRect(0, 0, W, 70);
      c.fillStyle = "#ffffff";
      c.font = font(46);
      c.fillText("ĐỀ BÀI", W / 2, 37);
      c.fillStyle = "#1d1d22";
      c.font = font(40);
      c.fillText("VẼ SƠ ĐỒ", W / 2, 120);
      c.fillText("TIỀN ĐIỆN THÁNG NÀY", W / 2, 170);
      axes();
      c.fillStyle = "#ffd84a";
      c.beginPath();
      c.moveTo(400, 200);
      c.lineTo(360, 270);
      c.lineTo(392, 268);
      c.lineTo(372, 330);
      c.lineTo(430, 240);
      c.lineTo(398, 242);
      c.closePath();
      c.fill();
      c.strokeStyle = "#b08a10";
      c.lineWidth = 3;
      c.stroke();
      break;
    case "chart": {
      c.fillStyle = "#e8231f";
      c.font = font(44);
      c.fillText("TIỀN ĐIỆN", W / 2, 46);
      axes();
      const cols = ["#3fd0ff", "#ffd23a", "#ff4d6d", "#7be06a", "#b07bff", "#ff9a1f"];
      const hs = [110, 170, 140, 210, 120, 190];
      for (let i = 0; i < Math.min(n, 6); i++) {
        c.fillStyle = cols[i];
        c.fillRect(90 + i * 62, 320 - hs[i], 44, hs[i]);
        c.strokeStyle = "#1d1d22";
        c.lineWidth = 3;
        c.strokeRect(90 + i * 62, 320 - hs[i], 44, hs[i]);
      }
      break;
    }
    case "pole":
      pole(W / 2, 250, 90, 4);
      break;
    case "ten":
      c.fillStyle = "#e8231f";
      c.font = font(200);
      c.fillText("10", 190, 190);
      c.strokeStyle = "rgba(29,29,34,0.35)";
      c.lineWidth = 4;
      for (let i = 0; i < 6; i++) {
        c.beginPath();
        c.moveTo(330, 90 + i * 40);
        c.lineTo(480, 90 + i * 40);
        c.stroke();
      }
      break;
    case "three":
      pole(330, 300, 80, 3);
      c.fillStyle = "#e8231f";
      c.font = font(200);
      c.fillText("3", 120, 160);
      if (n > 0) {
        c.save();
        c.translate(300, 120);
        c.rotate(-0.12);
        c.font = `italic 900 40px "Segoe UI Black", Arial`;
        c.fillText("Hứa nhiều,", 0, -24);
        c.fillText("làm ít", 20, 26);
        c.restore();
      }
      break;
    case "poles":
      for (let i = 0; i < Math.min(n, 6); i++) pole(70 + i * 75, 300, 120, 4);
      if (n > 1) {
        c.strokeStyle = "#1d1d22";
        c.lineWidth = 2;
        c.beginPath();
        for (let i = 0; i < Math.min(n, 6) - 1; i++) {
          c.moveTo(70 + i * 75 + 34, 300 - 103);
          c.quadraticCurveTo(70 + i * 75 + 37, 300 - 80, 70 + (i + 1) * 75 - 34, 300 - 103);
        }
        c.stroke();
      }
      break;
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  sheetTex.set(key, t);
  return t;
};

/** Tờ giấy nằm phẳng (mặt nhìn lên +Y) hoặc đứng (upright). Kích thước gốc 1.6 x 1.15. */
export const Paper = ({ kind = "blank", n = 0, erase = 0, pos = [0, 0, 0], rot = [0, 0, 0], w = 1.6, upright }: {
  kind?: Sheet; n?: number; erase?: number; pos?: V3; rot?: V3; w?: number; upright?: boolean;
}) => (
  <group position={pos} rotation={rot}>
    <mesh rotation={upright ? [0, 0, 0] : [-Math.PI / 2, 0, 0]} receiveShadow castShadow>
      <planeGeometry args={[w, w * 0.72]} />
      <meshStandardMaterial map={sheetTexture(kind, n, erase)} roughness={0.8} side={THREE.DoubleSide} />
    </mesh>
  </group>
);

/** Phần khung hình chữ nổi được phép chiếm (toạ độ NDC, 1 = mép). */
const POP_SAFE = 0.92;
/**
 * Chữ nổi (viền đen + chữ màu). Chữ dài tự thu nhỏ cho vừa w×h; nếu tâm chữ ở trong khung hình mà mép bị tràn ra
 * ngoài thì tự dịch (và thu nhỏ khi quá rộng) để đọc được hết.
 */
export const PopText = ({ lines, pos, s, color = "#ffd84a", w = 3, h = 1.2 }: { lines: string[]; pos: V3; s: number; color?: string; w?: number; h?: number }) => {
  const outer = useRef<THREE.Group>(null);
  const inner = useRef<THREE.Group>(null);
  const camera = useThree((st) => st.camera);
  useFrame(() => {
    const o = outer.current, g = inner.current;
    if (!o || !g) return;
    g.position.set(0, 0, 0);
    g.scale.setScalar(s);
    const cam = camera as THREE.PerspectiveCamera;
    if (!cam.isPerspectiveCamera) return;
    cam.updateMatrixWorld();
    o.updateWorldMatrix(true, false);
    const c = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld);
    const depth = -c.clone().applyMatrix4(cam.matrixWorldInverse).z;
    const n = c.clone().project(cam);
    if (depth <= cam.near || Math.abs(n.x) > 1 || Math.abs(n.y) > 1) return; // cố ý để ngoài khung
    // khung bao của chữ trên màn hình, tính ở cỡ đầy đủ (s = 1) để chữ không trượt trong lúc bật ra
    const box = (k: number) => {
      const b = new THREE.Box2();
      for (const x of [-w / 2, w / 2]) for (const y of [-h / 2, h / 2]) {
        const v = new THREE.Vector3(x * k, y * k, 0).applyMatrix4(o.matrixWorld).project(cam);
        b.expandByPoint(new THREE.Vector2(v.x, v.y));
      }
      return b;
    };
    let b = box(1);
    const size = b.getSize(new THREE.Vector2());
    const k = Math.min(1, (2 * POP_SAFE) / size.x, (2 * POP_SAFE) / size.y);
    if (k < 1) b = box(k);
    const push = (lo: number, hi: number) => (hi > POP_SAFE ? POP_SAFE - hi : lo < -POP_SAFE ? -POP_SAFE - lo : 0);
    const dx = push(b.min.x, b.max.x), dy = push(b.min.y, b.max.y);
    g.scale.setScalar(s * k);
    if (!dx && !dy) return;
    const e = cam.projectionMatrix.elements;
    const d = new THREE.Vector3((dx * depth) / e[0], (dy * depth) / e[5], 0).transformDirection(cam.matrixWorld)
      .multiplyScalar(Math.hypot((dx * depth) / e[0], (dy * depth) / e[5]));
    g.position.copy(o.worldToLocal(c.add(d)));
  });
  if (s <= 0.001) return null;
  return (
    <group ref={outer} position={pos}>
      <group ref={inner} scale={s}>
        <Label lines={lines} size={[w, h]} basic opts={{ size: 120, color, stroke: "#1d1d22", strokeW: 22 }} />
      </group>
    </group>
  );
};

/** Lấp lánh: các ngôi sao nhỏ bung ra từ một điểm trong ~0.5 s sau t0. */
export const Sparkles = ({ t, t0, pos, n = 10, r = 0.9, color = "#fff2a0" }: { t: number; t0: number; pos: V3; n?: number; r?: number; color?: string }) => {
  const u = (t - t0) / 0.6;
  if (u < 0 || u > 1) return null;
  const rand = rng(Math.round(t0 * 100));
  return (
    <group position={pos}>
      {Array.from({ length: n }, (_, i) => {
        const a = rand() * Math.PI * 2;
        const b = (rand() - 0.5) * 2;
        const d = r * smooth(u) * (0.5 + rand() * 0.5);
        return (
          <mesh key={i} position={[Math.cos(a) * d, b * d * 0.6, Math.sin(a) * d]} scale={(1 - u) * 0.12} rotation={[0, 0, a]}>
            <octahedronGeometry args={[1, 0]} />
            <meshBasicMaterial color={color} toneMapped={false} />
          </mesh>
        );
      })}
    </group>
  );
};

/** Bụi phụt ra khi va chạm. */
export const DustPuffs = ({ t, t0, pos, n = 7 }: { t: number; t0: number; pos: V3; n?: number }) => {
  const u = (t - t0) / 0.7;
  if (u < 0 || u > 1) return null;
  return (
    <group position={pos}>
      {Array.from({ length: n }, (_, i) => {
        const a = (i / n) * Math.PI * 2;
        const d = smooth(u) * 0.9;
        return (
          <mesh key={i} position={[Math.cos(a) * d, u * 0.3, Math.sin(a) * d]} scale={0.12 + u * 0.18}>
            <sphereGeometry args={[1, 10, 8]} />
            <meshStandardMaterial color="#f2efe8" transparent opacity={0.8 * (1 - u)} depthWrite={false} />
          </mesh>
        );
      })}
    </group>
  );
};

/** "Z z z" trôi lên (lặp). */
export const Zzz = ({ t, pos, size = 1 }: { t: number; pos: V3; size?: number }) => (
  <group position={pos} scale={size}>
    {[0, 1, 2].map((i) => {
      const ph = (((t * 0.6 + i / 3) % 1) + 1) % 1;
      return (
        <group key={i} position={[ph * 0.5, ph * 1.3, 0]} scale={0.4 + ph * 0.5}>
          <Label lines={["Z"]} size={[0.6, 0.6]} basic opts={{ size: 200, color: "#ffffff", stroke: "#3a4a8a", strokeW: 24 }} />
        </group>
      );
    })}
  </group>
);

/** Tia sáng xoay sau lưng (kiểu "trùm cuối"). */
export const Rays = ({ t, pos, n = 14, len = 7, color = "#ff2a2a" }: { t: number; pos: V3; n?: number; len?: number; color?: string }) => (
  <group position={pos} rotation={[0, 0, t * 0.6]}>
    {Array.from({ length: n }, (_, i) => (
      <mesh key={i} rotation={[0, 0, (i / n) * Math.PI * 2]} position={[0, 0, 0]}>
        <planeGeometry args={[0.5, len]} />
        <meshBasicMaterial color={color} transparent opacity={0.45} toneMapped={false} depthWrite={false} side={THREE.DoubleSide} />
      </mesh>
    ))}
  </group>
);

/** Ngôi sao 5 cánh đùn dày. */
const starShape = (() => {
  const s = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? 0.42 : 1;
    const a = (i / 10) * Math.PI * 2 + Math.PI / 2;
    if (i === 0) s.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    else s.lineTo(Math.cos(a) * r, Math.sin(a) * r);
  }
  s.closePath();
  return s;
})();
export const Star = ({ pos, s = 1, spin = 0, color = "#e8231f" }: { pos: V3; s?: number; spin?: number; color?: string }) =>
  s > 0.001 ? (
    <mesh position={pos} scale={s} rotation={[0, spin, 0]} castShadow>
      <extrudeGeometry args={[starShape, { depth: 0.25, bevelEnabled: true, bevelSize: 0.05, bevelThickness: 0.05, bevelSegments: 2 }]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.35} roughness={0.35} />
    </mesh>
  ) : null;

/** Hoa giấy rơi trong vùng quanh pos. */
export const Confetti = ({ t, t0, pos, n = 40, spread = 3 }: { t: number; t0: number; pos: V3; n?: number; spread?: number }) => {
  const u = t - t0;
  if (u < 0) return null;
  const rand = rng(Math.round(t0 * 10));
  const cols = ["#ff4d6d", "#ffd23a", "#3fd0ff", "#7be06a", "#b07bff"];
  return (
    <group position={pos}>
      {Array.from({ length: n }, (_, i) => {
        const x = (rand() - 0.5) * spread;
        const z = (rand() - 0.5) * spread;
        const v = 1.2 + rand();
        const y = 1.5 + rand() * 0.8 - u * v;
        return (
          <mesh key={i} position={[x + Math.sin(u * 4 + i) * 0.15, y, z]} rotation={[u * 5 + i, u * 3, i]}>
            <planeGeometry args={[0.12, 0.07]} />
            <meshBasicMaterial color={cols[i % 5]} side={THREE.DoubleSide} />
          </mesh>
        );
      })}
    </group>
  );
};

/** Mây xám đổ mưa. */
export const RainCloud = ({ t, pos, on }: { t: number; pos: V3; on: number }) =>
  on > 0 ? (
    <group position={pos} scale={on}>
      {[[-0.45, 0, 0.42], [0, 0.18, 0.55], [0.45, 0, 0.42]].map(([x, y, r], i) => (
        <mesh key={i} position={[x, y, 0]}>
          <sphereGeometry args={[r, 16, 12]} />
          <meshStandardMaterial color="#8d939e" roughness={0.9} />
        </mesh>
      ))}
      {Array.from({ length: 12 }, (_, i) => {
        const ph = (((t * 2.4 + i / 12) % 1) + 1) % 1;
        return <Box key={i} size={[0.03, 0.25, 0.03]} pos={[-0.7 + (i % 6) * 0.28, -0.3 - ph * 1.6, (i < 6 ? -0.15 : 0.15)]} color="#6fb4ff" r={0} shadow={false} />;
      })}
    </group>
  ) : null;

/** Vụn tẩy xuất hiện dần (0..1). */
export const Crumbs = ({ amount, pos, spread = [1.4, 0.8] as [number, number], floor }: { amount: number; pos: V3; spread?: [number, number]; floor?: boolean }) => {
  const rand = rng(21);
  const n = Math.round(60 * clamp01(amount));
  return (
    <group position={pos}>
      {Array.from({ length: 60 }, (_, i) => {
        const x = (rand() - 0.5) * spread[0];
        const z = (rand() - 0.5) * spread[1];
        const r = rand();
        if (i >= n) return null;
        return <Box key={i} size={[0.08, 0.05, 0.06]} pos={[x, floor ? 0.03 : 0.03 + r * 0.05, z]} rot={[0, r * 3, 0]} color={r > 0.5 ? "#ff9ac4" : "#9a9aa4"} r={0} shadow={false} />;
      })}
    </group>
  );
};

/** Tháp vở xanh; nhãn trên cùng "BÀI TẬP VỀ NHÀ". */
export const BookTower = ({ pos, n = 12 }: { pos: V3; n?: number }) => (
  <group position={pos}>
    {Array.from({ length: n }, (_, i) => (
      <Box key={i} size={[0.8, 0.12, 0.6]} pos={[Math.sin(i * 1.7) * 0.05, 0.06 + i * 0.13, Math.cos(i * 1.3) * 0.04]} rot={[0, Math.sin(i) * 0.15, 0]} color={i % 3 ? "#3fa0ff" : "#2f86e0"} r={0.02} />
    ))}
    <Label lines={["BÀI TẬP", "VỀ NHÀ"]} size={[0.74, 0.5]} pos={[0, n * 0.13 + 0.07, 0]} rot={[-Math.PI / 2, 0, 0]} opts={{ size: 110, color: "#ffffff" }} />
  </group>
);

/** Hộp nước cam có ống hút (cầm tay). */
export const JuiceBox = () => (
  <group position={[0, -0.1, 0.25]}>
    <Box size={[0.35, 0.5, 0.25]} color="#ff9a1f" r={0.04} />
    <mesh position={[0.08, 0.38, 0]} rotation={[0, 0, R(-15)]}>
      <cylinderGeometry args={[0.025, 0.025, 0.35, 8]} />
      <meshStandardMaterial color="#ffffff" />
    </mesh>
  </group>
);

/** Dấu hỏi 3D (nhãn có viền). */
export const QMark = ({ pos, s }: { pos: V3; s: number }) =>
  s > 0.001 ? (
    <group position={pos} scale={s}>
      <Label lines={["?"]} size={[1.4, 1.6]} basic opts={{ size: 300, color: "#ff9a1f", stroke: "#1d1d22", strokeW: 26 }} />
    </group>
  ) : null;

/** Rung camera: trả về độ lệch (seed theo khung). */
export const shake = (t: number, t0: number, t1: number, amp: number): V3 => {
  if (t < t0 || t > t1) return [0, 0, 0];
  const k = 1 - (t - t0) / (t1 - t0);
  const f = Math.round(t * 30);
  const r = rng(f * 7 + 1);
  return [(r() - 0.5) * 2 * amp * k, (r() - 0.5) * 2 * amp * k, (r() - 0.5) * 2 * amp * k];
};

export const flutter = (t: number, period: number, amp: number, phase = 0) => Math.sin(((t * 30) / period) * Math.PI * 2 + phase) * amp;

