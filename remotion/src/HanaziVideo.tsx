import { loadFont } from "@remotion/google-fonts/Baloo2";
import { AbsoluteFill, Audio, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BrollLayer } from "./Broll";
import { CLAMP, HEADING_DELAY, TRANSITION, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, isActive, useBeats } from "./StyleKit";
import type { BrollBeat, SceneData, VideoProps } from "./types";

// Template Hanazi (theo style 18-hanazi của mg-styles-15).
// Kiểu phụ đề show tạp kỹ Hàn/Nhật: chữ tròn mập nhiều lớp viền (trắng → màu → bóng đen),
// bật vào 0 → 1.15 → 1, lắc lư nhẹ, lấp lánh quanh chữ; ảnh nền Ken Burns có rung nhẹ khi con số xuất hiện.

const { fontFamily } = loadFont("normal", { weights: ["600", "800"], subsets: ["latin", "latin-ext", "vietnamese"] });
const ROUND = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const PINK = "#FF4F9A";
const YELLOW = "#FFE14A";
const SKY = "#3FB6FF";
const LIME = "#7BE85A";
const PURPLE = "#8A4FFF";
const WHITE = "#FFFFFF";
const DARK = "#1E1030";
const COLORS = [PINK, SKY, LIME, PURPLE];
const SUB_TOP = 1180;

const CHAPTER = {
  track: "rgba(255,255,255,0.35)", done: PINK, current: YELLOW, glow: false,
  labelBg: PINK, labelText: WHITE, labelNum: YELLOW, radius: 999,
};

/** Bật 0 → 1.15 → 1 trong ~10 frame. */
const pop = (frame: number, f0: number) =>
  interpolate(frame, [f0, f0 + 6, f0 + 10], [0, 1.15, 1], CLAMP);

/** Lắc lư nhẹ quanh 0°, lệch pha theo key. */
const wiggle = (frame: number, k: number, amp = 2.5) => amp * Math.sin(frame / 6 + k * 1.9);

/** Chữ nhiều lớp viền: viền trắng dày + bóng đen cứng ở dưới, viền màu ở giữa, ruột chữ trên cùng.
 * Xếp 3 lớp chồng nhau vì Chromium vẽ cả viền vào text-shadow, gộp một lớp sẽ thành khối trắng. */
const MultiStroke = ({ children, color, fill, w = 1, style, layerStyle }: {
  children: React.ReactNode; color: string; fill: string; w?: number;
  style?: React.CSSProperties; layerStyle?: React.CSSProperties;
}) => {
  const layer = (s: React.CSSProperties) => (
    <span style={{ gridArea: "1 / 1", ...layerStyle, ...s }}>{children}</span>
  );
  return (
    <div style={{ display: "grid", ...style }}>
      {layer({ color: WHITE, WebkitTextStroke: `${28 * w}px ${WHITE}`, textShadow: `${8 * w}px ${10 * w}px 0 ${DARK}` })}
      {layer({ color, WebkitTextStroke: `${14 * w}px ${color}` })}
      {layer({ color: fill })}
    </div>
  );
};

export const HanaziVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={DARK}
    chapterColors={CHAPTER}
    renderScene={(scene, i, frames) => <HanaziScene scene={scene} index={i} frames={frames} />}
  />
);

export const HanaziScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: DARK, overflow: "hidden" }}>
      <ShakyPhoto src={scene.image} frame={frame} index={index} frames={frames} shakeAt={statF} broll={scene.broll} />
      <AbsoluteFill style={{
        background: "linear-gradient(180deg, rgba(30,16,48,0.55) 0%, rgba(30,16,48,0) 30%, rgba(30,16,48,0) 50%, rgba(30,16,48,0.7) 100%)",
      }} />
      <Sparkles frame={frame} index={index} />
      <HanaziHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <HanaziStat stat={scene.stat} frame={frame} start={statF} /> : null}
      <HanaziKeywords keywords={keywords} starts={kwStarts} frame={frame} index={index} top={scene.stat ? 900 : 620} />
      <HanaziSubtitles scene={scene} index={index} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Ảnh nền: Ken Burns + rung 8 frame khi con số xuất hiện ----------

const ShakyPhoto = ({ src, frame, index, frames, shakeAt, broll }: {
  src: string | null; frame: number; index: number; frames: number; shakeAt: number | null;
  broll?: BrollBeat[] | null;
}) => {
  const p = interpolate(frame, [0, frames + TRANSITION], [0, 1], CLAMP);
  const d = shakeAt != null ? frame - shakeAt : -1;
  const shake = d >= 0 && d < 8 ? (1 - d / 8) * 14 : 0;
  const sx = shake * (random(`shx${frame}`) - 0.5) * 2;
  const sy = shake * (random(`shy${frame}`) - 0.5) * 2;
  const zoom = index % 2 ? 1.2 - 0.12 * p : 1.08 + 0.12 * p;
  return (
    <AbsoluteFill style={{ transform: `translate(${sx}px, ${sy}px) scale(${zoom})` }}>
      {src ? (
        <Img src={staticFile(src)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "saturate(1.25)" }} />
      ) : (
        <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 40%, ${PURPLE}, ${DARK})` }} />
      )}
      {/* Clip game/phim theo từng câu đè lên ảnh; beat không có clip thì lộ ảnh bên dưới */}
      <AbsoluteFill style={{ filter: "saturate(1.25)" }}>
        <BrollLayer beats={broll} index={index} frames={frames} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------- Lấp lánh: sao 4 cánh nhấp nháy rải quanh khung ----------

const Sparkles = ({ frame, index }: { frame: number; index: number }) => (
  <svg width={1080} height={1920} style={{ position: "absolute" }}>
    {Array.from({ length: 10 }, (_, k) => {
      const x = 60 + random(`sp${index}${k}x`) * 960;
      const y = 380 + random(`sp${index}${k}y`) * 1100;
      const s = Math.max(0, Math.sin(frame / 7 + k * 1.7)) * (0.6 + random(`sp${index}${k}s`) * 0.8);
      return (
        <path key={k} transform={`translate(${x} ${y}) scale(${s}) rotate(${frame * 2})`}
          d="M0 -30 Q4 -4 30 0 Q4 4 0 30 Q-4 4 -30 0 Q-4 -4 0 -30 Z"
          fill={[YELLOW, WHITE, PINK][k % 3]} />
      );
    })}
  </svg>
);

// ---------- Tiêu đề: băng rôn tròn màu + chữ viền trắng ----------

const HanaziHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const s = pop(frame, HEADING_DELAY);
  const c = COLORS[index % COLORS.length];
  return (
    <div style={{
      position: "absolute", top: 120, left: 50, right: 50, textAlign: "center",
      transform: `scale(${s}) rotate(${wiggle(frame, index, 1.5)}deg)`,
    }}>
      <div style={{
        display: "inline-block", padding: "6px 30px", marginBottom: 14, borderRadius: 999, background: YELLOW,
        border: `5px solid ${WHITE}`, boxShadow: `5px 6px 0 ${DARK}`,
        fontFamily: ROUND, fontWeight: 800, fontSize: 32, color: DARK,
      }}>
        ★ PHẦN {index + 1} ★
      </div>
      <MultiStroke color={c} fill={WHITE} style={{ fontFamily: ROUND, fontWeight: 800, fontSize: 80, lineHeight: 1.08 }}>
        {text}
      </MultiStroke>
    </div>
  );
};

// ---------- Con số: chữ vàng khổng lồ, nổ hào quang ----------

const HanaziStat = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start) return null;
  const s = pop(frame, start);
  const p = interpolate(frame, [start, start + 20], [0, 1], CLAMP);
  const rays = interpolate(frame, [start, start + 14], [0.4, 1], CLAMP);
  return (
    <div style={{ position: "absolute", top: 520, left: 0, right: 0, height: 320, display: "flex", alignItems: "center", justifyContent: "center" }}>
      <svg width={900} height={500} style={{ position: "absolute", transform: `scale(${rays}) rotate(${frame}deg)`, opacity: 0.85 }}>
        {Array.from({ length: 14 }, (_, k) => {
          const a = (k / 14) * Math.PI * 2;
          const b = a + 0.12;
          return <path key={k} d={`M450 250 L${450 + 600 * Math.cos(a)} ${250 + 600 * Math.sin(a)} L${450 + 600 * Math.cos(b)} ${250 + 600 * Math.sin(b)} Z`}
            fill={k % 2 ? YELLOW : PINK} opacity={0.5} />;
        })}
      </svg>
      <MultiStroke color={PINK} fill={YELLOW} w={1.2} style={{
        position: "relative", transform: `scale(${s}) rotate(${wiggle(frame, 3, 3)}deg)`,
        fontFamily: ROUND, fontWeight: 800, fontSize: fitSize(stat, 820, 210, 0.58), lineHeight: 1,
        whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums",
      }}>
        {countUp(stat, p)}
      </MultiStroke>
    </div>
  );
};

// ---------- Từ khóa: chữ viền màu bật vào, lắc lư so le ----------

const HanaziKeywords = ({ keywords, starts, frame, index, top }: {
  keywords: string[]; starts: number[]; frame: number; index: number; top: number;
}) => (
  <div style={{
    position: "absolute", top, bottom: 1920 - SUB_TOP + 30, left: 50, right: 50,
    display: "flex", flexDirection: "column", justifyContent: "center", gap: 34,
  }}>
    {keywords.map((kw, i) => (
      <MultiStroke key={i} color={COLORS[(i + index + 1) % COLORS.length]} fill={WHITE} w={0.8} style={{
        alignSelf: ["flex-start", "flex-end", "center"][i % 3], maxWidth: 960,
        transform: `scale(${pop(frame, starts[i])}) rotate(${(i % 2 ? 4 : -4) + wiggle(frame, i)}deg)`,
        fontFamily: ROUND, fontWeight: 800, fontSize: 66, lineHeight: 1.1,
      }} layerStyle={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", padding: "16px 18px" }}>
        {kw}
      </MultiStroke>
    ))}
  </div>
);

// ---------- Phụ đề: từ đang đọc phóng to + đổi màu, các từ khác viền đen ----------

const HanaziSubtitles = ({ scene, index }: { scene: SceneData; index: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const c = COLORS[index % COLORS.length];
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 40, right: 40, padding: "10px 10px",
      display: "flex", flexWrap: "wrap", justifyContent: "center", alignItems: "center", gap: "0 22px",
    }}>
      {page.words.map((w, i) => {
        const active = isActive(page, i, t);
        const s = active ? interpolate(frame, [w.start * fps, w.start * fps + 5, w.start * fps + 9], [1, 1.25, 1.12], CLAMP) : 1;
        return (
          <span key={i} style={{
            display: "inline-block", fontFamily: ROUND, fontWeight: 800, fontSize: 80, lineHeight: 1.3,
            color: active ? YELLOW : WHITE, transform: `scale(${s})`,
            WebkitTextStroke: `10px ${active ? c : DARK}`, paintOrder: "stroke fill",
            textShadow: `5px 6px 0 ${DARK}`,
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
