"""Màn hình Roblox Studio: chuyển tiếp lệnh tới robo runner trên Windows host, phục vụ ảnh/video đã có.

Runner (robo_runner/) chạy Blender/ffmpeg trên host; container chỉ đọc robo-videos qua mount read-only.
"""

import re
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from .config import OUTPUT_DIR, ROBO_MOUNT, ROBO_RUNNER_TOKEN, ROBO_RUNNER_URL

router = APIRouter(prefix="/api/robo")
STATE_DIR = OUTPUT_DIR / "robo"
PROJECT_RE = re.compile(r"[a-z0-9_]{1,64}", re.ASCII)
MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".m4a": "audio/mp4",
               ".wav": "audio/wav"}


async def _runner(method: str, path: str, *, json=None, params=None, content=None, headers=None):
    if not ROBO_RUNNER_TOKEN:
        raise HTTPException(503, "Chưa đặt ROBO_RUNNER_TOKEN trong .env (chạy robo_runner/start.ps1 rồi docker compose up -d)")
    try:
        async with httpx.AsyncClient(base_url=ROBO_RUNNER_URL, timeout=30) as c:
            r = await c.request(method, path, json=json, params=params, content=content,
                                headers={**(headers or {}), "X-Runner-Token": ROBO_RUNNER_TOKEN})
    except httpx.HTTPError:
        raise HTTPException(503, "Runner chưa bật: chạy robo_runner/start.ps1 trên máy Windows")
    if r.is_success and r.headers.get("content-type") == "image/jpeg":
        return Response(r.content, media_type="image/jpeg", headers={"Cache-Control": "no-cache"})
    try:
        body = r.json()
    except ValueError:
        body = {"detail": r.text[:500]}
    return JSONResponse(body, status_code=r.status_code)


AGENT_RE = re.compile(r"[A-Z][A-Z0-9]{0,15}")
FILE_KEY_RE = re.compile(r"shotlist|script|idea|vieneu|brief_(?:[A-Z][A-Z0-9]{0,15}|common)", re.ASCII)
SHOT_RE = re.compile(r"s\d{2}", re.ASCII)


def _project(p: str) -> str:
    if not PROJECT_RE.fullmatch(p):
        raise HTTPException(400, "Tên project không hợp lệ")
    return p


@router.get("/health")
async def health():
    return await _runner("GET", "/health")


@router.get("/projects")
async def projects():
    return await _runner("GET", "/projects")


SERIES_RE = re.compile(r"[a-z0-9_]{1,40}", re.ASCII)


def _series(name: str) -> str:
    if not SERIES_RE.fullmatch(name):
        raise HTTPException(400, "Tên series không hợp lệ")
    return name


KHO_RE = re.compile(r"[a-z][a-z0-9_]{1,63}", re.ASCII)


@router.get("/kho")
async def kho():
    return await _runner("GET", "/kho")


@router.get("/kho/{loai}/{ten}.jpg")
async def kho_anh(loai: str, ten: str):
    if loai not in ("mon", "phong", "nhan_vat") or not KHO_RE.fullmatch(ten):
        raise HTTPException(404)
    return await _runner("GET", f"/kho/{loai}/{ten}.jpg")


@router.get("/series")
async def series_list():
    return await _runner("GET", "/series")


@router.get("/series/{name}")
async def series_get(name: str):
    return await _runner("GET", f"/series/{_series(name)}")


@router.put("/series/{name}")
async def series_put(name: str, request: Request):
    return await _runner("PUT", f"/series/{_series(name)}", json=await _body(request))


@router.get("/compile/candidates")
async def compile_candidates(series: str):
    return await _runner("GET", "/compile/candidates", params={"series": _series(series)})


@router.get("/compile")
async def compile_list():
    return await _runner("GET", "/compile")


@router.get("/compile/{comp}")
async def compile_info(comp: str):
    return await _runner("GET", f"/compile/{_project(comp)}")


@router.post("/compile")
async def compile_start(request: Request):
    b = await _body(request)
    projects = b.get("projects")
    if not isinstance(projects, list) or not all(isinstance(p, str) for p in projects):
        raise HTTPException(400, "projects phải là danh sách tên project")
    return await _runner("POST", "/compile", json={"series": _series(str(b.get("series", ""))),
                                                   "projects": [_project(p) for p in projects]})


@router.get("/projects/{p}")
async def project(p: str):
    return await _runner("GET", f"/projects/{_project(p)}")


@router.get("/projects/{p}/agents")
async def agent_list(p: str):
    return await _runner("GET", f"/projects/{_project(p)}/agents")


@router.get("/projects/{p}/agents/{name}/{what}")
async def agent_info(p: str, name: str, what: str, since: int = 0):
    if what not in ("brief", "log") or not AGENT_RE.fullmatch(name):
        raise HTTPException(404)
    return await _runner("GET", f"/projects/{_project(p)}/agents/{name}/{what}",
                         params={"since": since} if what == "log" else None)


async def _body(request: Request) -> dict:
    return await request.json() if await request.body() else {}


@router.get("/projects/{p}/files/{key}")
async def file_get(p: str, key: str):
    if not FILE_KEY_RE.fullmatch(key):
        raise HTTPException(404)
    return await _runner("GET", f"/projects/{_project(p)}/files/{key}")


@router.put("/projects/{p}/files/{key}")
async def file_put(p: str, key: str, request: Request):
    if not FILE_KEY_RE.fullmatch(key):
        raise HTTPException(404)
    return await _runner("PUT", f"/projects/{_project(p)}/files/{key}", json=await _body(request))


@router.get("/projects/{p}/audio")
async def audio(p: str):
    return await _runner("GET", f"/projects/{_project(p)}/audio")


@router.get("/projects/{p}/publish")
async def publish_get(p: str):
    return await _runner("GET", f"/projects/{_project(p)}/publish")


@router.put("/projects/{p}/publish")
async def publish_put(p: str, request: Request):
    return await _runner("PUT", f"/projects/{_project(p)}/publish", json=await _body(request))


THUMB_MAX = 20 * 1024 * 1024


@router.put("/projects/{p}/publish/thumbnail")
async def publish_thumb(p: str, request: Request):
    _project(p)
    if int(request.headers.get("content-length") or 0) > THUMB_MAX:
        raise HTTPException(413, "Ảnh quá 20 MB")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > THUMB_MAX:
            raise HTTPException(413, "Ảnh quá 20 MB")
    return await _runner("PUT", f"/projects/{p}/publish/thumbnail", content=bytes(data),
                         headers={"Content-Type": "application/octet-stream"})


@router.post("/projects")
async def project_new(request: Request):
    body = await _body(request)
    title = body.get("title", "")  # trống = runner đặt tên tạm theo giờ (màn "Video mới"), tiêu đề lấy từ ý tưởng
    if not isinstance(title, str) or len(title) > 200:
        raise HTTPException(400, "Tên video không hợp lệ")
    return await _runner("POST", "/projects", json={"title": title})


@router.delete("/projects/{p}")
async def project_delete(p: str):
    return await _runner("DELETE", f"/projects/{_project(p)}")


@router.get("/projects/{p}/pipeline")
async def pipeline(p: str):
    return await _runner("GET", f"/projects/{_project(p)}/pipeline")


@router.get("/projects/{p}/state")
async def state(p: str):
    return await _runner("GET", f"/projects/{_project(p)}/state")


@router.put("/projects/{p}/review/{shot}")
async def review(p: str, shot: str, request: Request):
    if not SHOT_RE.fullmatch(shot):
        raise HTTPException(404)
    return await _runner("PUT", f"/projects/{_project(p)}/review/{shot}", json=await _body(request))


@router.post("/projects/{p}/{action:path}")
async def project_action(p: str, action: str, request: Request):
    if action not in ("render/test", "render/full", "compose", "sheet", "agents", "approve",
                      "audio/make", "audio/mix", "audio/captions", "audio/lufs", "audio/spectrum",
                      "publish/export", "publish/refs", "publish/thumb_gen", "pipeline/start", "pipeline/pick",
                      "pipeline/approve", "pipeline/cancel", "pipeline/retry", "pipeline/rewrite",
                      "pipeline/approve_shots", "pipeline/pause", "pipeline/resume", "pipeline/skip",
                      "pipeline/auto", "pipeline/approve_sets", "pipeline/revise_sets", "pipeline/qc_fix"):
        raise HTTPException(404)
    return await _runner("POST", f"/projects/{_project(p)}/{action}", json=await _body(request))


@router.get("/jobs")
async def jobs(project: str | None = None):
    return await _runner("GET", "/jobs", params={"project": _project(project)} if project else None)


@router.get("/jobs/{job_id}")
async def job(job_id: str, since: int = 0):
    if not re.fullmatch(r"[0-9a-f]{10}", job_id):
        raise HTTPException(404)
    return await _runner("GET", f"/jobs/{job_id}", params={"since": since})


@router.post("/jobs/{job_id}/cancel")
async def cancel(job_id: str):
    if not re.fullmatch(r"[0-9a-f]{10}", job_id):
        raise HTTPException(404)
    return await _runner("POST", f"/jobs/{job_id}/cancel")


@router.get("/file/{root}/{p}/{path:path}")
def media(root: str, p: str, path: str):
    """root = robo (thư mục project, mount ro) | state (output/robo/<project> của studio)."""
    base = {"robo": Path(ROBO_MOUNT), "state": STATE_DIR}.get(root)
    if base is None:
        raise HTTPException(404)
    base = (base / _project(p)).resolve()
    f = (base / path).resolve()
    if not f.is_relative_to(base) or f.suffix.lower() not in MEDIA_TYPES or not f.is_file():
        raise HTTPException(404, "Không có file")
    return FileResponse(f, media_type=MEDIA_TYPES[f.suffix.lower()],
                        headers={"Cache-Control": "no-cache"})
