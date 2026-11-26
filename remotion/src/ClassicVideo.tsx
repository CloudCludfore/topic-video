import { AbsoluteFill, Audio, staticFile } from "remotion";
import { BrollLayer } from "./Broll";
import { FPS, Heading, KenBurns, Subtitles, ThemedScrim } from "./Shared";
import { KeywordChips, StatCounter } from "./Effects";
import { VideoShell } from "./Shell";
import type { SceneData, VideoProps } from "./types";

export { FPS };

export const ClassicVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background="#000"
    renderScene={(scene, i, frames) => <Scene scene={scene} index={i} frames={frames} />}
  />
);

export const Scene = ({ scene, index, frames }: { scene: SceneData; index: number; frames: number }) => (
  <AbsoluteFill style={{ backgroundColor: "#000" }}>
    {/* Ảnh AI nằm dưới cùng, lộ ra ở những beat không tìm được b-roll */}
    {scene.image ? <KenBurns src={scene.image} index={index} frames={frames} /> : null}
    <BrollLayer beats={scene.broll} index={index} frames={frames} />
    {/* Tối phía trên cho heading và vùng giữa-dưới cho phụ đề, pha màu theo chủ đề */}
    <ThemedScrim index={index} />
    <Heading text={scene.heading} />
    <StatCounter stat={scene.stat} cues={scene.cues} top={640} fontSize={140} />
    <KeywordChips keywords={scene.keywords} emojis={scene.keywordEmojis} cues={scene.cues} frames={frames}
      top={400} fontSize={54} />
    <Subtitles cues={scene.cues} keywords={scene.keywords} />
    <Audio src={staticFile(scene.audio)} />
  </AbsoluteFill>
);
