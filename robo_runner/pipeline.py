"""Quy trình tự động: ý tưởng → WRITER viết kịch bản → duyệt → giọng → … (GĐ6a: đến bước giọng).

Trạng thái lưu ở STATE_ROOT/<p>/pipeline.json nên khởi động lại runner vẫn còn. Chuyển bước bằng callback khi job
kết thúc (agents.start_agent(after=...), tts.start(on_end=...)), không có vòng poll. Mỗi callback kiểm job id để
bỏ qua job cũ (đã hủy / chạy lại).
"""

import json
import os
import string
import threading
import time
from pathlib import Path

import agents
import jobs
import scripttext
import studio
import tts
from jobs import Busy, Job
from projects import PROJECT_RE, ROBO_ROOT, ProjectError, project_dir, state_dir

TEMPLATES = Path(__file__).resolve().parent / "templates"
CHECKER = (Path(__file__).resolve().parent / "scripttext.py").as_posix()
WRITER = "WRITER"
WRITER_TRIES = 2
MAX_IDEA = 2000
MAX_MOOD = 200
DEFAULT_MOOD = "hài hước, nhẹ nhàng, có cú bất ngờ ở cuối"
N_IDEAS = 5

STEPS = ["ideas", "pick", "script", "approve_script", "tts", "direct", "scenes", "test", "sheet",
         "approve_shots", "full", "sound", "audio", "captions", "compose", "publish"]
GATES = {"pick", "approve_script", "approve_shots"}
RUNNABLE = {"ideas", "script", "tts"}  # các bước GĐ6a có job để chạy / chạy lại
NEXT_TODO = "direct"  # bước đầu tiên chưa làm (GĐ6b)

_LOCK = threading.RLock()


# ---------- trạng thái ----------

def _file(project: str) -> Path:
    return state_dir(project) / "pipeline.json"


def _load(project: str) -> dict | None:
    try:
        s = json.loads(_file(project).read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else None
    except (OSError, ValueError):
        return None


def _save(project: str, s: dict) -> None:
    s["updated"] = time.time()
    f = _file(project)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def _new(mode: str, text: str, mood: str, seconds: int) -> dict:
    return {"mode": mode, "input": {"text": text, "mood": mood, "seconds": seconds}, "ideas": [], "idea": "",
            "step": STEPS[0], "status": "idle", "message": "", "created": time.time(),
            "steps": {n: {"status": "pending", "job": None, "started": None, "ended": None, "error": None}
                      for n in STEPS}}


def _set(s: dict, step: str, status: str, error: str | None = None, job: str | None = None) -> None:
    st = s["steps"][step]
    st["status"] = status
    st["error"] = error
    if status == "running":
        st["started"], st["ended"], st["job"] = time.time(), None, job
    elif status in ("ok", "failed", "skipped", "cancelled"):
        st["ended"] = time.time()
    if status in ("running", "waiting", "failed", "cancelled"):
        s["step"] = step
        s["status"] = status


def _reset_from(s: dict, step: str) -> None:
    for n in STEPS[STEPS.index(step):]:
        s["steps"][n] = {"status": "pending", "job": None, "started": None, "ended": None, "error": None}


def _require(s: dict | None, step: str, statuses: tuple[str, ...]) -> dict:
    if not s:
        raise ProjectError("Project chưa có quy trình")
    if s["step"] != step or s["steps"][step]["status"] not in statuses:
        raise ProjectError(f"Quy trình đang ở bước {s['step']} ({s['status']}), không phải {step}")
    return s


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _clean(text: str, limit: int, what: str) -> str:
    text = (text or "").replace("\r\n", "\n").strip()
    if len(text) > limit:
        raise ProjectError(f"{what} dài quá {limit} ký tự")
    if "\x00" in text:
        raise ProjectError(f"{what} có ký tự NUL")
    return text


# ---------- brief WRITER ----------

def _existing(project: str) -> str:
    """Tên + dòng đầu ý tưởng/kịch bản các project khác, để WRITER tránh trùng."""
    out = []
    for d in sorted(ROBO_ROOT.iterdir()):
        if d.name == project or not PROJECT_RE.fullmatch(d.name) or not (d / "build2.py").is_file():
            continue
        first = ""
        for f in ("idea.md", "script.txt"):
            try:
                first = next((l.strip() for l in (d / f).read_text(encoding="utf-8", errors="replace").splitlines()
                              if l.strip()), "")
            except OSError:
                continue
            if first:
                break
        out.append(f"- {d.name}: {first[:120] or '(chưa có)'}")
    return "\n".join(out) or "- (chưa có)"


def _brief(project: str, template: str, **values) -> None:
    tpl = string.Template((TEMPLATES / template).read_text(encoding="utf-8"))
    text = tpl.substitute(workdir=project_dir(project).as_posix(), **values)
    _write_text(project_dir(project) / "agents" / f"brief_{WRITER}.md", text)


def _run_ideas(project: str, s: dict) -> None:
    kw = s["input"]["text"]
    block = (f"Keywords from the user (all 5 ideas must clearly build on them): {kw}" if kw else
             "No keywords given: choose 5 clearly different topics yourself that suit short, funny "
             "Roblox-style videos (daily life, school, food, animals, jobs, weather, physics, holidays…).")
    (project_dir(project) / "ideas.json").unlink(missing_ok=True)
    _brief(project, "writer_ideas.md", seconds=s["input"]["seconds"], keywords_block=block,
           mood=s["input"]["mood"], existing=_existing(project))
    job = agents.start_agent(project, WRITER, WRITER_TRIES, after=lambda j: _ideas_end(project, j))
    _set(s, "ideas", "running", job=job.id)
    s["message"] = "WRITER đang nghĩ 5 ý tưởng"


def _run_script(project: str, s: dict) -> None:
    sec = s["input"]["seconds"]
    _brief(project, "writer_script.md", idea=s["idea"], mood=s["input"]["mood"], seconds=sec,
           words=round(sec * scripttext.WORDS_PER_SEC), checker=CHECKER)
    job = agents.start_agent(project, WRITER, WRITER_TRIES, after=lambda j: _script_end(project, j))
    _set(s, "script", "running", job=job.id)
    s["message"] = "WRITER đang viết kịch bản"


def _run_tts(project: str, s: dict) -> None:
    job = tts.start(project, on_end=lambda j: _tts_end(project, j))
    _set(s, "tts", "running", job=job.id)
    s["message"] = "Đang tạo giọng VieNeu"


RUNNERS = {"ideas": _run_ideas, "script": _run_script, "tts": _run_tts}


def _launch(project: str, s: dict, step: str) -> None:
    """Chạy job của một bước; lỗi khởi động (Busy, thiếu file…) ghi vào bước rồi ném lại cho API."""
    try:
        RUNNERS[step](project, s)
    except (Busy, ProjectError, OSError) as e:
        _set(s, step, "failed", error=str(e))
        s["message"] = f"Không chạy được bước {step}: {e}"
        _save(project, s)
        raise
    _save(project, s)


# ---------- callback khi job xong ----------

def _current(project: str, step: str, job: Job) -> dict | None:
    """Trạng thái nếu job này vẫn là job của bước đang chạy, ngược lại None (job cũ)."""
    s = _load(project)
    if not s or s["steps"][step]["job"] != job.id or s["steps"][step]["status"] != "running":
        return None
    if job.status == "cancelled":
        _set(s, step, "cancelled", error="Đã hủy")
        s["message"] = "Đã hủy"
        _save(project, s)
        return None
    if job.status != "done":
        _set(s, step, "failed", error=job.message)
        s["message"] = f"Bước {step} lỗi: {job.message}"
        _save(project, s)
        return None
    return s


def parse_ideas(raw: str) -> list[dict]:
    data = json.loads(raw)
    if not isinstance(data, list) or len(data) != N_IDEAS:
        raise ValueError(f"ideas.json phải là mảng {N_IDEAS} ý tưởng")
    out = []
    for x in data:
        if not isinstance(x, dict):
            raise ValueError("Mỗi ý tưởng phải là object")
        item = {k: str(x.get(k) or "").strip()[:600] for k in ("title", "premise", "pitch")}
        if not all(item.values()):
            raise ValueError("Ý tưởng thiếu title/premise/pitch")
        out.append(item)
    return out


def _ideas_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "ideas", job)):
            return
        try:
            s["ideas"] = parse_ideas((project_dir(project) / "ideas.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            _set(s, "ideas", "failed", error=f"ideas.json không hợp lệ: {e}")
            s["message"] = "WRITER không ghi được 5 ý tưởng hợp lệ"
            _save(project, s)
            return
        _set(s, "ideas", "ok")
        _set(s, "pick", "waiting")
        s["message"] = "Chọn một ý tưởng (sửa được) rồi bấm Viết kịch bản"
        _save(project, s)


def script_problems(project: str) -> list[str]:
    d = project_dir(project)
    try:
        a = (d / "script.txt").read_text(encoding="utf-8")
        b = (d / "vieneu" / "script.txt").read_text(encoding="utf-8")
    except OSError as e:
        return [f"Thiếu file kịch bản: {e.filename}"]
    return scripttext.check(a, b)


def _script_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "script", job)):
            return
        if not (project_dir(project) / "script.txt").is_file():
            _set(s, "script", "failed", error="WRITER không ghi script.txt")
            s["message"] = "WRITER không ghi script.txt"
            _save(project, s)
            return
        _set(s, "script", "ok")
        _set(s, "approve_script", "waiting")
        probs = script_problems(project)
        s["message"] = ("Đọc, sửa nếu cần, rồi bấm Duyệt kịch bản" if not probs else
                        f"Kịch bản còn {len(probs)} lỗi; sửa rồi duyệt, hoặc chạy lại WRITER")
        _save(project, s)


def _tts_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "tts", job)):
            return
        _set(s, "tts", "ok")
        s["step"] = NEXT_TODO
        s["status"] = "paused"
        dur = job.params.get("dur")
        s["message"] = (f"Đã có giọng (DUR = {dur} s). Bước tiếp theo (DIRECTOR viết shotlist) "
                        "chưa tự chạy được: làm tay ở tab Kịch bản/Agent")
        _save(project, s)


# ---------- API ----------

def _reconcile(project: str, s: dict) -> dict:
    """Sửa trạng thái lệch: job mất do runner khởi động lại, kịch bản bị sửa sau khi duyệt."""
    changed = False
    st = s["steps"].get(s["step"], {})
    if st.get("status") == "running":
        job = jobs.JOBS.get(st.get("job") or "")
        if job is None or (job.status != "running" and not job.finishing):
            _set(s, s["step"], "failed", error="Mất job (runner khởi động lại hoặc lỗi callback)")
            s["message"] = "Job của bước này không còn; bấm Chạy lại"
            changed = True
    if s["steps"]["approve_script"]["status"] == "ok" and s["status"] != "running":
        appr = studio.state(project)["approvals"]["script"]
        if not appr or "script.txt" in appr["changed"]:
            _reset_from(s, "approve_script")
            _set(s, "approve_script", "waiting")
            s["message"] = "Kịch bản đã sửa sau khi duyệt: duyệt lại để chạy tiếp"
            changed = True
    if changed:
        _save(project, s)
    return s


def view(project: str) -> dict:
    project_dir(project)
    with _LOCK:
        s = _load(project)
        if s:
            s = _reconcile(project, s)
    out = {"pipeline": s, "steps": STEPS, "gates": sorted(GATES), "next_todo": NEXT_TODO}
    if s:
        jid = s["steps"][s["step"]].get("job") if s["step"] in s["steps"] else None
        job = jobs.JOBS.get(jid or "")
        out["job"] = agents._job_view(job)
        if s["step"] == "approve_script":
            out["script_problems"] = script_problems(project)
    return out


def start(project: str, mode: str, text: str, mood: str, seconds: int) -> dict:
    d = project_dir(project)
    if mode not in ("idea", "suggest"):
        raise ProjectError("Chế độ phải là idea hoặc suggest")
    text = _clean(text, MAX_IDEA, "Ý tưởng")
    mood = _clean(mood, MAX_MOOD, "Mood") or DEFAULT_MOOD
    if not 30 <= int(seconds) <= 90:
        raise ProjectError("Độ dài phải trong 30–90 s")
    if mode == "idea" and not text:
        raise ProjectError("Nhập ý tưởng")
    with _LOCK:
        old = _load(project)
        if old and old["status"] == "running":
            raise Busy("Quy trình đang chạy; hủy trước khi bắt đầu lại")
        if old and old["steps"]["approve_script"]["status"] == "ok":
            raise ProjectError("Kịch bản đã duyệt; không bắt đầu lại trên project này (tạo video mới)")
        s = _new(mode, text, mood, int(seconds))
        if mode == "idea":
            s["idea"] = text
            _write_text(d / "idea.md", text + "\n")
            _set(s, "ideas", "skipped")
            _set(s, "pick", "skipped")
            _launch(project, s, "script")
        else:
            _launch(project, s, "ideas")
    return view(project)


def pick(project: str, index: int, text: str) -> dict:
    with _LOCK:
        s = _require(_load(project), "pick", ("waiting",))
        if not 0 <= index < len(s["ideas"]):
            raise ProjectError("Chọn ý tưởng không hợp lệ")
        text = _clean(text, MAX_IDEA, "Ý tưởng")
        if not text:
            it = s["ideas"][index]
            text = f"{it['title']}\n{it['premise']}\n{it['pitch']}"
        s["idea"] = text
        s["picked"] = index
        _write_text(project_dir(project) / "idea.md", text + "\n")
        _set(s, "pick", "ok")
        _launch(project, s, "script")
    return view(project)


def approve(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        s = _require(_reconcile(project, s) if s else None, "approve_script", ("waiting",))
        if probs := script_problems(project):
            raise ProjectError("Kịch bản chưa hợp lệ: " + "; ".join(probs[:5]))
        studio.approve(project, "script", True)
        _set(s, "approve_script", "ok")
        _launch(project, s, "tts")
    return view(project)


def cancel(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        if not s or s["status"] != "running":
            raise ProjectError("Quy trình không có bước nào đang chạy")
        jid = s["steps"][s["step"]].get("job")
        job = jobs.JOBS.get(jid or "")
        if job and (job.status == "running"):
            jobs.cancel(job.id)  # callback sẽ ghi "cancelled"
        else:
            _set(s, s["step"], "cancelled", error="Đã hủy")
            s["message"] = "Đã hủy"
            _save(project, s)
    return view(project)


def retry(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        step = s["step"]
        if s["status"] not in ("failed", "cancelled") or step not in RUNNABLE:
            raise ProjectError(f"Không chạy lại được bước {step} ({s['status']})")
        _reset_from(s, step)
        _launch(project, s, step)
    return view(project)


def rewrite(project: str) -> dict:
    """Ở cổng duyệt kịch bản: giao WRITER viết lại từ idea hiện tại (ghi đè script.txt / vieneu/script.txt)."""
    with _LOCK:
        s = _load(project)
        s = _require(_reconcile(project, s) if s else None, "approve_script", ("waiting",))
        if not s.get("idea"):
            raise ProjectError("Chưa có ý tưởng để viết lại")
        _reset_from(s, "script")
        _launch(project, s, "script")
    return view(project)
