"""Dựng video bằng Remotion: Python ghi props.json, rồi gọi `remotion render`."""

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .broll import Beat
from .config import REMOTION_DIR
from .tts import Cue

TMP_ROOT = Path(os.getenv("RENDER_TMP") or REMOTION_DIR.parent / ".tmp")


@dataclass
class RemotionScene:
    heading: str
    image: Path | None
    audio: Path
    duration: float
    cues: list[Cue]  # thời gian tương đối với đầu cảnh
    keywords: list[str] | None = None
    diagram: dict | None = None
    stat: str | None = None
    caption_joke: str | None = None
    broll: list[Beat] | None = None  # chỉ gồm beat đã tải được clip
    keyword_emojis: list[str] | None = None
    style: str | None = None  # template "mix": style riêng của cảnh


PROPS_FILE = "props.json"

TEMPLATE_COMPOSITIONS = {
    "classic": "ClassicVideo",
    "gradient": "GradientVideo",
    "flow": "FlowVideo",
    "meme": "MemeVideo",
    "hud": "HudVideo",
    "bauhaus": "BauhausVideo",
    "aurora": "AuroraVideo",
    "flat": "FlatVectorVideo",
    "lineart": "LineArtVideo",
    "isometric": "IsometricVideo",
    "render3d": "Render3dVideo",
    "celboil": "CelBoilVideo",
    "collage": "CollageVideo",
    "liquid": "LiquidVideo",
    "morph": "MorphVideo",
    "hanazi": "HanaziVideo",
    "paperclip": "PaperclipVideo",
    "pixel": "PixelVideo",
    "mix": "MixVideo",
}


def _cue_json(c: Cue) -> dict:
    return {"start": c.start, "end": c.end,
            "words": [{"text": w.text, "start": w.start, "end": w.end} for w in c.words]}


def render_with_remotion(title: str, scenes: list[RemotionScene], out: Path,
                         template: str = "classic", music: str | None = None,
                         music_volume: float = 0.18, sfx: dict[str, str] | None = None,
                         theme: str | None = None) -> None:
    work = out.parent
    props = {
        "title": title,
        "scenes": [{
            "heading": s.heading,
            # Ảnh/audio nằm trong thư mục job, được dùng làm public dir của Remotion
            "image": s.image.name if s.image else None,
            "audio": s.audio.name,
            "duration": s.duration,
            "cues": [_cue_json(c) for c in s.cues],
            "keywords": s.keywords,
            "diagram": s.diagram,
            "stat": s.stat,
            "captionJoke": s.caption_joke,
            "broll": [{"start": b.start, "end": b.end, "video": b.video.name,
                       "videoDuration": b.video_duration or 0} for b in s.broll] if s.broll else None,
            "keywordEmojis": s.keyword_emojis,
            "style": s.style,
        } for s in scenes],
        "theme": theme,
        # Tên file trong thư mục job; null thì Remotion bỏ qua
        "music": music,
        "musicVolume": music_volume,
        "sfx": sfx,
    }
    props_file = work / PROPS_FILE
    props_file.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    render_props(props_file, out, template)


def render_props(props_file: Path, out: Path, template: str = "classic") -> None:
    """Render từ props.json có sẵn; dùng cả khi sửa một cảnh rồi dựng lại mà không chạy lại pipeline."""
    work = out.parent
    if not (REMOTION_DIR / "node_modules").exists():
        raise RuntimeError("Chưa cài Remotion: chạy `npm install` trong thư mục remotion/.")
    npx = shutil.which("npx")
    if npx is None:
        raise RuntimeError("Không tìm thấy npx. Cài Node.js để dùng chế độ Remotion.")
    composition = TEMPLATE_COMPOSITIONS.get(template, "ClassicVideo")
    # TEMP riêng trên cùng ổ với repo: bundle webpack + profile Chrome của Remotion nằm ở đây, xoá sau mỗi lần render
    # (Remotion bị kill giữa chừng thì không tự dọn, để trong %TEMP% ổ C sẽ đầy dần)
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="render-", dir=TMP_ROOT)
    env = {**os.environ, "TEMP": tmp, "TMP": tmp, "TMPDIR": tmp}
    try:
        proc = subprocess.run(
            [npx, "remotion", "render", "src/index.ts", composition, str(out.resolve()),
             f"--props={props_file.resolve()}", f"--public-dir={work.resolve()}",
             "--codec=h264", "--log=error"],
            cwd=REMOTION_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if proc.returncode != 0 or not out.exists():
        detail = (proc.stderr or proc.stdout).strip()[-1500:]
        raise RuntimeError(f"Remotion lỗi: {detail}")
