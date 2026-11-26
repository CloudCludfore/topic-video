import type React from "react";
import { AuroraScene } from "./AuroraVideo";
import { BauhausScene } from "./BauhausVideo";
import { CelBoilScene } from "./CelBoilVideo";
import { Scene as ClassicScene } from "./ClassicVideo";
import { CollageScene } from "./CollageVideo";
import { FlatVectorScene } from "./FlatVectorVideo";
import { FlowScene } from "./FlowVideo";
import { GradientScene } from "./GradientVideo";
import { HanaziScene } from "./HanaziVideo";
import { HudScene } from "./HudVideo";
import { IsometricScene } from "./IsometricVideo";
import { LineArtScene } from "./LineArtVideo";
import { LiquidScene } from "./LiquidVideo";
import { MemeScene } from "./MemeVideo";
import { MorphScene } from "./MorphVideo";
import { PaperclipScene } from "./PaperclipVideo";
import { PixelScene } from "./PixelVideo";
import { Render3dScene } from "./Render3dVideo";
import { VideoShell } from "./Shell";
import type { SceneProps } from "./StyleKit";
import type { VideoProps } from "./types";

// Template Mix: mỗi cảnh một style (scene.style, Python gán), chuyển cảnh chung của VideoShell nối các style lại.
// Key phải khớp id template bên Python (TEMPLATE_COMPOSITIONS trong app/remotion_render.py).
export const SCENES: Record<string, (p: SceneProps) => React.ReactNode> = {
  classic: ClassicScene,
  gradient: GradientScene,
  flow: FlowScene,
  meme: MemeScene,
  hud: HudScene,
  bauhaus: BauhausScene,
  aurora: AuroraScene,
  flat: FlatVectorScene,
  lineart: LineArtScene,
  isometric: IsometricScene,
  render3d: Render3dScene,
  celboil: CelBoilScene,
  collage: CollageScene,
  liquid: LiquidScene,
  morph: MorphScene,
  hanazi: HanaziScene,
  paperclip: PaperclipScene,
  pixel: PixelScene,
};

export const MixVideo = (props: VideoProps) => (
  <VideoShell
    {...props}
    background="#000"
    punch={false} // nhiều style cần chuyển động êm; rung chỉ hợp vài style
    renderScene={(scene, i, frames) => {
      const Comp = SCENES[scene.style ?? ""] ?? GradientScene;
      return <Comp scene={scene} index={i} frames={frames} />;
    }}
  />
);
