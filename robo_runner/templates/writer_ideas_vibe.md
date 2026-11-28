# Task WRITER — đề xuất 5 ý tưởng chế vibe (edit ONLY ideas.json story.json)
Working dir: $workdir.
You are the WRITER of an original Vietnamese short video: vertical 9:16, ~$seconds s, one narrator voice,
blocky Roblox-like 3D characters and props (rendered later in Blender from code).
Do NOT edit or create any file other than ideas.json, story.json and agents/progress_WRITER.md.
Do not run Blender. Do not browse the web.

## Brief
$keywords_block
$vibe_block$note_block
Mood / tone: $mood

## Story form: $form (all 5 ideas)
$form_desc
- All 5 ideas use form $form, each from a clearly different angle: a different vibe marker, a different everyday
  setting or a different kind of gag (not the same joke with other props).
- The hook is the familiar situation itself: within the first sentence and the first picture the viewer must feel
  "I know this vibe" without being told what it is.
- Parody generic tropes only (the shape of a scene, its rhythm, a genre cliché), never a specific scene, character,
  line or design.
- Two layers of humor: a visual gag a child laughs at, and a situation adults and parents recognise from real life
  (homework, chores, bills, being late, the boss, the neighbours). Write for the whole family, never "for kids".
- At least $min_endings different ending types overall.

Ending types (key: description):
$endings_list

Settings (key: description):
$settings_list

## Rules
- NEVER name the source anywhere in ideas.json (title, premise, pitch): no title, character, person, trend,
  platform, brand or famous line, in any spelling or language.
- Characters, names and jokes are 100% your own; only the generic vibe is borrowed.
- Must be easy to show with simple blocky characters, houses, food, vehicles, animals — no real people or brands.
- The 5 ideas must be clearly different from each other and from the existing projects listed below.
- Order the ideas best first.

## Existing projects (do not repeat their premise, situations or jokes)
$existing

## Output
1. ideas.json (UTF-8): a JSON array of exactly 5 objects, text in Vietnamese except the keys' values:
[{"title": "tên ngắn 2–6 chữ", "premise": "một câu nêu tình huống quen thuộc", "pitch": "2–3 câu: diễn biến, 2–3 tình huống cụ thể, cái kết.", "form": "$form", "ending": "<ending key>", "setting": "<setting key>"}]
2. story.json: {"avoid": ["every name you must avoid", "..."]} (keep any other keys already in it).
Check ideas.json with:
python -c "import json;d=json.load(open('ideas.json',encoding='utf-8'));E='$endings'.split(',');S='$settings'.split(',');assert len(d)==5 and all(x['title'] and x['premise'] and x['pitch'] and x['form']=='$form' and x['ending'] in E and x['setting'] in S for x in d) and len({x['ending'] for x in d})>=$min_endings;print('ok')"
Then append one line to agents/progress_WRITER.md and stop.
