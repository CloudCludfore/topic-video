// Nhân vật kiểu Roblox R6 bằng three.js: các khối hộp lồng trong group, "rig" = xoay group quanh khớp.
// Hệ trục: nhân vật nhìn về +Z, trên là +Y, tay trái nhân vật ở +X. Đơn vị gốc: chân 2, thân 2, đầu ~1.25.
import * as THREE from "three";
import { Box, R, type V3, plastic, useCanvasTexture } from "./kit";

export type Face = "happy" | "laugh" | "surprised";

export type Look = {
  skin: string;
  shirt: string;
  sleeve?: string;
  pants: string;
  shoes: string;
  trim?: string; // cổ áo
  belt?: string;
  hair: "spiky" | "bob";
  hairColor: string;
  hairLight?: string;
  headScale?: number;
  face: Face;
  badge?: boolean;
};

/** Góc khớp (radian). armX âm = giơ tay ra trước/lên; armZ dương = dang sang ngang (tay trái). */
export type Pose = {
  armL?: V3;
  armR?: V3;
  legL?: V3;
  legR?: V3;
  head?: V3;
  torso?: V3; // nghiêng cả thân trên quanh hông
};

const FaceDecal = ({ face, size }: { face: Face; size: number }) => {
  const tex = useCanvasTexture(256, 256, (c) => {
    c.clearRect(0, 0, 256, 256);
    c.lineCap = "round";
    c.lineJoin = "round";
    c.strokeStyle = "#1d1d22";
    c.fillStyle = "#1d1d22";
    if (face === "surprised") {
      for (const x of [86, 170]) {
        c.beginPath();
        c.ellipse(x, 104, 17, 22, 0, 0, Math.PI * 2);
        c.fill();
        c.fillStyle = "#ffffff";
        c.beginPath();
        c.arc(x - 5, 96, 6, 0, Math.PI * 2);
        c.fill();
        c.fillStyle = "#1d1d22";
      }
      c.lineWidth = 9;
      for (const x of [86, 170]) {
        c.beginPath();
        c.moveTo(x - 20, 62);
        c.quadraticCurveTo(x, 44, x + 20, 62);
        c.stroke();
      }
      c.beginPath();
      c.ellipse(128, 182, 22, 28, 0, 0, Math.PI * 2);
      c.fill();
      c.fillStyle = "#e8546a";
      c.beginPath();
      c.ellipse(128, 194, 13, 11, 0, 0, Math.PI * 2);
      c.fill();
    } else {
      // mắt cong (cười híp)
      c.lineWidth = 12;
      for (const x of [86, 170]) {
        c.beginPath();
        c.arc(x, 112, 22, Math.PI * 1.12, Math.PI * 1.88);
        c.stroke();
      }
      // má hồng
      c.fillStyle = "rgba(255,120,140,0.45)";
      for (const x of [62, 194]) {
        c.beginPath();
        c.ellipse(x, 146, 18, 11, 0, 0, Math.PI * 2);
        c.fill();
      }
      // miệng mở cười
      c.fillStyle = "#1d1d22";
      const open = face === "laugh" ? 46 : 30;
      c.beginPath();
      c.moveTo(84, 160);
      c.quadraticCurveTo(128, 160 + open * 2, 172, 160);
      c.closePath();
      c.fill();
      c.fillStyle = "#e8546a";
      c.beginPath();
      c.ellipse(128, 160 + open * 0.72, 22, open * 0.3, 0, 0, Math.PI * 2);
      c.fill();
    }
  });
  return (
    <mesh position={[0, 0, 0]} renderOrder={1}>
      <planeGeometry args={[size, size]} />
      <meshStandardMaterial map={tex} transparent roughness={0.6} polygonOffset polygonOffsetFactor={-2} depthWrite={false} />
    </mesh>
  );
};

const SpikyHair = ({ base, light }: { base: string; light: string }) => {
  // (vị trí gốc trên đầu, nghiêng X, nghiêng Z, bán kính, cao) — toả ra như chóp tóc Bá Thước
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

const BobHair = ({ color }: { color: string }) => {
  const m = plastic(color, 0.6);
  return (
    <group>
      <Box size={[1.4, 0.36, 1.4]} pos={[0, 0.58, -0.02]} mat={m} r={0.16} />
      <Box size={[0.22, 1.05, 1.3]} pos={[-0.66, 0.08, -0.04]} mat={m} r={0.08} />
      <Box size={[0.22, 1.05, 1.3]} pos={[0.66, 0.08, -0.04]} mat={m} r={0.08} />
      <Box size={[1.4, 1.1, 0.26]} pos={[0, 0.08, -0.62]} mat={m} r={0.1} />
      <Box size={[1.2, 0.24, 0.2]} pos={[0, 0.42, 0.6]} mat={m} r={0.08} rot={[0, 0, R(-6)]} />
      {/* búi tóc */}
      <mesh position={[0, 0.72, -0.55]} material={m} castShadow>
        <sphereGeometry args={[0.36, 16, 12]} />
      </mesh>
    </group>
  );
};

export const RobloxChar = ({ look, pose = {}, pos = [0, 0, 0], rotY = 0, scale = 1 }: {
  look: Look;
  pose?: Pose;
  pos?: V3;
  rotY?: number;
  scale?: number;
}) => {
  const skin = plastic(look.skin, 0.42);
  const shirt = plastic(look.shirt, 0.55);
  const sleeve = plastic(look.sleeve ?? look.shirt, 0.55);
  const pants = plastic(look.pants, 0.55);
  const shoes = plastic(look.shoes, 0.45);
  const hs = look.headScale ?? 1;
  const arm = (side: 1 | -1, rot: V3 = [0, 0, 0]) => (
    <group position={[side * 1.5, 3.95, 0]} rotation={rot}>
      <Box size={[0.98, 0.72, 0.98]} pos={[0, -0.36, 0]} mat={sleeve} r={0.07} />
      <Box size={[0.94, 1.32, 0.94]} pos={[0, -1.32, 0]} mat={skin} r={0.1} />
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
    <group position={pos} rotation={[0, rotY, 0]} scale={scale}>
      {leg(1, pose.legL)}
      {leg(-1, pose.legR)}
      {/* thân trên xoay quanh hông */}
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
          {arm(1, pose.armL)}
          {arm(-1, pose.armR)}
          {/* đầu xoay quanh cổ */}
          <group position={[0, 4, 0]} rotation={pose.head ?? [0, 0, 0]}>
            <group scale={hs}>
              <Box size={[0.5, 0.2, 0.5]} pos={[0, 0.08, 0]} mat={skin} r={0.04} />
              <group position={[0, 0.66, 0]}>
                <Box size={[1.22, 1.18, 1.18]} mat={skin} r={0.22} />
                <group position={[0, -0.04, 0.595]}>
                  <FaceDecal face={look.face} size={1.05} />
                </group>
                {look.hair === "spiky" ? (
                  <SpikyHair base={look.hairColor} light={look.hairLight ?? "#fff1a8"} />
                ) : (
                  <BobHair color={look.hairColor} />
                )}
              </group>
            </group>
          </group>
        </group>
      </group>
    </group>
  );
};
