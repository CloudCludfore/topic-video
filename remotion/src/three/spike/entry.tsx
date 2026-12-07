// Entry riêng cho bản thử (không nằm trong Root của video).
import React from "react";
import { Composition, registerRoot } from "remotion";
import { BackyardAfter, BackyardBefore, DUR } from "./Backyard";
const W = 720, H = 1280, FPS = 30;
registerRoot(() => (
  <>
    <Composition id="Before" component={BackyardBefore} durationInFrames={DUR * FPS} fps={FPS} width={W} height={H} />
    <Composition id="After" component={BackyardAfter} durationInFrames={DUR * FPS} fps={FPS} width={W} height={H} />
  </>
));
