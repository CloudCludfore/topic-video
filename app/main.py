"""Web UI + API: tạo job, theo dõi tiến độ, tải video."""

import asyncio
import json
import re
import threading
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

import shutil

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import (DEFAULT_TEMPLATE, OUTPUT_DIR, RENDERER, SHORT_MAX_IMAGES, SHORT_MAX_SEC, SHORT_METADATA,
                     SHORT_MAX_UPLOAD_MB, VOICES)
from .render import audio_duration
from .short import (ShortError, SubtitleMode, copy_upload, cues_from_json, draft_cues, is_short, parse_durations,
                    plan_durations, prepare_short, render_short, short_info, short_stage, write_short_meta)
from .short_meta import MetaError
from .transcribe import parse_keywords, whisper_available
from .tts_vieneu import PREFIX as VIENEU_PREFIX, is_vieneu, vieneu_voices
from .pipeline import run_pipeline
from .scene_edit import EditError, drop_beat, load_edit, replace_beat, replace_image, rerender
from .news import latest_news
from .robo import router as robo_router
from .script_gen import MIX_STYLE_IDS, STYLE_IDS, TEMPLATE_IDS, VideoScript, generate_script
from .thumbnail import ThumbMode, render_thumbnail

# Tên hiển thị trên UI cho từng template (chỉ áp dụng khi dựng bằng Remotion)
TEMPLATES = {
    "classic": "Cổ điển (ảnh minh họa + Ken Burns) · hiện clip game/phim",
    "gradient": "Gradient động + từ khóa (không cần ảnh)",
    "flow": "Sơ đồ luồng (giải thích quy trình)",
    "meme": "Meme hài hước · hiện clip game/phim",
    "hud": "HUD viễn tưởng (radar, khóa mục tiêu, không cần ảnh)",
    "bauhaus": "Bauhaus (poster hình học đỏ/vàng/xanh, không cần ảnh)",
    "aurora": "Aurora glass (cực quang, thẻ kính mờ, êm dịu, không cần ảnh)",
    "flat": "Flat vector (hình phẳng màu tươi, không cần ảnh)",
    "lineart": "Line art (nét vẽ tự hiện, tối giản, không cần ảnh)",
    "isometric": "Isometric (khối 3D góc nghiêng, không cần ảnh)",
    "render3d": "Render 3D (khối bóng sáng, không cần ảnh)",
    "celboil": "Cel boil (hoạt hình nét rung tay, không cần ảnh)",
    "collage": "Collage (giấy kraft, ảnh cắt dán, chuyển động giật) · hiện ảnh/clip game/phim",
    "liquid": "Liquid (chất lỏng uốn lượn, không cần ảnh)",
    "morph": "Morph (hình biến hình theo nhịp, không cần ảnh)",
    "hanazi": "Hanazi (phụ đề show tạp kỹ, ảnh nền) · hiện ảnh/clip game/phim",
    "paperclip": "Paperclip (explainer báo chí, ảnh sticker, biểu đồ) · hiện ảnh/clip game/phim",
    "pixel": "Pixel (game 8-bit, hộp thoại RPG, không cần ảnh)",
    "mix": "Mix nhiều style (mỗi cảnh một style, tự chọn hoặc chọn danh sách; cảnh game/phim ưu tiên style hiện clip)",
}

# Phong cách nội dung kịch bản, áp dụng cho mọi renderer
STYLES = {
    "default": "Kiến thức chung",
    "game": "Game (hook, listicle, câu hỏi cuối video)",
}

app = FastAPI(title="Topic Video")
app.include_router(robo_router)
STATIC_DIR = Path(__file__).parent / "static"


@dataclass
class Job:
    id: str
    topic: str
    status: str = "queued"  # queued | running | done | error
    progress: float = 0.0
    message: str = "Đang chờ..."
    error: str | None = None
    title: str | None = None
    log: list[str] = field(default_factory=list)
    # Kịch bản trả về cho UI khi job chỉ sinh storyboard
    script: dict | None = None
    thumb_variant: int = 0  # số lần đã tạo lại thumbnail, để mỗi lần ra kết quả khác
    short: bool = False  # Short từ audio + ảnh: không có kịch bản, thumbnail AI
    notice: str | None = None  # cảnh báo không làm hỏng job (vd không viết được tiêu đề/hashtag)


JOBS: dict[str, Job] = {}
# Chỉ chạy 1 job một lúc để tránh bị giới hạn tốc độ TTS/ảnh
JOB_LOCK = threading.Lock()


class NewsPick(BaseModel):
    """Tin người dùng chọn ở UI; giới hạn độ dài vì toàn bộ được chèn vào prompt."""
    source: str = Field(default="", max_length=60)
    title: str = Field(min_length=1, max_length=300)
    summary: str = Field(default="", max_length=600)
    link: str = Field(pattern=r"^https?://", max_length=500)
    published: str = Field(default="", max_length=40)


class CreateJob(BaseModel):
    topic: str = Field(min_length=3, max_length=300)
    num_scenes: int = Field(default=6, ge=3, le=12)
    voice: str = "vi-VN-HoaiMyNeural"
    renderer: Literal["ffmpeg", "remotion"] = RENDERER  # type: ignore[assignment]
    template: str = DEFAULT_TEMPLATE
    style: str = "default"
    # Template "mix": danh sách style cho các cảnh; rỗng = tự mix
    templates: list[str] = Field(default_factory=list, max_length=len(MIX_STYLE_IDS))
    news: list[NewsPick] = Field(default_factory=list, max_length=10)
    # Kịch bản từ storyboard (đã sửa hoặc giữ nguyên); có thì bỏ qua bước viết kịch bản
    script: dict | None = None


class RegenThumbnail(BaseModel):
    mode: Literal["ai", "frame"] = "ai"


# Mỗi job chỉ tạo lại thumbnail một lần một lúc (bấm liên tục sẽ bị từ chối)
THUMB_LOCKS: dict[str, threading.Lock] = {}


class ReplaceBeat(BaseModel):
    query: str | None = Field(default=None, max_length=200)


class ReplaceImage(BaseModel):
    prompt: str | None = Field(default=None, max_length=1000)


# Sửa cảnh ghi đè file trong thư mục job: mỗi job chỉ một thao tác sửa một lúc
EDIT_LOCKS: dict[str, threading.Lock] = {}


class CreateStoryboard(BaseModel):
    topic: str = Field(min_length=3, max_length=300)
    num_scenes: int = Field(default=6, ge=3, le=12)
    template: str = DEFAULT_TEMPLATE
    style: str = "default"
    # Template "mix": danh sách style cho các cảnh; rỗng = tự mix
    templates: list[str] = Field(default_factory=list, max_length=len(MIX_STYLE_IDS))
    news: list[NewsPick] = Field(default_factory=list, max_length=10)


def _parse_script(data: dict) -> VideoScript:
    try:
        script = VideoScript.model_validate(data)
    except ValueError as e:
        raise HTTPException(400, f"Storyboard không hợp lệ: {e}")
    script.title = script.title.strip()
    if not script.title:
        raise HTTPException(400, "Tiêu đề video không được để trống")
    if not script.scenes:
        raise HTTPException(400, "Storyboard phải có ít nhất 1 cảnh")
    for i, scene in enumerate(script.scenes, 1):
        scene.heading, scene.narration = scene.heading.strip(), scene.narration.strip()
        if not scene.narration:
            raise HTTPException(400, f"Cảnh {i}: lời thuyết minh không được để trống")
    return script


def _storyboard_worker(job: Job, req: CreateStoryboard) -> None:
    # Không giữ JOB_LOCK: chỉ gọi Claude, có thể chạy song song với job đang dựng video
    job.status, job.progress, job.message = "running", 0.1, "Đang viết kịch bản với Claude..."
    try:
        script = generate_script(req.topic, req.num_scenes, req.template, req.style,
                                 lambda msg: setattr(job, "message", msg),
                                 [n.model_dump() for n in req.news], req.templates)
        job.script = script.model_dump(by_alias=True)
        job.title = script.title
        job.status, job.progress, job.message = "done", 1.0, "Kịch bản đã sẵn sàng"
    except Exception as e:
        job.status, job.error = "error", str(e)
        job.message = "Có lỗi xảy ra"


def _worker(job: Job, req: CreateJob, script: VideoScript | None = None) -> None:
    def progress(p: float, msg: str) -> None:
        job.progress, job.message = p, msg
        job.log.append(msg)

    with JOB_LOCK:
        job.status = "running"
        try:
            asyncio.run(run_pipeline(req.topic, OUTPUT_DIR / job.id, req.num_scenes,
                                     req.voice, progress, renderer=req.renderer,
                                     template=req.template, style=req.style, script=script,
                                     news=[n.model_dump() for n in req.news], templates=req.templates))
            job.title = _read_title(OUTPUT_DIR / job.id)
            job.status = "done"
        except Exception as e:  # báo lỗi về UI thay vì làm chết thread
            job.status, job.error = "error", str(e)
            job.message = "Có lỗi xảy ra"


def _check_template(template: str, styles: list[str]) -> None:
    if template not in TEMPLATE_IDS:
        raise HTTPException(400, "Template không hợp lệ")
    if any(t not in MIX_STYLE_IDS for t in styles):
        raise HTTPException(400, "Style trong danh sách mix không hợp lệ")


@app.get("/api/voices")
def voices():
    # Giọng VieNeu đứng trước (chỉ hiện khi container đang chạy), sau đó là Edge TTS
    vn = sorted(vieneu_voices(), key=lambda v: (v != "giong-cua-toi", v))
    out = {VIENEU_PREFIX + v: ("Giọng của tôi" if v == "giong-cua-toi" else v) + " (VieNeu)" for v in vn}
    return {**out, **{k: f"{v} (Edge)" for k, v in VOICES.items()}}


@app.get("/api/templates")
def templates():
    return TEMPLATES


@app.get("/api/styles")
def styles():
    return STYLES


@app.get("/api/news")
def news(refresh: bool = False):
    """Tin game mới nhất từ các feed RSS để người dùng chọn đưa vào video."""
    return latest_news(refresh)


@app.get("/api/config")
def config():
    return {"renderer": RENDERER, "template": DEFAULT_TEMPLATE}


@app.post("/api/jobs")
def create_job(req: CreateJob):
    if req.voice not in VOICES and not (is_vieneu(req.voice)
                                        and req.voice[len(VIENEU_PREFIX):] in vieneu_voices()):
        raise HTTPException(400, "Giọng đọc không hợp lệ")
    _check_template(req.template, req.templates)
    if req.style not in STYLE_IDS:
        raise HTTPException(400, "Phong cách nội dung không hợp lệ")
    script = _parse_script(req.script) if req.script is not None else None
    job = Job(id=uuid.uuid4().hex[:12], topic=req.topic.strip())
    JOBS[job.id] = job
    threading.Thread(target=_worker, args=(job, req, script), daemon=True).start()
    return {"id": job.id}


AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".aac", ".ogg"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def _ext(f: UploadFile, allowed: set[str], what: str) -> str:
    ext = Path(f.filename or "").suffix.lower()
    if ext not in allowed:
        raise HTTPException(400, f"{what} phải là {', '.join(sorted(allowed))} (nhận được {f.filename!r})")
    return ext


def _job_progress(job: Job):
    def progress(p: float, msg: str) -> None:
        job.progress, job.message = p, msg
        job.log.append(msg)
    return progress


def _finish_short(job: Job, work_dir: Path, cues) -> None:
    """Dựng video từ phụ đề (đã duyệt); gọi khi đang giữ JOB_LOCK."""
    render_short(work_dir, cues, _job_progress(job))
    err = short_info(work_dir).get("metadata_error")
    job.notice = f"Video đã xong nhưng chưa viết được tiêu đề, mô tả, hashtag: {err}" if err else None
    job.title = job.title or _read_title(work_dir)
    job.status = "done"


def _short_worker(job: Job, work_dir: Path, audio: Path, images: list[Path], durations: list[float | None],
                  srt: Path | None, mode: SubtitleMode, title: str, keywords: list[str], review: bool,
                  metadata: bool) -> None:
    with JOB_LOCK:
        job.status = "running"
        try:
            cues = prepare_short(work_dir, audio, images, durations, srt, mode, title, keywords, metadata,
                                 _job_progress(job))
            if review and cues:
                job.status, job.progress = "review", 0.2
                job.message = "Xem và sửa phụ đề, rồi bấm Dựng video"
                return
            _finish_short(job, work_dir, cues)
        except Exception as e:  # báo lỗi về UI thay vì làm chết thread
            job.status, job.error = "error", str(e)
            job.message = "Có lỗi xảy ra"


def _short_render_worker(job: Job, work_dir: Path, cues) -> None:
    with JOB_LOCK:
        try:
            _finish_short(job, work_dir, cues)
        except Exception as e:
            job.status, job.error = "error", str(e)
            job.message = "Có lỗi xảy ra"


@app.post("/api/shorts")
def create_short(audio: UploadFile = File(...), images: list[UploadFile] = File(...),
                 durations: str = Form(""), subtitle_mode: Literal["auto", "srt", "whisper", "none"] = Form("auto"),
                 title: str = Form("", max_length=200), subtitles: UploadFile | None = File(None),
                 keywords: str = Form("", max_length=1000), review: bool = Form(False),
                 metadata: bool = Form(SHORT_METADATA)):
    """Short dọc 9:16 từ audio + ảnh của người dùng, dài đúng bằng audio, không TTS.
    review=true: làm phụ đề xong thì dừng (trạng thái "review") để sửa, rồi POST /api/jobs/{id}/cues để dựng.
    keywords: tên sản phẩm, tên hãng... cách nhau bằng dấu phẩy, giúp Whisper nghe đúng.
    metadata=true: Claude viết tiêu đề, mô tả, hashtag từ lời thoại (hashtags.txt)."""
    if not 1 <= len(images) <= SHORT_MAX_IMAGES:
        raise HTTPException(400, f"Cần từ 1 đến {SHORT_MAX_IMAGES} ảnh")
    a_ext = _ext(audio, AUDIO_EXTS, "Audio")
    i_exts = [_ext(f, IMAGE_EXTS, "Ảnh") for f in images]
    has_srt = subtitles is not None and bool(subtitles.filename)
    if has_srt:
        _ext(subtitles, {".srt"}, "Phụ đề")
    if subtitle_mode == "srt" and not has_srt:
        raise HTTPException(400, "Chọn phụ đề từ SRT nhưng chưa đưa file .srt")
    if (subtitle_mode == "whisper" or (subtitle_mode == "auto" and not has_srt)) and not whisper_available():
        raise HTTPException(400, "Chưa cài faster-whisper nên không tự làm phụ đề được: "
                                 "đưa file .srt, chọn 'Không phụ đề', hoặc cài faster-whisper")
    try:
        dur = parse_durations(durations, len(images))
    except ShortError as e:
        raise HTTPException(400, str(e))

    job = Job(id=uuid.uuid4().hex[:12], topic=title.strip() or "Short từ audio + ảnh", title=title.strip() or None,
              short=True)
    work_dir = OUTPUT_DIR / job.id
    work_dir.mkdir(parents=True)
    limit = SHORT_MAX_UPLOAD_MB << 20
    try:
        a_path = work_dir / f"audio{a_ext}"
        copy_upload(audio.file, a_path, limit)
        img_paths = []
        for i, (f, ext) in enumerate(zip(images, i_exts)):
            p = work_dir / f"image_{i:02d}{ext}"
            copy_upload(f.file, p, limit)
            img_paths.append(p)
        srt_path = None
        if has_srt:
            srt_path = work_dir / "input.srt"
            copy_upload(subtitles.file, srt_path, 5 << 20)
        try:
            total = audio_duration(a_path)
        except Exception:
            raise ShortError("Không đọc được file audio")
        if total > SHORT_MAX_SEC:
            raise ShortError(f"Audio dài {total:.1f}s, tối đa {SHORT_MAX_SEC:g}s")
        plan_durations(dur, total)  # báo lỗi số giây ngay, khỏi đợi job chạy
    except ShortError as e:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise HTTPException(413 if "vượt quá" in str(e) else 400, str(e))

    JOBS[job.id] = job
    threading.Thread(target=_short_worker, args=(job, work_dir, a_path, img_paths, dur, srt_path,
                                                  subtitle_mode, title.strip(), parse_keywords(keywords),
                                                  review, metadata), daemon=True).start()
    return {"id": job.id}


class ReviewedCues(BaseModel):
    cues: list[dict] = Field(max_length=600)


def _review_job(job_id: str) -> tuple[Job, Path]:
    job = _get(job_id)
    work_dir = OUTPUT_DIR / job.id
    if job.status != "review" or short_stage(work_dir) != "review":
        raise HTTPException(409, "Short này không ở bước sửa phụ đề")
    return job, work_dir


@app.get("/api/jobs/{job_id}/cues")
def get_cues(job_id: str):
    """Phụ đề nháp (từ Whisper hoặc SRT) để người dùng sửa trước khi dựng."""
    _job, work_dir = _review_job(job_id)
    info = short_info(work_dir)
    return {"cues": draft_cues(work_dir), "audio_sec": info.get("audio_sec"), "keywords": info.get("keywords", [])}


@app.post("/api/jobs/{job_id}/cues")
def submit_cues(job_id: str, req: ReviewedCues):
    """Phụ đề đã sửa: dựng video bằng audio và ảnh đã tải lên trước đó (không cần chọn lại)."""
    job, work_dir = _review_job(job_id)
    try:
        cues = cues_from_json(req.cues, float(short_info(work_dir)["audio_sec"]))
    except ShortError as e:
        raise HTTPException(400, str(e))
    job.status, job.progress, job.message, job.error = "running", 0.2, "Đang dựng video...", None
    threading.Thread(target=_short_render_worker, args=(job, work_dir, cues), daemon=True).start()
    return {"id": job.id}


@app.get("/api/jobs/{job_id}/review-audio")
def get_review_audio(job_id: str):
    """Audio gốc của Short để nghe lại khi sửa phụ đề."""
    job = _get(job_id)
    work_dir = OUTPUT_DIR / job.id
    if not is_short(work_dir):
        raise HTTPException(404)
    path = work_dir / short_info(work_dir)["audio"]
    if not path.exists():
        raise HTTPException(404, "File không tồn tại")
    return FileResponse(path)


@app.post("/api/jobs/{job_id}/metadata")
def regen_metadata(job_id: str):
    """Claude viết lại tiêu đề, mô tả, hashtag cho Short đã dựng xong (từ phụ đề của video)."""
    job = _get(job_id)
    work_dir = OUTPUT_DIR / job.id
    if job.status != "done" or short_stage(work_dir) != "done":
        raise HTTPException(409, "Chỉ dùng cho Short đã dựng xong")
    lock = THUMB_LOCKS.setdefault(job.id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Đang viết, chờ chút")
    try:
        meta = write_short_meta(work_dir)
    except (MetaError, ShortError) as e:
        raise HTTPException(502, str(e))
    finally:
        lock.release()
    job.notice = None
    if not job.title:
        job.title = meta.title
        (work_dir / "script.json").write_text(json.dumps({"title": meta.title}, ensure_ascii=False),
                                              encoding="utf-8")
    return {"title": meta.title}


@app.post("/api/storyboard")
def create_storyboard(req: CreateStoryboard):
    _check_template(req.template, req.templates)
    if req.style not in STYLE_IDS:
        raise HTTPException(400, "Phong cách nội dung không hợp lệ")
    job = Job(id=uuid.uuid4().hex[:12], topic=req.topic.strip())
    JOBS[job.id] = job
    threading.Thread(target=_storyboard_worker, args=(job, req), daemon=True).start()
    return {"id": job.id}


# Tên thư mục job hợp lệ: chặn path traversal khi đọc thẳng từ OUTPUT_DIR
JOB_ID_RE = re.compile(r"[\w-]{1,64}", re.ASCII)


def _read_title(work_dir: Path) -> str | None:
    try:
        return json.loads((work_dir / "script.json").read_text(encoding="utf-8")).get("title")
    except (OSError, ValueError, AttributeError):
        return None


def _load_from_disk(job_id: str) -> Job | None:
    """Job đã render từ trước (vd trước khi restart server): dựng lại từ thư mục output."""
    if not JOB_ID_RE.fullmatch(job_id):
        return None
    work_dir = OUTPUT_DIR / job_id
    if short_stage(work_dir) == "review":  # Short đang chờ sửa phụ đề (vd server vừa khởi động lại)
        title = short_info(work_dir).get("title") or None
        return Job(id=job_id, topic=title or "Short từ audio + ảnh", status="review", progress=0.2,
                   message="Xem và sửa phụ đề, rồi bấm Dựng video", title=title, short=True)
    if not (work_dir / "video.mp4").exists():
        return None
    title = _read_title(work_dir)
    return Job(id=job_id, topic=title or job_id, status="done", progress=1.0, message="Hoàn tất", title=title,
               short=is_short(work_dir))


def _get(job_id: str) -> Job:
    job = JOBS.get(job_id)
    if not job:
        job = _load_from_disk(job_id)
        if not job:
            raise HTTPException(404, "Không tìm thấy job")
        JOBS[job.id] = job  # giữ lại để thumb_variant tăng dần giữa các lần tạo lại
    return job


@app.get("/api/outputs")
def list_outputs():
    """Các video đã render xong trong OUTPUT_DIR, mới nhất trước."""
    items = []
    for d in OUTPUT_DIR.iterdir():
        video = d / "video.mp4"
        if not d.is_dir() or not JOB_ID_RE.fullmatch(d.name) or not video.exists():
            continue
        job = JOBS.get(d.name)
        if job and job.status != "done":
            continue  # đang render dở
        items.append({"id": d.name, "title": _read_title(d) or d.name, "created": video.stat().st_mtime,
                      "has_thumbnail": (d / "thumbnail.jpg").exists()})
    items.sort(key=lambda x: -x["created"])
    return items


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    return asdict(_get(job_id))


@app.post("/api/jobs/{job_id}/thumbnail")
def regen_thumbnail(job_id: str, req: RegenThumbnail):
    """Tạo lại thumbnail từ kịch bản + footage đã có, không render lại video."""
    job = _get(job_id)
    if job.status != "done":
        raise HTTPException(409, "Video chưa render xong")
    work_dir = OUTPUT_DIR / job.id
    if is_short(work_dir):
        raise HTTPException(400, "Short từ audio + ảnh không có kịch bản nên không tạo lại thumbnail được")
    script_file = work_dir / "script.json"
    if not script_file.exists():
        raise HTTPException(404, "Không tìm thấy kịch bản của job")
    lock = THUMB_LOCKS.setdefault(job.id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Thumbnail đang được tạo lại")
    try:
        # script.json lưu theo tên field (from_) nên validate theo tên thay vì alias
        script = VideoScript.model_validate(json.loads(script_file.read_text(encoding="utf-8")), by_name=True)
        job.thumb_variant += 1
        mode: ThumbMode = req.mode
        render_thumbnail(script, work_dir, work_dir / "video.mp4", mode, job.thumb_variant)
    except Exception as e:
        raise HTTPException(500, f"Không tạo lại được thumbnail: {str(e)[-300:]}")
    finally:
        lock.release()
    return {"ok": True, "variant": job.thumb_variant}


def _edit(job_id: str, action):
    """Chạy một thao tác sửa cảnh trên job đã render xong, giữ khóa riêng của job."""
    job = _get(job_id)
    if job.status != "done":
        raise HTTPException(409, "Video chưa render xong hoặc đang dựng lại")
    lock = EDIT_LOCKS.setdefault(job.id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Đang có thao tác sửa khác, đợi xong rồi thử lại")
    try:
        return action(OUTPUT_DIR / job.id)
    except EditError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Sửa cảnh lỗi: {str(e)[-300:]}")
    finally:
        lock.release()


@app.get("/api/jobs/{job_id}/edit")
def get_edit(job_id: str):
    """Danh sách cảnh, beat, điểm khớp và ảnh của job để UI sửa từng cảnh."""
    job = _get(job_id)
    try:
        return load_edit(OUTPUT_DIR / job.id)
    except EditError as e:
        raise HTTPException(404, str(e))


@app.post("/api/jobs/{job_id}/scenes/{i}/beats/{j}/replace")
def edit_replace_beat(job_id: str, i: int, j: int, req: ReplaceBeat):
    return _edit(job_id, lambda d: replace_beat(d, i, j, req.query))


@app.post("/api/jobs/{job_id}/scenes/{i}/beats/{j}/drop")
def edit_drop_beat(job_id: str, i: int, j: int):
    return _edit(job_id, lambda d: drop_beat(d, i, j))


@app.post("/api/jobs/{job_id}/scenes/{i}/image")
def edit_replace_image(job_id: str, i: int, req: ReplaceImage):
    return _edit(job_id, lambda d: replace_image(d, i, req.prompt))


def _rerender_worker(job: Job, lock: threading.Lock) -> None:
    def progress(p: float, msg: str) -> None:
        job.progress, job.message = p, msg
        job.log.append(msg)

    try:
        with JOB_LOCK:  # dùng chung hàng đợi với job dựng video mới
            rerender(OUTPUT_DIR / job.id, progress)
        job.status, job.progress, job.message = "done", 1.0, "Đã dựng lại video"
    except Exception as e:
        job.status, job.error, job.message = "error", str(e)[-1500:], "Dựng lại lỗi"
    finally:
        lock.release()


@app.post("/api/jobs/{job_id}/rerender")
def edit_rerender(job_id: str):
    """Dựng lại video với các cảnh đã sửa; chạy nền, UI theo dõi qua GET /api/jobs/{id}."""
    job = _get(job_id)
    if job.status != "done":
        raise HTTPException(409, "Video chưa render xong hoặc đang dựng lại")
    try:
        load_edit(OUTPUT_DIR / job.id)
    except EditError as e:
        raise HTTPException(400, str(e))
    lock = EDIT_LOCKS.setdefault(job.id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Đang có thao tác sửa khác, đợi xong rồi thử lại")
    job.status, job.progress, job.message, job.error = "running", 0.05, "Đang chờ dựng lại...", None
    threading.Thread(target=_rerender_worker, args=(job, lock), daemon=True).start()
    return {"id": job.id}


# Chỉ cho xem file media của cảnh (clip/ảnh), tên cố định do pipeline đặt
MEDIA_RE = re.compile(r"(footage|broll)_\d{2}_\d{2}\.mp4|scene_\d{2}\.jpg", re.ASCII)


@app.get("/api/jobs/{job_id}/media/{name}")
def get_media(job_id: str, name: str):
    job = _get(job_id)
    if not MEDIA_RE.fullmatch(name):
        raise HTTPException(404)
    path = OUTPUT_DIR / job.id / name
    if not path.exists():
        raise HTTPException(404, "File không tồn tại")
    return FileResponse(path, media_type="video/mp4" if name.endswith(".mp4") else "image/jpeg")


@app.get("/api/jobs/{job_id}/{name}")
def get_file(job_id: str, name: str):
    job = _get(job_id)
    allowed = {"video.mp4": "video/mp4", "subtitles.srt": "application/x-subrip",
               "script.json": "application/json",
               "hashtags.txt": "text/plain; charset=utf-8",
               "thumbnail.jpg": "image/jpeg"}
    if name not in allowed:
        raise HTTPException(404)
    path = OUTPUT_DIR / job.id / name
    if not path.exists():
        raise HTTPException(404, "File chưa sẵn sàng")
    return FileResponse(path, media_type=allowed[name], filename=name)


class _RevalidateStatic(StaticFiles):
    """Trình duyệt phải hỏi lại server mỗi lần (ETag -> 304 nếu không đổi), không dùng robo.js/.css cũ trong cache.
    index.html: gắn ?v=<mtime> vào robo.js/robo.css để cache trung gian (Cloudflare tunnel) cũng lấy bản mới."""

    def file_response(self, *a, **kw):
        r = super().file_response(*a, **kw)
        r.headers["Cache-Control"] = "no-cache"
        return r

    async def get_response(self, path, scope):
        if path not in ("", ".", "index.html"):
            return await super().get_response(path, scope)
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        for name in ("robo.js", "robo.css"):
            f = STATIC_DIR / name
            if f.is_file():
                v = int(f.stat().st_mtime)
                html = html.replace(f'src="{name}"', f'src="{name}?v={v}"').replace(f'href="{name}"', f'href="{name}?v={v}"')
        return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


app.mount("/", _RevalidateStatic(directory=STATIC_DIR, html=True), name="static")
