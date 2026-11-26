import { Composition } from "remotion";
import { ClassicVideo } from "./ClassicVideo";
import { GradientVideo } from "./GradientVideo";
import { FlowVideo } from "./FlowVideo";
import { MemeVideo } from "./MemeVideo";
import { AuroraVideo } from "./AuroraVideo";
import { BauhausVideo } from "./BauhausVideo";
import { HudVideo } from "./HudVideo";
import { FlatVectorVideo } from "./FlatVectorVideo";
import { LineArtVideo } from "./LineArtVideo";
import { IsometricVideo } from "./IsometricVideo";
import { Render3dVideo } from "./Render3dVideo";
import { CelBoilVideo } from "./CelBoilVideo";
import { CollageVideo } from "./CollageVideo";
import { LiquidVideo } from "./LiquidVideo";
import { MorphVideo } from "./MorphVideo";
import { HanaziVideo } from "./HanaziVideo";
import { PaperclipVideo } from "./PaperclipVideo";
import { PixelVideo } from "./PixelVideo";
import { MixVideo } from "./MixVideo";
import { FPS, HEIGHT, WIDTH, totalFrames } from "./Shared";
import type { VideoProps } from "./types";

const defaultProps: VideoProps = { title: "Xem trước", scenes: [] };

// Tổng = intro + các cảnh + outro (transition chồng cảnh nhưng đã được bù trong VideoShell)
const calculateMetadata = ({ props }: { props: VideoProps }) => ({
  durationInFrames: Math.max(totalFrames(props.scenes), 1),
});

const COMPOSITIONS = [
  { id: "ClassicVideo", component: ClassicVideo },
  { id: "GradientVideo", component: GradientVideo },
  { id: "FlowVideo", component: FlowVideo },
  { id: "MemeVideo", component: MemeVideo },
  { id: "HudVideo", component: HudVideo },
  { id: "BauhausVideo", component: BauhausVideo },
  { id: "AuroraVideo", component: AuroraVideo },
  { id: "FlatVectorVideo", component: FlatVectorVideo },
  { id: "LineArtVideo", component: LineArtVideo },
  { id: "IsometricVideo", component: IsometricVideo },
  { id: "Render3dVideo", component: Render3dVideo },
  { id: "CelBoilVideo", component: CelBoilVideo },
  { id: "CollageVideo", component: CollageVideo },
  { id: "LiquidVideo", component: LiquidVideo },
  { id: "MorphVideo", component: MorphVideo },
  { id: "HanaziVideo", component: HanaziVideo },
  { id: "PaperclipVideo", component: PaperclipVideo },
  { id: "PixelVideo", component: PixelVideo },
  { id: "MixVideo", component: MixVideo },
];

export const RemotionRoot = () => (
  <>
    {COMPOSITIONS.map(({ id, component }) => (
      <Composition
        key={id}
        id={id}
        component={component}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        durationInFrames={FPS * 5}
        defaultProps={defaultProps}
        calculateMetadata={calculateMetadata}
      />
    ))}
  </>
);
