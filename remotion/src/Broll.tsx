import type { ReactNode } from "react";
import { AbsoluteFill, Loop, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { CLAMP, FPS, TRANSITION } from "./Shared";
import type { BrollBeat } from "./types";

// ---------- B-roll: clip stock đổi theo từng câu (dùng chung cho classic và meme) ----------

/** Toàn bộ b-roll của một cảnh; beat nào không có clip thì lộ ảnh AI nằm bên dưới. */
export const BrollLayer = ({ beats, index, frames }: { beats?: BrollBeat[] | null; index: number; frames: number }) => (
  <>
    {(beats ?? []).map((beat, j, all) => (
      <BrollClip key={j} beat={beat} index={index + j} last={j === all.length - 1} sceneFrames={frames} />
    ))}
  </>
);

/** Một đoạn b-roll: cắt thẳng (hard cut) giữa các beat, zoom nhẹ cho đỡ tĩnh. */
const BrollClip = ({ beat, index, last, sceneFrames }: {
  beat: BrollBeat; index: number; last: boolean; sceneFrames: number;
}) => {
  const from = Math.round(beat.start * FPS);
  // Beat cuối kéo thêm TRANSITION frame để phủ phần cảnh chồng lên cảnh sau
  const end = last ? sceneFrames + TRANSITION : Math.round(beat.end * FPS);
  const duration = Math.max(1, end - from);
  const clipFrames = Math.round(beat.videoDuration * FPS);

  const video = (
    <OffthreadVideo
      src={staticFile(beat.video)}
      muted
      style={{ width: "100%", height: "100%", objectFit: "cover" }}
    />
  );
  return (
    <Sequence from={from} durationInFrames={duration}>
      <Zoom frames={duration} index={index}>
        {/* Clip ngắn hơn beat thì lặp lại; không rõ độ dài thì phát một lần */}
        {clipFrames > 0 && clipFrames < duration ? <Loop durationInFrames={clipFrames}>{video}</Loop> : video}
      </Zoom>
    </Sequence>
  );
};

const Zoom = ({ frames, index, children }: { frames: number; index: number; children: ReactNode }) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [0, frames], [0, 1], CLAMP);
  const scale = index % 2 === 0 ? 1 + 0.08 * p : 1.08 - 0.08 * p;
  return <AbsoluteFill style={{ transform: `scale(${scale})` }}>{children}</AbsoluteFill>;
};
