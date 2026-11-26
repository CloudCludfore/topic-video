import { loadFont } from "@remotion/google-fonts/Lexend";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { findStatStart } from "./Effects";
import { CLAMP, HEADING_DELAY, currentPage, findKeywordStart } from "./Shared";
import { type ChapterColors, VideoShell } from "./Shell";
import type { SceneData, VideoProps } from "./types";

// Template Bauhaus: poster động hình học (theo style 09-bauhaus của mg-styles-15).
// Lưới module 120px (9 x 16 ô vừa khít khung dọc), chỉ dùng đỏ/vàng/xanh/đen trên nền giấy kem.
// Mỗi nhịp 0.5s một hình hành động: cung 1/4 xoay quanh góc, bán nguyệt trượt 1 ô, tam giác lật,
// ô vuông xoay quanh đỉnh. Mọi dịch chuyển là bội số nguyên của module, easing inOut quad, không overshoot.

const { fontFamily } = loadFont("normal", {
  weights: ["500", "800"],
  subsets: ["latin", "latin-ext", "vietnamese"],
});
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const PAPER = "#F1E9DA";
const RED = "#E03C31";
const YELLOW = "#F2B705";
const BLUE = "#1E4FA3";
const BLACK = "#111111";
const PRIMARIES = [RED, BLUE, YELLOW];
// Thanh chương trên nền giấy: rãnh đen mờ, chương hiện tại đỏ, góc vuông, không glow
const CHAPTER: ChapterColors = {
  track: "rgba(17,17,17,0.14)", done: BLACK, current: RED, glow: false,
  labelBg: BLACK, labelText: PAPER, labelNum: YELLOW, radius: 0,
};

const M = 120; // 1 module
const BEAT = 15; // 120 BPM ở 30 fps
const ACT = 9; // số frame của một động tác
const io2 = Easing.inOut(Easing.quad);
const ease = (frame: number, f0: number, dur = ACT) =>
  interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: io2 });

/**
 * Pha động tác (liên tục): hình hành động ở các nhịp b thỏa (b + offset) % period == 0, tính từ `start`.
 * Phần nguyên = số động tác đã xong, phần lẻ = tiến độ động tác đang chạy.
 */
const phase = (frame: number, start: number, period: number, offset: number) => {
  const b = Math.floor((frame - start) / BEAT);
  if (b < 1) return 0;
  const jMin = Math.ceil((1 + offset) / period);
  const jMax = Math.floor((b + offset) / period);
  const n = jMax - jMin + 1;
  if (n <= 0) return 0;
  return n - 1 + ease(frame, start + (period * jMax - offset) * BEAT);
};

/** Đi rồi về: 0→1 ở động tác lẻ, 1→0 ở động tác chẵn. */
const pingpong = (p: number) => (Math.floor(p) % 2 === 0 ? p % 1 : 1 - (p % 1));

export const BauhausVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={PAPER}
    punch={false} // rung + chớp trắng phá chất cơ khí của style
    chapterColors={CHAPTER}
    renderScene={(scene, i, frames) => <BauhausScene scene={scene} index={i} frames={frames} />}
  />
);

export const BauhausScene = ({ scene, index, frames }: { scene: SceneData; index: number; frames: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const keywords = (scene.keywords ?? []).map((k) => k.trim()).filter(Boolean).slice(0, 3);
  const kwStarts = keywords.map((k, i) => {
    const s = findKeywordStart(scene.cues, k);
    return s != null ? Math.round(s * fps) : Math.round((frames * (i + 1)) / (keywords.length + 1));
  });
  const statAt = scene.stat ? findStatStart(scene.cues, scene.stat) : null;
  const statF = scene.stat ? (statAt != null ? Math.round(statAt * fps) : Math.round(frames * 0.4)) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: PAPER, overflow: "hidden" }}>
      <Grid frame={frame} />
      <Poster frame={frame} index={index} stat={scene.stat ?? null} statF={statF} />
      <BauhausHeading text={scene.heading} frame={frame} index={index} />
      <KeywordBars keywords={keywords} starts={kwStarts} frame={frame} index={index} />
      <BauhausSubtitles scene={scene} />
      <Footer frame={frame} index={index} />
      <PaperTooth />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Lưới module mờ, kẻ dần lúc mở cảnh ----------

const Grid = ({ frame }: { frame: number }) => (
  <svg width={1080} height={1920} style={{ position: "absolute" }}>
    {Array.from({ length: 8 }, (_, k) => {
      const p = interpolate(frame, [k, k + 10], [0, 1], CLAMP);
      return <line key={`v${k}`} x1={(k + 1) * M} y1={0} x2={(k + 1) * M} y2={1920 * p}
        stroke={BLACK} strokeOpacity={0.08} strokeWidth={2} />;
    })}
    {Array.from({ length: 15 }, (_, k) => {
      const p = interpolate(frame, [k * 0.6, k * 0.6 + 10], [0, 1], CLAMP);
      return <line key={`h${k}`} x1={0} y1={(k + 1) * M} x2={1080 * p} y2={(k + 1) * M}
        stroke={BLACK} strokeOpacity={0.08} strokeWidth={2} />;
    })}
  </svg>
);

// ---------- Cụm hình học hàng 4-8; cảnh lẻ lật gương, màu xoay vòng theo cảnh ----------

const Poster = ({ frame, index, stat, statF }: {
  frame: number; index: number; stat: string | null; statF: number | null;
}) => {
  const role = (k: number) => PRIMARIES[(k + index) % 3];
  const mirror = index % 2 === 1;
  // Mỗi hình bật ra ngay trên nhịp (không fade), lệch nhau nửa nhịp
  const appear = (i: number) => 4 + i * 5;
  const shown = (i: number) => frame >= appear(i);
  const act = (i: number, period: number, offset: number) => phase(frame, appear(i) + BEAT, period, offset);

  const circleCx = 3 * M + M * pingpong(act(0, 4, 0));
  const quarterRot = 90 * act(1, 2, 1);
  const triScale = Math.cos(Math.PI * act(2, 3, 2));
  const barDy = M * pingpong(act(3, 4, 2));
  const semiDx = -M * pingpong(act(4, 2, 1));
  const squareRot = -90 * pingpong(act(5, 2, 0));
  const statOn = stat != null && statF != null && frame >= statF;
  const blend = { mixBlendMode: "multiply" as const };
  const ruleH = interpolate(frame, [0, 10], [0, 1], CLAMP);
  const ruleV = interpolate(frame, [4, 14], [0, 1], CLAMP);

  return (
    <>
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        <g transform={mirror ? "translate(1080 0) scale(-1 1)" : undefined}>
          <rect x={0} y={4 * M - 3} width={1080 * ruleH} height={6} fill={BLACK} />
          <rect x={7 * M - 3} y={4 * M} width={6} height={6 * M * ruleV} fill={BLACK} />
          {shown(0) ? <circle cx={circleCx} cy={6 * M} r={2 * M} fill={statOn ? BLACK : role(0)} style={blend} /> : null}
          {shown(1) ? (
            <path d={`M${6 * M} ${6 * M} L${8 * M} ${6 * M} A${2 * M} ${2 * M} 0 0 0 ${6 * M} ${4 * M} Z`}
              transform={`rotate(${quarterRot} ${6 * M} ${6 * M})`} fill={role(1)} style={blend} />
          ) : null}
          {shown(2) ? (
            <path d={`M${7 * M} ${6 * M} L${9 * M} ${6 * M} L${8 * M} ${4 * M} Z`}
              transform={`translate(${8 * M} 0) scale(${triScale} 1) translate(${-8 * M} 0)`} fill={role(2)} style={blend} />
          ) : null}
          {shown(3) ? <rect x={0} y={4 * M + barDy} width={M} height={3 * M} fill={BLACK} /> : null}
          {shown(4) ? (
            <path d={`M${4 * M + semiDx} ${9 * M} A${M} ${M} 0 0 1 ${6 * M + semiDx} ${9 * M} Z`} fill={role(2)} style={blend} />
          ) : null}
          {shown(5) ? (
            <rect x={8 * M} y={8 * M} width={M} height={M} fill={role(1)} style={blend}
              transform={`rotate(${squareRot} ${8 * M} ${9 * M})`} />
          ) : null}
        </g>
      </svg>
      {statOn ? <StatInCircle stat={stat!} local={frame - statF!} cx={mirror ? 1080 - circleCx : circleCx} /> : null}
    </>
  );
};

/** Con số in trong vòng tròn đã chuyển đen, lộ ra bằng một nhát gạt từ dưới lên (tuyến tính, cơ khí). */
const StatInCircle = ({ stat, local, cx }: { stat: string; local: number; cx: number }) => {
  const wipe = interpolate(local, [0, 6], [100, 0], CLAMP);
  const size = Math.min(170, (3.4 * M) / Math.max(1, Array.from(stat).length * 0.62));
  return (
    <div style={{
      position: "absolute", left: cx - 2 * M, top: 4 * M, width: 4 * M, height: 4 * M,
      display: "flex", alignItems: "center", justifyContent: "center",
      clipPath: `inset(${wipe}% 0 0 0)`,
      fontFamily: SANS, fontWeight: 800, fontSize: size, color: PAPER, letterSpacing: -2,
      fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap",
    }}>
      {stat}
    </div>
  );
};

// ---------- Tiêu đề: chữ in hoa đậm, căn trái, từng chữ hiện tức thì ----------

const BauhausHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const words = text.normalize("NFC").split(/\s+/).filter(Boolean);
  return (
    <>
      <div style={{
        position: "absolute", top: 118, left: 60, display: "flex", alignItems: "center", gap: 16,
        fontFamily: SANS, fontWeight: 500, fontSize: 24, letterSpacing: 6, color: BLACK,
        opacity: frame >= 2 ? 1 : 0,
      }}>
        <div style={{ width: 24, height: 24, background: RED }} />
        № {String(index + 1).padStart(2, "0")} · KONSTRUKTION
      </div>
      <div style={{
        position: "absolute", top: 166, left: 60, right: 60,
        fontFamily: SANS, fontWeight: 800, fontSize: 66, lineHeight: 1.15, letterSpacing: -1,
        color: BLACK, textTransform: "uppercase",
      }}>
        {words.map((w, i) => (
          <span key={i} style={{ visibility: frame >= HEADING_DELAY + i * 3 ? "visible" : "hidden" }}>{w} </span>
        ))}
      </div>
    </>
  );
};

// ---------- Từ khóa: dải màu cao 1 module trượt vào từ trái, hàng 9-11 ----------

const KeywordBars = ({ keywords, starts, frame, index }: {
  keywords: string[]; starts: number[]; frame: number; index: number;
}) => {
  const fills = [BLACK, RED, BLUE];
  return (
    <>
      {keywords.map((kw, i) => {
        if (frame < starts[i]) return null;
        const p = ease(frame, starts[i]);
        return (
          <div key={i} style={{
            position: "absolute", top: (9 + i) * M, left: 0, height: M, maxWidth: 1080,
            display: "flex", alignItems: "center", gap: 36, padding: "0 60px",
            background: fills[(i + index) % fills.length], transform: `translateX(${(p - 1) * 1080}px)`,
            fontFamily: SANS, fontWeight: 800, fontSize: 58, color: PAPER, letterSpacing: 1,
            whiteSpace: "nowrap", overflow: "hidden",
          }}>
            {kw}
            <span style={{ fontWeight: 500, fontSize: 26, letterSpacing: 4, opacity: 0.7 }}>
              {String(i + 1).padStart(2, "0")}
            </span>
          </div>
        );
      })}
    </>
  );
};

// ---------- Phụ đề: chữ đen trên giấy, từ đang đọc in nền đỏ ----------

const BauhausSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  return (
    <div style={{
      position: "absolute", top: 12 * M, left: 0, right: 0, height: 2 * M, padding: "0 60px",
      display: "flex", flexWrap: "wrap", gap: "4px 20px", alignContent: "center", alignItems: "baseline",
      background: YELLOW,
    }}>
      {page.words.map((w, i) => {
        const active = t >= w.start && (i === page.words.length - 1 || t < page.words[i + 1].start);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: 800, fontSize: 80, lineHeight: 1.15, padding: "0 12px",
            background: active ? BLACK : "transparent", color: active ? YELLOW : BLACK,
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};

// ---------- Chân poster: thước đen + chữ nhỏ kiểu Swiss ----------

const Footer = ({ frame, index }: { frame: number; index: number }) => {
  const p = interpolate(frame, [6, 18], [0, 1], CLAMP);
  return (
    <>
      <div style={{ position: "absolute", top: 14 * M + 30, left: 0, width: 1080 * p, height: 8, background: BLACK }} />
      <div style={{
        position: "absolute", top: 14 * M + 54, left: 60, right: 60, display: "flex", justifyContent: "space-between",
        fontFamily: SANS, fontWeight: 500, fontSize: 24, letterSpacing: 8, color: BLACK, opacity: p,
      }}>
        <span>FORM · FARBE · FUNKTION</span>
        <span>{String(index + 1).padStart(2, "0")}</span>
      </div>
    </>
  );
};

// Vân giấy rất nhẹ để nền kem không phẳng như màu số
const PaperTooth = () => (
  <svg width={1080} height={1920} style={{ position: "absolute", opacity: 0.12, mixBlendMode: "multiply", pointerEvents: "none" }}>
    <filter id="tooth">
      <feTurbulence type="fractalNoise" baseFrequency={0.9} numOctaves={2} seed={7} />
      <feColorMatrix type="saturate" values="0" />
    </filter>
    <rect width={1080} height={1920} filter="url(#tooth)" />
  </svg>
);
