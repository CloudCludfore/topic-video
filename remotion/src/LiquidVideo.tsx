import { loadFont } from "@remotion/google-fonts/Manrope";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, isActive, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template Liquid (theo style 07-liquid của mg-styles-15).
// Nền mận đậm, các giọt metaball cam → hồng → tím dính vào nhau (blur + feColorMatrix ngưỡng alpha),
// chảy chậm như chất lỏng; mọi thứ vào bằng ease (0.22,1,0.36,1), góc bo lớn, chữ dày mềm.

const { fontFamily } = loadFont("normal", { weights: ["500", "700", "800"], subsets: ["latin", "latin-ext", "vietnamese"] });
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const PLUM = "#1E0B2B";
const ORANGE = "#FF8A3D";
const PINK = "#FF3D8B";
const VIOLET = "#8A3DFF";
const BLUSH = "#FFE3EE";
const GOO = `linear-gradient(135deg, ${ORANGE} 0%, ${PINK} 50%, ${VIOLET} 100%)`;
const SUB_TOP = 1180;

const flow = Easing.bezier(0.22, 1, 0.36, 1);
const ease = (frame: number, f0: number, dur = 22) => interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: flow });

const CHAPTER = {
  track: "rgba(255,227,238,0.18)", done: PINK, current: ORANGE, glow: true,
  labelBg: "rgba(30,11,43,0.8)", labelText: BLUSH, labelNum: ORANGE, radius: 999,
};

export const LiquidVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={PLUM}
    punch={false}
    chapterColors={CHAPTER}
    renderScene={(scene, i, frames) => <LiquidScene scene={scene} index={i} frames={frames} />}
  />
);

export const LiquidScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: PLUM, overflow: "hidden" }}>
      <AbsoluteFill style={{ background: `radial-gradient(80% 60% at 50% 45%, #33133F 0%, ${PLUM} 70%)` }} />
      <Goo frame={frame} index={index} statAt={scene.stat ? statF : null} />
      <LiquidHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <LiquidStat stat={scene.stat} frame={frame} start={statF} /> : null}
      <LiquidKeywords keywords={keywords} starts={kwStarts} frame={frame} top={scene.stat ? 860 : 540} />
      <LiquidSubtitles scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Metaball: giọt tròn mờ + ngưỡng alpha cho ra mép dính sắc ----------

const Goo = ({ frame, index, statAt }: { frame: number; index: number; statAt: number | null }) => {
  const t = (frame + index * 120) / 30;
  // Khi có con số, các giọt hút về giữa vùng số rồi giãn ra
  const pull = statAt != null ? interpolate(frame, [statAt - 10, statAt + 10, statAt + 50], [0, 1, 0.35], CLAMP) : 0;
  const blobs = Array.from({ length: 7 }, (_, k) => {
    const bx = 540 + 330 * Math.sin(t * (0.18 + k * 0.04) + k * 2.1);
    const by = 380 + k * 210 + 120 * Math.cos(t * (0.15 + k * 0.03) + k);
    const r = 130 + 50 * Math.sin(t * 0.3 + k * 1.3);
    return { x: bx + (540 - bx) * pull, y: by + (640 - by) * pull, r: r * (1 + 0.3 * pull) };
  });
  const id = `goo-${index}`;
  return (
    <svg width={1080} height={1920} style={{ position: "absolute", opacity: 0.9 }}>
      <defs>
        <filter id={id} x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur in="SourceGraphic" stdDeviation={34} />
          <feColorMatrix values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 28 -12" />
        </filter>
        <linearGradient id={`${id}-g`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor={ORANGE} />
          <stop offset="50%" stopColor={PINK} />
          <stop offset="100%" stopColor={VIOLET} />
        </linearGradient>
      </defs>
      <g filter={`url(#${id})`} opacity={ease(frame, 0, 30)}>
        {blobs.map((b, k) => <circle key={k} cx={b.x} cy={b.y} r={b.r} fill={`url(#${id}-g)`} />)}
      </g>
    </svg>
  );
};

// ---------- Tiêu đề: viên chất lỏng trên nền mận trong ----------

const LiquidHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const p = ease(frame, HEADING_DELAY, 24);
  return (
    <div style={{
      position: "absolute", top: 120, left: 60, right: 60, padding: "30px 44px", borderRadius: 60,
      background: "rgba(30,11,43,0.72)", border: "2px solid rgba(255,61,139,0.4)",
      boxShadow: "0 30px 80px rgba(0,0,0,0.35)", fontFamily: SANS,
      opacity: p, transform: `translateY(${(1 - p) * 30}px)`,
      borderTopLeftRadius: 60 + 30 * (1 - p), borderBottomRightRadius: 60 + 30 * (1 - p),
    }}>
      <div style={{
        display: "inline-block", padding: "6px 20px", marginBottom: 14, borderRadius: 999, background: GOO,
        fontWeight: 800, fontSize: 26, letterSpacing: 3, color: "#fff",
      }}>
        #{String(index + 1).padStart(2, "0")}
      </div>
      <div style={{ fontWeight: 800, fontSize: 62, lineHeight: 1.18, color: BLUSH }}>{text}</div>
    </div>
  );
};

// ---------- Con số: chữ đặc trắng nằm giữa khối giọt hút về ----------

const LiquidStat = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start - 1) return null;
  const p = ease(frame, start, 28);
  return (
    <div style={{
      position: "absolute", top: 520, left: 0, right: 0, height: 240,
      display: "flex", alignItems: "center", justifyContent: "center",
      opacity: p, transform: `scale(${0.85 + 0.15 * p})`,
      fontFamily: SANS, fontWeight: 800, fontSize: fitSize(stat, 760, 190, 0.6), color: "#fff",
      letterSpacing: -3, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap",
      textShadow: "0 10px 40px rgba(30,11,43,0.6)",
    }}>
      {countUp(stat, p)}
    </div>
  );
};

// ---------- Từ khóa: viên gradient chảy ra từ trái ----------

const LiquidKeywords = ({ keywords, starts, frame, top }: {
  keywords: string[]; starts: number[]; frame: number; top: number;
}) => (
  <div style={{
    position: "absolute", top, bottom: 1920 - SUB_TOP + 40, left: 60, right: 60,
    display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "flex-start", gap: 26,
  }}>
    {keywords.map((kw, i) => {
      const p = ease(frame, starts[i], 22);
      return (
        <div key={i} style={{
          padding: "20px 44px", borderRadius: 999, maxWidth: 960, background: GOO,
          backgroundSize: "200% 100%", backgroundPosition: `${(1 - p) * 100}% 0`,
          boxShadow: "0 18px 40px rgba(255,61,139,0.3)",
          fontFamily: SANS, fontWeight: 800, fontSize: 54, color: "#fff",
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
          clipPath: `inset(0 ${(1 - p) * 100}% 0 0 round 999px)`, transform: `translateX(${(1 - p) * -30}px)`,
        }}>
          {kw}
        </div>
      );
    })}
  </div>
);

// ---------- Phụ đề: thẻ mận trong, từ đang đọc trên viên gradient ----------

const LiquidSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const p = ease(frame, page.start * fps, 10);
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 50, right: 50, padding: "26px 28px", borderRadius: 48,
      background: "rgba(30,11,43,0.78)", border: "2px solid rgba(255,138,61,0.35)",
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "6px 8px",
      opacity: p, transform: `translateY(${(1 - p) * 14}px)`,
    }}>
      {page.words.map((w, i) => {
        const a = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: 800, fontSize: 70, lineHeight: 1.22, padding: "0 14px", borderRadius: 999,
            background: a ? GOO : "transparent", color: a ? "#fff" : BLUSH, opacity: a ? 1 : 0.8,
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
