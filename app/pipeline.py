"""Chuỗi xử lý: chủ đề -> kịch bản -> giọng đọc + ảnh -> video có phụ đề."""

import asyncio
import json
from pathlib import Path
from typing import Callable

from .audio_assets import ensure_sfx, pick_music, stage_into
from .broll import Beat, fetch_broll, plan_beats
from .config import (
    DEFAULT_TEMPLATE, F5_VOICE_ID, FOOTAGE_ENABLED, INTRO_SEC, MUSIC_VOLUME, PEXELS_API_KEY, REMOTION_H, REMOTION_W, RENDERER,
    SCENE_PADDING_SEC, TTS_VOICE, VIDEO_H, VIDEO_W,
)
from .footage import FootageFinder
from .images import MEME_STYLE_SUFFIX, fetch_image, placeholder_image
from .remotion_render import RemotionScene, render_with_remotion
from .render import (
    audio_duration, concat_and_burn, normalize_loudness, render_scene, write_ass, write_srt,
)
from .music_gen import generate_music, music_gen_available
from .normalize import display_words, prepare
from .script_gen import VideoScript, generate_script
from .tts import Cue, Word, synthesize, words_to_cues
from .tts_f5 import synthesize_all

ProgressFn = Callable[[float, str], None]

# Template Remotion không hiển thị ảnh minh họa
NO_IMAGE_TEMPLATES = {"gradient", "flow"}
# Template Remotion chèn b-roll Pexels theo từng câu
BROLL_TEMPLATES = {"classic", "meme"}


def _shift(c: Cue, offset: float) -> Cue:
    return Cue(c.text, c.start + offset, c.end + offset,
               [Word(w.text, w.start + offset, w.end + offset) for w in c.words])


def _clean_tag(tag: str) -> str:
    tag = "".join(tag.split()).lstrip("#")
    return f"#{tag}" if tag else ""


def write_hashtags(script: VideoScript, path: Path) -> None:
    """Caption + hashtag cho từng nền tảng; Instagram giới hạn 5 hashtag mỗi Reel."""
    h = script.hashtags
    if h is None:
        return

    def tags(items: list[str], limit: int, extra: list[str] = ()) -> str:
        out: list[str] = []
        for t in [*items, *extra]:
            t = _clean_tag(t)
            if t and t.lower() not in (o.lower() for o in out):
                out.append(t)
        return " ".join(out[:limit])

    blocks = [
        ("TikTok", tags(h.tiktok, 5)),
        ("YouTube Shorts", tags(h.youtube, 5, ["#Shorts"])),
        ("Instagram Reels", tags(h.instagram, 5)),
    ]
    sections = [f"[{name}]\n{h.caption}\n{t}" for name, t in blocks]
    path.write_text(f"{script.title}\n\n" + "\n\n".join(sections) + "\n", encoding="utf-8")


async def run_pipeline(topic: str, work_dir: Path, num_scenes: int = 6,
                       voice: str = TTS_VOICE, progress: ProgressFn = lambda p, m: None,
                       script: VideoScript | None = None, renderer: str = RENDERER,
                       template: str = DEFAULT_TEMPLATE) -> Path:
    if renderer not in ("ffmpeg", "remotion"):
        raise ValueError(f"Renderer không hợp lệ: {renderer}")
    # FFmpeg/ASS không làm được animation theo template; chỉ Remotion mới áp dụng template.
    if renderer != "remotion":
        template = "classic"
    work_dir.mkdir(parents=True, exist_ok=True)

    if script is None:
        progress(0.05, "Đang viết kịch bản với Claude...")
        script = await asyncio.to_thread(generate_script, topic, num_scenes, template)
    (work_dir / "script.json").write_text(
        json.dumps(script.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    write_hashtags(script, work_dir / "hashtags.txt")

    # Chuẩn hóa lời đọc (số, số La Mã, tên tiếng Anh); phụ đề vẫn hiện nguyên văn narration
    lexicon = {p.written: p.spoken for p in script.pronunciations or [] if p.written and p.spoken}
    preps = [prepare(s.narration, lexicon) for s in script.scenes]
    (work_dir / "spoken.txt").write_text("\n".join(p.text for p in preps), encoding="utf-8")

    # Cắt cảnh thật từ YouTube khi chủ đề là một game/phim cụ thể
    finder = None
    if FOOTAGE_ENABLED and renderer == "remotion" and template in BROLL_TEMPLATES and script.footage_subject:
        finder = FootageFinder(script.footage_subject)

    # Remotion render lâu hơn nên dành nhiều phần thanh tiến độ hơn cho bước cuối
    span = 0.75 if renderer == "ffmpeg" else 0.55
    n = len(script.scenes)
    all_cues: list[Cue] = []
    clips: list[Path] = []
    remotion_scenes: list[RemotionScene] = []
    # Bản Remotion có intro trước cảnh đầu nên phụ đề .srt phải lùi lại tương ứng
    offset = INTRO_SEC if renderer == "remotion" else 0.0
    # Remotion dựng khung dọc cho Shorts/Reels, FFmpeg giữ khung ngang như cũ
    size = (REMOTION_W, REMOTION_H) if renderer == "remotion" else (VIDEO_W, VIDEO_H)
    used_broll: set[int] = set()  # id clip Pexels đã dùng, tránh lặp clip trong cùng video

    # F5-TTS nạp model mất vài chục giây nên đọc hết các cảnh trong một lần gọi worker
    f5_words: list[list[Word]] | None = None
    if voice == F5_VOICE_ID:
        progress(0.1, "Đang tạo giọng đọc bằng F5-TTS (GPU)...")
        f5_outs = [work_dir / f"scene_{i:02d}.wav" for i in range(n)]
        f5_words = await asyncio.to_thread(
            synthesize_all, [p.text for p in preps], f5_outs, work_dir)

    for i, scene in enumerate(script.scenes):
        base = 0.15 + span * i / n
        step = span / n

        if f5_words is not None:
            audio, heard = work_dir / f"scene_{i:02d}.wav", f5_words[i]
        else:
            progress(base, f"Cảnh {i + 1}/{n}: tạo giọng đọc")
            audio = work_dir / f"scene_{i:02d}.mp3"
            heard = await synthesize(preps[i].text, voice, audio)

        speech = audio_duration(audio)
        duration = speech + SCENE_PADDING_SEC
        words = display_words(preps[i], heard, speech)
        cues = words_to_cues(words, scene.narration)

        # B-roll Pexels: mỗi câu một clip; beat nào không tìm được clip sẽ hiện ảnh AI thay thế
        beats: list[Beat] = []
        if finder and scene.footage_queries:
            progress(base + step * 0.2, f"Cảnh {i + 1}/{n}: cắt cảnh {script.footage_subject}")
            beats = plan_beats(cues, scene.footage_queries, duration)
            for j, beat in enumerate(beats):
                clip = work_dir / f"footage_{i:02d}_{j:02d}.mp4"
                beat.video_duration = await asyncio.to_thread(
                    finder.fetch, beat.query, clip, beat.end - beat.start, size)
                beat.video = clip if beat.video_duration is not None else None
            if not any(b.video for b in beats):
                beats = []  # không cắt được đoạn nào thì thử b-roll Pexels bên dưới
        if (not beats and renderer == "remotion" and template in BROLL_TEMPLATES and PEXELS_API_KEY
                and scene.broll_queries):
            progress(base + step * 0.2, f"Cảnh {i + 1}/{n}: tìm video b-roll")
            beats = plan_beats(cues, scene.broll_queries, duration)
            for j, beat in enumerate(beats):
                clip = work_dir / f"broll_{i:02d}_{j:02d}.mp4"
                beat.video_duration = await asyncio.to_thread(
                    fetch_broll, beat.query, clip, beat.end - beat.start, used_broll, size)
                beat.video = clip if beat.video_duration is not None else None

        # Template gradient/flow không dùng ảnh minh họa; cảnh đã phủ kín b-roll cũng không cần ảnh
        image = work_dir / f"scene_{i:02d}.jpg"
        uses_image = template not in NO_IMAGE_TEMPLATES and not (beats and all(b.video for b in beats))
        if uses_image:
            progress(base + step * 0.4, f"Cảnh {i + 1}/{n}: tạo ảnh minh họa")
            style = MEME_STYLE_SUFFIX if template == "meme" else None
            ok = await asyncio.to_thread(fetch_image, scene.image_prompt, image, 1000 + i, 2, style, size)
            if not ok:
                placeholder_image(scene.heading, image, i, size)
        if renderer == "ffmpeg":
            progress(base + step * 0.6, f"Cảnh {i + 1}/{n}: dựng clip")
            clip = work_dir / f"scene_{i:02d}.mp4"
            await asyncio.to_thread(render_scene, image, audio, duration, clip, i)
            clips.append(clip)
        else:
            remotion_scenes.append(RemotionScene(
                scene.heading, image if uses_image else None, audio, duration, cues,
                keywords=scene.keywords, stat=scene.stat,
                diagram=scene.diagram.model_dump(by_alias=True) if scene.diagram else None,
                caption_joke=scene.caption_joke,
                broll=[b for b in beats if b.video] or None,
                keyword_emojis=scene.keyword_emojis,
            ))

        all_cues.extend(_shift(c, offset) for c in cues)
        offset += duration

    write_srt(all_cues, work_dir / "subtitles.srt")
    final = work_dir / "video.mp4"
    if renderer == "ffmpeg":
        progress(0.92, "Ghép video và gắn phụ đề...")
        ass = work_dir / "subtitles.ass"
        write_ass(all_cues, ass)
        await asyncio.to_thread(concat_and_burn, clips, ass, final)
    else:
        # Nhạc AI tạo mới theo không khí chủ đề; lỗi thì lấy nhạc có sẵn theo mood
        track = None
        if script.music_prompt and music_gen_available():
            progress(0.7, "Đang tạo nhạc nền bằng AI (GPU)...")
            track, err = await asyncio.to_thread(generate_music, script.music_prompt, work_dir)
            if err:
                progress(0.71, f"Không tạo được nhạc AI, dùng nhạc có sẵn: {err[-200:]}")
        track = track or pick_music(work_dir.name, script.music_mood)
        progress(0.72, "Đang render video bằng Remotion (có thể mất vài phút)...")
        music = stage_into(work_dir, track, "music") if track else None
        sfx = {k: stage_into(work_dir, p, f"sfx_{k}") for k, p in ensure_sfx().items()}
        await asyncio.to_thread(render_with_remotion, script.title, remotion_scenes, final,
                                template, music, MUSIC_VOLUME, sfx or None, script.theme)
        progress(0.97, "Chuẩn hóa âm lượng...")
        await asyncio.to_thread(normalize_loudness, final)

    progress(1.0, "Hoàn tất")
    return final
