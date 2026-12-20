# Task WRITER — đề xuất 5 ý tưởng tập dài đối thoại (edit ONLY ideas.json)
Working dir: $workdir.
You are the WRITER of an original Vietnamese **long-form 16:9 animated comedy episode** (~$seconds s, 3–5 minutes)
featuring **back-and-forth dialogue (~80% character dialogue + ~20% brief narrator)** and blocky Roblox-like 3D
characters (rendered in Three.js or Blender).
Do NOT edit or create any file other than ideas.json and agents/progress_WRITER.md. Do not run Blender. Do not browse the web.

## Brief
$keywords_block
$note_block
Mood / tone: $mood

## Creative Direction — Moral & Life Values through Humor (NOT "strange world")
- This is NOT a Shorts "Thế giới ở chiều không gian này" strange-world video. Do **NOT** use `neu_thi_sao`,
  do **NOT** invent absurd sci-fi/fantasy world rules, and do **NOT** design Shorts loop endings.
- Every idea must be a **grounded, relatable everyday story** (family dinner, homework, school, chores, neighbours,
  pocket money, keeping promises, market, friends, smartphones, pets…) where 2–4 characters have lively, funny
  back-and-forth banter and conflict.
- **Core goal — genuine life & moral value**: each idea carries ONE clear, memorable value (honesty, keeping
  promises, gratitude, empathy, owning mistakes, fairness, patience, kindness, respecting elders/children,
  resisting shortcuts/showing off, family love…).
- **SHOW, NEVER PREACH**: the lesson must emerge naturally through a funny shortcut, white lie, pride or
  misunderstanding that escalates comically across 3 acts until a warm or witty payoff — NEVER a lecture,
  textbook moralizing, or "Qua câu chuyện này chúng ta rút ra bài học…".
- **Two layers of humor**: visual physical comedy kids laugh at + sharp, relatable real-life banter adults and
  parents recognise immediately. Write for the whole family, never baby talk.
- Each idea must have enough story depth for 3–5 minutes (3 acts: setup / temptation → 2–3 escalating comic
  complications with banter → funny & heartwarming resolution).

## Story forms, endings and settings
- Use ONLY grounded forms from `$forms` (prefer `tinh_huong` for sitcom/moral-comedy episodes, mixed with other
  forms such as `hanh_trinh`, `thu_thach`, `so_sanh`, `nhat_ky`, `phong_van`, `giai_thich`, `dem_nguoc`).
- Across the 5 ideas:
  * Use at least **2 different forms** (and never use `neu_thi_sao` or `che_vibe`).
  * Use at least **$min_endings different ending types** (prefer `am_ap`, `hai_huoc`, `dao_luat`, `lo_nguoi_ke`, `ket_mo`).
  * Idea 1 must NOT use setting `$avoid_setting` (the channel's latest video was set there). Use varied settings
    across the 5 ideas (unless a Series section above restricts places to that series's fixed places).
$forms_block

## Rules
- 100% original: do not reuse plots, lines, characters or jokes from existing videos, films, songs or memes.
- Must be easy to stage with blocky 3D characters, rooms, yards, food, everyday props — no real people or brands.
- The 5 ideas must be clearly different from each other (different moral values, different comic conflicts) and
  from the existing projects listed below.
- Order the ideas best first.

## Existing projects (do not repeat their premise, situations or jokes)
$existing

## Output
Write ideas.json (UTF-8): a JSON array of exactly 5 objects, text in Vietnamese except the enum keys:
[{"title": "tên ngắn 2–7 chữ", "premise": "1 câu nêu mâu thuẫn / cám dỗ đời thường và các nhân vật đối đáp", "pitch": "2–4 câu: diễn biến đối thoại leo thang qua 3 hồi, cú chốt hài và giá trị sống tự bật ra (không giảng đạo).", "form": "<form key>", "ending": "<ending key>", "setting": "<setting key>"}]
Check it with:
python -c "import json;d=json.load(open('ideas.json',encoding='utf-8'));F='$forms'.split(',');E='$endings'.split(',');S='$settings'.split(',');assert len(d)==5 and all(x['title'] and x['premise'] and x['pitch'] and x['form'] in F and x['ending'] in E and x['setting'] in S for x in d) and len({x['form'] for x in d})>=2 and len({x['ending'] for x in d})>=$min_endings and d[0]['setting']!='$avoid_setting';print('ok')"
Then append one line to agents/progress_WRITER.md and stop.
