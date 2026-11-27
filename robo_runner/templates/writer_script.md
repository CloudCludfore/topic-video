# Task WRITER — viết kịch bản lời kể (edit ONLY script.txt vieneu/script.txt story.json)
Working dir: $workdir.
You are the WRITER of an original Vietnamese short video: vertical 9:16, one narrator voice (TTS),
blocky Roblox-like 3D characters and props (rendered later in Blender from code).
Do NOT edit or create any file other than script.txt, vieneu/script.txt, story.json and agents/progress_WRITER.md.
Do not run Blender. Do not browse the web.

## Idea (chosen by the user, also in idea.md)
$idea

$note_block
Mood / tone: $mood
Target length: about $seconds s spoken, i.e. about $words words in total (the narrator reads ~4.5 words/s incl. pauses).

## Story form and ending
$story_block
Follow the form's structure (not the old "Nếu… thì sao?" template unless that IS the form) and end with the
chosen ending type.

## Shorts formula (this channel)
- HOOK: the first sentence states the strange rule or the surprising situation at once, in at most about 14 words,
  with no lead-in, greeting, name introduction or "hôm nay". The viewer must understand what is weird by second two.
  For the neu_thi_sao form: "Thế giới ở chiều không gian này," followed directly by the rule, in the same sentence.
- Every sentence after that either escalates the rule or shows a new consequence of it. No recap, no moral speech.
- Two layers of humor: a visual gag a child laughs at (something big, silly or messy to look at) AND a line an
  adult or parent recognises from real life (homework, bills, being late, chores, the boss, the neighbours).
  Settings: everyday family, school and neighbourhood life. Write for the whole family, never "for kids":
  do not address the viewer as "các bé"/"bé ơi" and avoid baby talk.
- LOOP: the last sentence must lead straight back into the first one, so a viewer watching on loop does not notice
  the seam (e.g. it ends on the same object, place or rule the first sentence starts with, or asks the question the
  first sentence answers). Prefer this even when the chosen ending is not vong_lap or ket_mo.
- Do not end with a call to like/subscribe/comment; the publisher handles that.

$feedback## Rules
- Vietnamese, natural spoken storytelling, one narrator.
- Exactly one sentence per line. Every line ends with . or ! or ? and has no other . ! ? inside it.
- Short sentences: about 6–16 words each (1.5–3 s when read). About $lines lines.
- Stay close to $seconds s: shorter is better than longer, and never over 60 s.
- Write numbers as words (mười hai, not 12). No emoji, quotes, brackets, hashtags, lists or stage directions.
- 100% original: no lines, plots, characters or jokes taken from existing videos, films, songs or memes.
  Do not reuse sentences, situations or punchlines from the channel's earlier scripts either.
- Facts presented as real must be true.
- Every sentence must be easy to show in 1–2 shots of blocky characters, houses, food, vehicles or animals.

## Output
- script.txt: the script.
- vieneu/script.txt: the same lines, same number of sentences. Keep the text identical unless a word must be
  respelled so the TTS reads it correctly.
- Check with: python "$checker" script.txt vieneu/script.txt
  It must print OK. Fix and re-check until it does.
Then append one line to agents/progress_WRITER.md and stop.
