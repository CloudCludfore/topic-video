import { loadFont } from "@remotion/google-fonts/Montserrat";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, isActive, isDark, lightChapter, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template Flat vector (theo style 01-flat-vector của mg-styles-15).
// Màu phẳng tuyệt đối (không gradient, không blur), hình học cơ bản bật vào với overshoot
// cubic-bezier(0.34,1.56,0.64,1), so le 3 frame, squash & stretch ~10% lúc chạm đích.

const { fontFamily } = loadFont("normal", { weights: ["600", "800"], subsets: ["latin", "latin-ext", "vietnamese"] });
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const BLUE = "#2B2BFF";
const CORAL = "#FF5A4E";
const YELLOW = "#FFC62B";
const MINT = "#2EE6A8";
const CREAM = "#FFF6E9";
const INK = "#151433";
const FILLS = [BLUE, CORAL, YELLOW, MINT];
const SUB_TOP = 1180;
const on = (bg: string) => (isDark(bg) ? CREAM : INK);

const back = Easing.bezier(0.34, 1.56, 0.64, 1);
const pop = (frame: number, f0: number, dur = 12) => interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: back });
/** Dẹt 10% ngay lúc chạm đích rồi bật về. */
const squash = (frame: number, f0: number, dur = 12) => {
  const k = interpolate(frame, [f0 + dur - 2, f0 + dur + 2, f0 + dur + 7], [0, 1, 0], CLAMP);
  return `scale(${1 + 0.1 * k}, ${1 - 0.1 * k})`;
};

export const FlatVectorVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={CREAM}
    punch={false}
    chapterColors={lightChapter(INK, CORAL, CREAM, YELLOW)}
    renderScene={(scene, i, frames) => <FlatVectorScene scene={scene} index={i} frames={frames} />}
  />
);

export const FlatVectorScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: CREAM, overflow: "hidden" }}>
      <Shapes frame={frame} index={index} />
      <FlatHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <FlatStat stat={scene.stat} frame={frame} start={statF} index={index} /> : null}
      <FlatKeywords keywords={keywords} starts={kwStarts} frame={frame} index={index} top={scene.stat ? 850 : 520} />
      <FlatSubtitles scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Hình nền: tròn, vuông bo, tam giác, vòng, zigzag; bật vào so le rồi trôi nhẹ ----------

const Shapes = ({ frame, index }: { frame: number; index: number }) => {
  const c = (k: number) => FILLS[(k + index) % FILLS.length];
  const s = (k: number) => pop(frame, k * 3, 14);
  const float = (k: number) => 14 * Math.sin(frame / 24 + k * 1.3);
  const box = { transformBox: "fill-box", transformOrigin: "center" } as const;
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }}>
      <circle cx={1000} cy={430 + float(0)} r={250} fill={c(0)} style={{ ...box, transform: `scale(${s(0)})` }} />
      <rect x={-90} y={1470 + float(1)} width={380} height={380} rx={70} fill={c(1)}
        style={{ ...box, transform: `rotate(${14 + frame * 0.25}deg) scale(${s(1)})` }} />
      <path d="M60 300 L230 300 L145 150 Z" fill={c(2)}
        style={{ ...box, transform: `translateY(${float(2)}px) rotate(${-8 + 6 * Math.sin(frame / 30)}deg) scale(${s(2)})` }} />
      <circle cx={900} cy={1620 + float(3)} r={92} fill="none" stroke={c(3)} strokeWidth={28}
        style={{ ...box, transform: `scale(${s(3)})` }} />
      <polyline points="700,1760 760,1700 820,1760 880,1700 940,1760 1000,1700" fill="none" stroke={INK}
        strokeWidth={16} strokeLinecap="round" strokeLinejoin="round" style={{ ...box, transform: `scale(${s(4)})` }} />
      {Array.from({ length: 5 }, (_, k) => (
        <circle key={k} cx={380 + k * 60} cy={1700} r={12} fill={INK}
          style={{ ...box, transform: `scale(${pop(frame, 12 + k * 2, 10)})` }} />
      ))}
    </svg>
  );
};

// ---------- Tiêu đề: nhãn vàng + thẻ xanh phẳng, bật vào từ góc trái ----------

const FlatHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const p = pop(frame, HEADING_DELAY, 14);
  return (
    <div style={{
      position: "absolute", top: 120, left: 60, right: 60, transformOrigin: "left top",
      transform: `scale(${p}) ${squash(frame, HEADING_DELAY, 14)}`, fontFamily: SANS,
    }}>
      <div style={{
        display: "inline-block", padding: "8px 22px", marginBottom: 16, borderRadius: 999, background: YELLOW,
        color: INK, fontWeight: 800, fontSize: 28, letterSpacing: 3,
      }}>
        CẢNH {String(index + 1).padStart(2, "0")}
      </div>
      <div style={{
        padding: "30px 40px", borderRadius: 36, background: BLUE, color: CREAM,
        fontWeight: 800, fontSize: 62, lineHeight: 1.15,
      }}>
        {text}
      </div>
    </div>
  );
};

// ---------- Con số: viên thuốc màu phẳng có bóng đổ cứng, đếm lên lúc được đọc ----------

const FlatStat = ({ stat, frame, start, index }: { stat: string; frame: number; start: number; index: number }) => {
  if (frame < start - 1) return null;
  const p = pop(frame, start, 14);
  const count = interpolate(frame, [start, start + 24], [0, 1], { ...CLAMP, easing: Easing.out(Easing.cubic) });
  const bg = [CORAL, MINT, YELLOW, BLUE][index % 4];
  return (
    <div style={{
      position: "absolute", top: 510, left: 0, right: 0, height: 300, display: "flex", justifyContent: "center",
    }}>
      <div style={{ position: "relative", transform: `scale(${p}) ${squash(frame, start, 14)}` }}>
        <div style={{ position: "absolute", inset: 0, transform: "translate(18px, 18px)", borderRadius: 150, background: INK }} />
        <div style={{
          position: "relative", height: 300, minWidth: 300, padding: "0 70px", borderRadius: 150, background: bg,
          display: "flex", alignItems: "center", justifyContent: "center",
          fontFamily: SANS, fontWeight: 800, fontSize: fitSize(stat, 760, 190, 0.66), color: on(bg),
          fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap", letterSpacing: -3,
        }}>
          {countUp(stat, count)}
        </div>
      </div>
    </div>
  );
};

// ---------- Từ khóa: thẻ màu phẳng kèm icon hình học, bật vào đúng lúc được đọc ----------

const FlatKeywords = ({ keywords, starts, frame, index, top }: {
  keywords: string[]; starts: number[]; frame: number; index: number; top: number;
}) => (
  <div style={{
    position: "absolute", top, bottom: 1920 - SUB_TOP + 30, left: 60, right: 60,
    display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "flex-start", gap: 26,
  }}>
    {keywords.map((kw, i) => {
      const bg = FILLS[(i + index + 1) % FILLS.length];
      const icon = [
        <div key="c" style={{ width: 34, height: 34, borderRadius: "50%", background: on(bg) }} />,
        <div key="s" style={{ width: 32, height: 32, borderRadius: 6, background: on(bg) }} />,
        <div key="t" style={{
          width: 0, height: 0, borderLeft: "19px solid transparent", borderRight: "19px solid transparent",
          borderBottom: `32px solid ${on(bg)}`,
        }} />,
      ][i % 3];
      return (
        <div key={i} style={{
          display: "flex", alignItems: "center", gap: 22, padding: "20px 40px", borderRadius: 28, maxWidth: 960,
          background: bg, color: on(bg), fontFamily: SANS, fontWeight: 800, fontSize: 54,
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
          transformOrigin: "left center",
          transform: `scale(${pop(frame, starts[i])}) ${squash(frame, starts[i])}`,
        }}>
          <div style={{ flex: "none" }}>{icon}</div>
          {kw}
        </div>
      );
    })}
  </div>
);

// ---------- Phụ đề: thẻ mực, từ đang đọc nằm trên khối vàng ----------

const FlatSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const p = pop(frame, page.start * fps, 8);
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 60, right: 60, padding: "28px 30px", borderRadius: 36, background: INK,
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "6px 10px",
      transform: `scale(${0.85 + 0.15 * p})`, opacity: Math.min(1, p),
    }}>
      {page.words.map((w, i) => {
        const a = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: 800, fontSize: 72, lineHeight: 1.2, padding: "0 12px", borderRadius: 14,
            background: a ? YELLOW : "transparent", color: a ? INK : CREAM,
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
