# Task DIRECTOR — shot list + scene-agent briefs (edit ONLY shotlist.md agents/brief_common.md)
Working dir: $workdir.
You are the DIRECTOR of an original Vietnamese short video: vertical 9:16 (720x1280), 30 fps, one narrator voice,
blocky Roblox-like R6 characters and props built in Blender from Python code (lib.py + shots/kit_*.py).
The script and the voice are final. Your job is to plan the shots and split the build work between scene agents.
Do not run Blender. Do not browse the web. Do not create or edit shots/*.py, lib.py, build2.py or kit_*.py.
You may create/edit ONLY: shotlist.md, agents/brief_common.md, agents/brief_<X>.md (X = A, B, C, …) and
agents/progress_DIRECTOR.md.

## Read first
- script.txt (one sentence per line) and vieneu/starts.json: `starts[i] = [t0, t1]` is when sentence i+1 is spoken
  (seconds). words.json has per-word timing if you need finer cuts. The video lasts $seconds s (DUR in build2.py).
- agents/API.md (lib.py API) and agents/KITS.md (every public helper of shots/kit_*.py with its signature and
  docstring). These two catalogues are complete: do NOT grep or read lib.py / shots/kit_*.py to discover helpers;
  open one kit file only if a specific helper you plan to use needs a closer look.
- Format samples from an older, finished project (format only — do NOT reuse its story, cast or shots):
  agents/samples/shotlist.md, agents/samples/brief_common.md, agents/samples/brief_A.md and the finished shot files
  agents/samples/shot_*.py.

## 1. shotlist.md
- Header like the sample: title, 0–$seconds s, 30 fps, frame = T(s) = round(s*30)+1, one file per shot shots/sNN.py,
  `ox = (NN-1)*200`, camera named sNN via `shot(name, T(t0)-H, T(t1)+H, p0, p1, target0, target1, lens)`, H=10.
  Style rules (saturated colours, full backgrounds, camera always moving slightly, subject face in the upper 55% of the
  frame because captions sit at 60–72% height).
- A cast section: every recurring character with the exact helper call / colours so all agents draw them the same.
- A table `| # | t (s) | Lời | Bối cảnh / hành động | Camera (p0 → p1, target, lens) |` with rows numbered 1, 2, 3, …
  (no gaps), about $n_shots shots in total, each 1.5–3 s. Shots follow the sentence timings: cut on sentence or
  phrase boundaries, the first shot starts at 0, the last one ends at $seconds, no gaps or overlaps in time.
  Every row names concrete objects that exist in lib.py / the kits (or are simple boxes), concrete positions relative
  to ox, the action over time and real camera numbers.
- Shorts formula: shot 1 shows the strange rule or situation of sentence 1 already happening from its first frame
  (no establishing shot, no empty street, no slow fade-in, no title card); the viewer must see what is weird at
  once. Keep shot 1 at most about 2 s and make it the most striking image of the video.
- Cinematic shots: pick 2–4 special shots from the `cam.py` section of agents/KITS.md (orbit, dolly_zoom, crane,
  punch_in, rack_focus, whip, slowmo, freeze): one on shot 1 or 2 (hook) and the others on the climax / punchline.
  All other shots use plain `shot(...)`. In the Camera column write the exact call with real numbers, e.g.
  `cam.orbit('s01', f0, f1, (ox+2, 6, 2.4), 8.5, 55, 8, 2.7, 24)` or `shot(...) + cam.slowmo(f0, f1, T(12.3), T(12.7), 0.4)`.
  Slow-mo/freeze need a shot of at least ~2.5 s with a clear action moment (a jump, a fall, a hit, a reveal).
- Loop: the last shot ends on a picture that matches shot 1 (same place, framing and key object) so YouTube's
  automatic replay feels seamless. No fade to black, no empty end frame, no lingering hold after the last word.

## 2. agents/brief_common.md
Shared rules for all scene agents, adapted from agents/samples/brief_common.md: working dir $workdir, which files to
read (always agents/API.md and agents/KITS.md instead of grepping the kits), file layout of a shot file, ox/H/timing rules, camera call (plus `import cam` for the special shots marked in the table; call cam.slowmo/freeze
before lib.shake), backgrounds, faces, captions zone, the test command
`"$blender" -b --factory-startup -P build2.py -- $workdir/agents/out_<NAME> test 40 sNN,sMM`, what "done" means and
the progress note rule. Tell agents to look at agents/samples/shot_*.py as examples of finished shot files.

## 3. agents/brief_<X>.md — one per scene agent
- Split the shots into consecutive groups of 2–4 shots; one brief per group, named A, B, C, … in order.
- The FIRST line of each brief must be exactly this form (the runner parses it):
  `# Task A — build shots s01 s02 s03 (create ONLY these shots/sNN.py files)`
  listing every shot of that agent as sNN with two digits, and nothing else that looks like sNN.
- Then: "Read agents/brief_common.md first and follow it (NAME=A)." + which shotlist rows to build + anything special
  (props to build inline, tricky animation) + "Test command shot list: s01,s02,s03".
- Every shot in shotlist.md must appear in exactly one brief.

$vibe_block
Work efficiently: read the inputs above once, then write shotlist.md right away (in one go) before the briefs.
Do not explore the rest of the repository.

Do not re-read shotlist.md or the briefs after writing them and do not run a final review pass: the runner
checks the row numbering and that every row is in exactly one brief title. Write each brief title straight from
the shot groups you chose so they match the table 1:1.
Append one line to agents/progress_DIRECTOR.md after each of the 3 parts, then stop.
