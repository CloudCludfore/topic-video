"""Chạy tiến trình (Blender headless, ffmpeg) làm job nền và đọc tiến độ từ log."""

import collections
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from projects import (FPS, ROBO_ROOT, ProjectError, duration, engine, frames_dir, load_test_status, project_dir,
                      save_test_status, shots, state_dir, total_frames)

BLENDER = os.getenv("BLENDER_EXE", r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe")
FFMPEG = os.getenv("FFMPEG_EXE") or shutil.which("ffmpeg") or "ffmpeg"
MAX_LOG = 4000  # số dòng log giữ trong bộ nhớ cho mỗi job
RENDER_PROCS = max(1, int(os.getenv("ROBO_RENDER_PROCS", "3")))  # số Blender render song song (render full)
CHUNK_SCRIPT = Path(__file__).with_name("chunk_render.py")
# Engine three.js: render bằng Node + Remotion (remotion/scripts/robo_render.mjs), in dòng log y như Blender
NODE = os.getenv("NODE_EXE") or shutil.which("node") or "node"
THREE_RENDER = Path(os.getenv("ROBO_THREE_RENDER") or Path(__file__).resolve().parent.parent / "remotion" / "scripts" / "robo_render.mjs")

RENDERED_RE = re.compile(r"^rendered (s\d{2})\b")
BUILT_RE = re.compile(r"^built (s\d{2})\b")
FAILED_RE = re.compile(r"^!!! FAILED (s\d{2})\b")
SAVED_RE = re.compile(r"Saved: '.*?(\d{4})\.png'")
OUT_TIME_RE = re.compile(r"^out_time_us=(\d+)")
# QC (robo_render.mjs qc): "QC khung 40/120", "QC_SUMMARY nặng=3 nhẹ=5 shots=s02,s07"
QC_PROG_RE = re.compile(r"^QC khung (\d+)/(\d+)")
QC_SUM_RE = re.compile(r"^QC_SUMMARY nặng=(\d+) nhẹ=(\d+)")
QC_RES = int(os.getenv("ROBO_QC_RES", "25"))  # % độ phân giải khi kiểm QC (ảnh bỏ đi, chỉ cần cảnh báo)
# Thư mục tạm của tiến trình con (TEMP/TMP/TMPDIR): mỗi job một thư mục <TMP_ROOT>/<job id>, xoá khi job xong.
# Mặc định nằm cạnh các project (ổ E) để profile Chrome, bundle Remotion, file tạm Blender/agent không làm đầy ổ C.
TMP_ROOT = Path(os.getenv("ROBO_TMP") or ROBO_ROOT / ".tmp").resolve()
TMP_STALE_SEC = 3600  # thư mục tạm không thuộc job đang chạy và cũ hơn mức này thì dọn


class Busy(RuntimeError):
    pass


class Full(Busy):
    """Đã đủ số agent chạy cùng lúc: chờ có chỗ rồi chạy (không phải lỗi thật)."""


@dataclass
class Job:
    id: str
    project: str
    kind: str  # test | full | compose | agent | audio
    params: dict
    status: str = "running"  # running | done | error | cancelled
    message: str = "Đang khởi động..."
    progress: float = 0.0
    done: int = 0
    total: int = 0
    eta: float | None = None
    fps: float | None = None
    started: float = field(default_factory=time.time)
    ended: float | None = None
    returncode: int | None = None
    failed: dict = field(default_factory=dict)  # shot -> traceback (job test)
    rendered: list = field(default_factory=list)
    log: list = field(default_factory=list)
    log_offset: int = 0  # số dòng đầu đã bỏ khỏi bộ nhớ
    proc: subprocess.Popen | None = None
    tmp: Path | None = None  # thư mục TEMP riêng của job
    procs: list = field(default_factory=list)  # render full chia khung: mọi tiến trình (proc = cái đầu)
    _lock: object = field(default_factory=threading.Lock)
    _tb_shot: str | None = None
    _ticks: collections.deque = field(default_factory=lambda: collections.deque(maxlen=31))
    on_end: object = None  # hàm gọi khi tiến trình kết thúc (job agent, mix)
    finishing: bool = False  # tiến trình đã thoát, on_end đang chạy: vẫn coi là đang chạy

    def public(self, since: int = 0) -> dict:
        start = max(since - self.log_offset, 0)
        return {k: getattr(self, k) for k in ("id", "project", "kind", "params", "status", "message", "progress",
                                               "done", "total", "eta", "fps", "started", "ended", "returncode",
                                               "failed", "rendered")} | {
            "status": "running" if self.finishing else self.status,
            "log": self.log[start:], "log_next": self.log_offset + len(self.log)}


JOBS: dict[str, Job] = {}
LOCK = threading.Lock()


def _running(pred) -> Job | None:
    return next((j for j in JOBS.values() if (j.status == "running" or j.finishing) and pred(j)), None)


def _env() -> dict:
    env = dict(os.environ)
    env.pop("ROBO_RUNNER_TOKEN", None)  # tiến trình con không cần token của runner
    # python trong run_agent.sh / fit.py / make_captions.py mở file không ghi encoding; mặc định cp1252
    # trên Windows làm hỏng khi gặp tiếng Việt (vd. kết quả claude -p) -> bật UTF-8 mode
    env["PYTHONUTF8"] = "1"
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return env


def _job_tmp(job: Job) -> dict:
    """Tạo thư mục tạm riêng cho job (dọn thư mục mồ côi của job cũ trước) và trả env TEMP/TMP/TMPDIR trỏ vào đó."""
    sweep_tmp()
    job.tmp = TMP_ROOT / job.id
    job.tmp.mkdir(parents=True, exist_ok=True)
    return {"TEMP": str(job.tmp), "TMP": str(job.tmp), "TMPDIR": str(job.tmp)}


def _rm_tmp(path: Path | None) -> None:
    if not path:
        return
    for i in range(3):  # Chrome/Blender vừa thoát có thể còn giữ file một lúc
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
        time.sleep(1 + i)


def sweep_tmp() -> None:
    """Xoá thư mục tạm còn sót (job bị kill, runner tắt giữa chừng) của các job không còn chạy."""
    if not TMP_ROOT.is_dir():
        return
    live = {j.id for j in JOBS.values() if j.status == "running" or j.finishing}
    now = time.time()
    for d in TMP_ROOT.iterdir():
        try:
            if d.name not in live and now - d.stat().st_mtime > TMP_STALE_SEC:
                shutil.rmtree(d, ignore_errors=True) if d.is_dir() else d.unlink()
        except OSError:
            pass


def _start(job: Job, cmd: list[str], cwd: Path, on_line, env: dict | None = None) -> Job:
    return _start_many(job, [(cmd, env)], cwd, on_line)


def _start_many(job: Job, cmds: list, cwd: Path, on_line) -> Job:
    """Một job, một hoặc nhiều tiến trình [(cmd, env)]. Có >1 tiến trình thì gọi on_line(job, line, k)."""
    logdir = state_dir(job.project) / "logs"
    logdir.mkdir(exist_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    tmp_env = _job_tmp(job)
    try:
        for cmd, env in cmds:
            job.procs.append(subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                              stdin=subprocess.DEVNULL, env={**_env(), **tmp_env, **(env or {})},
                                              creationflags=flags))
    except Exception:
        for p in job.procs:
            _kill(p)
        _rm_tmp(job.tmp)
        raise
    job.proc = job.procs[0]
    JOBS[job.id] = job
    f = open(logdir / f"{job.id}.log", "w", encoding="utf-8")
    f.write(f"# {job.kind} {json.dumps(job.params, ensure_ascii=False)}\n")
    left = [len(job.procs)]
    for k, p in enumerate(job.procs):
        threading.Thread(target=_pump, args=(job, p, k, f, left, on_line), daemon=True).start()
    return job


def _kill(p: subprocess.Popen) -> None:
    # Blender có thể sinh tiến trình con: kill cả cây
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _pump(job: Job, proc: subprocess.Popen, k: int, f, left: list, on_line) -> None:
    many = len(job.procs) > 1
    for raw in proc.stdout:
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        if k:
            line = f"[{k}] {line}"
        with job._lock:
            f.write(line + "\n")
            f.flush()
            job.log.append(line)
            if len(job.log) > MAX_LOG:
                drop = len(job.log) - MAX_LOG
                del job.log[:drop]
                job.log_offset += drop
            try:
                on_line(job, line, k) if many else on_line(job, line)
            except Exception as e:  # lỗi parser không được làm chết job
                job.log.append(f"[runner] lỗi đọc log: {e}")
    rc = proc.wait()
    with job._lock:
        if rc and not job.returncode:
            job.returncode = rc
        left[0] -= 1
        last = left[0] == 0
    if rc and many and job.status == "running":  # một phần lỗi: dừng các phần còn lại, cả job tính là lỗi
        for p in job.procs:
            if p is not proc and p.poll() is None:
                _kill(p)
    if not last:
        return
    f.close()
    _rm_tmp(job.tmp)
    job.returncode = job.returncode or 0
    job.ended = time.time()
    job.finishing = True
    if job.status == "running":
        ok = job.returncode == 0 and (job.kind != "test" or not job.failed)
        job.status = "done" if job.returncode == 0 else "error"
        if job.status == "done":
            job.progress = 1.0
            job.eta = 0
        job.message = ("Xong" if ok else f"Xong, {len(job.failed)} shot lỗi" if job.returncode == 0
                       else f"Lỗi (mã thoát {job.returncode})")
    if job.kind == "test":
        _save_test_result(job)
    if job.on_end:
        try:
            job.on_end(job)
        except Exception as e:
            job.log.append(f"[runner] lỗi khi kết thúc job: {e}")
    job.finishing = False
    with open(state_dir(job.project) / "jobs.jsonl", "a", encoding="utf-8") as f:
        d = job.public()
        d.pop("log")
        f.write(json.dumps(d, ensure_ascii=False) + "\n")


def _save_test_result(job: Job) -> None:
    status = load_test_status(job.project)
    now = time.time()
    for s in job.rendered:
        status[s] = {"status": "ok", "time": now}
    for s, tb in job.failed.items():
        status[s] = {"status": "failed", "time": now, "traceback": tb}
    save_test_status(job.project, status)


def _blender_line(job: Job, line: str) -> None:
    if m := FAILED_RE.match(line):
        job._tb_shot = m.group(1)
        job.failed[job._tb_shot] = ""
        job.message = f"Shot {job._tb_shot} lỗi khi dựng"
        return
    if job._tb_shot:
        if BUILT_RE.match(line) or line.startswith(("Info:", "Fra:", "rendered", "DONE")) or "| render" in line:
            job._tb_shot = None
        elif len(job.failed[job._tb_shot]) < 6000:
            job.failed[job._tb_shot] += line + "\n"
            return
    if m := BUILT_RE.match(line):
        job.message = f"Dựng {m.group(1)}"
    elif m := RENDERED_RE.match(line):
        job.rendered.append(m.group(1))
        job.done = len(job.rendered)
        job.progress = job.done / max(job.total, 1)
        job.message = f"Đã render {m.group(1)}"
        _tick(job)
    elif SAVED_RE.search(line):
        job.done += 1  # đếm khung đã ghi (render chia khung: các tiến trình ghi xen kẽ)
        job.progress = job.done / max(job.total, 1)
        job.message = f"Khung {job.done}/{job.total}"
        _tick(job)
    elif line.startswith("Traceback") and not job.done:
        job.message = "Lỗi Python trong build2.py"


def _tick(job: Job) -> None:
    now = time.time()
    job._ticks.append((now, job.done))
    if len(job._ticks) >= 2:
        (t0, d0), (t1, d1) = job._ticks[0], job._ticks[-1]
        if t1 > t0 and d1 > d0:
            rate = (d1 - d0) / (t1 - t0)
            job.fps = rate
            job.eta = (job.total - job.done) / rate


def _chunk_line(job: Job, line: str, k: int) -> None:
    # tiến trình phụ dựng y hệt tiến trình 0: chỉ lấy dòng khung đã ghi, còn dựng/lỗi shot lấy từ tiến trình 0
    if k == 0 or SAVED_RE.search(line):
        _blender_line(job, line)


CHUNK_SAVE = "bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'scene2.blend'))"
CHUNK_RENDER = "bpy.ops.render.render(animation=True)"


def chunkable(d: Path) -> bool:
    """build2.py có đúng một lệnh ghi scene2.blend và một lệnh render animation như mẫu -> chia khung được."""
    try:
        src = (d / "build2.py").read_text(encoding="utf-8")
    except OSError:
        return False
    return src.count(CHUNK_SAVE) == 1 and src.count(CHUNK_RENDER) == 1


def _blender_cmd(d: Path, out: Path, mode: str, res: int, only: list[str] | None = None) -> list[str]:
    cmd = [BLENDER, "-b", "--factory-startup", "-P", str(d / "build2.py"), "--", str(out), mode, str(res)]
    if only:
        cmd.append(",".join(only))
    return cmd


def _three_cmd(d: Path, out: Path, mode: str, res: int, only: list[str] | None = None) -> list[str]:
    cmd = [NODE, str(THREE_RENDER), str(d), mode, str(res)]
    if mode == "test":
        cmd.append(",".join(only) if only else "all")
    return cmd + ["--out", str(out)]


def _render_cmd(d: Path, out: Path, mode: str, res: int, only: list[str] | None = None) -> list[str]:
    return _three_cmd(d, out, mode, res, only) if engine(d) == "three" else _blender_cmd(d, out, mode, res, only)


def _check_blender_free() -> None:
    # Job đang finishing đã thoát Blender (on_end của nó có thể chính là bước gọi render tiếp) -> không tính là bận
    if j := next((j for j in JOBS.values() if j.status == "running" and not j.finishing
                  and j.kind in ("test", "full", "qc", "bake")), None):
        raise Busy(f"Blender đang bận ({j.kind} {j.project}); mỗi lúc chỉ một lần render")


BAKE_RE = re.compile(r"^BẮT ĐẦU (\w+) (\w+)")
BAKE_STEP = {"canh": "dựng phòng", "hinh": "gộp lưới, trải UV", "tex": "nướng vân bề mặt", "lm": "nướng ánh sáng", "probe": "đo ánh sáng trong phòng", "hop": "đo hình khối đồ đạc",
             "kho": "cất đồ mới vào kho"}


def _bake_line(job: Job, line: str) -> None:
    if m := BAKE_RE.match(line):
        job.message = f"{m.group(1)}: {BAKE_STEP.get(m.group(2), m.group(2))} ({job.done + 1}/{job.total})"
        job.progress = job.done / max(job.total, 1)
        job.done += 1


def start_bake(project: str, names: list[str], on_end=None) -> Job:
    """Nướng các bối cảnh film đã đưa vào kho (~6 phút mỗi bối cảnh, chiếm GPU)."""
    project_dir(project)
    with LOCK:
        _check_blender_free()
        job = Job(uuid.uuid4().hex[:10], project, "bake", {"sets": names}, total=7 * len(names), on_end=on_end)
        script = Path(__file__).with_name("film_sets.py")
        return _start(job, [sys.executable, str(script), "build-many", *names, "--kho", str(project_dir(project))], script.parent.parent, _bake_line)


def start_test(project: str, only: list[str], res: int, on_end=None) -> Job:
    d = project_dir(project)
    all_shots = shots(d)
    bad = [s for s in only if s not in all_shots]
    if bad:
        raise ProjectError(f"Không có shot: {', '.join(bad)}")
    with LOCK:
        _check_blender_free()
        out = state_dir(project) / "test"
        out.mkdir(exist_ok=True)
        job = Job(uuid.uuid4().hex[:10], project, "test", {"shots": only, "res": res},
                  total=len(only) or len(all_shots))
        job.on_end = on_end
        return _start(job, _render_cmd(d, out, "test", res, only), d, _blender_line)


def qc_dir(project: str) -> Path:
    return state_dir(project) / "qc"


def load_qc(project: str) -> dict | None:
    """Báo cáo QC mới nhất (state/<p>/qc/qc.json do robo_render.mjs ghi), None nếu chưa có / hỏng."""
    try:
        x = json.loads((qc_dir(project) / "qc.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return x if isinstance(x, dict) else None


def _qc_line(job: Job, line: str) -> None:
    if m := QC_PROG_RE.match(line):
        job.done, job.total = int(m.group(1)), max(int(m.group(2)), 1)
        job.progress = job.done / job.total
        job.message = f"QC khung {job.done}/{job.total}"
        _tick(job)
    elif m := QC_SUM_RE.match(line):
        job.message = f"QC: {m.group(1)} lỗi nặng, {m.group(2)} lỗi nhẹ"
    else:
        _blender_line(job, line)


def start_qc(project: str, res: int = QC_RES, every: int | None = None, on_end=None) -> Job:
    """Kiểm chất lượng toàn video trước render full (chỉ engine three.js): chồng hình, xuyên vật, cắt đầu, che người
    đang nói, 3 giây đầu. Kết quả: state/<p>/qc/qc.json (load_qc)."""
    d = project_dir(project)
    if engine(d) != "three":
        raise ProjectError("QC tự động chỉ có cho engine three.js")
    if not total_frames(d):
        raise ProjectError("Không đọc được DUR trong build2.py")
    with LOCK:
        _check_blender_free()
        out = qc_dir(project)
        out.mkdir(parents=True, exist_ok=True)
        (out / "qc.json").unlink(missing_ok=True)
        job = Job(uuid.uuid4().hex[:10], project, "qc", {"res": res, "every": every}, total=1)
        job.on_end = on_end
        cmd = [NODE, str(THREE_RENDER), str(d), "qc", str(res), "--out", str(out)]
        if every:
            cmd[-2:-2] = ["--every", str(every)]
        return _start(job, cmd, d, _qc_line)


def start_full(project: str, res: int, source: str, on_end=None) -> Job:
    d = project_dir(project)
    total = total_frames(d)
    if not total:
        raise ProjectError("Không đọc được DUR trong build2.py")
    out = frames_dir(project, source)
    with LOCK:
        _check_blender_free()
        if j := _running(lambda j: j.project == project and j.kind == "compose"):
            raise Busy("Đang ghép video của project này")
        out.mkdir(parents=True, exist_ok=True)
        n = min(RENDER_PROCS, total) if engine(d) == "blender" and chunkable(d) else 1
        job = Job(uuid.uuid4().hex[:10], project, "full", {"res": res, "source": source, "procs": n}, total=total)
        job.on_end = on_end
        if n == 1:
            return _start(job, _render_cmd(d, out, "anim", res), d, _blender_line)
        cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(CHUNK_SCRIPT),
               "--", str(out), "anim", str(res)]
        return _start_many(job, [(cmd, {"ROBO_BUILD2": str(d / "build2.py"), "ROBO_CHUNK": f"{k}/{n}"})
                                 for k in range(n)], d, _chunk_line)


def _compose_line(job: Job, line: str) -> None:
    if m := OUT_TIME_RE.match(line):
        t = int(m.group(1)) / 1e6
        dur = job.params["duration"]
        job.done = int(t * FPS)
        job.progress = min(t / dur, 1.0) if dur else 0
        job.message = f"Ghép {t:.1f}/{dur:.1f} s"
        _tick(job)
    elif line == "progress=end":
        job.message = "Hoàn tất mã hoá"


def start_compose(project: str, source: str, force: bool, on_end=None) -> Job:
    d = project_dir(project)
    if j := _running(lambda j: j.project == project and j.kind in ("compose", "full", "audio")):
        raise Busy(f"Project đang bận ({j.kind})")
    dur = duration(d) or 0
    frames = frames_dir(project, source)
    total = total_frames(d) or 0
    n = len(list(frames.glob("[0-9][0-9][0-9][0-9].png"))) if frames.is_dir() else 0
    if not n:
        raise ProjectError("Chưa có khung hình nào để ghép")
    if n < total and not force:
        raise ProjectError(f"Mới có {n}/{total} khung; tick 'Ghép cả khi thiếu khung' nếu vẫn muốn ghép")
    audio = "audio/mix.m4a" if (d / "audio" / "mix.m4a").exists() else "voice.m4a" if (d / "voice.m4a").exists() else None
    out = (d / f"{project}.mp4") if source == "frames" else (state_dir(project) / "preview.mp4")
    # captions/fonts dùng đường dẫn tương đối (cwd = project) để khỏi phải escape "E:" trong filter
    vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    if (d / "captions.ass").exists():
        vf += ",ass=captions.ass" + (":fontsdir=fonts" if (d / "fonts").is_dir() else "")
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1",
           "-framerate", str(FPS), "-i", str(frames / "%04d.png")]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-vf", vf, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-movflags", "+faststart", str(out)]
    with LOCK:
        if j := _running(lambda j: j.project == project and j.kind in ("compose", "full", "audio")):
            raise Busy(f"Project đang bận ({j.kind})")
        job = Job(uuid.uuid4().hex[:10], project, "compose",
                  {"source": source, "audio": audio, "frames": n, "duration": min(dur, n / FPS) if dur else n / FPS,
                   "output": "robo" if source == "frames" else "state"}, total=n)
        job.on_end = on_end
        return _start(job, cmd, d, _compose_line)


def cancel(job_id: str) -> Job:
    job = JOBS.get(job_id)
    if not job:
        raise KeyError(job_id)
    if job.status == "running" and job.proc:
        job.status = "cancelled"
        job.message = "Đã hủy"
        for p in job.procs or [job.proc]:
            _kill(p)
    return job


def list_jobs(project: str | None) -> list[dict]:
    items = [j for j in JOBS.values() if not project or j.project == project]
    items.sort(key=lambda j: -j.started)
    out = []
    for j in items[:30]:
        d = j.public()
        d.pop("log")
        out.append(d)
    return out
