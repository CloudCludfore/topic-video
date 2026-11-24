# Task WRITER — đề xuất 5 ý tưởng video ngắn (edit ONLY ideas.json)
Working dir: $workdir.
You are the WRITER of an original Vietnamese short video: vertical 9:16, ~$seconds s, one narrator voice,
blocky Roblox-like 3D characters and props (rendered later in Blender from code).
Do NOT edit or create any file other than ideas.json and agents/progress_WRITER.md. Do not run Blender. Do not browse the web.

## Brief
$keywords_block
Mood / tone: $mood

## Rules
- Every idea is a "Nếu… thì sao?" premise: a strange world or situation with its own rule, ordinary people coping
  with it in funny, concrete ways, and a twist or punchline at the end.
- 100% original: do not reuse plots, lines, characters or jokes from existing videos, films, songs or memes.
- Must be easy to show with simple blocky characters, houses, food, vehicles, animals — no real people or brands.
- The 5 ideas must be clearly different from each other and from the existing projects listed below.

## Existing projects (do not repeat their premise)
$existing

## Output
Write ideas.json (UTF-8): a JSON array of exactly 5 objects, all text in Vietnamese:
[{"title": "tên ngắn 2–6 chữ", "premise": "Nếu ... thì sao?", "pitch": "2–3 câu: luật của thế giới, 2–3 tình huống hài, cú twist cuối."}]
Check it with:
python -c "import json;d=json.load(open('ideas.json',encoding='utf-8'));assert len(d)==5 and all(x['title'] and x['premise'] and x['pitch'] for x in d);print('ok')"
Then append one line to agents/progress_WRITER.md and stop.
