import { loadFont } from "@remotion/google-fonts/Lexend";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { findStatStart, useVoiceEnergy } from "./Effects";
import { CLAMP, HEADING_DELAY, currentPage, findKeywordStart } from "./Shared";
import { VideoShell } from "./Shell";
import type { SceneData, VideoProps } from "./types";

// Template Aurora glass (theo style 12-aurora-glass của mg-styles-15).
// Nền chàm sâu với 5 dải cực quang trôi rất chậm, nội dung nằm trên các thẻ kính mờ
// (backdrop blur, nền trắng 6-8%, viền sáng 1px). Mọi thứ vào bằng opacity + nâng 8px,
// easing sine, không rung, không overshoot.

const { fontFamily } = loadFont("normal", {
  weights: ["300", "400", "600"],
  subsets: ["latin", "latin-ext", "vietnamese"],
});
const SANS = `"${fontFamily}", "Segoe UI", Arial, sans-serif`;

const BASE = "#0A0820";
const VIOLET = "#B653F0";
const PERIWINKLE = "#9AA8FF";
const CYAN = "#43D3F2";
const MAGENTA = "#E07BD8";
const MIST = "#C9D2FF";
const LILAC = "#E9E4FF";
const ICE = "#BFF4FF";
const BLOBS = [VIOLET, PERIWINKLE, CYAN, MAGENTA, VIOLET];
const SUB_TOP = 1180; // phụ đề nằm trên vùng UI Shorts/Reels che (y > ~1570)

const sine = Easing.inOut(Easing.sin);
/** Hiện dần + nâng 8px, kéo dài ~0.7s. */
const rise = (frame: number, f0: number, dur = 20) => {
  const p = interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: sine });
  return { opacity: p, transform: `translateY(${(1 - p) * 8}px)` };
};

const glass = (radius = 40) => ({
  background: "rgba(255,255,255,0.07)",
  backdropFilter: "blur(30px) saturate(140%)",
  WebkitBackdropFilter: "blur(30px) saturate(140%)",
  border: "1px solid rgba(255,255,255,0.18)",
  boxShadow: "inset 0 1px 0 rgba(255,255,255,0.3), 0 30px 80px rgba(5,3,20,0.45)",
  borderRadius: radius,
});

export const AuroraVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={BASE}
    punch={false} // style cần êm, rung + chớp trắng phá không khí
    renderScene={(scene, i, frames) => <AuroraScene scene={scene} index={i} frames={frames} />}
  />
);

export const AuroraScene = ({ scene, index, frames }: { scene: SceneData; index: number; frames: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const energy = useVoiceEnergy(scene.audio);
  const keywords = (scene.keywords ?? []).map((k) => k.trim()).filter(Boolean).slice(0, 3);
  const kwStarts = keywords.map((k, i) => {
    const s = findKeywordStart(scene.cues, k);
    return s != null ? Math.round(s * fps) : Math.round((frames * (i + 1)) / (keywords.length + 1));
  });
  const statAt = scene.stat ? findStatStart(scene.cues, scene.stat) : null;
  const statF = scene.stat ? (statAt != null ? Math.round(statAt * fps) : Math.round(frames * 0.4)) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: BASE, overflow: "hidden" }}>
      <Aurora frame={frame} index={index} energy={energy} />
      <AuroraHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <StatCard stat={scene.stat} frame={frame} start={statF} /> : null}
      <KeywordPills keywords={keywords} starts={kwStarts} frame={frame} hasStat={!!scene.stat} />
      <AuroraSubtitles scene={scene} />
      <Grain />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// ---------- Nền cực quang: 5 đốm màu mờ lớn trôi theo sine, thở nhẹ theo giọng đọc ----------

const Aurora = ({ frame, index, energy }: { frame: number; index: number; energy: number }) => {
  const t = (frame + index * 90) / 30; // lệch pha theo cảnh để mỗi cảnh một bố cục
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ background: `radial-gradient(120% 80% at 50% 110%, #1a1450 0%, ${BASE} 60%)` }} />
      <AbsoluteFill style={{ filter: "blur(110px)", opacity: 0.85 }}>
        {BLOBS.map((c, k) => {
          const x = 540 + 380 * Math.sin(t * (0.11 + k * 0.03) + k * 1.7);
          const y = 300 + k * 330 + 140 * Math.cos(t * (0.09 + k * 0.02) + k);
          const size = (620 + 120 * Math.sin(t * 0.2 + k)) * (1 + 0.06 * energy);
          return (
            <div key={k} style={{
              position: "absolute", left: x - size / 2, top: y - size * 0.35, width: size, height: size * 0.7,
              borderRadius: "50%", background: c, opacity: 0.55,
              transform: `rotate(${20 * Math.sin(t * 0.07 + k)}deg)`,
            }} />
          );
        })}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------- Tiêu đề: thẻ kính, nhãn nhỏ + chữ nhẹ ----------

const AuroraHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => (
  <div style={{
    position: "absolute", top: 120, left: 60, right: 60, padding: "34px 44px",
    ...glass(44), ...rise(frame, HEADING_DELAY),
  }}>
    <div style={{
      display: "flex", alignItems: "center", gap: 14, marginBottom: 14,
      fontFamily: SANS, fontWeight: 400, fontSize: 24, letterSpacing: 6, color: ICE, opacity: 0.85,
    }}>
      <div style={{
        width: 12, height: 12, borderRadius: "50%",
        background: `linear-gradient(135deg, ${CYAN}, ${VIOLET})`, boxShadow: `0 0 16px ${CYAN}`,
      }} />
      CHƯƠNG {String(index + 1).padStart(2, "0")}
    </div>
    <div style={{
      fontFamily: SANS, fontWeight: 300, fontSize: 62, lineHeight: 1.22, color: LILAC, letterSpacing: -0.5,
    }}>
      {text}
    </div>
  </div>
);

// ---------- Con số: thẻ kính lớn giữa khung, chữ gradient ----------

const StatCard = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start - 2) return null;
  const size = Math.min(200, 820 / Math.max(1, Array.from(stat).length * 0.6));
  return (
    <div style={{
      position: "absolute", top: 470, left: 140, right: 140, height: 300,
      display: "flex", alignItems: "center", justifyContent: "center",
      ...glass(56), ...rise(frame, start, 24),
    }}>
      <span style={{
        fontFamily: SANS, fontWeight: 600, fontSize: size, letterSpacing: -3, whiteSpace: "nowrap",
        fontVariantNumeric: "tabular-nums",
        background: `linear-gradient(120deg, ${ICE}, ${PERIWINKLE} 45%, ${MAGENTA})`,
        WebkitBackgroundClip: "text", backgroundClip: "text", color: "transparent",
      }}>
        {stat}
      </span>
    </div>
  );
};

// ---------- Từ khóa: viên kính xếp dọc, hiện đúng lúc được đọc ----------

const KeywordPills = ({ keywords, starts, frame, hasStat }: {
  keywords: string[]; starts: number[]; frame: number; hasStat: boolean;
}) => {
  const dots = [CYAN, MAGENTA, PERIWINKLE];
  return (
    <div style={{
      position: "absolute", top: hasStat ? 800 : 460, bottom: 1920 - SUB_TOP + 30, left: 60, right: 60,
      display: "flex", flexDirection: "column", alignItems: "flex-start", justifyContent: "center", gap: 24,
    }}>
      {keywords.map((kw, i) => (
        <div key={i} style={{
          display: "flex", alignItems: "center", gap: 20, padding: "18px 38px", maxWidth: 960,
          ...glass(999), ...rise(frame, starts[i]),
          fontFamily: SANS, fontWeight: 400, fontSize: 50, color: LILAC,
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
        }}>
          <div style={{
            flex: "none", width: 16, height: 16, borderRadius: "50%",
            background: dots[i % dots.length], boxShadow: `0 0 18px ${dots[i % dots.length]}`,
          }} />
          {kw}
        </div>
      ))}
    </div>
  );
};

// ---------- Phụ đề: thẻ kính cố định, từ đang đọc sáng lên ----------

const AuroraSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const enter = interpolate(t, [page.start, page.start + 0.3], [0, 1], { ...CLAMP, easing: sine });
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 60, right: 60, padding: "30px 40px",
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "4px 22px",
      ...glass(40), opacity: enter, transform: `translateY(${(1 - enter) * 8}px)`,
    }}>
      {page.words.map((w, i) => {
        const active = t >= w.start && (i === page.words.length - 1 || t < page.words[i + 1].start);
        return (
          <span key={i} style={{
            fontFamily: SANS, fontWeight: active ? 600 : 300, fontSize: 70, lineHeight: 1.25,
            color: active ? "#ffffff" : MIST, opacity: active ? 1 : 0.75,
            textShadow: active ? `0 0 24px ${CYAN}aa` : "none",
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};

// Hạt nhiễu ~4% cho nền gradient không bị banding
const Grain = () => (
  <svg width={1080} height={1920} style={{ position: "absolute", opacity: 0.05, mixBlendMode: "overlay", pointerEvents: "none" }}>
    <filter id="grain">
      <feTurbulence type="fractalNoise" baseFrequency={0.85} numOctaves={2} seed={3} />
      <feColorMatrix type="saturate" values="0" />
    </filter>
    <rect width={1080} height={1920} filter="url(#grain)" />
  </svg>
);
