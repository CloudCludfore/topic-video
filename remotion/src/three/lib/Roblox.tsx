// Nhân vật kiểu Roblox R6 bằng three.js: các khối hộp lồng trong group, "rig" = xoay group quanh khớp.
// Hệ trục: nhân vật nhìn về +Z, trên là +Y, tay trái nhân vật ở +X. Đơn vị gốc: chân 2, thân 2, đầu ~1.2 (cao ~5.3).
// Khớp: hông (0,2,0), vai (±1.5,3.95,0), cổ (0,4,0). Bàn tay ở toạ độ cục bộ (0,-2,0) của group tay.
import type { ReactNode } from "react";
import * as THREE from "three";
import { Box, R, type V3, plastic } from "./kit";
import { NguoiPhim, nguoiMoi } from "./nguoi";

export type Face = "happy" | "laugh" | "smile" | "surprised" | "shock" | "sleep" | "stern";
export type Hair = "spiky" | "bob" | "short" | "gray" | "pigtails" | "cap" | "none";

export type Look = {
  skin: string;
  shirt: string;
  sleeve?: string;
  pants: string;
  shoes: string;
  trim?: string; // cổ áo
  belt?: string;
  hair: Hair;
  hairColor: string;
  hairLight?: string;
  headScale?: number;
  face: Face;
  badge?: boolean;
  bags?: boolean; // quầng thâm mắt
};

/** Góc khớp (radian). armX âm = giơ tay ra trước/lên; armZ dương = dang tay trái ra ngoài. legX âm = đá chân ra trước. */
export type Pose = {
  armL?: V3;
  armR?: V3;
  legL?: V3;
  legR?: V3;
  head?: V3;
  torso?: V3; // nghiêng cả thân trên quanh hông
};

// ---------- mặt: decal vẽ canvas, cache theo (biểu cảm, quầng thâm) ----------
const faceCache = new Map<string, THREE.CanvasTexture>();
/** blink: nhắm mắt (chớp). mouth: 0 = miệng mặc định của biểu cảm, 1..3 = đang nói, miệng mở to dần. */
const faceTexture = (face: Face, bags: boolean, blink = false, mouth = 0) => {
  const key = `${face}|${bags}|${blink}|${mouth}`;
  const hit = faceCache.get(key);
  if (hit) return hit;
  const cv = document.createElement("canvas");
  cv.width = cv.height = 256;
  const c = cv.getContext("2d")!;
  c.lineCap = "round";
  c.lineJoin = "round";
  const ink = "#1d1d22";
  c.strokeStyle = ink;
  c.fillStyle = ink;
  const closedEyes = () => {
    c.lineWidth = 10;
    for (const x of [86, 170]) {
      c.beginPath();
      c.moveTo(x - 18, 110);
      c.quadraticCurveTo(x, 118, x + 18, 110);
      c.stroke();
    }
  };
  const talkMouth = (lvl: number) => {
    c.fillStyle = ink;
    c.beginPath();
    c.ellipse(128, 168, 20 + lvl * 2, 5 + lvl * 8, 0, 0, Math.PI * 2);
    c.fill();
    c.fillStyle = "#e8546a";
    c.beginPath();
    c.ellipse(128, 171 + lvl * 3, 12, 1 + lvl * 3.5, 0, 0, Math.PI * 2);
    c.fill();
    c.fillStyle = ink;
  };
  const eyesOval = (ry = 20) => {
    if (blink) return closedEyes();
    for (const x of [86, 170]) {
      c.fillStyle = ink;
      c.beginPath();
      c.ellipse(x, 108, 15, ry, 0, 0, Math.PI * 2);
      c.fill();
      c.fillStyle = "#ffffff";
      c.beginPath();
      c.arc(x - 5, 100, 5, 0, Math.PI * 2);
      c.fill();
    }
    c.fillStyle = ink;
  };
  const eyesArc = (down: boolean) => {
    c.lineWidth = 11;
    for (const x of [86, 170]) {
      c.beginPath();
      if (down) c.arc(x, 100, 20, Math.PI * 0.15, Math.PI * 0.85);
      else c.arc(x, 114, 21, Math.PI * 1.12, Math.PI * 1.88);
      c.stroke();
    }
  };
  const cheeks = () => {
    c.fillStyle = "rgba(255,120,140,0.42)";
    for (const x of [60, 196]) {
      c.beginPath();
      c.ellipse(x, 148, 18, 10, 0, 0, Math.PI * 2);
      c.fill();
    }
    c.fillStyle = ink;
  };
  const openSmile = (open: number) => {
    c.fillStyle = ink;
    c.beginPath();
    c.moveTo(84, 160);
    c.quadraticCurveTo(128, 160 + open * 2, 172, 160);
    c.closePath();
    c.fill();
    c.fillStyle = "#e8546a";
    c.beginPath();
    c.ellipse(128, 160 + open * 0.72, 22, open * 0.3, 0, 0, Math.PI * 2);
    c.fill();
    c.fillStyle = ink;
  };
  if (bags) {
    c.fillStyle = "rgba(74,42,90,0.75)";
    for (const x of [86, 170]) {
      c.beginPath();
      c.ellipse(x, 140, 22, 7, 0, 0, Math.PI * 2);
      c.fill();
    }
    c.fillStyle = ink;
  }
  switch (face) {
    case "happy":
      eyesArc(false);
      cheeks();
      openSmile(mouth ? 14 + mouth * 12 : 30);
      break;
    case "laugh":
      eyesArc(false);
      cheeks();
      openSmile(mouth ? 30 + mouth * 8 : 46);
      break;
    case "smile":
      eyesOval(18);
      cheeks();
      if (mouth) {
        openSmile(10 + mouth * 12);
        break;
      }
      c.lineWidth = 10;
      c.beginPath();
      c.arc(128, 150, 36, Math.PI * 0.18, Math.PI * 0.82);
      c.stroke();
      break;
    case "surprised":
    case "shock": {
      eyesOval(face === "shock" ? 24 : 21);
      c.lineWidth = 9;
      for (const x of [86, 170]) {
        c.beginPath();
        c.moveTo(x - 20, 64);
        c.quadraticCurveTo(x, 44, x + 20, 64);
        c.stroke();
      }
      c.beginPath();
      c.ellipse(128, 184, face === "shock" ? 24 : 20, (face === "shock" ? 32 : 26) * (mouth ? 0.55 + mouth * 0.15 : 1), 0, 0, Math.PI * 2);
      c.fill();
      c.fillStyle = "#e8546a";
      c.beginPath();
      c.ellipse(128, 198, 13, 10, 0, 0, Math.PI * 2);
      c.fill();
      break;
    }
    case "sleep":
      eyesArc(true);
      c.lineWidth = 9;
      c.beginPath();
      c.moveTo(108, 176);
      c.quadraticCurveTo(128, 168, 148, 176);
      c.stroke();
      break;
    case "stern":
      eyesOval(16);
      c.lineWidth = 14;
      c.beginPath();
      c.moveTo(60, 66);
      c.lineTo(108, 84);
      c.moveTo(196, 66);
      c.lineTo(148, 84);
      c.stroke();
      if (mouth) {
        talkMouth(mouth);
        break;
      }
      c.lineWidth = 10;
      c.beginPath();
      c.moveTo(100, 176);
      c.lineTo(156, 172);
      c.stroke();
      break;
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  faceCache.set(key, t);
  return t;
};

const FaceDecal = ({ face, bags, size, blink, mouth }: { face: Face; bags: boolean; size: number; blink?: boolean; mouth?: number }) => (
  <mesh renderOrder={1}>
    <planeGeometry args={[size, size]} />
    <meshStandardMaterial
      map={faceTexture(face, bags, blink, mouth)}
      transparent
      roughness={0.6}
      polygonOffset
      polygonOffsetFactor={-2}
      depthWrite={false}
    />
  </mesh>
);

// ---------- tóc ----------
const SpikyHair = ({ base, light }: { base: string; light: string }) => {
  const spikes: [V3, number, number, number, number][] = [
    [[-0.3, 0.62, 0.22], R(28), R(24), 0.2, 0.55],
    [[0.0, 0.66, 0.26], R(32), 0, 0.22, 0.62],
    [[0.3, 0.62, 0.22], R(28), R(-24), 0.2, 0.55],
    [[-0.28, 0.68, -0.05], R(-6), R(30), 0.23, 0.8],
    [[0.0, 0.72, -0.02], R(-4), 0, 0.25, 0.95],
    [[0.28, 0.68, -0.05], R(-6), R(-30), 0.23, 0.8],
    [[-0.2, 0.62, -0.32], R(-48), R(16), 0.22, 0.7],
    [[0.2, 0.62, -0.32], R(-48), R(-16), 0.22, 0.7],
    [[-0.5, 0.5, 0.0], R(0), R(70), 0.17, 0.5],
    [[0.5, 0.5, 0.0], R(0), R(-70), 0.17, 0.5],
  ];
  const mBase = plastic(base, 0.55);
  const mLight = plastic(light, 0.45);
  return (
    <group>
      <Box size={[1.32, 0.24, 1.32]} pos={[0, 0.6, 0]} mat={mBase} r={0.08} />
      <Box size={[1.32, 0.7, 0.32]} pos={[0, 0.3, -0.52]} mat={mBase} r={0.06} />
      {spikes.map(([p, rx, rz, r, h], i) => {
        const e = new THREE.Euler(rx, 0, rz);
        const ax = new THREE.Vector3(0, 1, 0).applyEuler(e);
        const c = new THREE.Vector3(...p).addScaledVector(ax, h / 2);
        const tip = new THREE.Vector3(...p).addScaledVector(ax, h * 0.8);
        return (
          <group key={i}>
            <mesh position={c} rotation={e} material={mBase} castShadow>
              <coneGeometry args={[r, h, 4, 1]} />
            </mesh>
            <mesh position={tip} rotation={e} material={mLight} castShadow>
              <coneGeometry args={[r * 0.42, h * 0.4, 4, 1]} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

const CapHair = ({ color, back = 0.5, sides = true }: { color: string; back?: number; sides?: boolean }) => {
  const m = plastic(color, 0.6);
  return (
    <group>
      <Box size={[1.34, 0.3, 1.34]} pos={[0, 0.6, -0.01]} mat={m} r={0.12} />
      <Box size={[1.34, back + 0.3, 0.26]} pos={[0, 0.5 - back / 2, -0.58]} mat={m} r={0.08} />
      {sides && (
        <>
          <Box size={[0.16, 0.5, 1.1]} pos={[-0.64, 0.38, -0.08]} mat={m} r={0.06} />
          <Box size={[0.16, 0.5, 1.1]} pos={[0.64, 0.38, -0.08]} mat={m} r={0.06} />
        </>
      )}
    </group>
  );
};

const HairBlock = ({ look }: { look: Look }) => {
  const m = plastic(look.hairColor, 0.6);
  switch (look.hair) {
    case "spiky":
      return <SpikyHair base={look.hairColor} light={look.hairLight ?? "#fff1a8"} />;
    case "bob":
      return (
        <group>
          <Box size={[1.4, 0.36, 1.4]} pos={[0, 0.58, -0.02]} mat={m} r={0.16} />
          <Box size={[0.22, 1.05, 1.3]} pos={[-0.66, 0.08, -0.04]} mat={m} r={0.08} />
          <Box size={[0.22, 1.05, 1.3]} pos={[0.66, 0.08, -0.04]} mat={m} r={0.08} />
          <Box size={[1.4, 1.1, 0.26]} pos={[0, 0.08, -0.62]} mat={m} r={0.1} />
          <Box size={[1.2, 0.24, 0.2]} pos={[0, 0.42, 0.6]} mat={m} r={0.08} rot={[0, 0, R(-6)]} />
          <mesh position={[0, 0.72, -0.55]} material={m} castShadow>
            <sphereGeometry args={[0.36, 16, 12]} />
          </mesh>
        </group>
      );
    case "short":
      return <CapHair color={look.hairColor} back={0.6} />;
    case "gray":
      return (
        <group>
          <CapHair color={look.hairColor} back={0.9} />
          <Box size={[1.1, 0.2, 0.3]} pos={[0, 0.66, 0.5]} mat={m} r={0.08} rot={[R(-14), 0, 0]} />
        </group>
      );
    case "pigtails":
      return (
        <group>
          <CapHair color={look.hairColor} back={0.5} />
          {[-1, 1].map((s) => (
            <group key={s} position={[s * 0.78, 0.25, -0.15]} rotation={[0, 0, s * R(-28)]}>
              <mesh material={m} castShadow position={[0, -0.35, 0]}>
                <cylinderGeometry args={[0.2, 0.12, 0.9, 12]} />
              </mesh>
              <mesh position={[0, 0.12, 0]} castShadow>
                <sphereGeometry args={[0.14, 12, 8]} />
                <meshStandardMaterial color="#ff4d8b" roughness={0.4} />
              </mesh>
            </group>
          ))}
        </group>
      );
    case "cap":
      return (
        <group>
          <mesh position={[0, 0.52, 0]} castShadow material={m}>
            <sphereGeometry args={[0.7, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
          </mesh>
          <Box size={[1.0, 0.07, 0.6]} pos={[0, 0.52, 0.8]} mat={m} r={0.03} />
        </group>
      );
    default:
      return null;
  }
};

export type CharProps = {
  look: Look;
  pose?: Pose;
  pos?: V3;
  rotY?: number;
  scale?: number;
  face?: Face; // đổi biểu cảm theo khung
  blink?: boolean; // nhắm mắt khung này (chớp mắt)
  mouth?: number; // 0 = miệng của biểu cảm, 1..3 = đang nói (mở to dần)
  name?: string; // tên vai (bước kiểm chồng hình in ra tên này)
  sitting?: boolean; // đang ngồi (bước kiểm bỏ qua chạm ghế/sofa)
  talking?: boolean; // đang nói (bước kiểm bố cục: người đang nói không được bị che)
  lift?: number; // nâng cả người (toạ độ gốc, trước scale): nhảy, nhún khi đi
  squash?: number; // 1 = bình thường; <1 bẹp xuống (tiếp đất), >1 vươn cao (bật nhảy)
  head?: ReactNode; // gắn vào đầu (toạ độ cục bộ: tâm đầu)
  body?: ReactNode; // gắn vào thân trên (toạ độ như thân: hông ở y=2, vai y≈4)
  hip?: ReactNode; // gắn vào hông (không theo torso)
  handR?: ReactNode; // gắn vào bàn tay phải (gốc toạ độ = bàn tay)
  handL?: ReactNode;
};

export const RobloxChar = ({ look, pose = {}, pos = [0, 0, 0], rotY = 0, scale = 1, face, blink, mouth, name, sitting, talking, lift = 0, squash = 1, head, body, hip, handR, handL }: CharProps) => {
  const phim = nguoiMoi();
  const skin = plastic(look.skin, 0.42);
  const shirt = plastic(look.shirt, 0.55);
  const sleeve = plastic(look.sleeve ?? look.shirt, 0.55);
  const pants = plastic(look.pants, 0.55);
  const shoes = plastic(look.shoes, 0.45);
  const hs = look.headScale ?? 1;
  const arm = (side: 1 | -1, rot: V3 = [0, 0, 0], hand?: ReactNode) => (
    <group position={[side * 1.5, 3.95, 0]} rotation={rot}>
      <Box size={[0.98, 0.72, 0.98]} pos={[0, -0.36, 0]} mat={sleeve} r={0.07} />
      <Box size={[0.94, 1.32, 0.94]} pos={[0, -1.32, 0]} mat={skin} r={0.1} />
      {hand && <group position={[0, -2, 0]}>{hand}</group>}
    </group>
  );
  const leg = (side: 1 | -1, rot: V3 = [0, 0, 0]) => (
    <group position={[side * 0.5, 2, 0]} rotation={rot}>
      <Box size={[0.98, 1.66, 0.98]} pos={[0, -0.83, 0]} mat={pants} r={0.06} />
      <Box size={[1.0, 0.36, 1.08]} pos={[0, -1.82, 0.04]} mat={shoes} r={0.08} />
      <Box size={[0.7, 0.06, 0.02]} pos={[0, -1.84, 0.59]} color="#ffffff" r={0} shadow={false} />
    </group>
  );
  return (
    <group position={pos} rotation={[0, rotY, 0]} scale={scale} userData={{ robo: { kind: "actor", name: name ?? `vai áo ${look.shirt}`, sit: !!sitting, lift, talk: !!talking } }}>
     <group position={[0, lift, 0]} scale={[1 / Math.sqrt(squash), squash, 1 / Math.sqrt(squash)]}>
      {phim ? <NguoiPhim {...{ look, pose, face, blink, mouth, head, body, hip, handR, handL }} /> : <>
      {leg(1, pose.legL)}
      {leg(-1, pose.legR)}
      {hip}
      <group position={[0, 2, 0]} rotation={pose.torso ?? [0, 0, 0]}>
        <group position={[0, -2, 0]}>
          <Box size={[2, 2, 1]} pos={[0, 3, 0]} mat={shirt} r={0.08} />
          {look.belt && (
            <>
              <Box size={[2.02, 0.2, 1.02]} pos={[0, 2.12, 0]} color={look.belt} r={0.03} />
              <Box size={[0.26, 0.24, 0.06]} pos={[0, 2.12, 0.52]} color="#f2c230" r={0.02} />
            </>
          )}
          {look.trim && (
            <>
              <Box size={[0.5, 0.1, 0.06]} pos={[-0.2, 3.84, 0.5]} rot={[0, 0, R(-35)]} color={look.trim} r={0.02} />
              <Box size={[0.5, 0.1, 0.06]} pos={[0.2, 3.84, 0.5]} rot={[0, 0, R(35)]} color={look.trim} r={0.02} />
            </>
          )}
          {look.badge && (
            <mesh position={[0.5, 3.4, 0.52]} rotation={[R(90), 0, 0]} castShadow>
              <cylinderGeometry args={[0.15, 0.15, 0.05, 5]} />
              <meshStandardMaterial color="#ffc62a" metalness={0.5} roughness={0.3} />
            </mesh>
          )}
          {body}
          {arm(1, pose.armL, handL)}
          {arm(-1, pose.armR, handR)}
          <group position={[0, 4, 0]} rotation={pose.head ?? [0, 0, 0]}>
            <group scale={hs}>
              <Box size={[0.5, 0.2, 0.5]} pos={[0, 0.08, 0]} mat={skin} r={0.04} />
              <group position={[0, 0.66, 0]}>
                <Box size={[1.22, 1.18, 1.18]} mat={skin} r={0.22} />
                <group position={[0, -0.04, 0.595]}>
                  <FaceDecal face={face ?? look.face} bags={!!look.bags} size={1.05} blink={blink} mouth={mouth} />
                </group>
                <HairBlock look={look} />
                {head}
              </group>
            </group>
          </group>
        </group>
      </group>
      </>}
     </group>
    </group>
  );
};
