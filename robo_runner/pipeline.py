"""Quy trình tự động: ý tưởng → WRITER viết kịch bản → duyệt → giọng → DIRECTOR → agent cảnh → test → duyệt hình.

Trạng thái lưu ở STATE_ROOT/<p>/pipeline.json nên khởi động lại runner vẫn còn. Chuyển bước bằng callback khi job
kết thúc (agents.start_agent(after=...), tts.start(on_end=...), jobs.start_test(on_end=...)), không có vòng poll;
riêng hàng đợi agent cảnh có thêm hẹn giờ nhẹ khi phải chờ chỗ trống do agent của project khác. Mỗi callback kiểm job
id để bỏ qua job cũ (đã hủy / chạy lại).
"""

import ast
import json
import os
import re
import shutil
import string
import threading
import time
from pathlib import Path

import agents
import audio
import jobs
import publish
import scaffold
import scripttext
import studio
import tts
from jobs import Busy, Job
from projects import PROJECT_RE, ROBO_ROOT, ProjectError, duration, project_dir, shots, state_dir
from sheet import make_sheet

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
RUNNABLE = {"ideas", "script", "tts", "direct", "scenes", "test", "sheet",
            "full", "sound", "audio", "captions", "compose", "publish"}  # bước chạy / chạy lại được
SKIPPABLE = {"sound", "audio", "captions", "publish"}  # lỗi thì cho bỏ qua, đi tiếp bước sau
AFTER_SHOTS = STEPS[STEPS.index("full"):]

DIRECTOR = "DIRECTOR"
DIRECTOR_TRIES = 2
SCENE_TRIES = 3
SCENE_PROXY_RELAUNCH = 2  # agent hỏng vì proxy (400 orphaned tool_result) sau đủ số lần thử: tự chạy lại tối đa N lần
SCENE_RELAUNCH = 2  # agent báo xong nhưng thiếu file shot (thường do bị ngắt rồi chỉ phân tích): tự chạy lại tối đa N lần
SOUND = "SOUND"
SOUND_TRIES = 2
PUBLISHER = "PUBLISHER"
PUBLISHER_TRIES = 2
RESERVED = {WRITER, DIRECTOR, SOUND, PUBLISHER}  # brief không phải agent cảnh
EFFORT = {WRITER: "medium", DIRECTOR: "medium", SOUND: "medium", PUBLISHER: "medium"}
SCENE_EFFORT = "high"
FULL_RES = 100
KEY_RE = re.compile(r"^KEY\s*=\s*\{", re.M)
MAX_SHOTS_PER_AGENT = 6
TEST_RES = 40
WAIT_RETRY = 30  # giây: thử xếp lượt lại khi agent của project khác chiếm hết chỗ
ROW_RE = re.compile(r"^\|\s*(\d{1,3})\s*\|", re.M)
SHOT_FILE_RE = re.compile(r"shots/(s\d{2})\.py")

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


def _agent(project: str, name: str, tries: int, after) -> jobs.Job:
    """Chạy agent với effort theo loại: agent lên kế hoạch/viết chữ dùng medium (nhanh hơn nhiều), agent dựng cảnh
    giữ high vì phải render, xem ảnh và sửa nhiều vòng."""
    agents.patch_runner(project)
    return agents.start_agent(project, name, tries, after=after, effort=EFFORT.get(name, SCENE_EFFORT))


def _brief(project: str, template: str, name: str = WRITER, **values) -> None:
    tpl = string.Template((TEMPLATES / template).read_text(encoding="utf-8"))
    text = tpl.substitute(workdir=project_dir(project).as_posix(), **values)
    _write_text(project_dir(project) / "agents" / f"brief_{name}.md", text)


def _run_ideas(project: str, s: dict) -> None:
    kw = s["input"]["text"]
    block = (f"Keywords from the user (all 5 ideas must clearly build on them): {kw}" if kw else
             "No keywords given: follow the channel's usual format exactly (WORKFLOW.md §1). Each idea is ONE "
             "\"Nếu… thì sao?\" sentence: one strange rule changes the everyday world (gravity, rain, money, "
             "time, food, animals, school, jobs, weather, holidays…), told by one calm, witty narrator over "
             "~45–65 s, with 3–4 concrete funny situations and a twist ending that flips the rule. Choose 5 "
             "clearly different rules yourself; titles are short, catchy Vietnamese like the existing projects.")
    (project_dir(project) / "ideas.json").unlink(missing_ok=True)
    _brief(project, "writer_ideas.md", seconds=s["input"]["seconds"], keywords_block=block,
           mood=s["input"]["mood"], existing=_existing(project))
    job = _agent(project, WRITER, WRITER_TRIES, lambda j: _ideas_end(project, j))
    _set(s, "ideas", "running", job=job.id)
    s["message"] = "WRITER đang nghĩ 5 ý tưởng"


def _run_script(project: str, s: dict) -> None:
    sec = s["input"]["seconds"]
    _brief(project, "writer_script.md", idea=s["idea"], mood=s["input"]["mood"], seconds=sec,
           words=round(sec * scripttext.WORDS_PER_SEC), checker=CHECKER)
    job = _agent(project, WRITER, WRITER_TRIES, lambda j: _script_end(project, j))
    _set(s, "script", "running", job=job.id)
    s["message"] = "WRITER đang viết kịch bản"


def _run_tts(project: str, s: dict) -> None:
    job = tts.start(project, on_end=lambda j: _tts_end(project, j))
    _set(s, "tts", "running", job=job.id)
    s["message"] = "Đang tạo giọng VieNeu"


# ---------- DIRECTOR ----------

def _samples(project: str) -> None:
    """Chép mẫu định dạng (shotlist, brief, 2 file shot) từ project mẫu vào agents/samples/ (chỉ đọc project mẫu)."""
    src = ROBO_ROOT / scaffold.TEMPLATE
    out = project_dir(project) / "agents" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    for rel in ("shotlist.md", "agents/brief_common.md", "agents/brief_A.md"):
        if (src / rel).is_file():
            shutil.copyfile(src / rel, out / Path(rel).name)
    sh = shots(src) if (src / "shots").is_dir() else []
    for x in dict.fromkeys(sh[:1] + sh[len(sh) // 2:len(sh) // 2 + 1]):
        shutil.copyfile(src / "shots" / f"{x}.py", out / f"shot_{x}.py")


def kit_catalogue(d: Path) -> str:
    """Danh mục hàm/hằng của shots/kit_*.py (chữ ký + dòng đầu docstring) để DIRECTOR khỏi phải đọc/grep từng kit."""
    out = ["# shots/kit_*.py catalogue (auto-extracted; `from shots.kit_x import name`). Private helpers (_x) omitted.",
           "Use these names as-is; read a kit file only if you need the exact geometry of one helper.", ""]
    for f in sorted((d / "shots").glob("kit_*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as e:
            out += [f"## shots/{f.name}", f"(không đọc được: {e})", ""]
            continue
        out.append(f"## shots/{f.name}")
        if doc := ast.get_docstring(tree):
            out.append(_one(doc, 300))
        consts = [n.id for x in tree.body if isinstance(x, ast.Assign) for n in x.targets
                  if isinstance(n, ast.Name) and n.id.isupper() and not n.id.startswith("_")]
        if consts:
            out.append("Constants/materials: " + ", ".join(dict.fromkeys(consts)))
        for x in tree.body:
            if isinstance(x, (ast.FunctionDef, ast.ClassDef)) and not x.name.startswith("_"):
                sig = f"class {x.name}" if isinstance(x, ast.ClassDef) else f"def {x.name}({ast.unparse(x.args)})"
                doc = ast.get_docstring(x)
                out.append(f"- `{sig}`" + (f" — {_one(doc, 200)}" if doc else ""))
        out.append("")
    return "\n".join(out)


def _one(s: str, n: int) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1] + "…"


def write_kits(project: str) -> None:
    d = project_dir(project)
    _write_text(d / "agents" / "KITS.md", kit_catalogue(d))


def _scene_briefs(project: str) -> list[Path]:
    ad = project_dir(project) / "agents"
    return [b for b in sorted(ad.glob("brief_*.md"))
            if agents.NAME_RE.fullmatch(b.stem[6:]) and b.stem[6:] not in RESERVED]


def _run_direct(project: str, s: dict) -> None:
    d = project_dir(project)
    for f in ("script.txt", "words.json", "vieneu/starts.json"):
        if not (d / f).is_file():
            raise ProjectError(f"Thiếu {f} (chạy lại bước tạo giọng)")
    dur = duration(d)
    if not dur:
        raise ProjectError("Không đọc được DUR trong build2.py")
    for b in _scene_briefs(project):  # brief cũ của lần DIRECTOR trước
        b.unlink()
    _samples(project)
    write_kits(project)
    _brief(project, "director.md", name=DIRECTOR, seconds=f"{dur:g}", n_shots=max(4, round(dur / 2.2)),
           blender=str(jobs.BLENDER).replace("\\", "/"))
    job = _agent(project, DIRECTOR, DIRECTOR_TRIES, lambda j: _direct_end(project, j))
    _set(s, "direct", "running", job=job.id)
    s["steps"]["direct"]["invalid"] = False
    s["message"] = "DIRECTOR đang viết shotlist và chia việc cho agent cảnh"


def direction_problems(project: str) -> tuple[list[str], dict[str, list[str]]]:
    """Kiểm shotlist.md + brief agent cảnh. Trả (lỗi, {agent: [sNN…]} theo thứ tự shot)."""
    d = project_dir(project)
    try:
        text = (d / "shotlist.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ["Thiếu shotlist.md"], {}
    probs = []
    nums = [int(n) for n in ROW_RE.findall(text)]
    if not nums:
        probs.append("shotlist.md không có bảng shot (dòng dạng | 1 | …)")
    elif nums != list(range(1, len(nums) + 1)):
        probs.append("Số thứ tự shot trong shotlist.md phải liên tục 1, 2, 3, …")
    elif len(nums) > 99:
        probs.append("Quá 99 shot")
    want = [f"s{n:02d}" for n in nums if n <= 99]
    if not (d / "agents" / "brief_common.md").is_file():
        probs.append("Thiếu agents/brief_common.md")
    owner: dict[str, str] = {}
    plan: dict[str, list[str]] = {}
    for b in _scene_briefs(project):
        name = b.stem[6:]
        files = agents.brief_files(agents._title(b))
        if not files:
            probs.append(f"brief_{name}.md: tiêu đề thiếu '(create ONLY these shots/sNN.py files)' hoặc danh sách shot")
            continue
        if bad := [f for f in files if not SHOT_FILE_RE.fullmatch(f)]:
            probs.append(f"brief_{name}.md: file không phải shot: {', '.join(bad)}")
        sh = [m.group(1) for f in files if (m := SHOT_FILE_RE.fullmatch(f))]
        if len(sh) > MAX_SHOTS_PER_AGENT:
            probs.append(f"brief_{name}.md: {len(sh)} shot (tối đa {MAX_SHOTS_PER_AGENT})")
        for x in sh:
            if x in owner:
                probs.append(f"{x} nằm trong cả brief_{owner[x]}.md và brief_{name}.md")
            else:
                owner[x] = name
        if sh:
            plan[name] = sh
    if not plan:
        probs.append("Không có brief agent cảnh nào (agents/brief_A.md …)")
    if missing := [x for x in want if x not in owner]:
        probs.append(f"Shot chưa giao cho agent nào: {', '.join(missing)}")
    if extra := sorted(set(owner) - set(want)):
        probs.append(f"Brief giao shot không có trong shotlist.md: {', '.join(extra)}")
    plan = dict(sorted(plan.items(), key=lambda kv: min(kv[1])))
    return probs, plan


def _restamp_script(project: str) -> None:
    """DIRECTOR ghi shotlist.md làm duyệt kịch bản (theo dõi cả shotlist) hiện "đã đổi"; kịch bản không đổi thì
    ghi lại mốc duyệt (user đã cho phép chạy tự động sau khi duyệt)."""
    appr = studio.state(project)["approvals"]["script"]
    if appr and "script.txt" not in appr["changed"]:
        studio.approve(project, "script", True)


def _accept_direction(project: str, s: dict) -> bool:
    probs, plan = direction_problems(project)
    if probs:
        _set(s, "direct", "failed", error="; ".join(probs[:8]) + (" …" if len(probs) > 8 else ""))
        s["steps"]["direct"]["invalid"] = True
        s["message"] = (f"Shotlist/brief chưa hợp lệ ({len(probs)} lỗi). Sửa tay ở tab Kịch bản/Agent rồi bấm "
                        "Chạy lại (hợp lệ thì đi tiếp, không chạy lại DIRECTOR), hoặc xoá shotlist.md để DIRECTOR viết lại")
        _save(project, s)
        return False
    _set(s, "direct", "ok")
    _restamp_script(project)
    s["scenes"] = {"order": list(plan), "wait": "", "cancel": False,
                   "agents": {n: {"shots": sh, "status": "pending", "job": None, "error": None,
                                  "started": None, "ended": None} for n, sh in plan.items()}}
    _advance(project, s, "scenes")
    return True


def _direct_end(project: str, job: Job) -> None:
    with _LOCK:
        if s := _current(project, "direct", job):
            _accept_direction(project, s)


# ---------- agent cảnh: hàng đợi tối đa agents.MAX_AGENTS ----------

_TIMERS: dict[str, threading.Timer] = {}


def _wake_later(project: str) -> None:
    t = _TIMERS.get(project)
    if t and t.is_alive():
        return
    t = threading.Timer(WAIT_RETRY, _tick, (project,))
    t.daemon = True
    _TIMERS[project] = t
    t.start()


def _tick(project: str) -> None:
    with _LOCK:
        s = _load(project)
        if s and s["step"] == "scenes" and s["steps"]["scenes"]["status"] == "running":
            _fill(project, s)
            _save(project, s)


def _run_scenes(project: str, s: dict) -> None:
    sc = s.get("scenes")
    if not sc or not sc.get("agents"):
        raise ProjectError("Chưa có kế hoạch agent cảnh (chạy lại DIRECTOR)")
    d = project_dir(project)
    for a in sc["agents"].values():
        if a["status"] == "ok":
            continue
        if all((d / "shots" / f"{x}.py").is_file() for x in a["shots"]):
            # đã có đủ file shot (agent lỗi sau khi ghi xong, hoặc user chạy tay ở tab Agent): không chạy đè
            a.update(status="ok", job=None, error=None, relaunch=0,
                     note="Đã có đủ file shot → coi như xong (không chạy lại)")
            continue
        a.update(status="pending", job=None, error=None, started=None, ended=None, relaunch=0, proxy_relaunch=0,
                 note=None)
    sc["cancel"] = False
    _set(s, "scenes", "running")
    _fill(project, s)


def _fill(project: str, s: dict) -> None:
    """Chạy các agent đang chờ khi còn chỗ. Một agent lỗi không chặn các agent khác (shot của chúng độc lập);
    chỉ dừng xếp lượt khi đang hủy."""
    sc = s["scenes"]
    sc["wait"] = ""
    stop = bool(sc.get("cancel"))
    for name in sc["order"]:
        a = sc["agents"][name]
        if stop or a["status"] != "pending":
            continue
        try:
            job = _agent(project, name, SCENE_TRIES, lambda j, n=name: _scene_end(project, n, j))
        except Busy as e:
            sc["wait"] = str(e)
            break
        except (ProjectError, OSError) as e:
            a.update(status="failed", error=str(e), ended=time.time())
            continue
        a.update(status="running", job=job.id, error=None, started=time.time(), ended=None)
    _scenes_status(project, s)


def _scenes_status(project: str, s: dict) -> None:
    sc = s["scenes"]
    items = list(sc["agents"].values())
    n = len(items)
    count = {k: sum(a["status"] == k for a in items) for k in ("ok", "running", "pending", "failed", "cancelled")}
    if count["running"]:
        s["message"] = (f"Agent cảnh: {count['ok']}/{n} xong, {count['running']} đang chạy, {count['pending']} chờ"
                        + (f", {count['failed']} lỗi (chạy lại sau khi các agent khác xong)" if count["failed"] else "")
                        + (f" ({sc['wait']})" if sc.get("wait") and count["pending"] else ""))
        return
    if count["ok"] == n:
        _set(s, "scenes", "ok")
        s["message"] = f"{n} agent cảnh đã xong"
        _advance(project, s, "test")
        return
    if count["pending"] and not sc.get("cancel"):
        # còn agent chờ nhưng không có agent nào của project này chạy: chỗ bị project khác chiếm
        s["message"] = (f"Agent cảnh: {count['ok']}/{n} xong" + (f", {count['failed']} lỗi" if count["failed"] else "")
                        + f", đang chờ chỗ trống ({sc.get('wait') or 'đang xếp lượt'})")
        _wake_later(project)
        return
    if count["failed"]:
        errs = [f"{name}: {a['error']}" for name, a in sc["agents"].items() if a["status"] == "failed"]
        _set(s, "scenes", "failed", error="; ".join(errs)[:1500])
        s["message"] = (f"{count['failed']} agent cảnh lỗi. Xem log ở tab Agent; Chạy lại sẽ chạy lại các agent "
                        "chưa xong (agent đã xong giữ nguyên)")
        return
    if count["cancelled"] or sc.get("cancel"):
        _set(s, "scenes", "cancelled", error="Đã hủy")
        s["message"] = "Đã hủy các agent cảnh; Chạy lại sẽ chạy tiếp các agent chưa xong"
        return
    # còn agent chờ nhưng không có agent nào của project này chạy: chỗ bị project khác chiếm
    s["message"] = f"Agent cảnh: {count['ok']}/{n} xong, đang chờ chỗ trống ({sc.get('wait') or 'đang xếp lượt'})"
    _wake_later(project)


def _scene_end(project: str, name: str, job: Job) -> None:
    with _LOCK:
        s = _load(project)
        if not s or s["step"] != "scenes" or s["steps"]["scenes"]["status"] != "running":
            return
        a = s.get("scenes", {}).get("agents", {}).get(name)
        if not a or a["job"] != job.id or a["status"] != "running":
            return
        d = project_dir(project)
        if job.status == "cancelled":
            a.update(status="cancelled", error="Đã hủy")
        elif job.status != "done":
            res = agents._result(d / "agents", name) or {}
            n = a.get("proxy_relaunch", 0)
            if (res.get("problem") or {}).get("code") == "orphaned" and n < SCENE_PROXY_RELAUNCH and not sc_cancelled(s):
                a.update(status="pending", job=None, error=None, proxy_relaunch=n + 1,
                         note=f"Proxy báo 400 orphaned tool_result ở cả {SCENE_TRIES} lần thử → tự chạy lại phiên mới "
                              f"({n + 1}/{SCENE_PROXY_RELAUNCH})")
                _fill(project, s)
                _save(project, s)
                return
            a.update(status="failed", error=job.message + (f" (đã tự chạy lại {n} lần vì lỗi proxy)" if n else ""))
        elif missing := [x for x in a["shots"] if not (d / "shots" / f"{x}.py").is_file()]:
            n = a.get("relaunch", 0)
            if n < SCENE_RELAUNCH and not sc_cancelled(s):
                a.update(status="pending", job=None, error=None, relaunch=n + 1,
                         note=f"Lần trước agent dừng khi còn thiếu {', '.join(missing)} → tự chạy lại ({n + 1}/{SCENE_RELAUNCH})")
                _fill(project, s)
                _save(project, s)
                return
            a.update(status="failed", error=f"Agent xong nhưng thiếu {', '.join(missing)}"
                     + (f" (đã tự chạy lại {n} lần)" if n else ""))
        else:
            a.update(status="ok", error=None)
        a["ended"] = time.time()
        _fill(project, s)
        _save(project, s)


def sc_cancelled(s: dict) -> bool:
    return bool(s.get("scenes", {}).get("cancel"))


def _cancel_scenes(project: str, s: dict) -> None:
    sc = s["scenes"]
    sc["cancel"] = True
    for a in sc["agents"].values():
        if a["status"] != "running":
            continue
        job = jobs.JOBS.get(a["job"] or "")
        if job and job.status == "running":
            jobs.cancel(job.id)  # callback ghi "cancelled"
        else:
            a.update(status="cancelled", error="Đã hủy", ended=time.time())
    _scenes_status(project, s)


# ---------- render test + contact sheet ----------

def _plan_shots(s: dict) -> list[str]:
    return sorted(x for a in (s.get("scenes") or {}).get("agents", {}).values() for x in a["shots"])


def _run_test(project: str, s: dict) -> None:
    job = jobs.start_test(project, _plan_shots(s), TEST_RES, on_end=lambda j: _test_end(project, j))
    _set(s, "test", "running", job=job.id)
    s["message"] = "Đang render test các shot"


def _test_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "test", job)):
            return
        _set(s, "test", "ok")
        s["test_failed"] = sorted(job.failed)
        _advance(project, s, "sheet")


def _run_sheet(project: str, s: dict) -> None:
    s["sheet"] = make_sheet(project)
    _set(s, "sheet", "ok")
    _set(s, "approve_shots", "waiting")
    bad = s.get("test_failed") or []
    s["message"] = ("Chấm từng shot ở tab Chấm hình rồi bấm Duyệt hình" if not bad else
                    f"{len(bad)} shot lỗi khi dựng ({', '.join(bad[:8])}): chạy lại agent của shot đó ở tab Agent, "
                    "render test lại ở tab Chấm hình, rồi chấm và duyệt hình")


# ---------- GĐ6c: sau duyệt hình tự chạy full → SOUND → âm thanh → phụ đề → ghép → soạn đăng ----------

_HANDOFF: set[str] = set()  # job đã thoát, đang chờ chuyển sang bước sau (reconcile không coi là mất job)
HANDOFF_WAIT = 60  # giây


def _on(project: str, step: str, fn):
    """Callback on_end cho một bước: kiểm job còn là job của bước, rồi fn(project, s, job) dưới _LOCK.

    on_end chạy khi job còn `finishing` (jobs._running vẫn tính là đang chạy) nên job bước sau (cùng loại Blender /
    audio / compose) sẽ báo Busy; khi đó chuyển bước trong thread riêng, chờ job cũ xong hẳn."""
    def go(job: Job) -> None:
        try:
            with _LOCK:
                if s := _current(project, step, job):
                    fn(project, s, job)
        finally:
            _HANDOFF.discard(job.id)

    def cb(job: Job) -> None:
        _HANDOFF.add(job.id)
        if not job.finishing:
            go(job)
            return

        def wait() -> None:
            end = time.time() + HANDOFF_WAIT
            while job.finishing and time.time() < end:
                time.sleep(0.05)
            go(job)
        threading.Thread(target=wait, daemon=True).start()
    return cb


def _run_full(project: str, s: dict) -> None:
    job = jobs.start_full(project, FULL_RES, "frames", on_end=_on(project, "full", _full_end))
    _set(s, "full", "running", job=job.id)
    s["message"] = "Đang render full (Blender)"


def _full_end(project: str, s: dict, job: Job) -> None:
    _set(s, "full", "ok")
    _advance(project, s, "sound")


def _run_sound(project: str, s: dict) -> None:
    d = project_dir(project)
    dur = duration(d)
    if not dur:
        raise ProjectError("Không đọc được DUR trong build2.py")
    for f in ("make_captions.py", "words.json", "vieneu/starts.json", "voice.m4a"):
        if not (d / f).is_file():
            raise ProjectError(f"Thiếu {f}")
    src = ROBO_ROOT / scaffold.TEMPLATE / "audio" / "make_audio.py"
    if src.is_file():
        (d / "agents" / "samples").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, d / "agents" / "samples" / "make_audio.py")
    (d / "audio").mkdir(exist_ok=True)
    _brief(project, "sound.md", name=SOUND, seconds=f"{dur:g}",
           python=str(audio.PYTHON).replace("\\", "/"))
    job = _agent(project, SOUND, SOUND_TRIES, _on(project, "sound", _sound_end))
    _set(s, "sound", "running", job=job.id)
    s["message"] = "SOUND đang soạn nhạc nền, SFX và từ khoá phụ đề"


def sound_problems(project: str, since: float) -> list[str]:
    d = project_dir(project)
    probs = []
    f = d / "audio" / "make_audio.py"
    if not f.is_file():
        probs.append("SOUND không ghi audio/make_audio.py")
    elif f.stat().st_mtime < since:
        probs.append("audio/make_audio.py không được ghi lại trong lần chạy này")
    try:
        if not KEY_RE.search((d / "make_captions.py").read_text(encoding="utf-8", errors="replace")):
            probs.append("make_captions.py chưa có dòng KEY = {...}")
    except OSError:
        probs.append("Thiếu make_captions.py")
    return probs


def _sound_end(project: str, s: dict, job: Job) -> None:
    if probs := sound_problems(project, (s["steps"]["sound"].get("started") or 0) - 1):
        _set(s, "sound", "failed", error="; ".join(probs))
        s["message"] = "SOUND chưa xong: " + "; ".join(probs) + " (Chạy lại, hoặc sửa tay rồi Bỏ qua)"
        _save(project, s)
        return
    _set(s, "sound", "ok")
    _advance(project, s, "audio")


AUDIO_SUBS = ("make", "mix")


def _audio_sub(project: str, s: dict, sub: str) -> None:
    job = audio.start(project, sub, after=_on(project, "audio", _audio_end))
    st = s["steps"]["audio"]
    if st["status"] != "running":
        _set(s, "audio", "running", job=job.id)
    st["job"] = job.id
    s["audio_sub"] = sub
    s["message"] = "Âm thanh: " + ("tạo nhạc nền + SFX" if sub == "make" else "trộn giọng + nhạc + SFX, đo LUFS")


def _run_audio(project: str, s: dict) -> None:
    _audio_sub(project, s, "make")


def _audio_end(project: str, s: dict, job: Job) -> None:
    if s.get("audio_sub") == "make":
        try:
            _audio_sub(project, s, "mix")
        except (Busy, ProjectError, OSError) as e:
            _set(s, "audio", "failed", error=str(e))
            s["message"] = f"Không trộn được âm thanh: {e}"
        _save(project, s)
        return
    _set(s, "audio", "ok")
    lufs = (audio._load(project).get("lufs") or {}).get("mix") or {}
    s["lufs"] = {k: lufs.get(k) for k in ("i", "lra", "tp")}
    try:
        off = abs(float(lufs.get("i")) - audio.LUFS_TARGET) > audio.LUFS_TOL
    except (TypeError, ValueError):
        off = True
    s["warnings"] = [w for w in s.get("warnings", []) if "LUFS" not in w]
    if off:
        s["warnings"].append(f"Độ to {lufs.get('i')} LUFS lệch mục tiêu {audio.LUFS_TARGET:g}; kiểm ở tab Âm thanh")
    _advance(project, s, "captions")


def _run_captions(project: str, s: dict) -> None:
    job = audio.start(project, "captions", after=_on(project, "captions", _captions_end))
    _set(s, "captions", "running", job=job.id)
    s["message"] = "Đang tạo phụ đề"


def _captions_end(project: str, s: dict, job: Job) -> None:
    _set(s, "captions", "ok")
    _advance(project, s, "compose")


def _run_compose(project: str, s: dict) -> None:
    job = jobs.start_compose(project, "frames", False, on_end=_on(project, "compose", _compose_end))
    _set(s, "compose", "running", job=job.id)
    s["message"] = "Đang ghép mp4"


def _compose_end(project: str, s: dict, job: Job) -> None:
    _set(s, "compose", "ok")
    _advance(project, s, "publish")


def _title_of(project: str) -> str:
    try:
        t = json.loads((state_dir(project) / "meta.json").read_text(encoding="utf-8")).get("title")
        return t.strip() if isinstance(t, str) and t.strip() else project
    except (OSError, ValueError, AttributeError):
        return project


def set_title(project: str, title: str) -> None:
    """Ghi tiêu đề vào meta.json nếu project chưa có (tạo không tên → lấy tên ý tưởng được chọn)."""
    title = " ".join((title or "").split())[:120]
    f = state_dir(project) / "meta.json"
    try:
        meta = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(meta, dict):
            meta = {}
    except (OSError, ValueError):
        meta = {}
    if not title or (isinstance(meta.get("title"), str) and meta["title"].strip()):
        return
    meta["title"] = title
    _write_text(f, json.dumps(meta, ensure_ascii=False))


def _run_publish(project: str, s: dict) -> None:
    d = project_dir(project)
    (d / "publish_draft.json").unlink(missing_ok=True)
    _brief(project, "publisher.md", name=PUBLISHER, title_max=publish.TITLE_MAX)
    job = _agent(project, PUBLISHER, PUBLISHER_TRIES, _on(project, "publish", _publish_end))
    _set(s, "publish", "running", job=job.id)
    s["message"] = "PUBLISHER đang soạn tiêu đề, mô tả, tag"


def parse_draft(raw: str, heading: str) -> dict:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("publish_draft.json phải là object")
    title = str(data.get("title") or "").strip()
    if not title:
        raise ValueError("thiếu title")

    def strs(v, n, lim):
        return [str(x).strip()[:lim] for x in v if str(x).strip()][:n] if isinstance(v, list) else []
    return {"heading": heading[:publish.FIELDS["heading"]], "title": title[:publish.FIELDS["title"]],
            "alts": strs(data.get("alts"), 10, 300),
            "description": str(data.get("description") or "").strip()[:publish.FIELDS["description"]],
            "tags": [t.lstrip("#").strip() for t in strs(data.get("tags"), 60, 100) if t.lstrip("#").strip()],
            "thumb_prompt": ""}


def _publish_end(project: str, s: dict, job: Job) -> None:
    try:
        raw = (project_dir(project) / "publish_draft.json").read_text(encoding="utf-8")
        draft = parse_draft(raw, _title_of(project))
        publish.save(project, draft)
    except (OSError, ValueError, ProjectError) as e:
        _set(s, "publish", "failed", error=f"Bản soạn đăng không hợp lệ: {e}")
        s["message"] = "PUBLISHER không ghi được bản soạn đăng hợp lệ (Chạy lại hoặc Bỏ qua)"
        _save(project, s)
        return
    _set(s, "publish", "ok")
    if len(draft["title"]) > publish.TITLE_MAX:
        s.setdefault("warnings", []).append(f"Tiêu đề dài hơn {publish.TITLE_MAX} ký tự; sửa ở tab Đăng")
    _finish(project, s)


def _finish(project: str, s: dict) -> None:
    s["step"], s["status"] = "publish", "done"
    s.pop("pause", None)
    s["message"] = (f"Xong: {project}.mp4 đã ghép. Xem lại ở tab Ghép, sửa bản soạn đăng ở tab Đăng rồi bấm Xuất "
                    "publish.md" + (". Lưu ý: " + " ".join(s["warnings"]) if s.get("warnings") else ""))
    _save(project, s)


RUNNERS = {"ideas": _run_ideas, "script": _run_script, "tts": _run_tts, "direct": _run_direct,
           "scenes": _run_scenes, "test": _run_test, "sheet": _run_sheet, "full": _run_full,
           "sound": _run_sound, "audio": _run_audio, "captions": _run_captions, "compose": _run_compose,
           "publish": _run_publish}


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


def _advance(project: str, s: dict, step: str) -> None:
    """Đi tiếp từ trong callback: lỗi khởi động đã được _launch ghi vào bước. Đang có yêu cầu tạm dừng thì dừng
    trước bước này (bấm Tiếp tục để chạy)."""
    if s.get("pause"):
        s.pop("pause")
        s["step"], s["status"] = step, "paused"
        s["message"] = f"Đã tạm dừng trước bước {step}; bấm Tiếp tục để chạy"
        _save(project, s)
        return
    try:
        _launch(project, s, step)
    except (Busy, ProjectError, OSError):
        return
    _auto_gate(project, s)


def _auto_gate(project: str, s: dict) -> None:
    """Chế độ tự động: tự qua cổng đang chờ (chọn ý tưởng 1, duyệt kịch bản, duyệt hình). Kịch bản còn lỗi hoặc
    có shot dựng lỗi thì dừng ở cổng, chờ user."""
    if not s.get("auto") or s["status"] != "waiting" or s["step"] not in GATES:
        return
    step = s["step"]
    try:
        if step == "pick":
            _do_pick(project, s, 0, "")
        elif step == "approve_script":
            if probs := script_problems(project):
                s["message"] = (f"Tự động dừng: kịch bản còn {len(probs)} lỗi; sửa rồi Duyệt kịch bản "
                                "(hoặc chạy lại WRITER)")
                _save(project, s)
                return
            _do_approve(project, s)
        elif step == "approve_shots":
            if bad := s.get("test_failed"):
                s["message"] = (f"Tự động dừng: {len(bad)} shot dựng lỗi ({', '.join(bad[:8])}); sửa ở tab Agent / "
                                "Chấm hình rồi Duyệt hình")
                _save(project, s)
                return
            studio.approve(project, "shots", True)
            _set(s, "approve_shots", "ok")
            _reset_from(s, "full")
            _launch(project, s, "full")
    except (Busy, ProjectError, OSError) as e:
        if s["status"] == "waiting":  # lỗi trước khi chạy bước sau (vd. còn shot chấm Lỗi): ở lại cổng
            s["message"] = f"Tự động dừng ở {step}: {e}"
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
        _auto_gate(project, s)


def _accept_ideas(project: str, s: dict) -> bool:
    """ideas.json hợp lệ, ghi sau lúc bước ideas bắt đầu -> nhận luôn, chuyển sang chọn ý tưởng."""
    f = project_dir(project) / "ideas.json"
    started = s["steps"]["ideas"].get("started") or 0
    try:
        if f.stat().st_mtime < started:
            return False
        ideas = parse_ideas(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    s["ideas"] = ideas
    _set(s, "ideas", "ok")
    _set(s, "pick", "waiting")
    s["message"] = "Chọn một ý tưởng (sửa được) rồi bấm Viết kịch bản"
    _save(project, s)
    _auto_gate(project, s)
    return True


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
        _auto_gate(project, s)


def _tts_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "tts", job)):
            return
        _set(s, "tts", "ok")
        s["dur"] = job.params.get("dur")
        _advance(project, s, "direct")


# ---------- API ----------

def _alive(job: Job | None) -> bool:
    return job is not None and (job.status == "running" or job.finishing or job.id in _HANDOFF)


def _reconcile(project: str, s: dict) -> dict:
    """Sửa trạng thái lệch: job mất do runner khởi động lại, kịch bản bị sửa sau khi duyệt."""
    changed = False
    st = s["steps"].get(s["step"], {})
    if st.get("status") == "running" and s["step"] == "scenes":
        for a in s.get("scenes", {}).get("agents", {}).values():
            job = jobs.JOBS.get(a.get("job") or "")
            if a["status"] == "running" and not _alive(job):
                a.update(status="failed", error="Mất job (runner khởi động lại)", ended=time.time())
                changed = True
        if changed:
            _scenes_status(project, s)
    elif st.get("status") == "running":
        if not _alive(jobs.JOBS.get(st.get("job") or "")):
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
    if s["step"] == "approve_shots" and s["status"] == "waiting":
        if studio.shots_approved(project):
            _set(s, "approve_shots", "ok")
            _reset_from(s, "full")
            _advance(project, s, "full")  # tự lưu
            return s
    elif s["steps"]["approve_shots"]["status"] == "ok" and s["status"] != "running":
        if not studio.shots_approved(project):
            _reset_from(s, "approve_shots")
            _set(s, "approve_shots", "waiting")
            s["message"] = "Shot đã sửa sau khi duyệt hình (hoặc bỏ duyệt): chấm và duyệt lại"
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
    out = {"pipeline": s, "steps": STEPS, "gates": sorted(GATES), "skippable": sorted(SKIPPABLE)}
    if s:
        jid = s["steps"][s["step"]].get("job") if s["step"] in s["steps"] else None
        job = jobs.JOBS.get(jid or "")
        out["job"] = agents._job_view(job)
        if job and job.kind == "agent":
            out["activity"] = agents.activity(project, job.params["name"], job)
        if s["step"] == "approve_script":
            out["script_problems"] = script_problems(project)
        if sc := s.get("scenes"):
            out["scenes"] = [{"name": n, **{k: a[k] for k in ("shots", "status", "error", "started", "ended")},
                              "note": a.get("note"),
                              "job": agents._job_view(jobs.JOBS.get(a["job"] or "")),
                              "activity": agents.activity(project, n, jobs.JOBS.get(a["job"] or ""))}
                             for n, a in sc["agents"].items()]
        if s["step"] == "direct" and s["status"] == "failed":
            out["direction_problems"] = direction_problems(project)[0]
    return out


def start(project: str, mode: str, text: str, mood: str, seconds: int, auto: bool = False) -> dict:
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
        if not old and (shots(d) or (d / "shotlist.md").exists()):
            raise ProjectError("Project đã có shot/shotlist; quy trình tự động chỉ chạy trên video mới tạo")
        if old and old["status"] == "running":
            raise Busy("Quy trình đang chạy; hủy trước khi bắt đầu lại")
        if old and old["steps"]["approve_script"]["status"] == "ok":
            raise ProjectError("Kịch bản đã duyệt; không bắt đầu lại trên project này (tạo video mới)")
        s = _new(mode, text, mood, int(seconds))
        s["auto"] = bool(auto)
        if mode == "idea":
            s["idea"] = text
            _write_text(d / "idea.md", text + "\n")
            set_title(project, text.splitlines()[0][:80])
            _set(s, "ideas", "skipped")
            _set(s, "pick", "skipped")
            _launch(project, s, "script")
        else:
            _launch(project, s, "ideas")
    return view(project)


def pick(project: str, index: int, text: str) -> dict:
    with _LOCK:
        _do_pick(project, _require(_load(project), "pick", ("waiting",)), index, text)
    return view(project)


def _do_pick(project: str, s: dict, index: int, text: str) -> None:
    if not 0 <= index < len(s["ideas"]):
        raise ProjectError("Chọn ý tưởng không hợp lệ")
    text = _clean(text, MAX_IDEA, "Ý tưởng")
    if not text:
        it = s["ideas"][index]
        text = f"{it['title']}\n{it['premise']}\n{it['pitch']}"
    s["idea"] = text
    s["picked"] = index
    set_title(project, text.splitlines()[0])  # dòng đầu = tên ý tưởng (user có thể đã sửa)
    _write_text(project_dir(project) / "idea.md", text + "\n")
    _set(s, "pick", "ok")
    _launch(project, s, "script")


def approve(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        _do_approve(project, _require(_reconcile(project, s) if s else None, "approve_script", ("waiting",)))
    return view(project)


def _do_approve(project: str, s: dict) -> None:
    if probs := script_problems(project):
        raise ProjectError("Kịch bản chưa hợp lệ: " + "; ".join(probs[:5]))
    studio.approve(project, "script", True)
    _set(s, "approve_script", "ok")
    _launch(project, s, "tts")


def set_auto(project: str, on: bool) -> dict:
    """Bật/tắt chạy tự động; bật khi đang chờ ở cổng thì đi tiếp luôn."""
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        s["auto"] = bool(on)
        _save(project, s)
        if on:
            _auto_gate(project, s)
    return view(project)


def cancel(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        if not s or s["status"] != "running":
            raise ProjectError("Quy trình không có bước nào đang chạy")
        if s["step"] == "scenes":
            _cancel_scenes(project, s)
            _save(project, s)
            return view(project)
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
        if step == "direct" and s["steps"]["direct"].get("invalid"):
            _reset_from(s, "scenes")
            if _accept_direction(project, s):  # đã sửa tay cho hợp lệ: đi tiếp, không chạy lại DIRECTOR
                return view(project)
            if (project_dir(project) / "shotlist.md").exists():
                raise ProjectError("Shotlist/brief vẫn chưa hợp lệ: " + (s["steps"]["direct"]["error"] or ""))
        s.pop("pause", None)
        if step == "ideas" and _accept_ideas(project, s):  # agent báo lỗi nhưng đã ghi đủ 5 ý tưởng
            return view(project)
        if step == "scenes":  # giữ kết quả agent đã xong
            for n in STEPS[STEPS.index("test"):]:
                s["steps"][n] = {"status": "pending", "job": None, "started": None, "ended": None, "error": None}
        else:
            _reset_from(s, step)
        _launch(project, s, step)
    return view(project)


def approve_shots(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        _require(_reconcile(project, s) if s else None, "approve_shots", ("waiting",))
        studio.approve(project, "shots", True)  # còn shot chấm Lỗi -> ProjectError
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


def pause(project: str) -> dict:
    """Bước đang chạy vẫn chạy xong; quy trình dừng trước bước kế tiếp."""
    with _LOCK:
        s = _load(project)
        if not s or s["status"] != "running":
            raise ProjectError("Quy trình không có bước nào đang chạy")
        s["pause"] = True
        s["message"] = (s.get("message") or "") + " · sẽ tạm dừng khi bước này xong"
        _save(project, s)
    return view(project)


def resume(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        if s["status"] == "running" and s.get("pause"):  # bỏ yêu cầu tạm dừng
            s.pop("pause")
            s["message"] = s.get("message", "").replace(" · sẽ tạm dừng khi bước này xong", "")
            _save(project, s)
            return view(project)
        if s["status"] != "paused" or s["step"] not in RUNNABLE:
            raise ProjectError(f"Quy trình không ở trạng thái tạm dừng ({s['step']} {s['status']})")
        s.pop("pause", None)
        _reset_from(s, s["step"])
        _launch(project, s, s["step"])
    return view(project)


def skip(project: str) -> dict:
    """Bỏ qua bước lỗi/đã hủy (chỉ các bước không bắt buộc) rồi chạy bước sau."""
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        step = s["step"]
        if s["status"] not in ("failed", "cancelled") or step not in SKIPPABLE:
            raise ProjectError(f"Không bỏ qua được bước {step} ({s['status']})")
        _set(s, step, "skipped", error=s["steps"][step].get("error"))
        s.pop("pause", None)
        if step == STEPS[-1]:
            _finish(project, s)
        else:
            _launch(project, s, STEPS[STEPS.index(step) + 1])
    return view(project)
