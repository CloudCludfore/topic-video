import { Composition } from "remotion";
import { ThreePoc } from "./ThreePoc";
import { ThreeShort } from "./short/Short";

// ThreeShort cần --public-dir chứa mix.m4a + caps.json (xem handoff.md).
export const ThreeRoot = () => (
  <>
    <Composition id="ThreePoc" component={ThreePoc} fps={30} width={720} height={1280} durationInFrames={150} />
    <Composition id="ThreeShort" component={ThreeShort} fps={30} width={720} height={1280} durationInFrames={1467} />
  </>
);
