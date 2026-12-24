// Bundle DỰNG SẴN cho robo_render.mjs: build webpack một lần (cache theo hash mã engine + lib), mọi project/agent
// dùng chung. Shot KHÔNG nằm trong bundle: robo_render dịch từng three/sNN.tsx bằng esbuild (< 1 s) thành mã CommonJS
// rồi gửi qua inputProps; ở đây chạy mã đó, các import "@robo3d", "react", "three"… trỏ về module của bundle này
// qua window.__roboMods. Nhờ vậy mỗi lần render thử không phải chạy webpack lại (~10 s).
import * as React from "react";
import * as jsxRuntime from "react/jsx-runtime";
import { useMemo } from "react";
import { Composition, registerRoot } from "remotion";
import * as THREE from "three";
import * as TSL from "three/tsl";
import * as WEBGPU from "three/webgpu";
import * as LIB from "./lib";
import { Engine, type NamedShot } from "./Engine";
import { EngineFilm } from "./EngineFilm";
import { EngineGPU } from "./EngineGPU";
import type { FilmProps } from "./film/renderer";

/** Tên module shot được import → module thật. Phải khớp EXTERNALS trong scripts/robo_render.mjs. */
(window as unknown as { __roboMods: Record<string, unknown> }).__roboMods = {
  react: React,
  "react/jsx-runtime": jsxRuntime,
  three: THREE,
  "three/tsl": TSL,
  "three/webgpu": WEBGPU,
  "@robo3d": LIB,
};

export type ShotSrc = { id: string; a: number; b: number; code?: string; error?: string };
export type HostProps = { gpu: boolean; look?: "cine"; cineLook?: "bright"; film?: FilmProps; shots: ShotSrc[]; check: boolean; flat: boolean; w: number; h: number; dur: number };

const CAM = { p0: [0, -10, 4], p1: [0, -10, 4], g0: [0, 0, 3], g1: [0, 0, 3], lens: 30 } as NamedShot["cam"];
const broken = (s: ShotSrc, msg: string): NamedShot => ({
  id: s.id, a: s.a, b: s.b, cam: CAM,
  render: () => {
    throw new Error(msg);
  },
});

/** Chạy mã CommonJS của một shot (esbuild) → shot; lỗi khi nạp thì thành shot đỏ báo "!!! FAILED sNN". */
const load = (s: ShotSrc): NamedShot => {
  if (s.error || !s.code) return broken(s, s.error || `${s.id}: không có mã`);
  try {
    const module = { exports: {} as Record<string, unknown> };
    // eslint-disable-next-line no-new-func
    new Function("module", "exports", s.code)(module, module.exports);
    const shot = (module.exports.default ?? module.exports) as NamedShot;
    if (!shot || typeof shot.render !== "function") return broken(s, `${s.id}.tsx: export default phải là { a, b, cam, render }`);
    return { ...shot, id: s.id };
  } catch (e) {
    return broken(s, `${s.id}.tsx nạp lỗi: ${e instanceof Error ? `${e.message}\n${e.stack ?? ""}` : String(e)}`);
  }
};

const Host = ({ gpu, look, cineLook, film, shots, check, flat, w, h }: HostProps) => {
  if (film) (window as unknown as { __roboFilm: FilmProps & { check: boolean; ratio: number } }).__roboFilm = { ...film, check, ratio: w / h }; // FilmSet / filmSpot đọc thông số bối cảnh
  const list = useMemo(() => shots.map(load).sort((x, y) => x.a - y.a), [shots]);
  if (film) return <EngineFilm shots={list} check={check} film={film} />;
  return gpu ? <EngineGPU shots={list} check={check} look={look} cineLook={cineLook} /> :<Engine shots={list} check={check} flat={flat} />;
};

registerRoot(() => (
  <Composition
    id="Robo"
    component={Host}
    fps={30}
    width={720}
    height={1280}
    durationInFrames={1}
    defaultProps={{ gpu: false, shots: [], check: false, flat: false, w: 720, h: 1280, dur: 1 } as HostProps}
    calculateMetadata={({ props }) => ({ width: props.w, height: props.h, durationInFrames: props.dur })}
  />
));
