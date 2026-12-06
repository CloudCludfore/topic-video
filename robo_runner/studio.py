"""GĐ3: sửa shotlist/script/brief + trạng thái duyệt và chấm hình của studio.

- File của robo-videos chỉ được sửa qua danh sách cố định (shotlist.md, script.txt, agents/brief_X.md), ghi nguyên tử,
  có kiểm tra "file đã đổi bên ngoài" bằng mtime_ns lúc mở.
- Trạng thái duyệt/chấm lưu ở output/robo/<project>/state.json (không ghi vào robo-videos).
- Duyệt lưu ảnh chụp mtime các file liên quan; file đổi sau lúc duyệt -> mất duyệt (stale).
"""

import json
import os
import re
import threading
import time
from pathlib import Path

import jobs
from projects import SHOT_RE, ProjectError, _shot_image, project_dir, shots, state_dir

MAX_TEXT = 300_000
FILE_KEY_RE = re.compile(r"shotlist|script|idea|vieneu|brief_(?:[A-Z][A-Z0-9]{0,15}|common)", re.ASCII)
_LOCK = threading.Lock()

BRIEF_TEMPLATE = """# Task {name} — <mục tiêu một câu> (edit ONLY shots/sNN.py, shots/sNN.py)
Working dir: {workdir}. Read shotlist.md rows N–M, agents/API.md, shots/kit_b.py.
Read agents/brief_common.md first and follow it (NAME={name}).
Do NOT edit lib.py, build2.py, kit_*.py or other shots files.
## Job
- sNN: <bối cảnh>. Camera shot('sNN', f0, f1, p0 → p1, target (x,y,z), lens 32). <nhân vật/vật thể + toạ độ>.
## Done when
`blender -b --factory-startup -P build2.py -- agents/out_{name} test 40 sNN` runs with no Traceback and the PNGs exist.
Append a 1–3 line note to agents/progress_{name}.md after each shot.
"""


# ---------- file sửa được ----------

def _file_path(project: str, key: str) -> Path:
    if not FILE_KEY_RE.fullmatch(key):
        raise ProjectError("File không nằm trong danh sách được sửa")
    d = project_dir(project)
    if key == "shotlist":
        return d / "shotlist.md"
    if key == "script":
        return d / "script.txt"
    if key == "idea":
        return d / "idea.md"
    if key == "vieneu":
        return d / "vieneu" / "script.txt"
    return d / "agents" / f"{key}.md"


def _rel(project: str, p: Path) -> str:
    return p.relative_to(project_dir(project)).as_posix()


def read_file(project: str, key: str) -> dict:
    p = _file_path(project, key)
    if not p.is_file():
        tpl = BRIEF_TEMPLATE.format(name=key[6:], workdir=project_dir(project)) if key.startswith("brief_") else ""
        return {"key": key, "path": _rel(project, p), "exists": False, "text": tpl, "mtime_ns": None}
    raw = p.read_bytes()
    return {"key": key, "path": _rel(project, p), "exists": True, "mtime_ns": str(p.stat().st_mtime_ns),
            "text": raw.decode("utf-8", errors="replace").replace("\r\n", "\n")}


def write_file(project: str, key: str, text: str, base_mtime_ns: str | None) -> dict:
    p = _file_path(project, key)
    if len(text) > MAX_TEXT:
        raise ProjectError("File quá lớn")
    if "\x00" in text:
        raise ProjectError("Nội dung có ký tự NUL")
    with jobs.LOCK:
        if j := jobs._running(lambda j: j.project == project and j.kind in ("full", "compose")):
            raise jobs.Busy(f"Project đang {'render full' if j.kind == 'full' else 'ghép'}; chờ xong rồi mới sửa")
        if key.startswith("brief_") and jobs._running(
                lambda j: j.project == project and j.kind == "agent" and j.params.get("name") == key[6:]):
            raise jobs.Busy(f"Agent {key[6:]} đang chạy; hủy hoặc chờ xong rồi mới sửa brief")
        if key in ("script", "vieneu", "idea") and jobs._running(
                lambda j: j.project == project and (j.kind == "tts" or j.params.get("name") == "WRITER")):
            raise jobs.Busy("WRITER / tạo giọng đang chạy; chờ xong rồi mới sửa kịch bản")
    with _LOCK:
        exists = p.is_file()
        if base_mtime_ns is None:
            if exists:
                raise jobs.Busy("File đã có sẵn; mở lại để sửa")
        elif not exists or str(p.stat().st_mtime_ns) != base_mtime_ns:
            raise jobs.Busy("File đã bị sửa bên ngoài sau khi mở; tải lại rồi sửa tiếp")
        crlf = exists and b"\r\n" in p.read_bytes()
        data = text.replace("\r\n", "\n")
        if data and not data.endswith("\n"):
            data += "\n"
        if crlf:
            data = data.replace("\n", "\r\n")
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.studio.tmp")
        tmp.write_bytes(data.encode("utf-8"))
        os.replace(tmp, p)
    return read_file(project, key)


# ---------- duyệt + chấm ----------

def _state_file(project: str) -> Path:
    return state_dir(project) / "state.json"


def _load(project: str) -> dict:
    try:
        s = json.loads(_state_file(project).read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(project: str, s: dict) -> None:
    f = _state_file(project)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def _watched(project: str, step: str) -> dict[str, int]:
    """Các file mà một bước duyệt phụ thuộc -> mtime_ns."""
    d = project_dir(project)
    files = [d / "shotlist.md", d / "script.txt"]
    if step == "shots":
        files += sorted((d / "shots").glob("*.py")) + sorted((d / "three").glob("*.tsx")) + [d / "lib.py", d / "build2.py"]
    return {f.relative_to(d).as_posix(): f.stat().st_mtime_ns for f in files if f.is_file()}


def _check(project: str, appr: dict | None, step: str) -> dict | None:
    if not appr:
        return None
    now, then = _watched(project, step), appr.get("files", {})
    changed = sorted(k for k in now.keys() | then.keys() if now.get(k) != then.get(k))
    return {"at": appr.get("at"), "valid": not changed, "changed": changed[:20], "n_changed": len(changed)}


def state(project: str) -> dict:
    s = _load(project)
    appr = s.get("approvals", {})
    review = {k: v for k, v in s.get("review", {}).items() if SHOT_RE.fullmatch(k)}
    return {"approvals": {step: _check(project, appr.get(step), step) for step in ("script", "shots")},
            "review": review}


def approve(project: str, step: str, on: bool) -> dict:
    if step not in ("script", "shots"):
        raise ProjectError("Bước duyệt không hợp lệ")
    with _LOCK:
        s = _load(project)
        appr = s.setdefault("approvals", {})
        if on:
            if step == "shots":
                bad = [k for k, v in s.get("review", {}).items() if v.get("ok") is False]
                if bad:
                    raise ProjectError(f"Còn shot chấm Lỗi: {', '.join(sorted(bad))}")
            appr[step] = {"at": time.time(), "files": _watched(project, step)}
        else:
            appr.pop(step, None)
        _save(project, s)
    return state(project)


def review(project: str, shot: str, ok: bool | None, note: str) -> dict:
    d = project_dir(project)
    if not SHOT_RE.fullmatch(shot) or shot not in shots(d):
        raise ProjectError("Shot không có trong project")
    if len(note) > 2000:
        raise ProjectError("Ghi chú quá dài")
    with _LOCK:
        s = _load(project)
        rv = s.setdefault("review", {})
        img = _shot_image(project, d, shot)
        img_mtime = img["mtime"] if img else None
        if ok is None and not note.strip():
            rv.pop(shot, None)
        else:
            rv[shot] = {"ok": ok, "note": note.strip(), "at": time.time(), "img_mtime": img_mtime}
        _save(project, s)
    return state(project)


def shots_approved(project: str) -> bool:
    a = state(project)["approvals"]["shots"]
    return bool(a and a["valid"])
