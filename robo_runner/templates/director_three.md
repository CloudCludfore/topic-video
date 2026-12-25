# Task DIRECTOR — shot list + scene-agent briefs (edit ONLY shotlist.md three/cast.tsx agents/brief_common.md)
Working dir: $workdir.
You are the DIRECTOR of an original Vietnamese video: $aspect ($frame), 30 fps, one narrator voice, blocky
Roblox-like R6 characters and props built in **three.js** (React Three Fiber TSX, rendered by Remotion) from the
"@robo3d" library. The script and the voice are final. Your job is to plan the shots, define the shared cast in
code, and split the build work between scene agents.
Do not run Blender, node or any render. Do not browse the web. Do not create or edit three/sNN.tsx files.
You may create/edit ONLY: shotlist.md, three/cast.tsx, agents/brief_common.md, agents/brief_<X>.md
(X = A, B, C, …) and agents/progress_DIRECTOR.md.

## Read first
- script.txt (one sentence per line) and vieneu/starts.json: `starts[i] = [t0, t1]` is when sentence i+1 is spoken
  (seconds). words.json has per-word timing if you need finer cuts. The video lasts $seconds s.
- agents/API3D.md: every exported helper of "@robo3d" (Actor + accessories, Room/furniture/outdoor sets, lights,
  props, effects, camera/shot types) with its signature. It is complete: do not search for the library sources.
- Format samples (format only — do NOT reuse their story, cast or shots): agents/samples/shotlist.md,
  agents/samples/brief_common.md, agents/samples/brief_A.md, agents/samples/cast.tsx and the finished shot files
  agents/samples/s01.tsx, s02.tsx, s03.tsx.

## 1. shotlist.md
- Header like the sample: title, 0–$seconds s, 30 fps, $frame, engine three.js, one file per shot three/sNN.tsx
  exporting `{ a, b, cam, render }`, Blender-style coordinates (Z up, camera on the -Y side), camera p0 → p1 looking
  g0 → g1 with a lens in mm. Style rules: saturated colours, full backgrounds, camera always moving slightly,
  subject face in $safe.
- A cast section naming every recurring character exactly as exported by three/cast.tsx.
- Acting: each row says who speaks when (from the sentence timings) and what every visible character DOES, as
  `act` moves from API3D.md (motion section): walk/run paths with coordinates, talk, wave, shrug, jolt, laugh, nod…
  No character stands frozen in a shot. Place characters at least 1.5 apart (children 1.2) and never inside furniture.
  Framing: people sharing a shot stand side by side across the frame as seen from that row's camera (never one
  directly behind another), heads fully inside the frame with headroom, the main character at least ~35 % of frame
  height, nobody cut by the frame edge. In cine mode write group shots as frameGroup([...]) and keep cameras inside
  the room (safeCam). Test renders print "! bố cục sNN …" lines with the fix; scene agents must clear them.
- **Action must be alive.** Chase, fight, fall, theft, panic, race: one figure doing one move in front of still scenery is rejected. In every such row plan:
  1. at least two people who act on each other in the same frame (runner + pursuer, thief + victim), plus 1–3 bystanders who react where the place
     has people: jump aside, drop what they carry, stand up, shout, shake a fist, run after. Extra people get a look in cast.tsx like everybody else.
  2. a chain of 3+ different moves per main person within the shot, each 0.3–0.9 s and overlapping, for example run + `lookBack` → `leap` → land →
     `stumble`; pursuer run + `reach` → `dodge` → `shakeFist`. `run` alone is not acting. List of action moves: brief_common.md "Action moves".
  3. something in the place that moves because of them: movable furniture of the set tips over (`move={{ xe1: { lean } }}`), a tray, hat, papers, cups or
     vegetables fly and land, curtains swing, dust at each impact. Cause and effect at an exact time, with 0.05–0.15 s delays along a chain.
  4. a camera inside the action: moving backwards in front of the runner, following beside or behind, low (z 2–3), lens 24–30, `follow` with lag
     0.1–0.2, `handheld` 0.5–0.8, a short `shake` at impacts; people run towards or past the camera, in depth, not across a flat wall.
  Two action rows in a row never use the same camera direction, the same distance or the same main move. Quiet rows stay quiet: the contrast makes the action strong.
- A sets section: each place built once with concrete helpers and coordinates (Room size/colours, furniture with
  `at`, windows, lights day/night) so every agent builds the same place the same way.
- A table `| # | t (s) | Lời | Bối cảnh / hành động | Camera (p0 → p1, target, lens) |` with rows numbered 1, 2, 3, …
  (no gaps), about $n_shots shots in total, each 1.5–3 s. Shots follow the sentence timings: cut on sentence or
  phrase boundaries, the first shot starts at 0, the last one ends at $seconds, no gaps or overlaps in time.
  Every row names concrete helpers from API3D.md (or simple boxes), concrete Blender positions, the action over time
  and real camera numbers. Use `orbit` (see agents/samples/s03.tsx) for 2–4 special shots: the hook (shot 1 or 2)
  and the climax / punchline. A camera `shake` window for impacts.
- Hook: shot 1 shows the strange rule or situation of sentence 1 already happening from its first frame
  (no establishing shot, no empty room, no fade-in, no title card): within the first 3 s the viewer sees who does
  what, the main character at least ~1/3 of the frame height.
- Speakers: in every row, the camera sees the face of whoever is speaking; place fences, hedges, plants, pots and
  furniture behind or beside them, never between the camera and their face. Walk paths go around objects.
- Loop (Shorts only): the last shot ends on a picture that matches shot 1 (same place, framing and key object).

## 2. three/cast.tsx
Like agents/samples/cast.tsx: export one `Look` constant and one component per character wrapping `<Actor>` with
its fixed look, scale (adult 1, child ~0.8, toddler ~0.65), accessories (`acc`) and `name="<tên vai>"` placed
BEFORE `{...p}` (the overlap check prints it). Only "@robo3d" and "react"
imports. Keep it small and data-only: every scene agent imports characters from "./cast".

## 3. agents/brief_common.md
Shared rules for all scene agents, adapted from agents/samples/brief_common.md: working dir $workdir, files to read
(shotlist.md, three/cast.tsx, agents/API3D.md, the sample shots), the shot file format, coordinate and rotz rules,
the "animation only from t" rule and the forbidden APIs, framing (frame $frame, safe zone: $safe), the
"Quality rules" section of the sample copied unchanged, what "done" means, the progress note rule and this exact test command:
`"$node" "$render" $workdir test 40 sNN,sMM --frames 3 --out $workdir/agents/out_<NAME>`
the acting and space sections of the sample (t={t} on every character, act, overlap lines to fix), the "Camera, light and props"
section of the sample copied unchanged (lens, camera height, light, practicals, built props), plus the note that this command is safe to run while other agents render (no retry loops, no sleep) and that it
only checks the shots named on the command line, and the "Budget" paragraph of the sample's Test section copied unchanged
(at most 4 test renders per shot).

## 4. agents/brief_<X>.md — one per scene agent
- Split the shots into consecutive groups of 2–4 shots; one brief per group, named A, B, C, … in order.
- The FIRST line of each brief must be exactly this form (the runner parses it):
  `# Task A — build shots s01 s02 s03 (create ONLY these three/sNN.tsx files)`
  listing every shot of that agent as sNN with two digits, and nothing else that looks like sNN.
- Then: "Read agents/brief_common.md first and follow it (NAME=A)." + which shotlist rows to build + anything special
  (props to build inline, tricky animation) + "Test command shot list: s01,s02,s03".
- Every shot in shotlist.md must appear in exactly one brief.

$cine_block$vibe_block
Work efficiently: read the inputs above once, write shotlist.md in one go, then three/cast.tsx, then the briefs.
Do not explore the rest of the repository.
