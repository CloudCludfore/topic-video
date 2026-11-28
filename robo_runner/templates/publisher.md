# Task PUBLISHER — YouTube Shorts title/description/tags draft (edit ONLY publish_draft.json)
Working dir: $workdir.
Write the upload text for an original Vietnamese YouTube Short (blocky Roblox-like 3D animation, one narrator).
You may create/edit ONLY publish_draft.json and agents/progress_PUBLISHER.md. Do not run anything, do not browse
the web, do not edit any other file.

Read idea.md and script.txt (the narration, one sentence per line).

Write publish_draft.json (UTF-8) as a single JSON object:
{"title": "...", "alts": ["...", "..."], "description": "...", "tags": ["...", "..."], "pinned_comment": "...", "playlist": ""}
- title: Vietnamese, at most $title_max characters, a curiosity hook about the strange rule of the story; may end
  with one emoji; no hashtags; do not spoil the twist.
- alts: 3 other title options, same rules.
- Titles of the channel's latest videos are listed below. Do not reuse their wording, opening words, emoji or
  sentence pattern (e.g. if they start with "Thị trấn nơi…", start differently); each upload must look and read
  like its own video, never a template (YouTube treats templated, repetitive uploads as inauthentic content).
  Vary the description and the closing question the same way; no fixed sign-off line.
$previous_titles
- description: 2–4 short Vietnamese lines: what happens (without the twist), a question inviting comments, then a
  line of 3–5 hashtags including #shorts.
- pinned_comment: one short Vietnamese question (≤ 200 characters) for the channel to pin under the video,
  different from the question in the description; no hashtags, no links.
- playlist: leave "" unless told otherwise below.
- tags: 10–20 search tags, lowercase, without "#", mixing Vietnamese (with and without diacritics) and English.
- Everything original; do not name real brands, games, creators or other videos.
$vibe_block- Audience: a general, whole-family audience, NOT made for kids. Never use kid-directed words in the title,
  description, hashtags or tags: "cho bé", "bé yêu", "các bé", "thiếu nhi", "trẻ em", "mầm non", "nursery",
  "for kids", "kids", "children", "baby", "cartoon for kids", "nhạc thiếu nhi". Do not address the viewer as a child.
  Prefer tags about the story, the setting (gia đình, trường học, xóm…) and the strange rule.
$feedback
Check the file is valid JSON (`python -c "import json;json.load(open('publish_draft.json',encoding='utf-8'))"`),
append one line to agents/progress_PUBLISHER.md, then stop.
