# Task SOUND — music, SFX and caption keywords (edit ONLY audio/make_audio.py make_captions.py)
Working dir: $workdir.
You are the SOUND designer of an original Vietnamese short video (9:16, 30 fps, $seconds s, one narrator voice).
The script, the voice (voice.m4a), the shot list and the rendered frames are final.
You may create/edit ONLY: audio/make_audio.py, the single `KEY = ...` line of make_captions.py and
agents/progress_SOUND.md. Do not edit any other file, do not run Blender, do not browse the web, do not download
anything. Never write audio/mix.m4a or captions.ass yourself (the runner does that next).

$redo## Read first
- script.txt (one sentence per line), vieneu/starts.json (`starts[i] = [t0, t1]`, seconds, sentence i+1),
  words.json (per-word timing) and shotlist.md (what happens on screen and when).
- three/sNN.tsx (when the folder exists): the `act` lists and time constants give the exact second of every move, hit and
  fall. When they differ from shotlist.md, the shot file is right.
- agents/samples/make_audio.py: a finished make_audio.py from an older project. Use it as a model for structure and
  synthesis helpers only — compose NEW music and SFX for this story (different melody, chords and cues).

## 1. audio/make_audio.py
- Pure procedural synthesis with numpy / scipy / soundfile (no samples, no files from the internet, no other
  project's audio). It must write audio/bgm.wav and audio/sfx.wav next to itself: 44.1 kHz stereo, exactly
  LEN = $seconds s, paths built from `os.path.dirname(os.path.abspath(__file__))`.
- bgm.wav: an original light background loop that fits the mood; keep it under the voice (it is ducked later).
- sfx.wav: short cues placed on concrete moments from shotlist.md / words.json (whooshes on cuts, pops, boings,
  impacts…), timed with `T(s)` / seconds like the sample. Leave the punchline readable.
- Test it: `"$python" -u audio/make_audio.py` (from the working dir) must finish without errors in under 2 minutes
  and create both wav files with the right length. Fix and re-run until it does.

## 2. make_captions.py — KEY line only
Replace the line `KEY = set()  ...` with `KEY = {'word', ...}`: 15–30 lowercase Vietnamese syllables from
script.txt (as they appear, without punctuation) that carry the joke — key nouns, numbers, the strange rule,
the twist. These are painted red in the captions. Change nothing else in that file.

Append one line to agents/progress_SOUND.md after each part, then stop.
