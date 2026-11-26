import { loadFont } from "@remotion/google-fonts/Sriracha";
import { AbsoluteFill, Audio, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type Pt, type SceneProps, countUp, fitSize, isActive, lightChapter, partial, ptsD, ring, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template Cel boil (theo style 05-cel-boil của mg-styles-15).
// Hoạt hình vẽ tay: nét mực "sôi" (vẽ lại mỗi 2 frame bằng feTurbulence đổi seed), chuyển động "on 2s"
// (giữ mỗi tư thế 2 frame), smear khi bật vào, khói/tia lửa kiểu cel, vân giấy nhân 12%.

const { fontFamily } = loadFont("normal", { weights: ["400"], subsets: ["latin", "latin-ext", "vietnamese"] });
const HAND = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const PAPER = "#F6EBD3";
const INK = "#1B1714";
const TOMATO = "#E8452C";
const SUN = "#FFC93C";
const SKY = "#6EC1E4";
const CREAM = "#FFF8E8";
const SUB_TOP = 1180;

/** Frame "on 2s": giữ mỗi tư thế 2 frame như hoạt hình vẽ tay. */
const on2 = (frame: number) => frame - (frame % 2);

export const CelBoilVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={PAPER}
    punch={false}
    chapterColors={lightChapter(INK, TOMATO, PAPER, SUN, 2)}
    renderScene={(scene, i, frames) => <CelBoilScene scene={scene} index={i} frames={frames} />}
  />
);

export const CelBoilScene = ({ scene, index, frames }: SceneProps) => {
  const frame = on2(useCurrentFrame());
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  // Seed đổi mỗi 2 frame, xoay vòng 3 bản vẽ như boil thật
  const seed = Math.floor(frame / 2) % 3;
  return (
    <AbsoluteFill style={{ backgroundColor: PAPER, overflow: "hidden" }}>
      <svg width={0} height={0} style={{ position: "absolute" }}>
        <filter id={`boil-${index}`}>
          <feTurbulence type="fractalNoise" baseFrequency={0.035} numOctaves={2} seed={seed + index * 3} />
          <feDisplacementMap in="SourceGraphic" scale={5} />
        </filter>
      </svg>
      <AbsoluteFill style={{ filter: `url(#boil-${index})` }}>
        <Doodles frame={frame} index={index} />
        <CelHeading text={scene.heading} frame={frame} index={index} />
        {scene.stat && statF != null ? <CelStat stat={scene.stat} frame={frame} start={statF} /> : null}
        <CelKeywords keywords={keywords} starts={kwStarts} frame={frame} top={scene.stat ? 860 : 540} />
      </AbsoluteFill>
      <CelSubtitles scene={scene} />
      <PaperGrain />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Hình vẽ nền: mặt trời, mây, sao, nét ngoằn ngoèo vẽ dần ----------

const wobble = (pts: Pt[], key: string, amp = 6): Pt[] =>
  pts.map(([x, y], i) => [x + (random(`${key}x${i}`) - 0.5) * amp, y + (random(`${key}y${i}`) - 0.5) * amp]);

const Doodles = ({ frame, index }: { frame: number; index: number }) => {
  const draw = (f0: number, dur = 18) => interpolate(frame, [f0, f0 + dur], [0, 1], CLAMP);
  const left = index % 2 === 0;
  const sunX = left ? 880 : 200;
  const sun = wobble(ring(sunX, 1560, 90, 28), `sun${index}`, 8);
  const cloud: Pt[] = wobble([
    [0, 0], [30, -40], [80, -50], [120, -20], [170, -45], [220, -10], [240, 30], [0, 30], [0, 0],
  ].map(([x, y]) => [(left ? 90 : 760) + x, 1700 + y]), `cl${index}`, 6);
  const squiggle: Pt[] = Array.from({ length: 24 }, (_, i) => [60 + i * 40, 1050 + 22 * Math.sin(i * 1.3 + index)]);
  const bob = 6 * Math.sin(frame / 8);
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }}>
      <g transform={`translate(0 ${bob})`}>
        {draw(4) >= 1 ? <path d={ptsD(sun, true)} fill={SUN} /> : null}
        <path d={ptsD(partial(sun, draw(4)))} fill="none" stroke={INK} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" />
        {Array.from({ length: 8 }, (_, k) => {
          const a = (k / 8) * Math.PI * 2 + frame / 40;
          const p = draw(14 + k, 6);
          return <line key={k} x1={sunX + 120 * Math.cos(a)} y1={1560 + 120 * Math.sin(a)}
            x2={sunX + (120 + 50 * p) * Math.cos(a)} y2={1560 + (120 + 50 * p) * Math.sin(a)}
            stroke={INK} strokeWidth={7} strokeLinecap="round" />;
        })}
      </g>
      {draw(10) >= 1 ? <path d={ptsD(cloud, true)} fill={CREAM} /> : null}
      <path d={ptsD(partial(cloud, draw(10)))} fill="none" stroke={INK} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" />
      <path d={ptsD(partial(squiggle, draw(20, 24)))} fill="none" stroke={TOMATO} strokeWidth={6} strokeLinecap="round" opacity={0.7} />
      {[[140, 560], [960, 700], [100, 900]].map(([x, y], k) => {
        const s = 1 + 0.25 * Math.sin(frame / 5 + k * 2);
        return (
          <path key={k} transform={`translate(${x} ${y}) scale(${s})`}
            d="M0 -22 L6 -6 L22 0 L6 6 L0 22 L-6 6 L-22 0 L-6 -6 Z" fill={k === 1 ? SKY : SUN}
            stroke={INK} strokeWidth={4} strokeLinejoin="round" opacity={draw(8 + k * 4, 4)} />
        );
      })}
    </svg>
  );
};

// ---------- Tiêu đề: bảng giấy viền mực, smear lúc bật vào ----------

/** Smear kiểu cel: 2 frame kéo dãn theo chiều rơi rồi bật về đúng dáng (không nội suy mượt). */
const smear = (frame: number, f0: number) => {
  const d = frame - f0;
  if (d < 0) return { opacity: 0, transform: "translateY(-60px)" };
  if (d < 2) return { opacity: 1, transform: "translateY(-24px) scale(0.86, 1.25)" };
  if (d < 4) return { opacity: 1, transform: "translateY(6px) scale(1.12, 0.9)" };
  return { opacity: 1, transform: "none" };
};

const CelHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => (
  <div style={{
    position: "absolute", top: 120, left: 60, right: 60, padding: "26px 36px",
    background: CREAM, border: `6px solid ${INK}`, borderRadius: 28, boxShadow: `10px 10px 0 ${INK}`,
    rotate: `${index % 2 ? 1.2 : -1.2}deg`, ...smear(frame, HEADING_DELAY),
  }}>
    <div style={{ fontFamily: HAND, fontSize: 30, color: TOMATO, marginBottom: 4 }}>
      Tập {String(index + 1).padStart(2, "0")} ✎
    </div>
    <div style={{ fontFamily: HAND, fontSize: 66, lineHeight: 1.2, color: INK }}>{text}</div>
  </div>
);

// ---------- Con số: bong bóng nổ kiểu truyện tranh, có khói + tia lửa ----------

const CelStat = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start) return null;
  const local = frame - start;
  const burst: Pt[] = Array.from({ length: 25 }, (_, i) => {
    const a = (i / 24) * Math.PI * 2;
    const r = i % 2 ? 230 : 300;
    return [540 + r * 1.35 * Math.cos(a), 640 + r * 0.7 * Math.sin(a)];
  });
  const p = interpolate(local, [0, 20], [0, 1], CLAMP);
  return (
    <>
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        {Array.from({ length: 6 }, (_, k) => {
          const a = (k / 6) * Math.PI * 2 + 0.3;
          const d = 340 + 120 * p;
          return <circle key={k} cx={540 + d * Math.cos(a)} cy={640 + d * 0.6 * Math.sin(a)} r={30 * (1 - p) + 4}
            fill={CREAM} stroke={INK} strokeWidth={4} opacity={1 - p} />;
        })}
        <path d={ptsD(burst, true)} fill={SUN} stroke={INK} strokeWidth={7} strokeLinejoin="round" style={smear(frame, start)} />
      </svg>
      <div style={{
        position: "absolute", top: 520, left: 0, right: 0, height: 240,
        display: "flex", alignItems: "center", justifyContent: "center", ...smear(frame, start + 1),
        fontFamily: HAND, fontSize: fitSize(stat, 680, 170, 0.55), color: TOMATO, whiteSpace: "nowrap",
        WebkitTextStroke: `6px ${INK}`, paintOrder: "stroke fill",
      }}>
        {countUp(stat, interpolate(local, [0, 20], [0, 1], CLAMP))}
      </div>
    </>
  );
};

// ---------- Từ khóa: nhãn giấy dán lệch, bật vào bằng smear ----------

const CelKeywords = ({ keywords, starts, frame, top }: {
  keywords: string[]; starts: number[]; frame: number; top: number;
}) => {
  const fills = [TOMATO, SKY, SUN];
  return (
    <div style={{
      position: "absolute", top, bottom: 1920 - SUB_TOP + 30, left: 60, right: 60,
      display: "flex", flexDirection: "column", justifyContent: "center", gap: 26,
    }}>
      {keywords.map((kw, i) => (
        <div key={i} style={{
          alignSelf: i % 2 ? "flex-end" : "flex-start", maxWidth: 900, padding: "12px 34px",
          background: fills[i % fills.length], border: `5px solid ${INK}`, borderRadius: 18,
          boxShadow: `7px 7px 0 ${INK}`, rotate: `${i % 2 ? 2 : -2}deg`,
          fontFamily: HAND, fontSize: 56, color: i === 2 ? INK : CREAM,
          WebkitTextStroke: i === 2 ? undefined : `3px ${INK}`, paintOrder: "stroke fill",
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
          ...smear(frame, starts[i]),
        }}>
          {kw}
        </div>
      ))}
    </div>
  );
};

// ---------- Phụ đề: chữ viết tay trên dải giấy, từ đang đọc gạch chân đỏ ----------

const CelSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = on2(frame) / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 50, right: 50, padding: "22px 30px",
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 22px",
      background: CREAM, border: `6px solid ${INK}`, borderRadius: 24, boxShadow: `8px 8px 0 ${INK}`,
    }}>
      {page.words.map((w, i) => {
        const active = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: HAND, fontSize: 76, lineHeight: 1.25, color: active ? TOMATO : INK,
            textDecoration: active ? `underline 6px ${INK}` : "none", textUnderlineOffset: 10,
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};

// Vân giấy nhân ~12%
const PaperGrain = () => (
  <svg width={1080} height={1920} style={{ position: "absolute", opacity: 0.12, mixBlendMode: "multiply", pointerEvents: "none" }}>
    <filter id="cel-grain">
      <feTurbulence type="fractalNoise" baseFrequency={0.8} numOctaves={3} seed={11} />
      <feColorMatrix type="saturate" values="0" />
    </filter>
    <rect width={1080} height={1920} filter="url(#cel-grain)" />
  </svg>
);
