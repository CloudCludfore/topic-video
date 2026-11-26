import {
  AbsoluteFill, Audio, spring, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";
import { KeywordChips, StatCounter, VoiceBackground } from "./Effects";
import { ACCENT, COLORS, FONT, Heading, Subtitles } from "./Shared";
import { VideoShell } from "./Shell";
import type { DiagramEdge, DiagramNode, SceneData, VideoProps } from "./types";

export const FlowVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background="#0b0e1a"
    renderScene={(scene, i, frames) => <FlowScene scene={scene} index={i} frames={frames} />}
  />
);

export const FlowScene = ({ scene, index, frames }: { scene: SceneData; index: number; frames: number }) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill>
      <VoiceBackground audio={scene.audio} seed={index} grid intensity={0.7} />
      <Heading text={scene.heading} />
      {scene.diagram ? <Diagram diagram={scene.diagram} frame={frame} /> : (
        // Cảnh không có sơ đồ: hiện con số + từ khóa dạng nút ở giữa để khung không trống
        <>
          <StatCounter stat={scene.stat} cues={scene.cues} top={380} />
          <KeywordChips keywords={scene.keywords} emojis={scene.keywordEmojis} cues={scene.cues} frames={frames}
            top={scene.stat ? 660 : 640} fontSize={64} />
        </>
      )}
      <Subtitles cues={scene.cues} keywords={scene.keywords} top={1360} />
      <Audio src={staticFile(scene.audio)} />
    </AbsoluteFill>
  );
};

// Khung dọc: xếp các node theo cột, cách đều trong vùng giữa heading và phụ đề
const TOP = 420;
const BOTTOM = 1300;
const BOX_W = 620;
const BOX_H = 120;

const layoutNodes = (nodes: DiagramNode[], width: number) => {
  const step = nodes.length > 1 ? (BOTTOM - TOP - BOX_H) / (nodes.length - 1) : 0;
  return nodes.map((n, i) => ({
    ...n,
    x: width / 2,
    y: nodes.length === 1 ? (TOP + BOTTOM) / 2 : TOP + BOX_H / 2 + step * i,
  }));
};

const Diagram = ({ diagram, frame }: { diagram: NonNullable<SceneData["diagram"]>; frame: number }) => {
  const { fps, width, height } = useVideoConfig();
  const positioned = layoutNodes(diagram.nodes, width);
  const byId = new Map(positioned.map((n) => [n.id, n]));
  const nodeDelay = 14; // frame giữa mỗi node xuất hiện

  return (
    <svg width={width} height={height} style={{ position: "absolute", top: 0, left: 0 }}>
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" fill={ACCENT} />
        </marker>
      </defs>
      {diagram.edges.map((edge: DiagramEdge, i: number) => {
        const from = byId.get(edge.from);
        const to = byId.get(edge.to);
        if (!from || !to) return null;
        const fromIdx = positioned.findIndex((n) => n.id === edge.from);
        const draw = spring({ frame: frame - ((fromIdx + 1) * nodeDelay + 4), fps, config: { damping: 200 } });
        // Nối từ cạnh dưới node trước tới cạnh trên node sau
        const dir = to.y >= from.y ? 1 : -1;
        const y1 = from.y + dir * BOX_H / 2;
        const y2 = to.y - dir * (BOX_H / 2 + 6);
        const len = Math.abs(y2 - y1) + Math.abs(to.x - from.x);
        if (draw <= 0.01) return null;
        return (
          <line
            key={i}
            x1={from.x} y1={y1} x2={to.x} y2={y2}
            stroke={ACCENT} strokeWidth={6}
            strokeDasharray={len}
            strokeDashoffset={len * (1 - draw)}
            markerEnd={draw > 0.9 ? "url(#arrow)" : undefined}
          />
        );
      })}
      {positioned.map((node, i) => {
        const enter = spring({ frame: frame - i * nodeDelay, fps, config: { damping: 14, mass: 0.6 } });
        const label = node.label.length > 24 ? node.label.slice(0, 23) + "…" : node.label;
        // Node vừa hiện thì sáng rực rồi dịu dần, sau đó phát sáng nhẹ theo nhịp
        const glow = 10 + 18 * Math.max(0, 1 - (frame - i * nodeDelay) / 30) + 6 * Math.sin((frame + i * 10) / 10);
        return (
          <g key={node.id} transform={`translate(${node.x}, ${node.y}) scale(${enter})`}>
            <rect x={-BOX_W / 2} y={-BOX_H / 2} width={BOX_W} height={BOX_H} rx={28}
              fill={COLORS.panelSolid} stroke={ACCENT} strokeWidth={4}
              style={{ filter: `drop-shadow(0 0 ${Math.max(4, glow)}px ${ACCENT})` }} />
            <text
              textAnchor="middle" dominantBaseline="middle" fill="#fff"
              fontFamily={FONT} fontSize={48} fontWeight={800}
            >
              {label}
            </text>
          </g>
        );
      })}
    </svg>
  );
};
