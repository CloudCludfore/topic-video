import { loadFont } from "@remotion/google-fonts/VT323";
import { AbsoluteFill, Audio, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template Pixel (theo style 20-pixel của mg-styles-15).
// Lưới 180×320 điểm ảnh phóng ×6, bảng màu PICO-8, chuyển cảnh/di chuyển theo bậc (không nội suy mượt),
// dither bàn cờ giữa các dải màu, scanline CRT, hộp thoại gõ chữ kiểu RPG, font VT323.

const { fontFamily } = loadFont("normal", { weights: ["400"], subsets: ["latin", "latin-ext", "vietnamese"] });
const PIX = `"${fontFamily}", "Courier New", monospace`;

// Bảng màu PICO-8
const BLACK = "#000000";
const NAVY = "#1D2B53";
const PLUM = "#7E2553";
const GREEN = "#008751";
const BROWN = "#AB5236";
const LIGHT = "#C2C3C7";
const WHITE = "#FFF1E8";
const RED = "#FF004D";
const ORANGE = "#FFA300";
const YELLOW = "#FFEC27";
const LIME = "#00E436";
const BLUE = "#29ADFF";
const LAVENDER = "#83769C";
const PINK = "#FF77A8";

const P = 6; // 1 điểm ảnh = 6px
const SUB_TOP = 1180;
const snap = (v: number) => Math.round(v / P) * P;
/** Tiến độ theo bậc: chia [f0, f0+dur] thành `steps` nấc, không có giá trị trung gian. */
const steps = (frame: number, f0: number, dur: number, n = 4) =>
  Math.floor(interpolate(frame, [f0, f0 + dur], [0, 1], CLAMP) * n) / n;
const blink = (frame: number, period = 16) => Math.floor(frame / (period / 2)) % 2 === 0;

const CHAPTER = {
  track: "rgba(255,241,232,0.2)", done: BLUE, current: YELLOW, glow: false,
  labelBg: NAVY, labelText: WHITE, labelNum: YELLOW, radius: 0,
};

/** Viền pixel 2 lớp (đen ngoài, màu trong) bằng box-shadow cứng, góc vát 1 điểm ảnh. */
const pixBox = (fill: string, edge: string) => ({
  background: fill,
  boxShadow: [
    `0 0 0 ${P}px ${edge}`, `0 0 0 ${P * 2}px ${BLACK}`, `${P * 2}px ${P * 2}px 0 ${P * 2}px ${BLACK}`,
  ].join(", "),
});

export const PixelVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={NAVY}
    punch={false}
    chapterColors={CHAPTER}
    renderScene={(scene, i, frames) => <PixelScene scene={scene} index={i} frames={frames} />}
  />
);

export const PixelScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: NAVY, overflow: "hidden" }}>
      <World frame={frame} index={index} />
      <PixelHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <PixelStat stat={scene.stat} frame={frame} start={statF} /> : null}
      <PixelMenu keywords={keywords} starts={kwStarts} frame={frame} top={scene.stat ? 860 : 520} />
      <DialogBox scene={scene} />
      <Crt />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Thế giới nền: trời dải màu + dither, sao nhấp nháy, núi và mặt đất ô gạch, sprite nhảy ----------

const SKIES = [[NAVY, PLUM, ORANGE], [BLACK, NAVY, BLUE], [NAVY, LAVENDER, PINK], [BLACK, PLUM, RED]];

const World = ({ frame, index }: { frame: number; index: number }) => {
  const [top, mid, low] = SKIES[index % SKIES.length];
  const scroll = snap((frame * 1.5) % (P * 40)); // núi trôi chậm theo nấc 6px
  const bands: [number, number, string, string][] = [
    [0, 900, top, top], [900, 60, top, mid], [960, 420, mid, mid], [1380, 60, mid, low], [1440, 480, low, low],
  ];
  const stars = Array.from({ length: 26 }, (_, k) => ({
    x: snap(random(`sx${index}-${k}`) * 1080), y: snap(random(`sy${index}-${k}`) * 880),
    on: random(`st${index}-${k}-${Math.floor(frame / 10)}`) > 0.25, big: k % 5 === 0,
  }));
  const ridge = (off: number, amp: number, base: number) =>
    Array.from({ length: 1080 / P / 4 + 2 }, (_, i) => {
      const x = i * P * 4 - (off % (P * 4));
      const h = snap(amp * (0.5 + 0.5 * Math.sin((i + Math.floor(off / (P * 4))) * 0.7 + index)));
      return <rect key={i} x={x} y={base - h} width={P * 4} height={h + 400} />;
    });
  const hop = [0, -P * 2, -P * 4, -P * 5, -P * 4, -P * 2][Math.floor(frame / 4) % 6];
  const spriteX = snap(120 + ((frame * 3) % 840));
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }} shapeRendering="crispEdges">
      <defs>
        {bands.map(([, , a, b], k) => a !== b ? (
          <pattern key={k} id={`dither-${index}-${k}`} width={P * 2} height={P * 2} patternUnits="userSpaceOnUse">
            <rect width={P * 2} height={P * 2} fill={a} />
            <rect width={P} height={P} fill={b} />
            <rect x={P} y={P} width={P} height={P} fill={b} />
          </pattern>
        ) : null)}
      </defs>
      {bands.map(([y, h, a, b], k) => (
        <rect key={k} x={0} y={y} width={1080} height={h} fill={a === b ? a : `url(#dither-${index}-${k})`} />
      ))}
      {stars.map((s, k) => s.on ? (
        <rect key={k} x={s.x} y={s.y} width={s.big ? P * 2 : P} height={s.big ? P * 2 : P} fill={s.big ? YELLOW : WHITE} />
      ) : null)}
      <g fill={LAVENDER} opacity={0.9}>{ridge(scroll * 0.5, 180, 1560)}</g>
      <g fill={NAVY}>{ridge(scroll, 120, 1660)}</g>
      {/* Mặt đất: cỏ + gạch */}
      <rect x={0} y={1700} width={1080} height={P * 3} fill={LIME} />
      <rect x={0} y={1700 + P * 3} width={1080} height={220} fill={BROWN} />
      {Array.from({ length: 12 }, (_, i) => (
        <rect key={i} x={i * 96} y={1760} width={P * 8} height={P} fill={BLACK} opacity={0.35} />
      ))}
      <rect x={0} y={1700} width={1080} height={P} fill={GREEN} />
      {/* Sprite đồng xu nhảy */}
      <g transform={`translate(${spriteX} ${1700 - P * 8 + hop})`}>
        <rect x={P * 2} y={0} width={P * 4} height={P * 8} fill={BLACK} />
        <rect x={P} y={P} width={P * 6} height={P * 6} fill={BLACK} />
        <rect x={P * 2} y={P} width={P * 4} height={P * 6} fill={YELLOW} />
        <rect x={P * 3} y={P * 2} width={P} height={P * 4} fill={ORANGE} />
      </g>
    </svg>
  );
};

// ---------- Tiêu đề: bảng tên kiểu game, rơi xuống theo 4 nấc ----------

const PixelHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const p = steps(frame, HEADING_DELAY, 12, 4);
  if (p <= 0) return null;
  return (
    <div style={{
      position: "absolute", top: 132, left: 72, right: 72, padding: "24px 36px",
      ...pixBox(BLACK, WHITE), transform: `translateY(${snap((1 - p) * -120)}px)`,
    }}>
      <div style={{ fontFamily: PIX, fontSize: 40, color: YELLOW, letterSpacing: 2, marginBottom: 6 }}>
        STAGE {index + 1}-{(index % 4) + 1} {blink(frame, 20) ? "★" : "☆"}
      </div>
      <div style={{ fontFamily: PIX, fontSize: 76, lineHeight: 1, color: WHITE, textShadow: `${P}px ${P}px 0 ${PLUM}` }}>
        {text}
      </div>
    </div>
  );
};

// ---------- Con số: bảng SCORE, số nhảy theo nấc ----------

const PixelStat = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start) return null;
  const p = steps(frame, start, 24, 8);
  const pop = frame - start < 4 ? 1.08 : 1;
  return (
    <div style={{ position: "absolute", top: 520, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
      <div style={{
        padding: "18px 56px 26px", textAlign: "center", ...pixBox(NAVY, BLUE), transform: `scale(${pop})`,
      }}>
        <div style={{ fontFamily: PIX, fontSize: 44, color: PINK, letterSpacing: 6 }}>HI-SCORE</div>
        <div style={{
          fontFamily: PIX, fontSize: fitSize(stat, 760, 200, 0.5), lineHeight: 1, color: YELLOW, whiteSpace: "nowrap",
          textShadow: `${P}px ${P}px 0 ${RED}, ${P * 2}px ${P * 2}px 0 ${BLACK}`,
        }}>
          {countUp(stat, p)}
        </div>
      </div>
    </div>
  );
};

// ---------- Từ khóa: menu lựa chọn, con trỏ ▶ nhấp nháy ở mục mới nhất ----------

const PixelMenu = ({ keywords, starts, frame, top }: {
  keywords: string[]; starts: number[]; frame: number; top: number;
}) => {
  const shown = keywords.filter((_, i) => frame >= starts[i]).length;
  if (!shown) return null;
  const colors = [LIME, BLUE, PINK];
  return (
    <div style={{
      position: "absolute", top, bottom: 1920 - SUB_TOP + 36, left: 72, right: 72,
      display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "flex-start",
    }}>
      <div style={{ padding: "20px 34px", maxWidth: 936, display: "flex", flexDirection: "column", gap: 10, ...pixBox(BLACK, LIGHT) }}>
        {keywords.map((kw, i) => frame >= starts[i] ? (
          <div key={i} style={{
            display: "flex", alignItems: "center", gap: 18, fontFamily: PIX, fontSize: 64, lineHeight: 1,
            color: i === shown - 1 ? colors[i % colors.length] : LIGHT, whiteSpace: "nowrap", overflow: "hidden",
            textOverflow: "ellipsis",
          }}>
            <span style={{ flex: "none", width: 36, color: YELLOW, opacity: i === shown - 1 && blink(frame) ? 1 : 0 }}>▶</span>
            {kw}
          </div>
        ) : null)}
      </div>
    </div>
  );
};

// ---------- Phụ đề: hộp thoại RPG, chữ gõ dần theo lời đọc, ▼ nhấp nháy cuối câu ----------

const DialogBox = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const words = page.words;
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 60, right: 60, minHeight: 220, padding: "24px 36px 34px",
      ...pixBox(NAVY, WHITE),
    }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0 22px" }}>
        {words.map((w, i) => {
          if (t < w.start) return null;
          const next = i + 1 < words.length ? words[i + 1].start : page.end;
          const active = t < next;
          // Gõ từng ký tự trong khoảng thời gian của từ (tối đa 0.25s)
          const chars = Array.from(w.text);
          const k = Math.ceil(interpolate(t, [w.start, w.start + Math.min(0.25, next - w.start)], [0, chars.length], CLAMP));
          return (
            <span key={i} style={{ fontFamily: PIX, fontSize: 80, lineHeight: 1.1, color: active ? YELLOW : WHITE }}>
              {chars.slice(0, Math.max(1, k)).join("")}
            </span>
          );
        })}
      </div>
      {blink(frame) ? (
        <div style={{ position: "absolute", right: 30, bottom: 8, fontFamily: PIX, fontSize: 44, color: YELLOW }}>▼</div>
      ) : null}
    </div>
  );
};

// Scanline CRT + tối góc nhẹ
const Crt = () => (
  <AbsoluteFill style={{ pointerEvents: "none" }}>
    <AbsoluteFill style={{
      background: `repeating-linear-gradient(0deg, rgba(0,0,0,0.22) 0px, rgba(0,0,0,0.22) 2px, transparent 2px, transparent ${P}px)`,
    }} />
    <AbsoluteFill style={{ background: "radial-gradient(120% 90% at 50% 50%, transparent 60%, rgba(0,0,0,0.45) 100%)" }} />
  </AbsoluteFill>
);
