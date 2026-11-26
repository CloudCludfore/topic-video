import { loadFont } from "@remotion/google-fonts/CormorantGaramond";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CLAMP, HEADING_DELAY, currentPage } from "./Shared";
import { VideoShell } from "./Shell";
import { type Pt, type SceneProps, countUp, fitSize, isActive, partial, ptsD, ring, useBeats } from "./StyleKit";
import type { SceneData, VideoProps } from "./types";

// Template Line art (theo style 02-line-art của mg-styles-15).
// Nền nửa đêm, một nét vàng champagne 3px không đổi độ dày, vẽ dần với đầu bút phát sáng,
// nét khép kín thì đổ màu mờ (line-to-fill). Easing inOut cubic-bezier(0.65,0,0.35,1), chữ serif mảnh giãn cách.

const { fontFamily } = loadFont("normal", { weights: ["300", "500", "600"], subsets: ["latin", "latin-ext", "vietnamese"] });
const SERIF = `"${fontFamily}", Georgia, "Times New Roman", serif`;

const NIGHT = "#0B1320";
const GOLD = "#E9D7A5";
const DIM = "rgba(233,215,165,0.35)";
const SUB_TOP = 1180;
const LINE = 3;

const io = Easing.bezier(0.65, 0, 0.35, 1);
const draw = (frame: number, f0: number, dur: number) => interpolate(frame, [f0, f0 + dur], [0, 1], { ...CLAMP, easing: io });

const CHAPTER = {
  track: "rgba(233,215,165,0.18)", done: DIM, current: GOLD, glow: true,
  labelBg: "rgba(11,19,32,0.85)", labelText: GOLD, labelNum: "#fff", radius: 0,
};

export const LineArtVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background={NIGHT}
    punch={false}
    chapterColors={CHAPTER}
    renderScene={(scene, i, frames) => <LineArtScene scene={scene} index={i} frames={frames} />}
  />
);

export const LineArtScene = ({ scene, index, frames }: SceneProps) => {
  const frame = useCurrentFrame();
  const { keywords, kwStarts, statF } = useBeats(scene, frames);
  return (
    <AbsoluteFill style={{ backgroundColor: NIGHT, overflow: "hidden" }}>
      <AbsoluteFill style={{ background: `radial-gradient(90% 60% at 50% 40%, #13213a 0%, ${NIGHT} 70%)` }} />
      <Ornament frame={frame} index={index} hasStat={!!scene.stat} />
      <LineHeading text={scene.heading} frame={frame} index={index} />
      {scene.stat && statF != null ? <LineStat stat={scene.stat} frame={frame} start={statF} /> : null}
      <LineKeywords keywords={keywords} starts={kwStarts} frame={frame} top={scene.stat ? 880 : 560} />
      <LineSubtitles scene={scene} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

/** Nét đang vẽ + đầu bút sáng; `fill` > 0 thì đổ màu mờ vào hình khép kín. */
const Stroke = ({ pts, p, close = false, fill = 0, width = LINE }: {
  pts: Pt[]; p: number; close?: boolean; fill?: number; width?: number;
}) => {
  const drawn = partial(pts, p);
  if (!drawn.length) return null;
  const tip = drawn[drawn.length - 1];
  return (
    <>
      {fill > 0 ? <path d={ptsD(pts, true)} fill={GOLD} fillOpacity={0.08 * fill} stroke="none" /> : null}
      <path d={ptsD(drawn, close && p >= 1)} fill="none" stroke={GOLD} strokeWidth={width}
        strokeLinecap="round" strokeLinejoin="round" />
      {p > 0 && p < 1 ? (
        <>
          <circle cx={tip[0]} cy={tip[1]} r={14} fill={GOLD} opacity={0.25} />
          <circle cx={tip[0]} cy={tip[1]} r={5} fill="#fff" />
        </>
      ) : null}
    </>
  );
};

// ---------- Họa tiết nền: vòng đồng tâm, đa giác và chòm sao vẽ dần, mỗi cảnh xoay một kiểu ----------

const Ornament = ({ frame, index, hasStat }: { frame: number; index: number; hasStat: boolean }) => {
  const cx = 540;
  const cy = hasStat ? 690 : 760;
  const sides = [6, 5, 8, 3][index % 4];
  const rot = (frame / 30) * 2 + index * 20; // xoay rất chậm, ~2°/s
  const poly = ring(cx, cy, 300, sides, -Math.PI / 2 + (rot * Math.PI) / 180);
  const outer = ring(cx, cy, 380, 96);
  const inner = ring(cx, cy, 220, 96, Math.PI / 2);
  // Chòm sao: điểm giả ngẫu nhiên ổn định theo cảnh, nối thành một đường gấp khúc
  const stars: Pt[] = Array.from({ length: 6 }, (_, k) => {
    const a = (k / 6) * Math.PI * 2 + index;
    const r = 420 + 60 * Math.sin(k * 2.3 + index);
    return [cx + r * Math.cos(a), cy + r * 0.9 * Math.sin(a)];
  });
  const fillP = interpolate(frame, [60, 80], [0, 1], CLAMP);
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }}>
      <g opacity={0.55}>
        <Stroke pts={outer} p={draw(frame, 4, 40)} width={1.5} />
        <Stroke pts={inner} p={draw(frame, 14, 36)} width={1.5} />
      </g>
      <Stroke pts={poly} p={draw(frame, 20, 40)} close fill={fillP} />
      <g opacity={0.6}>
        <Stroke pts={stars} p={draw(frame, 30, 50)} width={1.5} />
        {stars.map(([x, y], k) => (
          <circle key={k} cx={x} cy={y} r={4} fill={GOLD}
            opacity={interpolate(frame, [30 + k * 8, 36 + k * 8], [0, 1], CLAMP)} />
        ))}
      </g>
    </svg>
  );
};

// ---------- Tiêu đề: nhãn giãn cách + serif mảnh, gạch chân vẽ dần ----------

const LineHeading = ({ text, frame, index }: { text: string; frame: number; index: number }) => {
  const p = draw(frame, HEADING_DELAY, 18);
  const under = draw(frame, HEADING_DELAY + 8, 24);
  return (
    <div style={{ position: "absolute", top: 120, left: 70, right: 70, textAlign: "center" }}>
      <div style={{
        fontFamily: SERIF, fontWeight: 500, fontSize: 26, letterSpacing: 12, color: GOLD, opacity: 0.7 * p,
        marginBottom: 18,
      }}>
        — {String(index + 1).padStart(2, "0")} —
      </div>
      <div style={{
        fontFamily: SERIF, fontWeight: 300, fontSize: 72, lineHeight: 1.15, letterSpacing: 2, color: "#F6EEDC",
        opacity: p, transform: `translateY(${(1 - p) * 10}px)`,
      }}>
        {text}
      </div>
      <svg width={940} height={30} style={{ marginTop: 16 }}>
        <Stroke pts={[[470 - 300, 15], [470 + 300, 15]]} p={under} width={2} />
        <circle cx={470} cy={15} r={6} fill="none" stroke={GOLD} strokeWidth={2} opacity={under} />
      </svg>
    </div>
  );
};

// ---------- Con số: vòng tròn vẽ quanh số, số đếm lên ----------

const LineStat = ({ stat, frame, start }: { stat: string; frame: number; start: number }) => {
  if (frame < start - 2) return null;
  const p = draw(frame, start, 26);
  const size = fitSize(stat, 560, 170, 0.55);
  return (
    <>
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        <Stroke pts={ring(540, 690, 200, 96)} p={p} close fill={p} />
      </svg>
      <div style={{
        position: "absolute", top: 590, left: 0, right: 0, height: 200,
        display: "flex", alignItems: "center", justifyContent: "center",
        fontFamily: SERIF, fontWeight: 500, fontSize: size, color: GOLD, letterSpacing: 2,
        fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap", opacity: Math.min(1, p * 2),
        textShadow: "0 0 30px rgba(233,215,165,0.35)",
      }}>
        {countUp(stat, p)}
      </div>
    </>
  );
};

// ---------- Từ khóa: đường dẫn vẽ ra rồi chữ hiện ----------

const LineKeywords = ({ keywords, starts, frame, top }: {
  keywords: string[]; starts: number[]; frame: number; top: number;
}) => (
  <div style={{
    position: "absolute", top, bottom: 1920 - SUB_TOP + 40, left: 90, right: 90,
    display: "flex", flexDirection: "column", justifyContent: "center", gap: 40,
  }}>
    {keywords.map((kw, i) => {
      const line = draw(frame, starts[i], 14);
      const txt = draw(frame, starts[i] + 8, 14);
      return (
        <div key={i} style={{ display: "flex", alignItems: "center", gap: 26 }}>
          <svg width={120} height={20} style={{ flex: "none" }}>
            <Stroke pts={[[4, 10], [100, 10]]} p={line} width={2} />
            {line >= 1 ? <circle cx={110} cy={10} r={5} fill={GOLD} /> : null}
          </svg>
          <span style={{
            fontFamily: SERIF, fontWeight: 500, fontStyle: "italic", fontSize: 60, color: "#F6EEDC",
            letterSpacing: 1, opacity: txt, transform: `translateX(${(1 - txt) * -12}px)`,
            whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
          }}>
            {kw}
          </span>
        </div>
      );
    })}
  </div>
);

// ---------- Phụ đề: serif, từ đang đọc chuyển vàng, khung mảnh hai đầu ----------

const LineSubtitles = ({ scene }: { scene: SceneData }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const page = currentPage(scene.cues, t);
  if (!page) return null;
  const enter = interpolate(t, [page.start, page.start + 0.25], [0, 1], { ...CLAMP, easing: io });
  return (
    <div style={{
      position: "absolute", top: SUB_TOP, left: 70, right: 70, padding: "26px 20px",
      borderTop: `1px solid ${DIM}`, borderBottom: `1px solid ${DIM}`,
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 24px", opacity: enter,
    }}>
      {page.words.map((w, i) => {
        const active = isActive(page, i, t);
        return (
          <span key={i} style={{
            fontFamily: SERIF, fontWeight: active ? 600 : 500, fontSize: 82, lineHeight: 1.2,
            color: active ? GOLD : "#F6EEDC", opacity: active ? 1 : 0.7,
            textShadow: active ? "0 0 24px rgba(233,215,165,0.5)" : "none",
          }}>
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
