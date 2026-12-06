// Short đầy đủ dựng bằng three.js: 23 shot trên MỘT ThreeCanvas (đổi cảnh theo khung), âm thanh mix + phụ đề từng cụm chữ.
// Dữ liệu ngoài (public dir): mix.m4a (giọng VieNeu + nhạc + sfx), caps.json (từ captions.ass của project robo).
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { useEffect, useLayoutEffect, useState } from "react";
import * as THREE from "three";
import { AbsoluteFill, Audio, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { B, R, lerp, smooth } from "../kit";
import { type Cam, SHOTS } from "./shots";

const ease = (u: number) => lerp(u, smooth(u), 0.6);

const CameraRig = ({ cam, u, jitter }: { cam: Cam; u: number; jitter: [number, number, number] }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  useLayoutEffect(() => {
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
    // Blender (sensor 36 mm, fit AUTO) cho khung dọc này khớp với cảm biến đặt theo chiều NGANG: fov dọc = 2·atan(18·H/W / lens)
    camera.fov = (2 * Math.atan((18 * 1280) / 720 / cam.lens) * 180) / Math.PI;
    camera.near = 0.05;
    camera.far = 120;
    camera.lookAt(g[0], g[1], g[2]);
    camera.updateProjectionMatrix();
  }, [cam, u, jitter, camera]);
  return null;
};

const Scene = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const shot = SHOTS.find((s) => t < s.b) ?? SHOTS[SHOTS.length - 1];
  const u = Math.min(1, Math.max(0, (t - shot.a) / (shot.b - shot.a)));
  const jitter = shot.shake ? shot.shake(t) : ([0, 0, 0] as [number, number, number]);
  return (
    <>
      <CameraRig cam={shot.cam} u={u} jitter={jitter} />
      {shot.render(t)}
    </>
  );
};

type Cap = { a: number; b: number; s: [string, boolean][] };

const Captions = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const [caps, setCaps] = useState<Cap[] | null>(null);
  const [handle] = useState(() => delayRender("caps.json"));
  useEffect(() => {
    fetch(staticFile("caps.json"))
      .then((r) => r.json())
      .then((j) => {
        setCaps(j);
        continueRender(handle);
      })
      .catch((e) => cancelRender(e));
  }, [handle]);
  if (!caps) return null;
  const t = frame / fps;
  const c = caps.find((x) => t >= x.a && t < x.b);
  if (!c) return null;
  const k = Math.min(1, (t - c.a) / 0.08);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "flex-start" }}>
      <div
        style={{
          position: "absolute",
          top: 853,
          left: 27,
          right: 27,
          transform: `translateY(-50%) scale(${0.8 + 0.2 * k})`,
          textAlign: "center",
          fontFamily: '"Segoe UI Black", "Segoe UI", Arial',
          fontWeight: 900,
          fontSize: 96,
          lineHeight: 1.05,
          WebkitTextStroke: "16px #000",
          paintOrder: "stroke fill",
          textShadow: "0 6px 0 rgba(0,0,0,0.45)",
        }}
      >
        {c.s.map(([txt, red], i) => (
          <span key={i} style={{ color: red ? "#ff2b2b" : "#ffffff" }}>
            {txt}
          </span>
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const ThreeShort = () => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows="soft"
        camera={{ fov: 50, near: 0.05, far: 120, position: [0, 4, 10] }}
        gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05 }}
      >
        <Scene />
      </ThreeCanvas>
      <Captions />
      <Audio src={staticFile("mix.m4a")} />
    </AbsoluteFill>
  );
};
