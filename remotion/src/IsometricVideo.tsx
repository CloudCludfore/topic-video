import { loadFont } from "@remotion/google-fonts/Nunito";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, isActive, lightChapter, shade, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template Isometric (theo style 03-isometric của mg-styles-15).
// Thành phố khối isometric pastel (góc 30°), khối mọc lên từ mặt đất với overshoot, so le;
// ba mặt sáng/vừa/tối cố định nguồn sáng trên-trái, lớp nền trôi chậm hơn lớp trước (parallax).

const { fontFamily } = loadFont("normal", { weights: ["700", "800", "900"], subsets: ["latin", "latin-ext", "vietnamese"] });
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const SKY = "#EEF0FF";
const INK = "#2D2A4A";
const LAV = "#B9A8FF";
const PEACH = "#FFB8A1";
const MINT = "#9EE6C8";
const BUTTER = "#FFE08A";
const ROSE = "#FF8FB1";
const FILLS = [LAV, PEACH, MINT, BUTTER, ROSE];
const SUB_TOP = 1180;

const back = Easing.bezier(0.34, 1.56, 0.64, 1);
const grow = (frame: number, f0: number, dur = 16) => interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: back });

const C30 = Math.cos(Math.PI / 6);
const S30 = 0.5;
/** Chiếu điểm (x, y, z) lưới isometric ra màn hình, gốc (ox, oy), đơn vị `u` px. */
const iso = (ox: number, oy: number, u: number) => (x: number, y: number, z: number) =>
  `${(ox + (x - y) * C30 * u).toFixed(1)},${(oy + (x + y) * S30 * u - z * u).toFixed(1)}`;

/** Khối hộp isometric: đáy (x, y), kích thước w × d, cao h (h có thể > đích khi overshoot). */
const Block = ({ P, x, y, w, d, h, color }: {
  P: ReturnType<typeof iso>; x: number; y: number; w: number; d: number; h: number; color: string;
}) => {
  if (h <= 0.001) return null;
  const top = [P(x, y, h), P(x + w, y, h), P(x + w, y + d, h), P(x, y + d, h)].join(" ");
  const left = [P(x, y + d, 0), P(x + w, y + d, 0), P(x + w, y + d, h), P(x, y + d, h)].join(" ");
  const right = [P(x + w, y, 0), P(x + w, y + d, 0), P(x + w, y + d, h), P(x + w, y, h)].join(" ");
  return (
    <g strokeLinejoin="round" stroke={shade(color, 0.55)} strokeWidth={2}>
      <polygon points={left} fill={shade(color, 0.86)} />
      <polygon points={right} fill={shade(color, 0.7)} />
      <polygon points={top} fill={shade(color, 1.12)} />
    </g>
  );
};

export const IsometricVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={SKY}
    punch={false}
    chapterColors={lightChapter(INK, ROSE, SKY, BUTTER)}
    renderScene={(scene, i, frames) => <IsometricScene scene={scene} index={i} frames={frames} />}
  />
);

export const IsometricScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: SKY, overflow: "hidden" }}>
      <AbsoluteFill style={{ background: `linear-gradient(180deg, #F7F4FF 0%, ${SKY} 55%, #E2E6FF 100%)` }} />
      <City frame={frame} index={index} frames={frames} />
      <IsoHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <IsoStat stat={scene.stat} frame={frame} start={statF} /> : null}
      <IsoKeywords keywords={keywords} starts={kwStarts} frame={frame} index={index} top={scene.stat ? 860 : 540} />
      <IsoSubtitles scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Thành phố khối: hai lớp parallax, khối mọc so le 3 frame ----------

type B = { x: number; y: number; w: number; d: number; h: number };

const FAR: B[] = [
  { x: 0, y: 0, w: 1, d: 1, h: 2.2 }, { x: 2, y: -1, w: 1, d: 1, h: 3 }, { x: 4, y: -2, w: 1.2, d: 1, h: 1.6 },
  { x: -2, y: 1, w: 1, d: 1.2, h: 2.6 }, { x: -4, y: 2, w: 1, d: 1, h: 1.8 },
];
const NEAR: B[] = [
  { x: 0, y: 0, w: 1.4, d: 1.4, h: 1.2 }, { x: 2, y: 0.4, w: 1, d: 1, h: 2.4 }, { x: 0.4, y: 2.2, w: 1, d: 1, h: 1.8 },
  { x: -1.6, y: 0.6, w: 1, d: 1.2, h: 0.8 }, { x: 3.2, y: 2.2, w: 1.2, d: 1.2, h: 1 }, { x: 1.8, y: 3.6, w: 1.6, d: 1, h: 0.6 },
];

const City = ({ frame, index, frames }: { frame: number; index: number; frames: number }) => {
  const drift = interpolate(frame, [0, frames], [0, 1], CLAMP);
  const farP = iso(540 - 30 * drift, 1470, 70);
  const nearP = iso(560 - 80 * drift, 1640, 95);
  const groundP = iso(560 - 80 * drift, 1640, 95);
  const col = (k: number) => FILLS[(k + index) % FILLS.length];
  // Vẽ từ xa tới gần (x + y nhỏ trước) để khối trước che khối sau
  const order = (bs: B[]) => bs.map((b, k) => ({ b, k })).sort((a, c) => a.b.x + a.b.y - (c.b.x + c.b.y));
  const ground = [groundP(-4, -2, 0), groundP(6, -2, 0), groundP(6, 6, 0), groundP(-4, 6, 0)].join(" ");
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }}>
      <g opacity={0.5}>
        {order(FAR).map(({ b, k }) => (
          <Block key={k} P={farP} {...b} h={b.h * grow(frame, k * 3, 18)} color={col(k + 2)} />
        ))}
      </g>
      <polygon points={ground} fill="#DCD8FA" stroke="#C9C3F5" strokeWidth={2}
        opacity={interpolate(frame, [0, 10], [0, 1], CLAMP)} />
      {order(NEAR).map(({ b, k }) => {
        const bob = 0.05 * Math.sin(frame / 20 + k);
        return <Block key={k} P={nearP} {...b} h={(b.h + bob) * grow(frame, 6 + k * 3)} color={col(k)} />;
      })}
    </svg>
  );
};

// ---------- Tiêu đề: tấm thẻ dày (mặt trên + cạnh nghiêng), bật lên ----------

const IsoHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const p = grow(frame, HEADING_DELAY, 16);
  const color = FILLS[index % FILLS.length];
  return (
    <div style={{
      position: "absolute", top: 120, left: 60, right: 60, transformOrigin: "center bottom",
      transform: `translateY(${(1 - p) * 60}px) scaleY(${Math.max(0, p)})`, opacity: Math.min(1, p * 2),
    }}>
      <div style={{
        padding: "30px 40px", borderRadius: 30, background: "#fff", color: INK,
        boxShadow: `0 16px 0 ${shade(color, 0.75)}, 0 30px 40px rgba(45,42,74,0.18)`,
        border: `3px solid ${shade(color, 0.75)}`, fontFamily: SANS,
      }}>
        <div style={{
          display: "inline-block", padding: "6px 18px", marginBottom: 12, borderRadius: 12, background: color,
          fontWeight: 900, fontSize: 26, letterSpacing: 3, color: INK,
        }}>
          KHỐI {String(index + 1).padStart(2, "0")}
        </div>
        <div style={{ fontWeight: 900, fontSize: 62, lineHeight: 1.15 }}>{text}</div>
      </div>
    </div>
  );
};

// ---------- Con số: đứng trên một bệ isometric lớn mọc lên ----------

const IsoStat = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start - 1) return null;
  const p = grow(frame, start, 16);
  const count = interpolate(frame, [start, start + 24], [0, 1], { ...CLAMP, easing: Easing.out(Easing.cubic) });
  const P = iso(540, 640, 150);
  return (
    <>
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        <Block P={P} x={-1.6} y={-1.6} w={3.2} d={3.2} h={0.6 * p} color={BUTTER} />
      </svg>
      <div style={{
        position: "absolute", top: 470, left: 0, right: 0, height: 240,
        display: "flex", alignItems: "center", justifyContent: "center",
        transform: `translateY(${(1 - p) * 90}px)`, opacity: Math.min(1, p * 1.5),
        fontFamily: SANS, fontWeight: 900, fontSize: fitSize(stat, 700, 180, 0.6), color: INK,
        fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap", letterSpacing: -2,
        textShadow: `0 8px 0 ${shade(BUTTER, 0.7)}`,
      }}>
        {countUp(stat, count)}
      </div>
    </>
  );
};

// ---------- Từ khóa: viên gạch dày mọc lên, so le trái phải ----------

const IsoKeywords = ({ keywords, starts, frame, index, top }: {
  keywords: string[]; starts: number[]; frame: number; index: number; top: number;
}) => (
  <div style={{
    position: "absolute", top, bottom: 1920 - SUB_TOP + 40, left: 60, right: 60,
    display: "flex", flexDirection: "column", justifyContent: "center", gap: 34,
  }}>
    {keywords.map((kw, i) => {
      const p = grow(frame, starts[i], 14);
      const color = FILLS[(i + index + 1) % FILLS.length];
      return (
        <div key={i} style={{
          alignSelf: i % 2 ? "flex-end" : "flex-start", maxWidth: 900, padding: "18px 36px", borderRadius: 22,
          background: color, color: INK, fontFamily: SANS, fontWeight: 900, fontSize: 54,
          boxShadow: `0 12px 0 ${shade(color, 0.7)}`, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
          transformOrigin: "center bottom", transform: `translateY(${(1 - p) * 40}px) scale(${Math.max(0, p)})`,
          opacity: Math.min(1, p * 2),
        }}>
          {kw}
        </div>
      );
    })}
  </div>
);

// ---------- Phụ đề: thẻ trắng dày, từ đang đọc nhô lên trên viên gạch hồng ----------

const IsoSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const p = grow(frame, page.start * fps, 10);
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 50, right: 50, padding: "26px 28px", borderRadius: 30,
      background: "#fff", boxShadow: `0 14px 0 ${shade(LAV, 0.7)}`, border: `3px solid ${shade(LAV, 0.7)}`,
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "8px 10px",
      transform: `translateY(${(1 - p) * 20}px)`, opacity: Math.min(1, p * 2),
    }}>
      {page.words.map((w, i) => {
        const a = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: 900, fontSize: 70, lineHeight: 1.2, padding: "0 12px", borderRadius: 14,
            background: a ? ROSE : "transparent", color: INK,
            boxShadow: a ? `0 6px 0 ${shade(ROSE, 0.7)}` : "none", transform: a ? "translateY(-4px)" : "none",
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
