// Bài thử: 1 shot 5 s, 720x1280 — Bá Thước nhảy giữa phòng khách, Mẹ ngạc nhiên, camera lượn vòng.
// Mọi chuyển động tính từ useCurrentFrame() (không dùng đồng hồ / requestAnimationFrame).
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { useLayoutEffect } from "react";
import * as THREE from "three";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { R, lerp, smooth, type V3 } from "./lib/kit";
import { type Look, type Pose, RobloxChar } from "./lib/Roblox";
import { Room } from "./Room";

const BA_THUOC: Look = {
  skin: "#f7d21e",
  shirt: "#2a4d7c",
  pants: "#34509e",
  shoes: "#e84a3c",
  trim: "#eef2f8",
  belt: "#6b4022",
  hair: "spiky",
  hairColor: "#e8a91a",
  hairLight: "#ffe066",
  headScale: 1.28,
  face: "laugh",
  badge: true,
};

const ME: Look = {
  skin: "#f7d21e",
  shirt: "#f06b6b",
  pants: "#2c3560",
  shoes: "#3a2a22",
  trim: "#ffffff",
  hair: "bob",
  hairColor: "#6b3f22",
  face: "surprised",
};

/** Camera lượn: đẩy vào chậm (0–1 s), rồi vòng cung từ trái sang phải, hạ thấp nhẹ cho dáng "hoành tráng". */
const CameraRig = ({ frame }: { frame: number }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  useLayoutEffect(() => {
    const t = frame / 30;
    const push = smooth(t / 1.2);
    const arc = smooth((t - 0.8) / 4.2);
    const ang = lerp(R(-16), R(18), arc);
    const dist = lerp(19, 15.5, push) - arc * 0.8;
    const y = lerp(4.6, 3.4, arc);
    camera.position.set(Math.sin(ang) * dist, y, Math.cos(ang) * dist + 0.4);
    camera.lookAt(-0.9, lerp(3.3, 3.0, arc), 0);
    camera.updateProjectionMatrix();
  }, [frame, camera]);
  return null;
};

/** Điệu nhảy 120 BPM: nảy theo phách, hai tay luân phiên giơ cao, đá chân sang bên. */
const dance = (frame: number): { pose: Pose; y: number; rotY: number } => {
  const t = frame / 30;
  const k = smooth((t - 0.6) / 0.5); // 0 → 1: từ đứng yên vào nhảy
  const beat = t * 2; // 2 phách / giây
  const ph = beat * Math.PI;
  const bounce = Math.abs(Math.sin(ph));
  const sw = Math.sin(ph);
  const up = (a: number) => lerp(0, a, k);
  return {
    y: up(bounce * 0.35),
    rotY: up(Math.sin(ph * 0.5) * R(22)),
    pose: {
      armL: [up(R(-150) + sw * R(25)), 0, up(R(30) + sw * R(20))],
      armR: [up(R(-150) - sw * R(25)), 0, up(R(-30) + sw * R(20))],
      legL: [up(Math.max(0, sw) * R(-25)), 0, up(Math.max(0, sw) * R(22))],
      legR: [up(Math.max(0, -sw) * R(-25)), 0, up(Math.min(0, sw) * R(22))],
      torso: [0, 0, up(sw * R(8))],
      head: [up(R(-8) + bounce * R(6)), 0, up(-sw * R(10))],
    },
  };
};

const Scene = () => {
  const frame = useCurrentFrame();
  const d = dance(frame);
  const t = frame / 30;
  // Mẹ: giật mình lùi lại (0.9–1.3 s), hai tay áp má, đầu lắc nhẹ
  const jolt = smooth((t - 0.9) / 0.35);
  const meX: V3 = [-2.9, 0, 0.9 - jolt * 0.35];
  const mePose: Pose = {
    armL: [lerp(0, R(-112), jolt), 0, lerp(0, R(-14), jolt)],
    armR: [lerp(0, R(-112), jolt), 0, lerp(0, R(14), jolt)],
    torso: [lerp(0, R(-10), jolt), 0, 0],
    head: [lerp(0, R(-6), jolt), Math.sin(t * 7) * R(6) * jolt, 0],
  };
  return (
    <>
      <CameraRig frame={frame} />
      <hemisphereLight args={["#fff6e8", "#b98a5e", 1.5]} />
      <directionalLight position={[-6, 6, 10]} intensity={0.7} color="#dfe9ff" />
      <directionalLight
        position={[6, 12, 8]}
        intensity={2.6}
        color="#fff1dc"
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-bias={-0.0012}
        shadow-normalBias={0.1}
        shadow-camera-left={-12}
        shadow-camera-right={12}
        shadow-camera-top={12}
        shadow-camera-bottom={-12}
      />
      {/* đèn viền tím/xanh kiểu "sàn nhảy" quanh nhân vật chính */}
      <pointLight position={[-3, 5, -2]} intensity={lerp(0, 30, smooth((t - 0.6) / 0.6))} color="#b06bff" distance={12} />
      <pointLight position={[3.5, 4, -1]} intensity={lerp(0, 24, smooth((t - 0.6) / 0.6))} color="#3fd2ff" distance={12} />
      <Room />
      <RobloxChar look={BA_THUOC} pose={d.pose} pos={[0.3, d.y, 0.2]} rotY={d.rotY} scale={0.8} />
      <RobloxChar look={ME} pose={mePose} pos={meX} rotY={R(32)} scale={0.92} />
    </>
  );
};

export const ThreePoc = () => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#f1e3cc" }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows="soft"
        camera={{ fov: 42, near: 0.1, far: 100, position: [0, 4.5, 15] }}
        gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05 }}
      >
        <Scene />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
