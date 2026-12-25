"""Agent Claude headless của robo-videos: liệt kê brief, chạy agents/run_agent.sh, đọc log trực tiếp.

Log trực tiếp ghép từ transcript của Claude Code (~/.claude/projects/<cwd mã hoá>/*.jsonl), đuôi <X>.err
và agents/progress_<X>.md. Runner không đọc/ghi giá trị CLIPROXY_API_KEY; tiến trình con tự kế thừa biến môi trường.
"""

import hashlib
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import jobs
import modelfwd
from jobs import Busy, Full, Job
from projects import ROBO_ROOT, ProjectError, project_dir

GIT_BASH = os.getenv("GIT_BASH_EXE", r"C:\Program Files\Git\bin\bash.exe")
CLAUDE_PROJECTS = Path(os.getenv("CLAUDE_PROJECTS_DIR", Path.home() / ".claude" / "projects"))
MAX_AGENTS = 6
WARN_AFTER = 600  # giây: cảnh báo agent chạy lâu
EFFORTS = ("low", "medium", "high")
EFFORT_FLAG = "--effort high"
EFFORT_VAR = '--effort "${AGENT_EFFORT:-high}"'


RUNNER_TEMPLATE = Path(__file__).resolve().parent / "templates" / "run_agent.sh"
# có trong run_agent.sh bản mới (effort + Kiro qua bộ theo dõi lỗi + model dự phòng Gemini chạy bằng agy)
RUNNER_MARK = "AGENT_KIRO_LIMIT"
# sha256 (LF) của các bản run_agent.sh cũ do runner ghi (d81ebd4, add280a, bản KIRO_WATCH dự phòng qua CLIProxy):
# được thay bằng bản mới
OLD_RUNNERS = {"6a8d16b7c350ab942727dfdf8c6808a1d5eaa65fd5166a97fae5b130dbdc653e",
               "3b5b34f2704dc8e76c77ec977e4770e6c632d83b321611eedb53e498b55159b8",
               "f00223530bae536605cd59c38f3ff0f3a051bb09c185956b0d14286110b46e73",
               "d2686e110cd7f1882c5c053d73ac436ed19f6e41b58a97bc468df3795937f8ae",  # bản AGY_FALLBACK (32345cb)
               "e04640fb2cd1495edcaae49e9d719d8954f4f9f898f4214260b7e5ab2a462910",  # bản NODE_ALLOW (agy setting "permission" cũ)
               "8d1325844d43adb1586268f64bea9f3bffd6829a49ef246f1418e49b64c1728b",  # bản AGY_PERMISSIONS (luật lệnh hẹp)
               "f545317c5dc858defdb412b137b0988fc438f8673a2400934b45aedbc8b81d1f",  # bản AGY_CMD_ALL (chưa có skill)
               "53ea15609e3ebf6820c4498880908a9a8f49ca224c4ec609fd223a8d47698397"}  # bản AGENT_SKILLS (Kiro chạy không giới hạn giờ)
# phút tối đa cho một lần chạy qua cliproxy (Kiro); quá thì dừng, lần sau làm tiếp bằng Gemini qua agy. Agent cảnh: "" (tên A, B, …)
KIRO_LIMIT = {"WRITER": 15, "SETS": 75, "DIRECTOR": 35, "SOUND": 30, "PUBLISHER": 15, "": 45}
USE_AGY = "dung_agy"  # file agents/dung_agy có mặt: mọi agent của video này chạy thẳng bằng agy
TEMPLATE_PROJECT = os.getenv("ROBO_TEMPLATE", "khong_trong_luc")  # = scaffold.TEMPLATE (không import để tránh vòng)
PROTECTED = {"demo", "mua_dua", "khong_trong_luc", TEMPLATE_PROJECT}


def runner_script() -> str:
    return RUNNER_TEMPLATE.read_text(encoding="utf-8").replace("\r\n", "\n")


def patch_runner(project: str) -> bool:
    """Thay agents/run_agent.sh của project do quy trình tạo bằng bản mới (effort qua AGENT_EFFORT, chuyển sang
    model dự phòng khi Kiro lỗi). Chỉ thay khi script còn đúng bản scaffold đã chép (mẫu + vá effort), không bao giờ
    đụng project gốc hay script đã sửa tay; không thay khi có agent của project đang chạy (bash đọc script dần).
    Sao lưu bản cũ thành run_agent.sh.bak. Trả True nếu script đã là bản mới."""
    f = _agents_dir(project) / "run_agent.sh"
    try:
        text = f.read_text(encoding="utf-8")
    except OSError:
        return False  # start_agent báo lỗi thiếu script
    if RUNNER_MARK in text:
        return True
    if project in PROTECTED:
        return False
    lf = text.replace("\r\n", "\n")
    if hashlib.sha256(lf.encode("utf-8")).hexdigest() not in OLD_RUNNERS:  # bản runner cũ thì thay luôn
        if EFFORT_VAR not in text:
            return False
        try:
            tpl = (ROBO_ROOT / TEMPLATE_PROJECT / "agents" / "run_agent.sh").read_text(encoding="utf-8")
        except OSError:
            return False
        if lf != tpl.replace("\r\n", "\n").replace(EFFORT_FLAG, EFFORT_VAR):
            return False
    with jobs.LOCK:
        if any(j.kind == "agent" and j.project == project and j.status == "running" for j in jobs.JOBS.values()):
            return False
        bak = f.with_name("run_agent.sh.bak")
        if not bak.exists():
            bak.write_text(text, encoding="utf-8", newline="")
        f.write_text(runner_script(), encoding="utf-8", newline="")
    return True

NAME_RE = re.compile(r"[A-Z][A-Z0-9]{0,15}", re.ASCII)
TRY_RE = re.compile(r"^try (\d+): (\w+)")
MODEL_LINE_RE = re.compile(r"^model: ([a-z0-9][a-z0-9.\-]{0,63})$")  # run_agent.sh chuyển sang model dự phòng
ONLY_RE = re.compile(r"\((?:edit|create) ONLY ([^)]*)\)", re.I)
PATH_RE = re.compile(r"[\w./-]+\.\w+")
SHOT_TOKEN_RE = re.compile(r"\bs\d{2}\b")


# ---------- brief ----------

def _agents_dir(project: str) -> Path:
    d = project_dir(project) / "agents"
    if not d.is_dir():
        raise ProjectError("Project chưa có thư mục agents/")
    return d


def _check_name(name: str) -> None:
    if not NAME_RE.fullmatch(name):
        raise ProjectError("Tên agent không hợp lệ (A, B, G1...)")


def brief_files(title: str) -> list[str] | None:
    """Danh sách file agent được sửa, đọc từ '(edit ONLY ...)' / '(create ONLY ...)' ở tiêu đề brief."""
    m = ONLY_RE.search(title)
    if not m:
        return None
    inner = m.group(1)
    files = [p for p in PATH_RE.findall(inner) if "NN" not in p]
    if "three/sNN.tsx" in inner:  # engine three.js: "create ONLY these three/sNN.tsx files"
        files += [f"three/{s}.tsx" for s in SHOT_TOKEN_RE.findall(title)]
    elif "sNN" in inner:  # "create ONLY these shots/sNN.py files" -> các shot ghi trong tiêu đề
        files += [f"shots/{s}.py" for s in SHOT_TOKEN_RE.findall(title)]
    return sorted(set(files))


def _title(path: Path) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.readline().strip().lstrip("#").strip()


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None


def classify(text: str) -> dict | None:
    """Nhận diện lỗi hay gặp của proxy/agent."""
    if not text:
        return None
    if "auth_unavailable" in text:
        return {"code": "auth_unavailable", "label": "Proxy hết tài khoản kiro (503 auth_unavailable)"}
    if "orphaned tool_result" in text:
        return {"code": "orphaned", "label": "400 orphaned tool_result (lịch sử hội thoại hỏng; thử lại sẽ mở phiên mới)"}
    if m := re.search(r"API Error[^\n\"]{0,160}", text):
        return {"code": "api_error", "label": m.group(0)}
    return None


def _result(d: Path, name: str) -> dict | None:
    f = d / f"{name}.json"
    data = _read_json(f)
    if data is None:
        return {"status": "noparse", "mtime": f.stat().st_mtime} if f.exists() else None
    res = str(data.get("result", ""))
    bad = bool(data.get("is_error")) or "API Error" in res
    return {"status": "error" if bad else "ok", "mtime": f.stat().st_mtime, "turns": data.get("num_turns"),
            "duration_ms": data.get("duration_ms"), "summary": res[:600],
            "problem": classify(res) if bad else None}


def _images(d: Path, name: str, limit: int = 12) -> list[dict]:
    out = d / f"out_{name}"
    if not out.is_dir():
        return []
    files = sorted(out.glob("*.png"), key=lambda p: -p.stat().st_mtime)[:limit]
    return [{"path": f"agents/out_{name}/{p.name}", "mtime": p.stat().st_mtime} for p in files]


def _agent_job(project: str, name: str) -> Job | None:
    items = [j for j in jobs.JOBS.values() if j.kind == "agent" and j.project == project and j.params["name"] == name]
    return max(items, key=lambda j: j.started) if items else None


def _job_view(job: Job | None) -> dict | None:
    if not job:
        return None
    d = job.public()
    d.pop("log")
    return d


def list_agents(project: str) -> dict:
    d = _agents_dir(project)
    items = []
    for b in sorted(d.glob("brief_*.md")):
        name = b.stem[len("brief_"):]
        if not NAME_RE.fullmatch(name):  # brief_common.md...
            continue
        title = _title(b)
        items.append({"name": name, "brief": b.name, "title": title, "files": brief_files(title),
                      "result": _result(d, name), "progress": (d / f"progress_{name}.md").is_file(),
                      "images": _images(d, name, 4), "job": _job_view(_agent_job(project, name))})
    return {"agents": items, "has_runner": (d / "run_agent.sh").is_file(), "now": time.time(),
            "max_agents": MAX_AGENTS, "warn_after": WARN_AFTER}


def brief(project: str, name: str) -> dict:
    _check_name(name)
    f = _agents_dir(project) / f"brief_{name}.md"
    if not f.is_file():
        raise ProjectError("Không có brief này")
    return {"name": name, "text": f.read_text(encoding="utf-8", errors="replace")}


# ---------- chạy ----------

def _agent_line(job: Job, line: str) -> None:
    if m := MODEL_LINE_RE.match(line.strip()):
        job.params["model"] = m.group(1)
        why = ("Chạy bằng" if job.params.get("start_fallback") else "cliproxy quá giờ → chuyển sang" if job.params.get("slow") else
               "Kiro lỗi → chuyển sang")
        job.message = f"{why} {m.group(1)}"
    elif line.strip() == "kiro: slow":
        job.params["slow"] = True
        modelfwd.mark_slow()
    elif m := TRY_RE.match(line):
        n, res = int(m.group(1)), m.group(2)
        job.done = n
        job.progress = n / max(job.total, 1)
        job.params["tries_done"] = n
        if res == "ok":
            job.message = f"Lần {n}: xong"
        else:
            why = {"api": "API Error", "noparse": "không có kết quả", "err": "lỗi"}.get(res, res)
            job.message = f"Lần {n}: {why}" + (", đang thử lại" if n < job.total else "")


def _agent_end(job: Job) -> None:
    d = project_dir(job.project) / "agents"
    r = _result(d, job.params["name"])
    if job.status == "error" and r and r.get("problem"):
        job.params["agy_out"] = modelfwd.note_agy(r["problem"]["label"])
        job.message = f"Lỗi: {r['problem']['label']}"
    elif job.status == "done":
        job.message = f"Xong sau {job.done} lần chạy" if job.done else "Xong"


def start_agent(project: str, name: str, tries: int, after=None, effort: str | None = None, read: tuple = ()) -> Job:
    """after(job): gọi sau _agent_end khi tiến trình kết thúc (pipeline dùng để đi bước tiếp).
    effort: mức suy nghĩ (low|medium|high) truyền qua AGENT_EFFORT; chỉ có tác dụng với run_agent.sh đã vá
    (patch_runner), bản gốc luôn dùng high."""
    if effort is not None and effort not in EFFORTS:
        raise ProjectError("effort không hợp lệ")
    _check_name(name)
    d = project_dir(project)
    ad = _agents_dir(project)
    bf = ad / f"brief_{name}.md"
    if not bf.is_file():
        raise ProjectError("Không có brief này")
    if not (ad / "run_agent.sh").is_file():
        raise ProjectError("Project chưa có agents/run_agent.sh")
    if not os.path.exists(GIT_BASH):
        raise ProjectError(f"Không thấy Git Bash ({GIT_BASH})")
    files = brief_files(_title(bf))
    with jobs.LOCK:
        running = [j for j in jobs.JOBS.values() if j.kind == "agent" and j.status == "running"]
        if any(j.project == project and j.params["name"] == name for j in running):
            raise Busy(f"Agent {name} đang chạy")
        if len(running) >= MAX_AGENTS:
            raise Full(f"Đã có {len(running)} agent đang chạy (tối đa {MAX_AGENTS})")
        if j := jobs._running(lambda j: j.project == project and j.kind in ("full", "compose")):
            raise Busy(f"Project đang {j.kind}; chờ xong rồi mới chạy agent")
        for j in running:
            if j.project != project:
                continue
            other = j.params.get("files")
            if files is None or other is None:
                raise Busy(f"Không xác định được file của {name if files is None else j.params['name']}; "
                           f"chờ agent {j.params['name']} xong")
            if same := sorted(set(files) & set(other)):
                raise Busy(f"Trùng file với agent {j.params['name']}: {', '.join(same)}")
        job = Job(uuid.uuid4().hex[:10], project, "agent",
                  {"name": name, "brief": bf.name, "tries": tries, "files": files, "tries_done": 0},
                  total=tries, message="Lần 1 đang chạy")
        job.on_end = _agent_end if after is None else (lambda j: (_agent_end(j), after(j)))
        # việc mới của agent: đặt lại số lần render thử mỗi shot (robo_render.mjs đếm trong agents/out_<NAME>);
        # các lần thử lại bên trong run_agent.sh (resume) vẫn dùng chung bộ đếm
        (ad / f"out_{name}" / ".test_counts.json").unlink(missing_ok=True)
        cmd = [GIT_BASH, "agents/run_agent.sh", f"agents/{bf.name}", name, str(tries)]
        if effort:
            job.params["effort"] = effort
        env = {"AGENT_EFFORT": effort} if effort else {}
        if read:  # Gemini (agy) chạy ngầm chỉ đọc được trong project: mở thêm quyền CHỈ ĐỌC cho các chỗ brief bắt đọc
            env["AGENT_AGY_ALLOW"] = ",".join(f"read_file({Path(p).as_posix()})" for p in read)
        agy_out = modelfwd.agy_out()  # agy hết hạn mức: chạy qua cliproxy, không giới hạn giờ (không có ai làm thay)
        env["AGENT_KIRO_LIMIT"] = "0" if agy_out else str(60 * KIRO_LIMIT.get(name, KIRO_LIMIT[""]))
        if not agy_out and (modelfwd.kiro_down() or (ad / USE_AGY).exists()):  # Kiro vừa sập / quá chậm: khởi động thẳng bằng model dự phòng thay vì chờ lại
            env["AGENT_START_FALLBACK"] = "1"
            job.params["start_fallback"] = True
        return jobs._start(job, cmd, d, _agent_line, env=env or None)


# ---------- log trực tiếp ----------

_CACHE: dict[str, tuple[int, list]] = {}
_CACHE_LOCK = threading.Lock()


def _transcript_dir(project: str) -> Path:
    return CLAUDE_PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", str(project_dir(project)))


def _rel(p: str, root: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(root)).replace("\\", "/")
    except (ValueError, OSError):
        return p


def _one_line(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n - 1] + "…"


def _summarize(d: dict, root: Path) -> list[dict]:
    t = d.get("type")
    ts = d.get("timestamp")
    out = []
    if t == "system" and d.get("subtype") == "api_error":
        e = d.get("error") or {}
        msg = e.get("formatted") or e.get("message") or "lỗi API"
        retry = f" (thử lại {d['retryAttempt']}/{d['maxRetries']})" if d.get("retryAttempt") else ""
        out.append({"t": ts, "kind": "api", "text": _one_line(msg, 240) + retry})
    elif t in ("assistant", "user") and not d.get("isSidechain"):
        content = (d.get("message") or {}).get("content")
        if isinstance(content, str):
            return out
        for b in content or []:
            bt = b.get("type")
            if t == "assistant" and bt == "tool_use":
                inp = b.get("input") or {}
                name = b.get("name", "?")
                if "file_path" in inp:
                    arg = _rel(inp["file_path"], root)
                elif "command" in inp:
                    arg = inp["command"]
                elif "pattern" in inp:
                    arg = inp["pattern"]
                else:
                    arg = json.dumps(inp, ensure_ascii=False)
                out.append({"t": ts, "kind": "use", "text": f"{name}: {_one_line(arg, 200)}"})
            elif t == "assistant" and bt == "text" and b.get("text", "").strip():
                txt = b["text"]
                out.append({"t": ts, "kind": "api" if txt.startswith("API Error") else "text",
                            "text": _one_line(txt, 300)})
            elif t == "user" and bt == "tool_result" and b.get("is_error"):
                c = b.get("content")
                if isinstance(c, list):
                    c = " ".join(x.get("text", "") for x in c if isinstance(x, dict))
                out.append({"t": ts, "kind": "err", "text": _one_line(c or "lỗi", 240)})
    return out


def _parse(path: Path, root: Path) -> list[dict]:
    key = str(path)
    with _CACHE_LOCK:
        offset, entries = _CACHE.get(key, (0, []))
        try:
            size = path.stat().st_size
        except OSError:
            return entries
        if size < offset:  # file bị ghi lại từ đầu
            offset, entries = 0, []
        if size > offset:
            with open(path, "rb") as f:
                f.seek(offset)
                chunk = f.read(size - offset)
            end = chunk.rfind(b"\n") + 1
            for raw in chunk[:end].splitlines():
                try:
                    entries.extend(_summarize(json.loads(raw), root))
                except ValueError:
                    continue
            offset += end
            entries = entries[-3000:]
        _CACHE[key] = (offset, entries)
        return entries


def _matches_brief(path: Path, name: str) -> bool:
    needle = f"agents/brief_{name}.md".encode()
    try:
        with open(path, "rb") as f:
            head = f.read(20000)
    except OSError:
        return False
    return needle in head and (b"Read " + needle) in head


def _sessions(project: str, name: str, job: Job | None) -> list[Path]:
    tdir = _transcript_dir(project)
    if not tdir.is_dir():
        return []
    if job:  # phiên tạo ra sau lúc bắt đầu job, có prompt đọc brief này
        since = job.started - 5
        cands = [p for p in tdir.glob("*.jsonl") if p.stat().st_mtime >= since]
        found = [p for p in cands if _born(p) >= since and _matches_brief(p, name)]
        return sorted(found, key=_born)
    # không có job trong bộ nhớ: lấy các phiên của lần chạy gần nhất qua <X>_tryN.json
    ad = project_dir(project) / "agents"
    tries = sorted(ad.glob(f"{name}_try[0-9]*.json"), key=lambda p: p.stat().st_mtime)
    t1 = ad / f"{name}_try1.json"
    if t1.exists():
        tries = [p for p in tries if p.stat().st_mtime >= t1.stat().st_mtime]
    out = []
    for p in tries:
        sid = (_read_json(p) or {}).get("session_id", "")
        if re.fullmatch(r"[0-9a-f-]{36}", sid) and (tdir / f"{sid}.jsonl").is_file():
            out.append(tdir / f"{sid}.jsonl")
    return out


def _born(p: Path) -> float:
    st = p.stat()
    return getattr(st, "st_birthtime", st.st_ctime)


def _tail(path: Path, n: int) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(max(path.stat().st_size - n, 0))
            return f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def agent_log(project: str, name: str, since: int = 0) -> dict:
    _check_name(name)
    ad = _agents_dir(project)
    root = project_dir(project)
    job = _agent_job(project, name)
    sessions = _sessions(project, name, job)
    entries = []
    for i, s in enumerate(sessions):
        entries.append({"t": None, "kind": "session", "text": f"— phiên {i + 1}: {s.stem[:8]} —"})
        entries.extend(_parse(s, root))
    err = _tail(ad / f"{name}.err", 3000)
    progress = _tail(ad / f"progress_{name}.md", 6000)
    result = _result(ad, name)
    running = bool(job and job.status == "running")
    # lỗi hiện tại: lúc đang chạy xem các mục cuối của transcript, xong rồi thì xem <X>.json + .err
    recent = " ".join(e["text"] for e in entries[-6:] if e["kind"] in ("api", "err"))
    problem = classify(recent) if running else (result or {}).get("problem") or classify(err)
    return {"name": name, "job": _job_view(job), "entries": entries[since:], "next": len(entries),
            "sessions": [s.stem for s in sessions], "err": err, "progress": progress, "result": result,
            "problem": problem, "images": _images(ad, name), "now": time.time(), "warn_after": WARN_AFTER}


def _epoch(ts) -> float | None:
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def activity(project: str, name: str, job: Job | None) -> dict | None:
    """Việc agent làm gần nhất (dòng cuối transcript phiên đang chạy): {"t": epoch, "kind", "text"}."""
    if not job or job.status != "running":
        return None
    try:
        sessions = _sessions(project, name, job)
    except OSError:
        return None
    if not sessions:
        return None
    root = project_dir(project)
    for e in reversed(_parse(sessions[-1], root)):
        if e["kind"] != "session":
            return {"t": _epoch(e["t"]), "kind": e["kind"], "text": e["text"], "n": len(sessions)}
    return {"t": None, "kind": "session", "text": "đang mở phiên", "n": len(sessions)}
