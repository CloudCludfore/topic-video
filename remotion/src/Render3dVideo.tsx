import { loadFont } from "@remotion/google-fonts/Quicksand";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, isActive, lightChapter, shade, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template 3D render (theo style 04-3d-render của mg-styles-15).
// Khối kẹo pastel bóng: cầu, viên thuốc, xuyến giả 3D bằng radial-gradient (đèn trên-trái, bóng đổ mềm dưới đất),
// chuyển động nặng có quán tính (ease-out dài), trôi nổi chậm, thẻ "nhựa" mềm bo tròn.

const { fontFamily } = loadFont("normal", { weights: ["500", "700"], subsets: ["latin", "latin-ext", "vietnamese"] });
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const BG = "#F3E9F7";
const INK = "#3B2E58";
const PINK = "#FF9EC7";
const LILAC = "#B7A2FF";
const AQUA = "#8FE3E8";
const LEMON = "#FFE27A";
const PEACH = "#FFB59A";
const CANDY = [PINK, LILAC, AQUA, LEMON, PEACH];
const SUB_TOP = 1180;

const heavy = Easing.bezier(0.16, 1, 0.3, 1);
const settle = (frame: number, f0: number, dur = 26) => interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: heavy });

/** Bề mặt kẹo bóng: điểm sáng trên-trái, lõi màu, viền tối dưới-phải. */
const glossy = (c: string) =>
  `radial-gradient(circle at 32% 28%, #ffffff 0%, ${shade(c, 1.35)} 12%, ${c} 42%, ${shade(c, 0.72)} 82%, ${shade(c, 0.55)} 100%)`;

const plastic = (c: string, radius = 40) => ({
  background: `linear-gradient(160deg, ${shade(c, 1.25)} 0%, ${c} 55%, ${shade(c, 0.88)} 100%)`,
  borderRadius: radius,
  boxShadow: `inset 0 6px 10px rgba(255,255,255,0.7), inset 0 -10px 18px ${shade(c, 0.75)}, 0 24px 40px rgba(59,46,88,0.22)`,
});

export const Render3dVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={BG}
    punch={false}
    chapterColors={lightChapter(INK, PINK, BG, LEMON, 999)}
    renderScene={(scene, i, frames) => <Render3dScene scene={scene} index={i} frames={frames} />}
  />
);

export const Render3dScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: BG, overflow: "hidden" }}>
      <AbsoluteFill style={{ background: `radial-gradient(90% 60% at 50% 30%, #FFF7FB 0%, ${BG} 60%, #E6D9F2 100%)` }} />
      <Props frame={frame} index={index} />
      <Heading3d text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <Stat3d stat={scene.stat} frame={frame} start={statF} index={index} /> : null}
      <Keywords3d keywords={keywords} starts={kwStarts} frame={frame} index={index} top={scene.stat ? 860 : 540} />
      <Subtitles3d scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Đồ vật kẹo nổi: cầu, viên thuốc, xuyến; rơi vào có quán tính rồi trôi ----------

type Obj = { kind: "sphere" | "pill" | "torus"; x: number; y: number; s: number; rot: number };
const LAYOUTS: Obj[][] = [
  [{ kind: "sphere", x: 900, y: 520, s: 220, rot: 0 }, { kind: "pill", x: 150, y: 1600, s: 170, rot: -30 },
    { kind: "torus", x: 880, y: 1640, s: 200, rot: 20 }, { kind: "sphere", x: 120, y: 760, s: 90, rot: 0 }],
  [{ kind: "torus", x: 160, y: 560, s: 210, rot: -15 }, { kind: "sphere", x: 920, y: 1580, s: 240, rot: 0 },
    { kind: "pill", x: 940, y: 820, s: 140, rot: 40 }, { kind: "sphere", x: 220, y: 1700, s: 110, rot: 0 }],
];

const Props = ({ frame, index }: { frame: number; index: number }) => {
  const objs = LAYOUTS[index % LAYOUTS.length];
  return (
    <AbsoluteFill>
      {objs.map((o, k) => {
        const p = settle(frame, k * 5, 30);
        const c = CANDY[(k + index) % CANDY.length];
        const fy = 16 * Math.sin(frame / 28 + k * 1.7);
        const y = o.y + (1 - p) * -260 + fy;
        const spin = o.rot + 8 * Math.sin(frame / 40 + k);
        const shadowScale = 1 - fy / 120;
        return (
          <div key={k}>
            <div style={{
              position: "absolute", left: o.x - o.s * 0.5, top: o.y + o.s * 0.62, width: o.s, height: o.s * 0.18,
              borderRadius: "50%", background: "rgba(59,46,88,0.22)", filter: "blur(14px)",
              transform: `scale(${shadowScale})`, opacity: p,
            }} />
            <div style={{
              position: "absolute", left: o.x - o.s / 2, top: y - o.s / 2, width: o.s, height: o.s,
              opacity: Math.min(1, p * 2), transform: `rotate(${spin}deg)`,
              display: "flex", alignItems: "center", justifyContent: "center",
            }}>
              {o.kind === "sphere" ? (
                <div style={{ width: o.s, height: o.s, borderRadius: "50%", background: glossy(c) }} />
              ) : o.kind === "pill" ? (
                <div style={{ width: o.s, height: o.s * 0.46, borderRadius: 999, background: glossy(c) }} />
              ) : (
                <div style={{
                  width: o.s, height: o.s, borderRadius: "50%",
                  background: `radial-gradient(circle, transparent 0 30%, ${shade(c, 0.6)} 31%, ${c} 45%, ${shade(c, 1.35)} 55%, ${c} 68%, ${shade(c, 0.6)} 70%, transparent 71%)`,
                }} />
              )}
            </div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

// ---------- Tiêu đề: thẻ nhựa mềm, hạ xuống có quán tính ----------

const Heading3d = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const p = settle(frame, HEADING_DELAY);
  const c = CANDY[index % CANDY.length];
  return (
    <div style={{
      position: "absolute", top: 120, left: 60, right: 60, padding: "30px 42px",
      ...plastic("#FFFFFF", 44), opacity: p, transform: `translateY(${(1 - p) * -50}px) scale(${0.94 + 0.06 * p})`,
      fontFamily: SANS,
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 10 }}>
        <div style={{ width: 34, height: 34, borderRadius: "50%", background: glossy(c) }} />
        <span style={{ fontWeight: 700, fontSize: 28, letterSpacing: 4, color: shade(c, 0.6) }}>
          PHẦN {String(index + 1).padStart(2, "0")}
        </span>
      </div>
      <div style={{ fontWeight: 700, fontSize: 64, lineHeight: 1.16, color: INK }}>{text}</div>
    </div>
  );
};

// ---------- Con số: quả cầu kẹo lớn chứa số ----------

const Stat3d = ({ stat, frame, start, index }: { stat: string; frame: number; start: number; index: number }) => {
  if (frame < start - 1) return null;
  const p = settle(frame, start, 28);
  const c = CANDY[(index + 2) % CANDY.length];
  const len = Array.from(stat).length;
  const w = Math.min(860, Math.max(320, len * 95 + 120));
  return (
    <div style={{ position: "absolute", top: 480, left: 0, right: 0, height: 320, display: "flex", justifyContent: "center" }}>
      <div style={{
        position: "absolute", top: 300, width: w * 0.8, height: 40, borderRadius: "50%",
        background: "rgba(59,46,88,0.2)", filter: "blur(16px)", opacity: p,
      }} />
      <div style={{
        width: w, height: 300, borderRadius: 150, background: glossy(c),
        display: "flex", alignItems: "center", justifyContent: "center",
        transform: `translateY(${(1 - p) * -200}px) scale(${0.8 + 0.2 * p})`, opacity: Math.min(1, p * 2),
        fontFamily: SANS, fontWeight: 700, fontSize: fitSize(stat, w - 100, 180, 0.6), color: "#fff",
        textShadow: `0 6px 0 ${shade(c, 0.6)}, 0 12px 20px rgba(59,46,88,0.3)`,
        fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap",
      }}>
        {countUp(stat, p)}
      </div>
    </div>
  );
};

// ---------- Từ khóa: viên nhựa màu, hạt cầu nhỏ đầu dòng ----------

const Keywords3d = ({ keywords, starts, frame, index, top }: {
  keywords: string[]; starts: number[]; frame: number; index: number; top: number;
}) => (
  <div style={{
    position: "absolute", top, bottom: 1920 - SUB_TOP + 40, left: 60, right: 60,
    display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", gap: 30,
  }}>
    {keywords.map((kw, i) => {
      const p = settle(frame, starts[i], 22);
      const c = CANDY[(i + index + 1) % CANDY.length];
      return (
        <div key={i} style={{
          display: "flex", alignItems: "center", gap: 20, padding: "20px 42px 20px 24px", maxWidth: 960,
          ...plastic(c, 999), opacity: p, transform: `translateY(${(1 - p) * 60}px) scale(${0.9 + 0.1 * p})`,
          fontFamily: SANS, fontWeight: 700, fontSize: 54, color: INK,
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
        }}>
          <div style={{ flex: "none", width: 46, height: 46, borderRadius: "50%", background: glossy("#FFFFFF") }} />
          {kw}
        </div>
      );
    })}
  </div>
);

// ---------- Phụ đề: thẻ nhựa trắng, từ đang đọc nằm trên viên kẹo hồng ----------

const Subtitles3d = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const p = settle(frame, page.start * fps, 12);
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 50, right: 50, padding: "26px 28px",
      ...plastic("#FFFFFF", 40), display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "8px 10px",
      opacity: p, transform: `translateY(${(1 - p) * 16}px)`,
    }}>
      {page.words.map((w, i) => {
        const a = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: 700, fontSize: 70, lineHeight: 1.22, padding: "0 14px", borderRadius: 999,
            color: a ? "#fff" : INK, background: a ? glossy(PINK) : "transparent",
            textShadow: a ? `0 3px 0 ${shade(PINK, 0.6)}` : "none",
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
