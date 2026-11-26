import {
  AbsoluteFill, Audio, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";
import { BrollLayer } from "./Broll";
import { COLORS, FONT, Heading, KenBurns, Subtitles, ThemedScrim } from "./Shared";
import { KeywordChips } from "./Effects";
import { VideoShell } from "./Shell";
import type { SceneData, VideoProps } from "./types";

export const MemeVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background="#000"
    renderScene={(scene, i, frames) => <MemeScene scene={scene} index={i} frames={frames} />}
  />
);

export const MemeScene = ({ scene, index, frames }: { scene: SceneData; index: number; frames: number }) => (
  <AbsoluteFill style={{ backgroundColor: "#000" }}>
    {/* Ảnh meme AI nằm dưới, b-roll phủ lên theo từng câu; beat không có clip thì lộ ảnh */}
    {scene.image ? <KenBurns src={scene.image} index={index} frames={frames} /> : null}
    <BrollLayer beats={scene.broll} index={index} frames={frames} />
    <ThemedScrim index={index} />
    <Heading text={scene.heading} />
    <KeywordChips keywords={scene.keywords} emojis={scene.keywordEmojis} cues={scene.cues} frames={frames}
      top={400} fontSize={54} />
    {scene.captionJoke ? <CaptionJoke text={scene.captionJoke} frames={frames} /> : null}
    <Subtitles cues={scene.cues} keywords={scene.keywords} />
    <Audio src={staticFile(scene.audio)} />
  </AbsoluteFill>
);

// Câu chêm hài hước bật ra giữa màn hình ở nửa đầu cảnh, giữ vài giây rồi biến mất
const CaptionJoke = ({ text, frames }: { text: string; frames: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const triggerAt = Math.round(frames * 0.15);
  const holdFor = Math.min(Math.round(fps * 2.2), Math.max(frames - triggerAt - 10, fps));
  const local = frame - triggerAt;
  if (local < 0) return null;

  const enter = spring({ frame: local, fps, config: { damping: 9, mass: 0.5, stiffness: 180 } });
  const fadeOut = interpolate(local, [holdFor, holdFor + 12], [1, 0], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  const rotate = interpolate(enter, [0, 1], [-8, -3]);

  return (
    <div style={{
      position: "absolute", top: "42%", left: "50%",
      transform: `translate(-50%, -50%) scale(${enter}) rotate(${rotate}deg)`,
      opacity: fadeOut,
      background: COLORS.hilite, color: COLORS.ink, padding: "24px 36px", borderRadius: 20,
      border: `6px solid ${COLORS.ink}`, fontFamily: FONT, fontSize: 64, fontWeight: 900,
      width: 880, textAlign: "center", lineHeight: 1.2, boxShadow: "0 12px 0 rgba(0,0,0,0.4)",
    }}>
      {text}
    </div>
  );
};
