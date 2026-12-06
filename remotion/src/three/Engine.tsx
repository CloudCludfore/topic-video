// Bộ chạy shot three.js: MỘT ThreeCanvas cho cả video, chọn shot theo khung, camera theo shot (quy ước Blender),
// mỗi shot bọc error boundary (shot lỗi → nền đỏ + log "!!! FAILED sNN", các shot khác vẫn render).
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import { Component, type ReactNode, useLayoutEffect } from "react";
import * as THREE from "three";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { B, R, lerp, smooth } from "./lib/kit";
import type { Cam, Shot } from "./lib/shot";

export type NamedShot = Shot & { id: string };

const ease = (u: number) => lerp(u, smooth(u), 0.6);

/** fov dọc khớp Blender (sensor 36 mm, fit AUTO) — đã đo trên cả khung dọc lẫn ngang: 2·atan(18·H/W / lens). */
export const fovFor = (lens: number, w: number, h: number) => (2 * Math.atan((18 * h) / w / lens) * 180) / Math.PI;

const CameraRig = ({ cam, u, jitter }: { cam: Cam; u: number; jitter: [number, number, number] }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const { width, height } = useVideoConfig();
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
    camera.fov = fovFor(cam.lens, width, height);
    camera.near = 0.05;
    camera.far = 150;
    camera.lookAt(g[0], g[1], g[2]);
    camera.updateProjectionMatrix();
  }, [cam, u, jitter, camera, width, height]);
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

const Scene = ({ shots }: { shots: NamedShot[] }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const shot = shots.find((s) => t < s.b) ?? shots[shots.length - 1];
  if (!shot) return null;
  const u = Math.min(1, Math.max(0, (t - shot.a) / Math.max(1e-3, shot.b - shot.a)));
  let jitter: [number, number, number] = [0, 0, 0];
  try {
    if (shot.shake) jitter = shot.shake(t);
  } catch {
    jitter = [0, 0, 0];
  }
  return (
    <>
      <CameraRig cam={shot.cam} u={u} jitter={jitter} />
      <ShotBoundary key={shot.id} id={shot.id}>
        <ShotBody shot={shot} t={t} />
      </ShotBoundary>
    </>
  );
};

export const Engine = ({ shots }: { shots: NamedShot[] }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows="soft"
        camera={{ fov: 50, near: 0.05, far: 150, position: [0, 4, 10] }}
        gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05, preserveDrawingBuffer: true }}
      >
        <Scene shots={shots} />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
