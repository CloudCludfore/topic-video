// Bộ chạy shot three.js bản "film" (story.json "renderer": "film"): cùng định dạng shot, camera, error boundary và Checker
// với Engine.tsx; khác ở phần hình (xem film/renderer.ts). Mỗi khung: dựng cảnh React tại vài thời điểm trong lúc mở màn
// trập (nhoè chuyển động), chụp thành dữ liệu phẳng, rồi cộng dồn nhiều lượt vẽ trên WebGL.
import { ThreeCanvas } from "@remotion/three";
import { flushSync, useFrame, useThree } from "@react-three/fiber";
import { useLayoutEffect, useRef, useState } from "react";
import * as THREE from "three";
import { AbsoluteFill, useCurrentFrame, useDelayRender, useVideoConfig } from "remotion";
import { Scene, type NamedShot } from "./Engine";
import { FilmRenderer, type FilmProps } from "./film/renderer";
import { snapshot, type Snapshot } from "./film/snapshot";
import { loadNhanVat } from "./lib/nhanvat";
import { loadWear } from "./lib/wear";

const SHUTTER = 0.45; // phần khung hình màn trập mở (như máy quay phim ~160°)
const UNIT = 3; // đơn vị robo mỗi mét (người lớn 4,9 đơn vị ≈ 1,63 m)

const Film = ({ shots, check, film }: { shots: NamedShot[]; check?: boolean; film: FilmProps }) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const { fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const { delayRender, continueRender } = useDelayRender();
  const [dt, setDt] = useState(0);
  const wear = useRef(false);
  const made = useRef<{ r: FilmRenderer; key: string } | null>(null);
  useLayoutEffect(() => {
    const t = frame / fps;
    const id = (shots.find((s) => t < s.b) ?? shots[shots.length - 1])?.id ?? "s00";
    const h = delayRender(`film: khung ${frame}`, { timeoutInMilliseconds: 280000 });
    let over = false;
    const finish = () => {
      if (!over) continueRender(h);
      over = true;
    };
    // ra khỏi pha commit của React rồi mới flushSync được
    const timer = setTimeout(async () => {
      try {
        // cỡ canvas thật (đã nhân tỉ lệ render) chỉ biết chắc sau khi R3F dựng xong
        const b = gl.getDrawingBufferSize(new THREE.Vector2());
        const key = `${b.x}x${b.y}`;
        if (made.current?.key !== key) made.current = { r: new FilmRenderer(gl, b.x, b.y, film), key };
        const r = made.current.r;
        if (!wear.current) {
          await Promise.all([loadWear(film.url), loadNhanVat(film.url, film.nhanVat ?? [])]);
          wear.current = true;
          flushSync(() => setDt(1e-6)); // dựng lại cảnh: lượt đầu chưa có khăn, chưa có nhân vật dựng riêng
        }
        const mid = await r.frame(frame, t, (j, n) => {
          flushSync(() => setDt((((j + 0.5) / n - 0.5) * SHUTTER) / fps));
          return snapshot(scene, camera, r.maps, UNIT);
        });
        if (check) outOfRoom(id, t, mid, film);
      } catch (e) {
        console.error(`!!! FAILED ${id}: ${e instanceof Error ? `${e.message}\n${e.stack ?? ""}` : String(e)}`);
      }
      flushSync(() => setDt(0));
      finish();
    }, 0);
    return () => {
      clearTimeout(timer);
      finish();
    };
  }, [frame, fps, gl, scene, camera, shots, check, film, delayRender, continueRender]);
  useFrame(() => {}, 1); // tắt lượt vẽ mặc định của R3F
  return <Scene shots={shots} check={check && dt === 0} dt={dt} />;
};

/** Bước kiểm: máy quay ra ngoài phòng của bối cảnh nướng sẵn thì chỉ thấy lưng tường. */
const outOfRoom = (id: string, t: number, s: Snapshot, film: FilmProps) => {
  const c = s.set ? film.sets[s.set]?.cam : null;
  if (!c) return;
  const p = new THREE.Vector3().setFromMatrixPosition(s.cam).multiplyScalar(UNIT);
  const bad = (["x", "y", "z"] as const).filter((k) => p[k] < c[k][0] || p[k] > c[k][1]);
  if (bad.length) console.log(`ROBO_CHECK ${id} t=${t.toFixed(2)}: camera nằm trong tường / ngoài phòng ${s.set} (${bad.map((k) => `${k}=${p[k].toFixed(1)}, cho phép ${c[k][0]}…${c[k][1]}`).join("; ")}) — đưa camera vào trong phòng`);
};

export const EngineFilm = ({ shots, check, film }: { shots: NamedShot[]; check?: boolean; film: FilmProps }) => {
  const { width, height } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <ThreeCanvas width={width} height={height} linear flat camera={{ fov: 50, near: 0.05, far: 150, position: [0, 4, 10] }} gl={{ antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" }}>
        <Film shots={shots} check={check} film={film} />
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
