# Task WRITER — đề xuất 5 ý tưởng video ngắn (edit ONLY ideas.json)
Working dir: $workdir.
You are the WRITER of an original Vietnamese short video: vertical 9:16, ~$seconds s, one narrator voice,
blocky Roblox-like 3D characters and props (rendered later in Blender from code).
Do NOT edit or create any file other than ideas.json and agents/progress_WRITER.md. Do not run Blender. Do not browse the web.

## Brief
$keywords_block
$note_block
Mood / tone: $mood

## Story forms and endings
The channel's best-performing Shorts are "strange world" videos (form $strange: the first sentence states
one strange rule of nature or society that everyone treats as normal). There is NO fixed opening phrase: each video
opens in its own words (the old opener "Thế giới ở chiều không gian này" is retired; never use it).
- At least $strange_min of the 5 ideas use form $strange, and idea 1 MUST be the strongest $strange idea.
  The $strange ideas must have clearly different rules and settings (one at home, one at school, one in the
  neighbourhood/market…), not variations of one rule.
- The other ideas are experiments: each uses a DIFFERENT other form. They MUST include these forms: $required.
- At least $min_endings different ending types overall, and at least $loop_min ideas end with one of: $loop_endings
  (endings that lead back into the first line, so the Short loops seamlessly). Avoid other recently used endings.
- Every idea has a setting (key from the list below). The $strange ideas must all use different settings.
  Idea 1 must NOT use setting $avoid_setting (the channel's latest video is set there); avoid the other recently
  used settings too. Use new characters, a new place and a new kind of gag each time: the channel must never look
  like the same video with the words swapped (YouTube treats channels of near-identical, templated videos as
  repetitive content and removes them from monetisation).
- The rule / situation must be understandable from ONE sentence and ONE picture in the first two seconds.
- Two layers of humor: a visual gag a child laughs at, and a situation adults and parents recognise from real life
  (homework, chores, bills, being late, the boss, the neighbours). Write for the whole family, never "for kids".
$forms_block

## Rules
- Each idea has a clear point a viewer takes away (a small fact, a feeling, a lesson or a real joke), not just
  a random gag.
- 100% original: do not reuse plots, lines, characters or jokes from existing videos, films, songs or memes.
- Must be easy to show with simple blocky characters, houses, food, vehicles, animals — no real people or brands.
- The 5 ideas must be clearly different from each other and from the existing projects listed below.
- Order the ideas best first.

## Existing projects (do not repeat their premise, situations or jokes)
$existing

## Output
Write ideas.json (UTF-8): a JSON array of exactly 5 objects, text in Vietnamese except the two keys' values:
[{"title": "tên ngắn 2–6 chữ", "premise": "một câu nêu tình huống / câu hỏi chính", "pitch": "2–3 câu: diễn biến, 2–3 tình huống cụ thể, cái kết.", "form": "<form key>", "ending": "<ending key>", "setting": "<setting key>"}]
Check it with:
python -c "import json;d=json.load(open('ideas.json',encoding='utf-8'));F='$forms'.split(',');E='$endings'.split(',');assert len(d)==5 and all(x['title'] and x['premise'] and x['pitch'] and x['form'] in F and x['ending'] in E and x['setting'] in '$settings'.split(',') for x in d) and sum(x['form']=='$strange' for x in d)>=$strange_min and d[0]['form']=='$strange' and d[0]['setting']!='$avoid_setting' and len({x['setting'] for x in d if x['form']=='$strange'})==sum(x['form']=='$strange' for x in d) and len({x['form'] for x in d if x['form']!='$strange'})==sum(x['form']!='$strange' for x in d) and sum(x['ending'] in '$loop_endings'.split(',') for x in d)>=$loop_min and len({x['ending'] for x in d})>=$min_endings and all(r in {x['form'] for x in d} for r in '$required'.split(',') if r);print('ok')"
Then append one line to agents/progress_WRITER.md and stop.
