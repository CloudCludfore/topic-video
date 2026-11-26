import { loadFont as loadAnton } from "@remotion/google-fonts/Anton";
import { loadFont as loadOswald } from "@remotion/google-fonts/Oswald";
import { AbsoluteFill, Audio, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BrollLayer } from "./Broll";
import { CLAMP, HEADING_DELAY, TRANSITION, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type SceneProps, countUp, fitSize, isActive, lightChapter, useBeats } from "./StyleKit";
import type { BrollBeat, SceneData, VideoProps } from "./types";

// Template Collage (theo style 06-collage của mg-styles-15).
// Giấy kraft, ảnh cắt dán viền trắng + lưới halftone, băng dính, chữ đỏ/đen xếp chéo.
// Chuyển động "giật" 12fps (giữ mỗi tư thế ~2.5 frame), mỗi mảnh rung nhẹ vị trí/góc theo nhịp đó.

const { fontFamily: anton } = loadAnton("normal", { weights: ["400"], subsets: ["latin", "latin-ext", "vietnamese"] });
const { fontFamily: oswald } = loadOswald("normal", { weights: ["500", "700"], subsets: ["latin", "latin-ext", "vietnamese"] });
const DISPLAY = `"${anton}", Impact, "Arial Narrow", sans-serif`;
const COND = `"${oswald}", "Arial Narrow", Arial, sans-serif`;

const KRAFT = "#D9C3A0";
const KRAFT_DARK = "#B89C72";
const RED = "#D7261E";
const BLACK = "#141210";
const WHITE = "#FBF8F1";
const TAPE = "rgba(245,236,200,0.78)";
const SUB_TOP = 1180;

/** Bước thời gian kiểu 12fps trên timeline 30fps. */
const step = (frame: number) => Math.floor(frame / 2.5);

/** Rung vị trí/góc giật theo nhịp 12fps, ổn định theo key. */
const jitter = (frame: number, key: string, amp = 3, rot = 0.8) => {
  const s = step(frame);
  return `translate(${(random(`${key}x${s}`) - 0.5) * amp}px, ${(random(`${key}y${s}`) - 0.5) * amp}px) rotate(${(random(`${key}r${s}`) - 0.5) * rot}deg)`;
};

/** Mảnh giấy "đập" vào bàn: to hơn rồi đặt xuống, đi theo bước 12fps (không mượt). */
const slap = (frame: number, f0: number) => {
  const d = step(frame) - step(f0);
  if (frame < f0) return { opacity: 0, scale: 1.3 };
  if (d < 1) return { opacity: 1, scale: 1.18 };
  if (d < 2) return { opacity: 1, scale: 0.97 };
  return { opacity: 1, scale: 1 };
};

export const CollageVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={KRAFT}
    punch={false}
    chapterColors={lightChapter(BLACK, RED, WHITE, RED, 0)}
    renderScene={(scene, i, frames) => <CollageScene scene={scene} index={i} frames={frames} />}
  />
);

export const CollageScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: KRAFT, overflow: "hidden" }}>
      <KraftTexture index={index} />
      <Cutout src={scene.image} frame={frame} index={index} frames={frames} broll={scene.broll} />
      <CollageHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <CollageStat stat={scene.stat} frame={frame} start={statF} index={index} /> : null}
      <CollageKeywords keywords={keywords} starts={kwStarts} frame={frame} index={index} />
      <CollageSubtitles scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Nền giấy kraft: nhiễu sợi giấy + vài mẩu giấy xé ----------

const KraftTexture = ({ index }: { index: number }) => (
  <svg width={1080} height={1920} style={{ position: "absolute" }}>
    <filter id={`kraft-${index}`}>
      <feTurbulence type="fractalNoise" baseFrequency="0.9 0.04" numOctaves={3} seed={index + 4} />
      <feColorMatrix type="matrix" values="0 0 0 0 0.45  0 0 0 0 0.33  0 0 0 0 0.2  0 0 0 0.35 0" />
    </filter>
    <rect width={1080} height={1920} filter={`url(#kraft-${index})`} />
    {/* Mẩu giấy xé lót nền, đổi chỗ theo cảnh */}
    {[0, 1, 2].map((k) => {
      const x = 80 + random(`scrap${index}${k}x`) * 820;
      const y = 380 + random(`scrap${index}${k}y`) * 1300;
      const w = 160 + random(`scrap${index}${k}w`) * 180;
      const torn = Array.from({ length: 9 }, (_, j) => `${x + (w * j) / 8},${y + (random(`t${index}${k}${j}`) - 0.5) * 14}`).join(" ");
      return (
        <polygon key={k} points={`${torn} ${x + w},${y + w * 0.7} ${x},${y + w * 0.7}`}
          fill={k === 1 ? WHITE : KRAFT_DARK} opacity={k === 1 ? 0.55 : 0.6}
          transform={`rotate(${(random(`scrap${index}${k}r`) - 0.5) * 30} ${x + w / 2} ${y})`} />
      );
    })}
  </svg>
);

// ---------- Ảnh cắt dán: viền trắng dày, halftone đè, băng dính hai góc ----------

const Cutout = ({ src, frame, index, frames, broll }: {
  src: string | null; frame: number; index: number; frames: number; broll?: BrollBeat[] | null;
}) => {
  const s = slap(frame, 4);
  const tilt = index % 2 ? 3 : -3;
  // Trôi rất chậm, cũng đi theo bước 12fps
  const drift = interpolate(step(frame), [0, step(frames + TRANSITION)], [0, 1], CLAMP);
  return (
    <div style={{
      position: "absolute", top: 400, left: 110, width: 860, height: 700, padding: 18, background: WHITE,
      boxShadow: "8px 14px 0 rgba(20,18,16,0.28)", opacity: s.opacity,
      transform: `rotate(${tilt}deg) scale(${s.scale}) ${jitter(frame, `cut${index}`, 4, 0.6)}`,
      clipPath: "polygon(0 1%, 4% 0, 30% 1.5%, 58% 0, 86% 1%, 100% 0, 99% 30%, 100% 62%, 99% 100%, 70% 98.5%, 40% 100%, 12% 98.8%, 0 100%, 1% 55%)",
    }}>
      <div style={{ position: "relative", width: "100%", height: "100%", overflow: "hidden", background: BLACK }}>
        {src ? (
          <Img src={staticFile(src)} style={{
            width: "100%", height: "100%", objectFit: "cover",
            filter: "grayscale(1) contrast(1.35) brightness(1.05)",
            transform: `scale(${1.08 + 0.06 * drift})`,
          }} />
        ) : (
          <div style={{ width: "100%", height: "100%", background: `repeating-linear-gradient(45deg, ${RED} 0 40px, ${BLACK} 40px 80px)` }} />
        )}
        {/* Clip game/phim theo từng câu, cùng tông đen trắng in chồng như ảnh */}
        <AbsoluteFill style={{ filter: "grayscale(1) contrast(1.35) brightness(1.05)" }}>
          <BrollLayer beats={broll} index={index} frames={frames} />
        </AbsoluteFill>
        {/* Halftone đỏ in chồng */}
        <div style={{
          position: "absolute", inset: 0, mixBlendMode: "multiply", opacity: 0.55,
          backgroundImage: `radial-gradient(${RED} 34%, transparent 36%)`, backgroundSize: "14px 14px",
        }} />
      </div>
      <Tape style={{ top: -22, left: 40, rotate: "-12deg" }} />
      <Tape style={{ bottom: -20, right: 50, rotate: "8deg" }} />
    </div>
  );
};

const Tape = ({ style }: { style: React.CSSProperties }) => (
  <div style={{
    position: "absolute", width: 170, height: 50, background: TAPE,
    boxShadow: "0 2px 4px rgba(0,0,0,0.15)", ...style,
  }} />
);

// ---------- Tiêu đề: nhãn đỏ + chữ đen trên dải giấy trắng xếp chéo ----------

const CollageHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const s = slap(frame, HEADING_DELAY);
  const tilt = index % 2 ? 2.5 : -2.5;
  return (
    <div style={{
      position: "absolute", top: 110, left: 50, right: 50, opacity: s.opacity,
      transform: `rotate(${tilt}deg) scale(${s.scale}) ${jitter(frame, `h${index}`, 3, 0.5)}`,
    }}>
      <div style={{
        display: "inline-block", padding: "6px 20px", marginBottom: -8, marginLeft: 20, background: RED, color: WHITE,
        fontFamily: COND, fontWeight: 700, fontSize: 30, letterSpacing: 4, transform: "rotate(-4deg)",
      }}>
        SỐ {String(index + 1).padStart(2, "0")}
      </div>
      <div style={{
        padding: "22px 34px", background: WHITE, boxShadow: `6px 6px 0 ${BLACK}`,
        fontFamily: DISPLAY, fontSize: 70, lineHeight: 1.12, color: BLACK, textTransform: "uppercase",
      }}>
        {text}
      </div>
    </div>
  );
};

// ---------- Con số: chữ đỏ khổng lồ dán chéo lên ảnh ----------

const CollageStat = ({ stat, frame, start, index }: { stat: string; frame: number; start: number; index: number }) => {
  if (frame < start) return null;
  const s = slap(frame, start);
  // Đếm số cũng giật theo bước 12fps
  const p = interpolate(step(frame), [step(start), step(start) + 8], [0, 1], CLAMP);
  return (
    <div style={{
      position: "absolute", top: 820, left: 0, right: 0, display: "flex", justifyContent: "center",
      transform: `rotate(${index % 2 ? -6 : 6}deg) scale(${s.scale}) ${jitter(frame, `st${index}`, 4, 0.8)}`,
    }}>
      <div style={{
        padding: "4px 40px", background: RED, boxShadow: `10px 10px 0 ${BLACK}`,
        fontFamily: DISPLAY, fontSize: fitSize(stat, 820, 200, 0.52), lineHeight: 1.1, color: WHITE,
        whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums",
      }}>
        {countUp(stat, p)}
      </div>
    </div>
  );
};

// ---------- Từ khóa: mẩu giấy cắt chữ kiểu thư nặc danh, xen đỏ/đen/trắng ----------

const CollageKeywords = ({ keywords, starts, frame, index }: {
  keywords: string[]; starts: number[]; frame: number; index: number;
}) => {
  const looks = [
    { bg: BLACK, fg: WHITE }, { bg: WHITE, fg: RED }, { bg: RED, fg: WHITE },
  ];
  return (
    <div style={{
      position: "absolute", top: 860, bottom: 1920 - SUB_TOP + 20, left: 50, right: 50,
      display: "flex", flexDirection: "column", justifyContent: "flex-end", gap: 14,
    }}>
      {keywords.map((kw, i) => {
        const s = slap(frame, starts[i]);
        const look = looks[(i + index) % looks.length];
        return (
          <div key={i} style={{
            alignSelf: ["flex-start", "flex-end", "center"][i % 3], maxWidth: 940, padding: "8px 26px",
            background: look.bg, color: look.fg, fontFamily: DISPLAY, fontSize: 58, lineHeight: 1.15,
            textTransform: "uppercase", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
            boxShadow: "5px 6px 0 rgba(20,18,16,0.35)", opacity: s.opacity,
            transform: `rotate(${[-3, 2.5, -1.5][i % 3]}deg) scale(${s.scale}) ${jitter(frame, `k${index}${i}`, 3, 0.8)}`,
          }}>
            {kw}
          </div>
        );
      })}
    </div>
  );
};

// ---------- Phụ đề: dải giấy trắng, từ đang đọc là mẩu đỏ dán đè ----------

const CollageSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 50, right: 50, padding: "20px 24px",
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "8px 14px",
      background: WHITE, boxShadow: `7px 7px 0 ${BLACK}`, rotate: "-1deg",
    }}>
      {page.words.map((w, i) => {
        const active = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: COND, fontWeight: 700, fontSize: 72, lineHeight: 1.2, padding: "0 10px",
            textTransform: "uppercase", color: active ? WHITE : BLACK, background: active ? RED : "transparent",
            rotate: active ? `${(random(`sw${i}`) - 0.5) * 6}deg` : "0deg",
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
