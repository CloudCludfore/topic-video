import { loadFont } from "@remotion/google-fonts/Inter";
import { AbsoluteFill, Audio, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BrollLayer } from "./Broll";
import { CLAMP, HEADING_DELAY, TRANSITION, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, isActive, lightChapter, useBeats } from "./StyleKit";
import type { BrollBeat, SceneData, VideoProps } from "./types";

// Template Paperclip (theo style 19-paperclip của mg-styles-15).
// Kiểu explainer báo chí: nền xám xanh nhạt, chữ slate, một màu nhấn cam #FF5A36,
// ảnh dán như sticker viền trắng 10px + kẹp giấy, camera lia chậm qua bố cục, biểu đồ cột mọc lên, số đếm.

const { fontFamily } = loadFont("normal", { weights: ["500", "700", "800"], subsets: ["latin", "latin-ext", "vietnamese"] });
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const BG = "#E9EEF2";
const SLATE = "#22303C";
const MUTED = "#6B7A88";
const ORANGE = "#FF5A36";
const WHITE = "#FFFFFF";
const LINE = "#CBD5DD";
const SUB_TOP = 1180;

const out = Easing.bezier(0.22, 1, 0.36, 1);
const ease = (frame: number, f0: number, dur = 18) => interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: out });
const enter = (frame: number, f0: number, dy = 30) => {
  const p = ease(frame, f0);
  return { opacity: p, transform: `translateY(${(1 - p) * dy}px)` };
};

export const PaperclipVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={BG}
    punch={false}
    chapterColors={lightChapter(SLATE, ORANGE, WHITE, ORANGE, 3)}
    renderScene={(scene, i, frames) => <PaperclipScene scene={scene} index={i} frames={frames} />}
  />
);

export const PaperclipScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  // Camera lia dọc chậm qua toàn bố cục (cả cảnh dịch ~40px)
  const pan = interpolate(frame, [0, frames + TRANSITION], [20, -20], CLAMP);
  return (
    <AbsoluteFill style={{ backgroundColor: BG, overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `translateY(${pan}px)` }}>
        <Grid />
        <PaperHeading text={scene.heading} frame={frame} index={index} />
        <Sticker src={scene.image} frame={frame} index={index} frames={frames} small={!!scene.stat} broll={scene.broll} />
        {scene.stat && statF != null ? <StatPanel stat={scene.stat} frame={frame} start={statF} /> : null}
        <PaperKeywords keywords={keywords} starts={kwStarts} frame={frame} />
      </AbsoluteFill>
      <PaperSubtitles scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// Lưới chấm mảnh như giấy kẻ
const Grid = () => (
  <AbsoluteFill style={{
    top: -60, bottom: -60,
    backgroundImage: `radial-gradient(${LINE} 2px, transparent 2.5px)`, backgroundSize: "48px 48px",
  }} />
);

// ---------- Tiêu đề: nhãn cam + chữ slate đậm, gạch cam chạy ra ----------

const PaperHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const bar = ease(frame, HEADING_DELAY + 6, 20);
  return (
    <div style={{ position: "absolute", top: 120, left: 70, right: 70, ...enter(frame, HEADING_DELAY) }}>
      <div style={{
        display: "flex", alignItems: "center", gap: 14, marginBottom: 14,
        fontFamily: SANS, fontWeight: 700, fontSize: 28, letterSpacing: 3, color: ORANGE,
      }}>
        <div style={{ width: 14, height: 14, borderRadius: 3, background: ORANGE }} />
        PHẦN {String(index + 1).padStart(2, "0")}
      </div>
      <div style={{ fontFamily: SANS, fontWeight: 800, fontSize: 66, lineHeight: 1.12, color: SLATE, letterSpacing: -1 }}>
        {text}
      </div>
      <div style={{ marginTop: 20, height: 8, width: 200 * bar, borderRadius: 4, background: ORANGE }} />
    </div>
  );
};

// ---------- Ảnh: sticker viền trắng 10px, bóng mềm, kẹp giấy, nghiêng nhẹ ----------

const Sticker = ({ src, frame, index, frames, small, broll }: {
  src: string | null; frame: number; index: number; frames: number; small: boolean; broll?: BrollBeat[] | null;
}) => {
  const p = ease(frame, 6, 22);
  const tilt = index % 2 ? 2.5 : -2.5;
  const w = small ? 560 : 820;
  const h = small ? 420 : 560;
  const left = small ? (index % 2 ? 450 : 70) : 130;
  return (
    <div style={{
      position: "absolute", top: small ? 470 : 500, left, width: w, height: h, padding: 10, background: WHITE,
      borderRadius: 18, boxShadow: "0 18px 40px rgba(34,48,60,0.18), 0 3px 8px rgba(34,48,60,0.12)",
      opacity: p, transform: `translateY(${(1 - p) * 60}px) rotate(${tilt * p}deg) scale(${0.92 + 0.08 * p})`,
    }}>
      <div style={{ position: "relative", width: "100%", height: "100%", borderRadius: 10, overflow: "hidden", background: LINE }}>
        {src ? (
          <Img src={staticFile(src)} style={{
            width: "100%", height: "100%", objectFit: "cover",
            transform: `scale(${1.05 + 0.05 * Math.min(1, frame / 300)})`,
          }} />
        ) : null}
        {/* Clip game/phim theo từng câu nằm trong sticker */}
        <BrollLayer beats={broll} index={index} frames={frames} />
      </div>
      <Paperclip />
    </div>
  );
};

const Paperclip = () => (
  <svg width={60} height={130} viewBox="0 0 60 130" style={{ position: "absolute", top: -50, right: 60, rotate: "12deg" }}>
    <path d="M18 40 V100 a12 12 0 0 0 24 0 V25 a18 18 0 0 0 -36 0 V95" fill="none"
      stroke={MUTED} strokeWidth={6} strokeLinecap="round" />
  </svg>
);

// ---------- Con số: thẻ trắng có số đếm lên + biểu đồ cột mọc ----------

const StatPanel = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start - 2) return null;
  const p = ease(frame, start, 26);
  // Cột cuối là con số; các cột trước là mức tham chiếu thấp hơn để có "câu chuyện" tăng dần
  const bars = [0.35, 0.55, 0.7, 1];
  return (
    <div style={{
      position: "absolute", top: 940, left: 70, right: 70, height: 220, padding: "22px 30px",
      display: "flex", alignItems: "flex-end", gap: 30, background: WHITE, borderRadius: 20,
      boxShadow: "0 12px 30px rgba(34,48,60,0.12)", ...enter(frame, start - 2, 20),
    }}>
      <div style={{ flex: 1, alignSelf: "center" }}>
        <div style={{
          fontFamily: SANS, fontWeight: 800, fontSize: fitSize(stat, 520, 120, 0.6), lineHeight: 1,
          color: ORANGE, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums", letterSpacing: -2,
        }}>
          {countUp(stat, p)}
        </div>
        <div style={{ marginTop: 10, height: 6, width: 120, borderRadius: 3, background: LINE }} />
      </div>
      <div style={{ display: "flex", alignItems: "flex-end", gap: 14, height: "100%" }}>
        {bars.map((b, k) => {
          const g = ease(frame, start + k * 4, 20);
          const last = k === bars.length - 1;
          return (
            <div key={k} style={{
              width: 44, height: `${b * g * 100}%`, borderRadius: "8px 8px 2px 2px",
              background: last ? ORANGE : LINE,
            }} />
          );
        })}
      </div>
    </div>
  );
};

// ---------- Từ khóa: ghi chú kiểu post-it trắng có số thứ tự cam ----------

const PaperKeywords = ({ keywords, starts, frame }: { keywords: string[]; starts: number[]; frame: number }) => (
  <div style={{
    position: "absolute", top: 1000, left: 70, right: 70, bottom: 1920 - SUB_TOP + 30,
    display: "flex", flexDirection: "column", justifyContent: "flex-end", gap: 16,
  }}>
    {keywords.map((kw, i) => (
      <div key={i} style={{
        display: "flex", alignItems: "center", gap: 18, padding: "14px 26px", maxWidth: 940, alignSelf: "flex-start",
        background: WHITE, borderRadius: 14, borderLeft: `8px solid ${ORANGE}`,
        boxShadow: "0 8px 20px rgba(34,48,60,0.1)", ...enter(frame, starts[i], 20),
        fontFamily: SANS, fontWeight: 700, fontSize: 44, color: SLATE,
        whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
      }}>
        <span style={{ flex: "none", color: ORANGE, fontWeight: 800 }}>{String(i + 1).padStart(2, "0")}</span>
        {kw}
      </div>
    ))}
  </div>
);

// ---------- Phụ đề: thẻ trắng, từ đang đọc màu cam gạch dưới ----------

const PaperSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const e = interpolate(t, [page.start, page.start + 0.25], [0, 1], { ...CLAMP, easing: out });
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 60, right: 60, padding: "26px 30px",
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "2px 18px",
      background: WHITE, borderRadius: 24, boxShadow: "0 14px 34px rgba(34,48,60,0.16)",
      opacity: e, transform: `translateY(${(1 - e) * 12}px)`,
    }}>
      {page.words.map((w, i) => {
        const active = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: active ? 800 : 700, fontSize: 68, lineHeight: 1.25,
            color: active ? ORANGE : SLATE, textDecoration: active ? `underline 6px ${ORANGE}` : "none",
            textUnderlineOffset: 10,
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
