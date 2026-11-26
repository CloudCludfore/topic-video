import { TransitionSeries, springTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import React from "react";
import {
  AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";
import { AnimatedBackground, Punch, findStatStart } from "./Effects";
import {
  ACCENT, CLAMP, COLORS, FONT, FPS, HEADING_DELAY, HILITE, INTRO, OUTRO, SfxContext, TRANSITION, ThemeContext,
  sceneFrames,
} from "./Shared";
import type { SceneData, VideoProps } from "./types";

// ---------- Khung video: intro, các cảnh, outro, chuyển cảnh, nhạc nền, SFX ----------

const timing = springTiming({ config: { damping: 200 }, durationInFrames: TRANSITION });

// Gọi như hàm (không phải component) để TransitionSeries nhận đúng kiểu phần tử con
const transitionAt = (i: number) => {
  const key = `t${i}`;
  switch (i % 4) {
    case 1: return <TransitionSeries.Transition key={key} presentation={slide({ direction: "from-right" })} timing={timing} />;
    case 2: return <TransitionSeries.Transition key={key} presentation={wipe({ direction: "from-bottom" })} timing={timing} />;
    case 3: return <TransitionSeries.Transition key={key} presentation={slide({ direction: "from-bottom" })} timing={timing} />;
    default: return <TransitionSeries.Transition key={key} presentation={fade()} timing={timing} />;
  }
};

/** Frame (trong cảnh) cần "đập" mạnh: câu hook đầu video và lúc con số nổi bật được đọc. */
const punchTriggers = (scene: SceneData, index: number): number[] => {
  const result: number[] = [];
  if (index === 0) {
    const first = scene.cues[0]?.words[0]?.start;
    result.push(first != null ? Math.round(first * FPS) : HEADING_DELAY);
  }
  if (scene.stat) {
    const s = findStatStart(scene.cues, scene.stat);
    if (s != null) result.push(Math.round(s * FPS));
  }
  return result;
};

/** Màu thanh chương; mặc định hợp nền tối, template nền sáng truyền bảng màu riêng. */
export type ChapterColors = {
  track: string; done: string; current: string; glow: boolean;
  labelBg: string; labelText: string; labelNum: string; radius: number;
};

const DARK_CHAPTER: ChapterColors = {
  track: "rgba(255,255,255,0.22)", done: ACCENT, current: HILITE, glow: true,
  labelBg: "rgba(10,12,24,0.7)", labelText: "#fff", labelNum: HILITE, radius: 5,
};

type ShellProps = VideoProps & {
  background: string;
  chapterColors?: ChapterColors;
  // false: bỏ rung + chớp trắng ở câu hook/con số (template cần chuyển động êm, không overshoot)
  punch?: boolean;
  renderScene: (scene: SceneData, index: number, frames: number) => React.ReactNode;
};

export const VideoShell = ({ title, scenes, music, musicVolume, sfx, theme, background, punch = true, chapterColors = DARK_CHAPTER, renderScene }: ShellProps) => {
  const frames = scenes.map(sceneFrames);
  const starts: number[] = [];
  frames.reduce((acc, f) => { starts.push(acc); return acc + f; }, INTRO);
  const outroStart = INTRO + frames.reduce((a, b) => a + b, 0);

  // Mỗi đoạn (trừ outro) kéo dài thêm TRANSITION frame để chồng lên đoạn sau,
  // nhờ vậy đoạn i vẫn bắt đầu đúng ở starts[i] và tổng thời lượng không đổi.
  const items: React.ReactNode[] = [
    <TransitionSeries.Sequence key="intro" durationInFrames={INTRO + TRANSITION}>
      <Intro title={title} />
    </TransitionSeries.Sequence>,
  ];
  scenes.forEach((scene, i) => {
    items.push(transitionAt(i));
    items.push(
      <TransitionSeries.Sequence key={`s${i}`} durationInFrames={frames[i] + TRANSITION}>
        {punch
          ? <Punch triggers={punchTriggers(scene, i)}>{renderScene(scene, i, frames[i])}</Punch>
          : renderScene(scene, i, frames[i])}
      </TransitionSeries.Sequence>,
    );
  });
  items.push(transitionAt(scenes.length));
  items.push(
    <TransitionSeries.Sequence key="outro" durationInFrames={OUTRO}>
      <Outro title={title} />
    </TransitionSeries.Sequence>,
  );

  // Khoảng thời gian có giọng đọc (giây, tính từ đầu video) để giảm nhạc nền
  const speech = scenes
    .map((s, i) => s.cues.length
      ? [starts[i] / FPS + s.cues[0].start, starts[i] / FPS + s.cues[s.cues.length - 1].end] as const
      : null)
    .filter((x): x is readonly [number, number] => x !== null);

  return (
    <ThemeContext.Provider value={theme ?? "general"}>
      <SfxContext.Provider value={sfx ?? null}>
        <AbsoluteFill style={{ backgroundColor: background }}>
          <TransitionSeries>{items}</TransitionSeries>
          <Sequence from={INTRO} durationInFrames={outroStart - INTRO}>
            <ChapterBar scenes={scenes} frames={frames} colors={chapterColors} />
          </Sequence>
          {music ? <BackgroundMusic src={music} volume={musicVolume ?? 0.18} speech={speech} /> : null}
          {sfx?.whoosh ? [...starts, outroStart].map((s, i) => (
            <Sequence key={`w${i}`} from={Math.max(0, s - 4)} durationInFrames={FPS}>
              <Audio src={staticFile(sfx.whoosh!)} volume={0.35} />
            </Sequence>
          )) : null}
          {sfx?.pop ? starts.map((s, i) => (
            <Sequence key={`p${i}`} from={s + HEADING_DELAY} durationInFrames={FPS / 2}>
              <Audio src={staticFile(sfx.pop!)} volume={0.3} />
            </Sequence>
          )) : null}
        </AbsoluteFill>
      </SfxContext.Provider>
    </ThemeContext.Provider>
  );
};

const BackgroundMusic = ({ src, volume, speech }: {
  src: string; volume: number; speech: (readonly [number, number])[];
}) => {
  const { fps, durationInFrames: total } = useVideoConfig();
  return (
    <Audio
      src={staticFile(src)}
      loop
      volume={(f) => {
        const t = f / fps;
        // Khoảng cách tới đoạn có giọng đọc gần nhất: đang đọc thì nhạc nhỏ, khoảng lặng thì to lên
        let d = Infinity;
        for (const [a, b] of speech) {
          if (t >= a && t <= b) { d = 0; break; }
          d = Math.min(d, t < a ? a - t : t - b);
        }
        const duck = interpolate(d, [0.1, 0.6], [1, 0], CLAMP);
        const fadeInOut = interpolate(
          f, [0, fps, Math.max(fps + 1, total - fps * 1.5), Math.max(fps + 2, total)], [0, 1, 1, 0], CLAMP,
        );
        return volume * (1 - 0.6 * duck) * fadeInOut;
      }}
    />
  );
};

// ---------- Thanh tiến độ chia chương ----------

/** Mỗi cảnh một đoạn, rộng theo thời lượng; kèm nhãn "2/5 · tên cảnh" hiện vài giây đầu mỗi cảnh. */
const ChapterBar = ({ scenes, frames, colors: c }: { scenes: SceneData[]; frames: number[]; colors: ChapterColors }) => {
  const frame = useCurrentFrame();
  const total = frames.reduce((a, b) => a + b, 0);
  let acc = 0;
  let current = 0;
  const segs = frames.map((f, i) => {
    const from = acc;
    acc += f;
    if (frame >= from && frame < acc) current = i;
    return { from, f, fill: interpolate(frame, [from, from + f], [0, 1], CLAMP) };
  });
  const local = frame - segs[current].from;
  const label = interpolate(local, [4, 12, 75, 90], [0, 1, 1, 0], CLAMP);

  return (
    <>
      <div style={{ position: "absolute", top: 14, left: 24, right: 24, height: 10, display: "flex", gap: 8 }}>
        {segs.map((s, i) => (
          <div key={i} style={{
            flex: s.f / total, height: "100%", borderRadius: c.radius, overflow: "hidden", background: c.track,
          }}>
            <div style={{
              width: `${s.fill * 100}%`, height: "100%", background: i === current ? c.current : c.done,
              boxShadow: i === current && c.glow ? `0 0 12px ${c.current}` : "none",
            }} />
          </div>
        ))}
      </div>
      <div style={{
        position: "absolute", top: 40, left: 24, opacity: label,
        transform: `translateY(${(1 - label) * -12}px)`,
        padding: "6px 16px", borderRadius: c.radius * 2.4, background: c.labelBg,
        fontFamily: FONT, fontSize: 28, fontWeight: 700, color: c.labelText, whiteSpace: "nowrap",
        maxWidth: 900, overflow: "hidden", textOverflow: "ellipsis",
      }}>
        <span style={{ color: c.labelNum }}>{current + 1}/{scenes.length}</span> · {scenes[current].heading}
      </div>
    </>
  );
};

// ---------- Intro: tiêu đề video bật từng chữ ----------

const THEME_LABELS: Record<string, string> = {
  tech: "💻 Công nghệ", nature: "🌿 Thiên nhiên", science: "🔬 Khoa học", business: "📈 Kinh doanh", general: "💡 Kiến thức",
};

const Intro = ({ title }: { title: string }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = React.useContext(ThemeContext);
  const words = title.split(/\s+/).filter(Boolean);
  const underline = interpolate(frame, [words.length * 3 + 4, words.length * 3 + 16], [0, 1], CLAMP);
  // Nhãn chủ đề trượt xuống trước tiêu đề, vòng sáng lan từ tâm lúc mở video
  const badge = spring({ frame, fps, config: { damping: 14, mass: 0.5 } });
  const burst = interpolate(frame, [0, 18], [0, 1], CLAMP);
  return (
    <AbsoluteFill>
      <AnimatedBackground seed={99} />
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
        <div style={{
          width: 1400 * burst, height: 1400 * burst, borderRadius: "50%",
          border: `10px solid ${HILITE}`, opacity: 0.5 * (1 - burst),
        }} />
      </AbsoluteFill>
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: 70 }}>
        <div style={{
          marginBottom: 36, padding: "12px 30px", borderRadius: 999, background: COLORS.panel,
          border: `4px solid ${ACCENT}`, fontFamily: FONT, fontSize: 40, fontWeight: 800, color: "#fff",
          transform: `translateY(${(1 - badge) * -40}px)`, opacity: Math.min(badge, 1),
        }}>
          {THEME_LABELS[theme] ?? THEME_LABELS.general}
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "8px 26px" }}>
          {words.map((w, i) => {
            const enter = spring({ frame: frame - i * 3, fps, config: { damping: 11, mass: 0.5, stiffness: 200 } });
            return (
              <span key={i} style={{
                display: "inline-block", fontFamily: FONT, fontSize: 104, fontWeight: 900, lineHeight: 1.15,
                color: "#fff", WebkitTextStroke: "12px #000", paintOrder: "stroke fill",
                textShadow: "0 10px 30px rgba(0,0,0,0.5)",
                transform: `translateY(${(1 - enter) * 80}px) scale(${0.5 + 0.5 * enter})`, opacity: Math.min(enter, 1),
              }}>
                {w}
              </span>
            );
          })}
        </div>
        <div style={{
          marginTop: 30, height: 12, width: 520 * underline, borderRadius: 6,
          background: `linear-gradient(90deg, ${ACCENT}, ${HILITE})`, boxShadow: `0 0 24px ${HILITE}88`,
        }} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// ---------- Outro: kêu gọi follow + nút bấm động ----------

const TAP_AT = 42;

const Outro = ({ title }: { title: string }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sfx = React.useContext(SfxContext);
  // Dòng nhắc lại tiêu đề trượt xuống đầu tiên
  const recap = spring({ frame, fps, config: { damping: 14, mass: 0.5 } });
  const text = spring({ frame: frame - 6, fps, config: { damping: 12, mass: 0.6 } });
  const btn = spring({ frame: frame - 16, fps, config: { damping: 10, mass: 0.6, stiffness: 180 } });
  const tapped = frame >= TAP_AT;
  // Con trỏ "ngón tay" trượt tới nút rồi bấm
  const handX = interpolate(frame, [22, TAP_AT - 4], [320, 150], CLAMP);
  const handY = interpolate(frame, [22, TAP_AT - 4], [260, 60], CLAMP);
  const handIn = interpolate(frame, [20, 28, TAP_AT + 14, TAP_AT + 22], [0, 1, 1, 0], CLAMP);
  const press = interpolate(frame, [TAP_AT - 3, TAP_AT, TAP_AT + 6], [1, 0.88, 1], CLAMP);
  const ripple = interpolate(frame, [TAP_AT, TAP_AT + 20], [0, 1], CLAMP);
  const bell = tapped ? 18 * Math.sin((frame - TAP_AT) / 2) * Math.exp(-(frame - TAP_AT) / 14) : 0;

  return (
    <AbsoluteFill>
      <AnimatedBackground seed={77} />
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", gap: 60 }}>
        <div style={{
          maxWidth: 900, padding: "14px 32px", borderRadius: 24, background: COLORS.panel,
          borderBottom: `6px solid ${ACCENT}`, fontFamily: FONT, fontSize: 38, fontWeight: 700,
          color: "#fff", textAlign: "center", lineHeight: 1.3,
          transform: `translateY(${(1 - recap) * -40}px)`, opacity: Math.min(recap, 1),
        }}>
          <span style={{ color: HILITE }}>Bạn vừa xem:</span> {title}
        </div>
        <div style={{
          fontFamily: FONT, fontSize: 84, fontWeight: 900, color: "#fff", textAlign: "center", lineHeight: 1.2,
          WebkitTextStroke: "10px #000", paintOrder: "stroke fill", padding: "0 60px",
          transform: `scale(${0.6 + 0.4 * text})`, opacity: Math.min(text, 1),
        }}>
          Thấy hay thì<br /><span style={{ color: HILITE }}>follow</span> để xem thêm nhé!
        </div>
        <div style={{ position: "relative", transform: `scale(${Math.max(0, btn) * press})`, opacity: Math.min(btn, 1) }}>
          {ripple > 0 && ripple < 1 ? (
            <div style={{
              position: "absolute", inset: 0, borderRadius: 999, border: "6px solid #fff",
              transform: `scale(${1 + 0.5 * ripple})`, opacity: 1 - ripple,
            }} />
          ) : null}
          <div style={{
            display: "flex", alignItems: "center", gap: 20, padding: "28px 56px", borderRadius: 999,
            background: tapped ? COLORS.panelSolid : COLORS.cta, color: "#fff",
            border: `4px solid ${tapped ? ACCENT : COLORS.cta}`,
            fontFamily: FONT, fontSize: 64, fontWeight: 900,
            boxShadow: tapped ? "0 10px 30px rgba(0,0,0,0.4)" : `0 10px 40px ${COLORS.cta}99`,
          }}>
            <span style={{ display: "inline-block", transform: `rotate(${bell}deg)` }}>{tapped ? "🔔" : "➕"}</span>
            {tapped ? "Đã follow ✓" : "Follow"}
          </div>
          <div style={{
            position: "absolute", left: handX, top: handY, fontSize: 110, opacity: handIn,
            transform: `scale(${tapped && frame < TAP_AT + 6 ? 0.9 : 1})`,
          }}>
            👆
          </div>
        </div>
      </AbsoluteFill>
      {sfx?.pop ? (
        <Sequence from={TAP_AT} durationInFrames={fps}>
          <Audio src={staticFile(sfx.pop)} volume={0.5} />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};
