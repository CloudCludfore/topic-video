"""Job tạo giọng VieNeu (chạy tts_worker.py với cwd = project)."""

import re
import sys
import uuid
from pathlib import Path

import jobs
from jobs import Busy, Job
from projects import ProjectError, project_dir

SUB_RE = re.compile(r"^[a-z0-9_]{1,32}$")
WORKER = Path(__file__).resolve().parent / "tts_worker.py"
TOTAL_RE = re.compile(r"^tts total (\d+)")
STEP_RE = re.compile(r"^tts (\d+)/(\d+)")
DUR_RE = re.compile(r"^DUR ([\d.]+)")


def _line(job: Job, line: str) -> None:
    if m := TOTAL_RE.match(line):
        job.total = int(m.group(1)) + 1  # +1 cho bước fit
        job.message = f"Đọc {job.total - 1} câu"
    elif m := STEP_RE.match(line):
        job.done = int(m.group(1))
        job.progress = job.done / max(job.total, 1)
        job.message = f"Câu {m.group(1)}/{m.group(2)}"
        jobs._tick(job)
    elif line == "fit start":
        job.message = "Ghép giọng (fit.py)"
    elif m := DUR_RE.match(line):
        job.params["dur"] = float(m.group(1))
        job.message = f"Xong: DUR = {m.group(1)} s"
    elif line.startswith("!!! "):
        job.params["error"] = line[4:]
        job.message = line[4:]


def start(project: str, voice: str, sub: str, on_end=None) -> Job:
    """voice: tên giọng VieNeu; sub: thư mục vieneu/<sub> chứa câu mp3."""
    d = project_dir(project)
    if not voice or not SUB_RE.match(sub):
        raise ProjectError("Giọng / thư mục giọng không hợp lệ")
    with jobs.LOCK:
        if j := jobs._running(lambda j: j.kind == "tts"):
            raise Busy(f"Đang tạo giọng cho {j.project}; VieNeu mỗi lúc một việc")
        if j := jobs._running(lambda j: j.project == project and j.kind in ("full", "compose", "audio")):
            raise Busy(f"Project đang {j.kind}")
        job = Job(uuid.uuid4().hex[:10], project, "tts", {"voice": voice}, total=1, message="Kiểm kịch bản")
        job.on_end = on_end
        return jobs._start(job, [sys.executable, str(WORKER), voice, sub], d, _line)
