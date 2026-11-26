import { loadFont } from "@remotion/google-fonts/BeVietnamPro";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type Pt, type SceneProps, countUp, fitSize, isActive, ptsD, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template Morph (theo style 08-morph của mg-styles-15).
// Một hình "nhân vật" duy nhất biến hình liên tục: tròn → vuông → sao → tam giác → giọt, mỗi lần đổi
// đúng lúc từ khóa/con số được đọc. Easing inOut mạnh cubic-bezier(0.7,0,0.3,1), chữ hiện bằng mặt nạ lớn dần.

const { fontFamily } = loadFont("normal", { weights: ["400", "700", "800"], subsets: ["latin", "latin-ext", "vietnamese"] });
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const BG = "#14121F";
const VIOLET = "#7C5CFF";
const PINK = "#FF6B9A";
const LIME = "#C8FF4D";
const TEXT = "#F4F1FF";
const MUTED = "rgba(244,241,255,0.55)";
const HUES = [VIOLET, PINK, LIME];
const SUB_TOP = 1180;
const N = 120;

const io = Easing.bezier(0.7, 0, 0.3, 1);
const ease = (frame: number, f0: number, dur: number) => interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: io });

const CHAPTER = {
  track: "rgba(244,241,255,0.16)", done: VIOLET, current: LIME, glow: true,
  labelBg: "rgba(20,18,31,0.85)", labelText: TEXT, labelNum: LIME, radius: 999,
};

// Mỗi hình là hàm bán kính theo góc (đơn vị 1); cùng số điểm nên nội suy trực tiếp được.
const SHAPES: ((a: number) => number)[] = [
  () => 1,
  (a) => 0.86 / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a))),
  (a) => 0.72 + 0.28 * Math.cos(5 * (a + Math.PI / 2)),
  (a) => {
    const k = Math.PI / 3;
    const t = ((((a + Math.PI / 2) % (2 * k)) + 2 * k) % (2 * k)) - k;
    return 0.62 / Math.cos(t);
  },
  (a) => 0.9 + 0.12 * Math.sin(3 * a) + 0.06 * Math.cos(5 * a + 1),
];

const shapePts = (from: number, to: number, p: number, cx: number, cy: number, r: number, spin: number): Pt[] =>
  Array.from({ length: N }, (_, i) => {
    const a = (i / N) * Math.PI * 2;
    const k = SHAPES[from](a) * (1 - p) + SHAPES[to](a) * p;
    const b = a + spin;
    return [cx + r * k * Math.cos(b), cy + r * k * Math.sin(b)];
  });

const mix = (a: string, b: string, p: number) => {
  const pa = parseInt(a.slice(1), 16);
  const pb = parseInt(b.slice(1), 16);
  const ch = (s: number) => Math.round(((pa >> s) & 255) * (1 - p) + ((pb >> s) & 255) * p);
  return `rgb(${ch(16)},${ch(8)},${ch(0)})`;
};

export const MorphVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={BG}
    punch={false}
    chapterColors={CHAPTER}
    renderScene={(scene, i, frames) => <MorphScene scene={scene} index={i} frames={frames} />}
  />
);

export const MorphScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  // Mốc biến hình: lúc vào cảnh, mỗi từ khóa, con số
  const beats = [0, ...kwStarts, ...(statF != null ? [statF] : [])].sort((a, b) => a - b);
  return (
    <AbsoluteFill style={{ backgroundColor: BG, overflow: "hidden" }}>
      <Hero frame={frame} index={index} beats={beats} cy={scene.stat ? 690 : 720} />
      <MorphHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <MorphStat stat={scene.stat} frame={frame} start={statF} /> : null}
      <MorphKeywords keywords={keywords} starts={kwStarts} frame={frame} top={scene.stat ? 880 : 560} />
      <MorphSubtitles scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Hình chính: biến hình theo từng mốc, có bóng viền lệch và vòng quỹ đạo ----------

const Hero = ({ frame, index, beats, cy }: { frame: number; index: number; beats: number[]; cy: number }) => {
  let step = 0;
  for (let k = 1; k < beats.length; k++) if (frame >= beats[k]) step = k;
  const p = step > 0 ? ease(frame, beats[step], 18) : 1;
  const shapeAt = (s: number) => (s + index) % SHAPES.length;
  const from = step > 0 ? shapeAt(step - 1) : shapeAt(0);
  const to = shapeAt(step);
  const grow = ease(frame, 0, 22);
  const breathe = 1 + 0.025 * Math.sin(frame / 14);
  const r = 330 * grow * breathe;
  const spin = (frame / 30) * 0.15 + index;
  const color = mix(HUES[(step + index - (step > 0 ? 1 : 0)) % 3], HUES[(step + index) % 3], p);
  const body = shapePts(from, to, p, 540, cy, r, spin);
  const echo = shapePts(from, to, p, 540 + 26, cy + 26, r, spin);
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }}>
      <circle cx={540} cy={cy} r={460 * grow} fill="none" stroke={MUTED} strokeWidth={1.5} strokeDasharray="4 14" opacity={0.6}
        style={{ transformOrigin: `540px ${cy}px`, transform: `rotate(${frame * 0.3}deg)` }} />
      <path d={ptsD(echo, true)} fill="none" stroke={TEXT} strokeWidth={3} opacity={0.35} />
      <path d={ptsD(body, true)} fill={color} opacity={0.92} />
      {/* Vệ tinh nhỏ chạy quanh quỹ đạo */}
      <circle cx={540 + 460 * grow * Math.cos(frame / 20 + index)} cy={cy + 460 * grow * Math.sin(frame / 20 + index)}
        r={14} fill={LIME} />
    </svg>
  );
};

// ---------- Tiêu đề: chữ đậm hiện qua mặt nạ quét ngang ----------

const MorphHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const p = ease(frame, HEADING_DELAY, 20);
  return (
    <div style={{ position: "absolute", top: 120, left: 70, right: 70, fontFamily: SANS }}>
      <div style={{
        display: "flex", alignItems: "center", gap: 14, marginBottom: 14, fontWeight: 700, fontSize: 26,
        letterSpacing: 6, color: LIME, opacity: p,
      }}>
        <div style={{ width: 40 * p, height: 4, borderRadius: 2, background: LIME }} />
        {String(index + 1).padStart(2, "0")}
      </div>
      <div style={{
        fontWeight: 800, fontSize: 68, lineHeight: 1.15, color: TEXT, letterSpacing: -1,
        clipPath: `inset(0 ${(1 - p) * 100}% 0 0)`,
      }}>
        {text}
      </div>
    </div>
  );
};

// ---------- Con số: nằm giữa hình chính, mặt nạ tròn nở ra ----------

const MorphStat = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start) return null;
  const p = ease(frame, start + 4, 20);
  return (
    <div style={{
      position: "absolute", top: 590, left: 0, right: 0, height: 200,
      display: "flex", alignItems: "center", justifyContent: "center",
      fontFamily: SANS, fontWeight: 800, fontSize: fitSize(stat, 600, 180, 0.62), color: BG, letterSpacing: -4,
      fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap", clipPath: `circle(${p * 75}% at 50% 50%)`,
    }}>
      {countUp(stat, p)}
    </div>
  );
};

// ---------- Từ khóa: viên thuốc co giãn từ chấm tròn thành nhãn ----------

const MorphKeywords = ({ keywords, starts, frame, top }: {
  keywords: string[]; starts: number[]; frame: number; top: number;
}) => (
  <div style={{
    position: "absolute", top, bottom: 1920 - SUB_TOP + 30, left: 60, right: 60,
    display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: 24,
  }}>
    {keywords.map((kw, i) => {
      const dot = ease(frame, starts[i], 8);
      const open = ease(frame, starts[i] + 6, 16);
      const c = HUES[(i + 1) % 3];
      return (
        <div key={i} style={{
          display: "flex", alignItems: "center", gap: 18, padding: "18px 36px", maxWidth: 960,
          borderRadius: 999, background: "rgba(20,18,31,0.72)", border: `2px solid ${c}`,
          transform: `scale(${dot})`, clipPath: `inset(0 ${(1 - open) * 45}% 0 ${(1 - open) * 45}% round 999px)`,
          fontFamily: SANS, fontWeight: 700, fontSize: 54, color: TEXT,
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
        }}>
          <div style={{ flex: "none", width: 18, height: 18, borderRadius: "50%", background: c }} />
          {kw}
        </div>
      );
    })}
  </div>
);

// ---------- Phụ đề: từ đang đọc nằm trên viên thuốc màu đổi theo từ ----------

const MorphSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const enter = ease(frame, page.start * fps, 8);
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 60, right: 60, padding: "24px 26px",
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "6px 8px",
      opacity: enter, transform: `translateY(${(1 - enter) * 14}px)`,
    }}>
      {page.words.map((w, i) => {
        const a = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: 800, fontSize: 72, lineHeight: 1.25, padding: "0 14px", borderRadius: 999,
            background: a ? HUES[i % 3] : "transparent", color: a ? BG : TEXT,
            textShadow: a ? "none" : "0 3px 14px rgba(0,0,0,0.6)",
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
