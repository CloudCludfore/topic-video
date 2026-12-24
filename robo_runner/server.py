"""Runner chạy trên Windows host: nhận lệnh từ app topic-video (container) để chạy Blender headless / ffmpeg
cho các project trong robo-videos. Chỉ có các thao tác cố định, không chạy lệnh tuỳ ý.

Chạy: robo_runner/start.ps1 (127.0.0.1:8320, cần ROBO_RUNNER_TOKEN).
"""

import hmac
import os
import urllib.error
import urllib.request

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import agents
import audio
import compilation
import film_kho
import jobs
import modelfwd
import pipeline
import publish
import scaffold
import series
from sheet import make_sheet
import studio
import remove
from projects import (ROBO_ROOT, SHOT_RE, ProjectError, detail, list_projects, project_dir,
                      state_dir)

TOKEN = os.getenv("ROBO_RUNNER_TOKEN", "")
if len(TOKEN) < 16:
    raise SystemExit("Thiếu ROBO_RUNNER_TOKEN (>= 16 ký tự); chạy bằng robo_runner/start.ps1")
PROXY_URL = os.getenv("CLIPROXY_URL", "http://127.0.0.1:8317")


def auth(x_runner_token: str = Header(default="")) -> None:
    if not hmac.compare_digest(x_runner_token.encode(), TOKEN.encode()):
        raise HTTPException(401, "Sai token runner")


app = FastAPI(title="robo runner", dependencies=[Depends(auth)], docs_url=None, redoc_url=None, openapi_url=None)
modelfwd.start()  # agent dự phòng (Gemini) đi qua bộ chuyển tiếp đổi tên model, chỉ nghe 127.0.0.1


def _call(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except ProjectError as e:
        raise HTTPException(400, str(e))
    except jobs.Busy as e:
        raise HTTPException(409, str(e))


@app.get("/health")
def health():
    proxy = None
    key = os.getenv("CLIPROXY_API_KEY", "")
    try:  # chỉ gửi key tới proxy trên localhost, không ghi ra đâu
        req = urllib.request.Request(f"{PROXY_URL}/v1/models", headers={"Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(req, timeout=3) as r:
            proxy = r.status
    except urllib.error.HTTPError as e:
        proxy = e.code
    except OSError:
        proxy = 0
    return {"ok": True, "robo_root": str(ROBO_ROOT), "blender": os.path.exists(jobs.BLENDER),
            "ffmpeg": jobs.FFMPEG, "proxy_status": proxy, "has_proxy_key": bool(key),
            "model_fwd": modelfwd._SERVER is not None,
            "running": [j for j in jobs.list_jobs(None) if j["status"] == "running"]}


@app.get("/projects")
def projects():
    return list_projects()


@app.get("/kho")
def kho():
    return film_kho.tong_quan()


@app.get("/kho/{loai}/{ten}.jpg")
def kho_anh(loai: str, ten: str):
    if not (f := film_kho.anh(loai, ten)):
        raise HTTPException(404, "Không có ảnh")
    return FileResponse(f, media_type="image/jpeg")


@app.get("/series")
def series_list():
    return _call(series.list_series)


@app.get("/series/{name}")
def series_get(name: str):
    return _call(series.load, name)


@app.put("/series/{name}")
async def series_put(name: str, request: Request):
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(400, "Body phải là JSON")
    return _call(series.save, name, data)


class CompileReq(BaseModel):
    series: str = Field(min_length=1, max_length=40)
    projects: list[str] = Field(min_length=2, max_length=10)


@app.get("/compile/candidates")
def compile_candidates(series: str):
    return _call(compilation.candidates, series)


@app.get("/compile")
def compile_list():
    return _call(compilation.list_compiles)


@app.get("/compile/{comp}")
def compile_info(comp: str):
    return _call(compilation.info, comp)


@app.post("/compile")
def compile_start(req: CompileReq):
    return _call(compilation.start, req.series, req.projects)


@app.get("/projects/{p}")
def project(p: str):
    return _call(lambda: {**detail(p), "studio": studio.state(p)})


class TestReq(BaseModel):
    shots: list[str] = Field(default_factory=list, max_length=99)
    res: int = Field(default=40, ge=10, le=100)


class FullReq(BaseModel):
    res: int = Field(default=100, ge=10, le=100)
    source: str = Field(default="preview", pattern="^(frames|preview)$")
    force: bool = False  # render vào frames/ khi chưa "Duyệt hình"


class ComposeReq(BaseModel):
    source: str = Field(default="frames", pattern="^(frames|preview)$")
    force: bool = False


@app.post("/projects/{p}/render/test")
def render_test(p: str, req: TestReq):
    if any(not SHOT_RE.fullmatch(s) for s in req.shots):
        raise HTTPException(400, "Tên shot không hợp lệ (sNN)")
    return _call(jobs.start_test, p, req.shots, req.res).public()


@app.post("/projects/{p}/render/full")
def render_full(p: str, req: FullReq):
    if req.source == "frames" and not req.force and not _call(studio.shots_approved, p):
        raise HTTPException(428, "Chưa duyệt hình (hoặc file shot/shotlist đã đổi sau lúc duyệt); xác nhận nếu vẫn muốn render vào frames/")
    return _call(jobs.start_full, p, req.res, req.source).public()


@app.get("/projects/{p}/audio")
def audio_info(p: str):
    return _call(audio.info, p)


class LufsReq(BaseModel):
    target: str = Field(default="mix", pattern="^(mix|voice)$")


@app.post("/projects/{p}/audio/lufs")
def audio_lufs(p: str, req: LufsReq):
    return _call(audio.measure, p, req.target)


@app.post("/projects/{p}/audio/spectrum")
def audio_spectrum(p: str):
    return _call(audio.spectrum, p)


@app.post("/projects/{p}/audio/{step}")
def audio_step(p: str, step: str):
    if step not in audio.STEPS:
        raise HTTPException(404)
    return _call(audio.start, p, step).public()


@app.post("/projects/{p}/compose")
def compose(p: str, req: ComposeReq):
    return _call(jobs.start_compose, p, req.source, req.force).public()


@app.post("/projects/{p}/sheet")
def sheet(p: str):
    return _call(make_sheet, p)


class AgentReq(BaseModel):
    name: str = Field(pattern="^[A-Z][A-Z0-9]{0,15}$")
    tries: int = Field(default=3, ge=1, le=3)


@app.get("/projects/{p}/agents")
def agent_list(p: str):
    return _call(agents.list_agents, p)


@app.post("/projects/{p}/agents")
def agent_start(p: str, req: AgentReq):
    def run():
        agents.patch_runner(p)  # chạy tay cũng có model dự phòng như quy trình (không đụng project gốc/script sửa tay)
        return agents.start_agent(p, req.name, req.tries)
    return _call(run).public()


@app.get("/projects/{p}/agents/{name}/brief")
def agent_brief(p: str, name: str):
    return _call(agents.brief, p, name)


@app.get("/projects/{p}/agents/{name}/log")
def agent_log(p: str, name: str, since: int = 0):
    return _call(agents.agent_log, p, name, max(since, 0))


# ---------- GĐ3: file sửa được + duyệt + chấm ----------

class FileReq(BaseModel):
    text: str = Field(max_length=studio.MAX_TEXT)
    base_mtime_ns: str | None = Field(default=None, pattern=r"^\d{1,25}$")


class ApproveReq(BaseModel):
    step: str = Field(pattern="^(script|shots)$")
    approve: bool = True


class ReviewReq(BaseModel):
    ok: bool | None = None
    note: str = Field(default="", max_length=2000)


@app.get("/projects/{p}/files/{key}")
def file_get(p: str, key: str):
    return _call(studio.read_file, p, key)


@app.put("/projects/{p}/files/{key}")
def file_put(p: str, key: str, req: FileReq):
    return _call(studio.write_file, p, key, req.text, req.base_mtime_ns)


@app.get("/projects/{p}/state")
def state_get(p: str):
    return _call(studio.state, p)


@app.post("/projects/{p}/approve")
def approve(p: str, req: ApproveReq):
    return _call(studio.approve, p, req.step, req.approve)


@app.put("/projects/{p}/review/{shot}")
def review(p: str, shot: str, req: ReviewReq):
    return _call(studio.review, p, shot, req.ok, req.note)


# ---------- GĐ6: video mới + quy trình tự động ----------

class NewProjectReq(BaseModel):
    title: str = Field(default="", max_length=scaffold.MAX_TITLE)  # tên tuỳ ý (trống = tên tạm theo giờ)


class PipelineStartReq(BaseModel):
    mode: str = Field(pattern="^(idea|suggest)$")
    text: str = Field(default="", max_length=pipeline.MAX_IDEA)
    mood: str = Field(default="", max_length=pipeline.MAX_MOOD)
    seconds: int = Field(default=40, ge=15, le=300)
    auto: bool = False
    note: str = Field(default="", max_length=pipeline.MAX_NOTE)  # ý riêng của user, không bắt buộc
    voice: str = Field(default=pipeline.DEFAULT_VOICE, max_length=40)
    vibe: str = Field(default="", max_length=pipeline.MAX_NOTE)  # nguồn cảm hứng chế vibe, không bao giờ nêu tên
    avoid: str = Field(default="", max_length=pipeline.MAX_AVOID)  # tên cần giấu, phân cách bằng dấu phẩy
    series: str = Field(default="", pattern="^[a-z0-9_]{0,40}$")  # tập của series (bible ở refs/series), trống = video lẻ
    length: str = Field(default="short", pattern="^(short|long)$")  # long = tập 3–5 phút khung ngang 16:9
    engine: str = Field(default="blender", pattern="^(blender|three|three_cine|three_film)$")  # three = three.js (Remotion); three_cine = three.js Điện ảnh; three_film = three.js Phim
    dialogue: bool = False  # True = kịch bản tình huống đối thoại đa nhân vật + giá trị cuộc sống


class PickReq(BaseModel):
    index: int = Field(ge=0, le=pipeline.N_IDEAS - 1)
    text: str = Field(default="", max_length=pipeline.MAX_IDEA)


@app.post("/projects")
def project_new(req: NewProjectReq):
    return _call(scaffold.create_titled, req.title)


@app.delete("/projects/{p}")
def project_delete(p: str):
    """Xoá hẳn project (không lấy lại được)."""
    return _call(remove.remove, p)


@app.get("/projects/{p}/pipeline")
def pipeline_get(p: str):
    return _call(pipeline.view, p)


@app.post("/projects/{p}/pipeline/start")
def pipeline_start(p: str, req: PipelineStartReq):
    return _call(pipeline.start, p, req.mode, req.text, req.mood, req.seconds, req.auto, req.note, req.voice,
                 vibe=req.vibe, avoid=req.avoid, series_name=req.series, length=req.length, eng=req.engine,
                 dialogue=req.dialogue)


class AutoReq(BaseModel):
    on: bool
    pick: int | None = Field(default=None, ge=0, le=pipeline.N_IDEAS - 1)
    text: str = Field(default="", max_length=pipeline.MAX_IDEA)


@app.post("/projects/{p}/pipeline/auto")
def pipeline_auto(p: str, req: AutoReq):
    return _call(pipeline.set_auto, p, req.on, req.pick, req.text)


@app.post("/projects/{p}/pipeline/pick")
def pipeline_pick(p: str, req: PickReq):
    return _call(pipeline.pick, p, req.index, req.text)


class ReviseSetsReq(BaseModel):
    note: str = Field(max_length=pipeline.MAX_NOTE)


@app.post("/projects/{p}/pipeline/revise_sets")
def pipeline_revise_sets(p: str, req: ReviseSetsReq):
    return _call(pipeline.revise_sets, p, req.note)


@app.post("/projects/{p}/pipeline/{action}")
def pipeline_action(p: str, action: str):
    fn = {"approve": pipeline.approve, "cancel": pipeline.cancel, "retry": pipeline.retry,
          "rewrite": pipeline.rewrite, "approve_shots": pipeline.approve_shots, "approve_sets": pipeline.approve_sets, "pause": pipeline.pause,
          "resume": pipeline.resume, "skip": pipeline.skip,
          "qc_fix": pipeline.qc_fix}.get(action)
    if not fn:
        raise HTTPException(404, "Không có thao tác này")
    return _call(fn, p)


class PublishReq(BaseModel):
    heading: str = ""
    title: str = ""
    alts: list[str] = []
    description: str = ""
    tags: list[str] = []
    thumb_prompt: str = ""
    pinned_comment: str = ""
    playlist: str = ""


class RefsReq(BaseModel):
    frames: list[int] = Field(min_length=3, max_length=3)


@app.get("/projects/{p}/publish")
def publish_get(p: str):
    return _call(publish.info, p)


@app.put("/projects/{p}/publish")
def publish_put(p: str, req: PublishReq):
    return _call(publish.save, p, req.model_dump())


@app.post("/projects/{p}/publish/export")
def publish_export(p: str):
    return _call(publish.export_md, p)


@app.post("/projects/{p}/publish/refs")
def publish_refs(p: str, req: RefsReq):
    return _call(publish.make_refs, p, req.frames)


class ThumbGenReq(BaseModel):
    prompt: str = Field(max_length=5000)


@app.post("/projects/{p}/publish/thumb_gen")
def publish_thumb_gen(p: str, req: ThumbGenReq):
    return _call(publish.start_thumb, p, req.prompt).public()


@app.put("/projects/{p}/publish/thumbnail")
async def publish_thumb(p: str, request: Request):
    if int(request.headers.get("content-length") or 0) > publish.MAX_THUMB:
        raise HTTPException(413, "Ảnh quá 20 MB")
    data = await request.body()
    return _call(publish.save_thumbnail, p, data)


@app.get("/jobs")
def list_jobs(project: str | None = None):
    return jobs.list_jobs(project)


@app.get("/jobs/{job_id}")
def get_job(job_id: str, since: int = 0):
    job = jobs.JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Không tìm thấy job")
    return job.public(since)


@app.post("/jobs/{job_id}/cancel")
def cancel(job_id: str):
    try:
        return jobs.cancel(job_id).public()
    except KeyError:
        raise HTTPException(404, "Không tìm thấy job")
