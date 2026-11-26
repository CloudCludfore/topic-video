"""Web UI + API: tạo job, theo dõi tiến độ, tải video."""

import asyncio
import json
import threading
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import DEFAULT_TEMPLATE, F5_VOICE_ID, OUTPUT_DIR, RENDERER, VOICES
from .tts_f5 import f5_available
from .pipeline import run_pipeline
from .robo import router as robo_router
from .script_gen import TEMPLATE_IDS

# Tên hiển thị trên UI cho từng template (chỉ áp dụng khi dựng bằng Remotion)
TEMPLATES = {
    "classic": "Cổ điển (ảnh minh họa + Ken Burns)",
    "gradient": "Gradient động + từ khóa (không cần ảnh)",
    "flow": "Sơ đồ luồng (giải thích quy trình)",
    "meme": "Meme hài hước",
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


JOBS: dict[str, Job] = {}
# Chỉ chạy 1 job một lúc để tránh bị giới hạn tốc độ TTS/ảnh
JOB_LOCK = threading.Lock()


class CreateJob(BaseModel):
    topic: str = Field(min_length=3, max_length=300)
    num_scenes: int = Field(default=6, ge=3, le=12)
    voice: str = "vi-VN-HoaiMyNeural"
    renderer: Literal["ffmpeg", "remotion"] = RENDERER  # type: ignore[assignment]
    template: str = DEFAULT_TEMPLATE


def _worker(job: Job, req: CreateJob) -> None:
    def progress(p: float, msg: str) -> None:
        job.progress, job.message = p, msg
        job.log.append(msg)

    with JOB_LOCK:
        job.status = "running"
        try:
            asyncio.run(run_pipeline(req.topic, OUTPUT_DIR / job.id, req.num_scenes,
                                     req.voice, progress, renderer=req.renderer,
                                     template=req.template))
            script_file = OUTPUT_DIR / job.id / "script.json"
            if script_file.exists():
                job.title = json.loads(script_file.read_text(encoding="utf-8")).get("title")
            job.status = "done"
        except Exception as e:  # báo lỗi về UI thay vì làm chết thread
            job.status, job.error = "error", str(e)
            job.message = "Có lỗi xảy ra"


@app.get("/api/voices")
def voices():
    # Chỉ hiện giọng F5-TTS khi đã cài engine
    return {k: v for k, v in VOICES.items() if k != F5_VOICE_ID or f5_available()}


@app.get("/api/templates")
def templates():
    return TEMPLATES


@app.get("/api/config")
def config():
    return {"renderer": RENDERER, "template": DEFAULT_TEMPLATE}


@app.post("/api/jobs")
def create_job(req: CreateJob):
    if req.voice not in VOICES:
        raise HTTPException(400, "Giọng đọc không hợp lệ")
    if req.template not in TEMPLATE_IDS:
        raise HTTPException(400, "Template không hợp lệ")
    job = Job(id=uuid.uuid4().hex[:12], topic=req.topic.strip())
    JOBS[job.id] = job
    threading.Thread(target=_worker, args=(job, req), daemon=True).start()
    return {"id": job.id}


def _get(job_id: str) -> Job:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Không tìm thấy job")
    return job


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    return asdict(_get(job_id))


@app.get("/api/jobs/{job_id}/{name}")
def get_file(job_id: str, name: str):
    job = _get(job_id)
    allowed = {"video.mp4": "video/mp4", "subtitles.srt": "application/x-subrip",
               "script.json": "application/json",
               "hashtags.txt": "text/plain; charset=utf-8"}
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
