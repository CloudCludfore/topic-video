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
The channel must NOT feel like one template repeated. Each of the 5 ideas uses a DIFFERENT story form, and the
ideas MUST use at least $min_endings different ending types. The ideas MUST include these forms: $required.
neu_thi_sao (a strange world whose script opens with "Thế giới ở chiều không gian này,") is the channel's signature
and is in every set of 5; the others are the forms the channel has not used for the longest time. Avoid the
recently used forms and endings when you can.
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
[{"title": "tên ngắn 2–6 chữ", "premise": "một câu nêu tình huống / câu hỏi chính", "pitch": "2–3 câu: diễn biến, 2–3 tình huống cụ thể, cái kết.", "form": "<form key>", "ending": "<ending key>"}]
Check it with:
python -c "import json;d=json.load(open('ideas.json',encoding='utf-8'));F='$forms'.split(',');E='$endings'.split(',');assert len(d)==5 and all(x['title'] and x['premise'] and x['pitch'] and x['form'] in F and x['ending'] in E for x in d) and len({x['form'] for x in d})==5 and len({x['ending'] for x in d})>=$min_endings and all(r in {x['form'] for x in d} for r in '$required'.split(',') if r);print('ok')"
Then append one line to agents/progress_WRITER.md and stop.
