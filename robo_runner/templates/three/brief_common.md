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
- Animation ONLY from `t`: positions, angles, faces, visibility are functions of t (keys/lerp/pop/spring).
  Forbidden: Math.random (use `rng(seed)`), Date, performance.now, setTimeout, useFrame, useState, fetch, imports
  other than "@robo3d", "react", "three" and "./cast". No external images, fonts or models.
- Hooks (useMemo, useCanvasTexture) only inside your own small components, never directly inside render().
## Acting (this is what makes the video feel alive — never leave a character frozen)
- Pass `t={t}` to EVERY character. With t they breathe, sway and blink by themselves, and `act` works.
- Movement and gestures go in `act` (absolute seconds, blended in/out smoothly) — do not hand-write leg/arm swings:
  `<Dad t={t} at={[-4, 1]} rotz={20} face="smile" act={[`
  `  { do: "walk", from: 0.4, to: 2.2, path: [[-4, 1], [-1, 2.5]], face: 0 },   // walks the path, turns to rotz 0`
  `  { do: "talk", from: 2.3, to: 3.9 },                                       // mouth + head + hand while speaking`
  `  { do: "shrug", from: 4.0, to: 5.0 }]} />`
  Moves: walk / run / tiptoe (path in Blender [x, y], first point = where the character stands), turn {rotz},
  jump {height}. Gestures: wave, cheer, point, pointUp, raiseHand, shrug, facepalm, think, clap, nod, headShake,
  laugh, jolt (startled jump-back), cry, present, crossArms, handsOnHead, scared, sad, proud, bow, dance, stomp
  (side: "L" for the left hand). Hold any POSES entry with { do: "pose", pose: "armsUp" } or your own Pose.
- **Action moves** (stack them on top of a `run`/`walk`: the legs keep running while body, arms and head act): stumble (trips, arms grab for balance),
  flail (loses balance, arms windmill), dodge (leans hard aside), duck (crouches, arms over the head), lookBack (over the shoulder while fleeing), reach (lunges, hand out to
  grab), shakeFist (angry, chasing a debt), shove (pushes with both hands), kick (draws the knee in, kicks straight), dizzy (sways after a spin), fallDown (lands on the
  bottom), jumpScare, panic, shiver, hooray; side "L" mirrors them. `{ do: "leap", from, to, height }` jumps over an obstacle during a run (0.7–0.8 s, height
  1–1.5 × the obstacle): start it before the obstacle and check from the run path that the landing is behind it.
  `<Ga t={t} at={[-13, 0]} rotz={90} act={[{ do: "run", from: 5, to: 8.4, path: [[-13, 0], [16, 0]] }, { do: "lookBack", from: 5.3, to: 6.1 },`
  `  { do: "leap", from: 6.1, to: 6.9, height: 4 }, { do: "stumble", from: 7.2, to: 8 }]} />`
  A run that is already going when the shot starts has `from` before the shot and `to` after its end (otherwise the person starts and stops inside the shot).
- An action shot: two or more people act on each other, bystanders react 0.1–0.3 s after the event, and something in the place moves because of them.
  Flying things follow a throw: position = p0 + v·d − ½·g·d² (g ≈ 19), spin while in the air, stop on the floor. One person with one move is not enough.
- Whoever speaks a line in your shot gets a `talk` act for the time they speak (shotlist.md says who speaks when);
  listeners react (nod, laugh, jolt, crossArms…). Every character on screen does at least one act per shot.
- Props and cameras: `keys(t, [[t0, v0], [t1, v1, "outBack"]])` / `keysV` give Blender-like eased keyframes;
  `spring(t, t0)` for a bouncy arrival, `wobble(t, t0)` for a hit, `pop(t, t0)` for appearing text.
- `pose={…}` is only the base posture (radians, `R(deg)`; armX negative raises the arm forward/up, R(-90) = straight
  forward); `sit={seatHeight}` makes a character sit (act gestures still work seated).
- Faces: happy, laugh, smile, surprised, shock, sleep, stern (switch with face={…} over time).

## Space — no characters inside each other or inside furniture
- Two characters need about 1.5 apart (adults) / 1.2 (children) between their `at` points; more if arms are out.
- Do not place a standing character inside a Table/Sofa/Bed/Chair footprint; sit them (`sit`) or stand them beside it.
- Wrap furniture you build yourself in `<Solid name="…">` so the test can check it.
- Text in the scene: `Label` / `PopText` with Vietnamese diacritics written exactly.

## Framing
- Frame <W>x<H>. Keep the main face / key object in the safe zone (<SAFE>).
- The camera always moves a little (p0 ≠ p1). Fill the background (no empty grey/black areas).

## Quality rules (same for every video — copy this section unchanged)
- First 3 seconds of the video (shot 1): the main event of sentence 1 is already happening and clearly visible —
  who does what. The main character fills at least 1/3 of the frame height; no scenery / establishing shot, no empty
  room, no tiny far-away people. A wide shot of the place can come later.
- Heads: never cut by the frame edge. A deliberate face close-up may lose a little hair, never the forehead or eyes.
- The person who is speaking: nothing between the camera and their face — no fence, bush, plant, pot, furniture edge,
  door frame or other person. Outdoors put the camera on the open side of a fence or hedge (or above it), indoors
  keep furniture behind or beside the speaker, not in front.
- No clipping, at ANY moment of the shot (not only at the three test frames): walk / run paths go around furniture,
  fences, plants and people with at least 0.8 of free space; nobody stands inside an object or another person;
  props held in a hand are attached with handR / handL and do not pass through a body or a table.
  In a Cine set give every walk / run / tiptoe `avoid: CINE_<SET>.solids` (CINE_LIVING, CINE_BEDROOM, CINE_KITCHEN,
  CINE_CLASSROOM, CINE_YARD): the path then goes around the furniture by itself with rounded corners — write only
  the start and the end point. Add other characters standing in the way as `{at: [x, y], r: 0.9}`.
- Sitting down or standing up inside a shot: use the acts `{do: "sitDown", from, to, seat: <seat z>}` (start
  standing ~0.6 in front of the seat, back to it) and `{do: "standUp", from, to}` (character placed with `sit`),
  about 0.8 s each. Never switch `sit` on or off between shots of the same moment and never teleport into a seat.
- After all scene agents finish, the runner checks the WHOLE video every 0.5 s for clipping, cut heads, a hidden
  speaker and a weak opening, and sends serious problems back to the agent that built the shot. Getting it right the
  first time saves that round.

## Camera, light and props (adapted from the three.js graphics skill pack scottstts/Threejs-Awesome-Graphics-Agent-Skills)
- Lens: 35–50 mm for normal shots, 70–85 mm for close-ups, 24–28 mm only for a wide establishing shot of a room.
  Never wider than 24 mm: it bends the room and shrinks the characters. One lens per shot — to reframe, move the
  camera, do not change `lens`. Set the distance from the subject size: the subject fills about 1/3 (wide), 1/2
  (medium) or 3/4 (close-up) of the frame height.
- Camera height: at the characters' eye/chest height for dialogue; a high or low angle only when the shotlist asks
  for it. One clear movement per shot (slow push in, pan or orbit — not several at once); `shake` stays small and
  only on an impact.
- Light: use the set's lights (DayLights / NightLights / NhaLights / TruongLights…). They already have one key light
  from above and to the side; keep that one key. A face too dark → move the camera or the character into the light,
  or add a motivated lamp; never raise ambient/hemisphere light (the image goes flat) and never make characters
  emissive. Never light a face from below unless the story has a light source there.
- Practicals: a lamp, candle, screen or lit window visible in the frame gets a small `pointLight` beside it with
  `castShadow={false}`, `decay={2}`, a short `distance` and the matching colour (candle #ff9329, bulb #ffc58f,
  screen #dfe9ff, dimmer than the key). Only the set's key light casts shadows.
- Separation: a dark character in front of a dark background disappears — change the camera angle or put a lighter
  wall / window behind them.
- The engine already does tone mapping, AO and soft shadows: do not add post-processing, tone mapping, fog or
  environment maps.
- Props you build yourself: every object rests on the floor or on something (nothing floats, nothing sinks into the
  floor); two surfaces at the same place flicker, so lift a sticker/poster/rug 0.01 off its support; no paper-thin
  boxes (at least 0.03 thick); round the silhouette of hero props with a few more pieces instead of one big box.
- Judge every shot on all three frames of the strip (start, middle, end), not only the middle frame.

## Cinematic mode (ONLY when agents/API3D.md says "cine"; keep this section only for such projects)
- Use PART 1 of agents/API3D.md (lib/cine) first; agents/samples/cine_s01.tsx and cine_s02_roblox.tsx are the
  approved reference shots (copy their structure: CineLivingRoom + Curtain/LightShafts/Dust/CineSteam + a Cam path).
- Characters come from ./cast and are `<CineActor style="roblox" …>`; never the plain <Actor>.
- Sets light themselves (CineLivingRoom `hour`); no DayLights/NightLights, no extra key light. Place people/props on
  CINE_LIVING (seats.L/R, table, window) and CINE_TEA.
- Camera: a cine/camera.ts helper (dollyIn, pushInFace, overShoulder, twoShot, establishing…) or a Cam path; one move.
  2+ people in frame: `frameGroup([A, B, …], {h, fill, from})` picks a side where nobody blocks anybody; wrap indoor
  cameras in `safeCam(cam, {ceil, bounds, avoid})`. The test render prints "! bố cục sNN …" lines (head cut, person
  hidden, people overlapping, subject too small, at the edge) with the fix: apply every one before the next render.
- Priority: (1) existing components, (2) compose existing components + style helpers (CINE_PALETTE, shade,
  cineMaterial, wind, hash1/pick), (3) only if unavoidable a small custom TSL material built with style.ts helpers
  (noiseNode, fbmNode, windNode, bumpNormal) inside useMemo — then write "hiệu ứng mới: …" in your progress note.
- Do not load three.js skills in this mode: the knowledge is in the library.

## Film mode (ONLY when agents/API3D.md says "film"; keep this section only for such projects)
- Follow agents/SKILLS.md; agents/samples/film_s01.tsx (baked set) and film_s02.tsx (own set) show the format.
- In a baked set: one `<FilmSet name="…" keyAt={[x, y, z]} />`, actors and small props only. No DayLights, NightLights,
  Room, floor or wall, and nothing that overlaps the furniture listed for that set in agents/API3D.md.
- Place people with `filmSpot(set, spot)` or on the free floor; keep the whole camera move inside the camera bounds of
  the set. The test prints `camera nằm trong tường / ngoài phòng …` when it leaves the room: fix every one.

## Test
Render your shots at 40 % and look at the PNGs:
`"<node>" "<render>" <workdir> test 40 sNN,sMM --frames 3 --out <workdir>/agents/out_<NAME>`
It prints `rendered sNN` or `!!! FAILED sNN` with the TypeScript / runtime error — fix every FAILED line.
Lines `! chồng hình sNN t=… A chồng lên B / đứng xuyên vào Sofa / camera nằm trong …` are overlaps found at the start,
middle and end of the shot: move the characters / furniture / camera and test again until none is left (an
intentional overlap, e.g. a hug, is fine — say so in your progress note).
Each run is isolated: it is safe while other agents render, and it only checks the shots you name. Run it once and
read the result; never wrap it in retry loops or sleep.
Budget: each shot gets at most 4 test renders (the script counts them and says how many are left; after the last one
it only typechecks). Plan the shot fully from shotlist.md, the samples and the skills BEFORE the first render, test
all your shots in one command, and fix every problem you see in one edit pass before the next render. Fix FAILED
lines and overlaps first; small taste tweaks are not worth a render. When the budget is used up, keep the best
version and write what is still not right in your progress note.
Look at agents/out_<NAME>/test_sNN_strip.jpg (start | middle | end of the shot side by side) and fix framing and
acting problems: is everyone moving, is the action readable, is anyone cut by the frame edge?
Done = every shot file exists, tests print `rendered` for all of them and the pictures match shotlist.md.
Write a short note in agents/progress_<NAME>.md when you finish (what you built, anything left).
