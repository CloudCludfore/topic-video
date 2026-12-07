# Common rules for scene agents (three.js engine) — SAMPLE, adapt it to this video

Working dir: <workdir>. You build shots as React Three Fiber code (TypeScript/TSX) rendered by Remotion.
Never run Blender. Never edit files other than the shot files named in the first line of your own brief.

## Read first
- shotlist.md: your rows (time, lines, set, action, camera numbers) and the cast section.
- three/cast.tsx: the shared cast components (written by DIRECTOR). Import characters ONLY from "./cast".
- agents/API3D.md: every helper of "@robo3d" with its signature. Do not grep the library; use these names.
- agents/samples/s01.tsx, s02.tsx, s03.tsx and cast.tsx: finished example files (format only).

## Shot file format — three/sNN.tsx
```tsx
import { B, DayLights, Room, R, lerp, smooth } from "@robo3d";
import { Dad, Kid } from "./cast";
export default {
  a: 2.1, b: 4.0,                       // seconds, NUMBERS written literally (absolute time in the video)
  cam: { p0: [x, y, z], p1: [x, y, z], g0: [x, y, z], g1: [x, y, z], lens: 28 },  // Blender coords, mm
  shake: (t: number) => shake(t, 3.0, 3.3, 0.08),   // optional
  render: (t: number) => (<>…</>),      // t = absolute seconds; return the WHOLE scene of this shot
};
```
- Every shot renders its full scene itself: lights (DayLights / NightLights / own lights), set (Room, furniture…),
  cast, props. Nothing carries over from other shots.
- Coordinates: Blender style through `B(x, y, z)` (Z up, the camera is usually on the -Y side). Components with `at`
  (Actor/cast, Table, Sofa…) already take Blender `[x, y]` (+ optional z). `rotz` is in degrees like Blender
  (0 = faces -Y towards the usual camera, 90 = faces +X, 180 = faces +Y).
- Animation ONLY from `t`: positions, angles, faces, visibility are functions of t (lerp/smooth/pop/sin).
  Forbidden: Math.random (use `rng(seed)`), Date, performance.now, setTimeout, useFrame, useState, fetch, imports
  other than "@robo3d", "react", "three" and "./cast". No external images, fonts or models.
- Hooks (useMemo, useCanvasTexture) only inside your own small components, never directly inside render().
- Poses are radians: `R(deg)`. armX negative raises the arm forward/up (R(-90) = straight forward, R(-170) = up);
  sit={seatHeight} makes a character sit.
- Faces: happy, laugh, smile, surprised, shock, sleep, stern (switch with face={…} over time).
- Text in the scene: `Label` / `PopText` with Vietnamese diacritics written exactly.

## Framing
- Frame <W>x<H>. Keep the main face / key object in the safe zone (<SAFE>).
- The camera always moves a little (p0 ≠ p1). Fill the background (no empty grey/black areas).

## Test
Render your shots at 40 % and look at the PNGs:
`"<node>" "<render>" <workdir> test 40 sNN,sMM --out <workdir>/agents/out_<NAME>`
It prints `rendered sNN` or `!!! FAILED sNN` with the TypeScript / runtime error — fix every FAILED line.
Each run is isolated: it is safe while other agents render, and it only checks the shots you name. Run it once and
read the result; never wrap it in retry loops or sleep.
Look at agents/out_<NAME>/test_sNN.png (one frame from the middle of each shot) and fix framing problems.
Done = every shot file exists, tests print `rendered` for all of them and the pictures match shotlist.md.
Write a short note in agents/progress_<NAME>.md when you finish (what you built, anything left).
