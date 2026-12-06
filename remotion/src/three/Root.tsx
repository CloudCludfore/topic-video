import { Composition } from "remotion";
import { ThreePoc } from "./ThreePoc";

export const ThreeRoot = () => (
  <Composition id="ThreePoc" component={ThreePoc} fps={30} width={720} height={1280} durationInFrames={150} />
);
