"""Bước đăng (WORKFLOW mục 10–11): tiêu đề/mô tả/tag, ảnh ref cho thumbnail, thumbnail.

- Bản đang soạn lưu ở output/robo/<p>/publish.json (không ghi vào robo-videos).
- "Xuất publish.md" ghi <p>/publish.md theo đúng mẫu đang dùng; bản cũ chép vào output/robo/<p>/backup/.
- Ảnh ref: chọn 3 khung trong frames/ -> thumb/ref_1..3.jpg (rộng 540 px) + thumb/_refs3.jpg (ghép ngang).
- Thumbnail: nhận ảnh PNG/JPEG/WebP tải lên -> thumb/thumbnail.png. Bản cũ đều được sao lưu trước khi ghi đè.
"""

import io
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

from PIL import Image

import frames_gc
from projects import ProjectError, project_dir, state_dir

LOCK = threading.Lock()
MAX_THUMB = 20 * 1024 * 1024
REF_W = 540
TITLE_MAX = 60
REFS = ["thumb/ref_1.jpg", "thumb/ref_2.jpg", "thumb/ref_3.jpg"]
STRIP = "thumb/_refs3.jpg"
THUMB = "thumb/thumbnail.png"
FIELDS = {"heading": 200, "title": 300, "description": 5000, "thumb_prompt": 5000, "pinned_comment": 500,
          "playlist": 100}
Image.MAX_IMAGE_PIXELS = 50_000_000


def _stat(f: Path) -> dict | None:
    try:
        s = f.stat()
    except OSError:
        return None
    return {"mtime": s.st_mtime, "size": s.st_size}


def _write_atomic(f: Path, data: bytes) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f".{f.name}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, f)


def _backup(project: str, d: Path, rels: list[str]) -> list[str]:
    done = []
    for rel in rels:
        src = d / rel
        if src.is_file():
            dst = state_dir(project) / "backup" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            done.append(rel)
    return done


# ---------- publish.md <-> dữ liệu ----------
def parse_md(text: str) -> dict:
    """Đọc publish.md theo mẫu: # heading, ## Tiêu đề (dòng đầu + 'Phương án khác:' gạch đầu dòng), ## Mô tả, ## Tag,
    và (nếu có) ## Bình luận ghim, ## Playlist."""
    out = {"heading": "", "title": "", "alts": [], "description": "", "tags": [], "pinned_comment": "", "playlist": ""}
    sec, buf = None, {}
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith("# ") and not out["heading"]:
            out["heading"] = re.sub(r"\s*[—-]\s*đăng YouTube Shorts\s*$", "", line[2:].strip())
            continue
        if line.startswith("## "):
            h = line[3:].lower()
            sec = "title" if h.startswith("tiêu đề") else "description" if h.startswith("mô tả") else \
                "tags" if h.startswith("tag") else "pinned_comment" if h.startswith("bình luận ghim") else \
                "playlist" if h.startswith("playlist") else None
            continue
        if sec:
            buf.setdefault(sec, []).append(line)
    lines = [x for x in buf.get("title", []) if x.strip()]
    if lines:
        out["title"] = lines[0].strip()
        out["alts"] = [x.strip()[2:].strip() for x in lines[1:] if x.strip().startswith("- ")]
    out["description"] = "\n".join(buf.get("description", [])).strip()
    out["tags"] = [t.strip() for t in ",".join(buf.get("tags", [])).split(",") if t.strip()]
    out["pinned_comment"] = "\n".join(buf.get("pinned_comment", [])).strip()
    out["playlist"] = " ".join(x.strip() for x in buf.get("playlist", []) if x.strip())
    return out


def render_md(p: dict) -> str:
    parts = [f"# {p['heading'] or 'Video'} — đăng YouTube Shorts", "", f"## Tiêu đề (≤ {TITLE_MAX} ký tự)",
             p["title"]]
    alts = [a for a in p["alts"] if a.strip()]
    if alts:
        parts += ["", "Phương án khác:"] + [f"- {a}" for a in alts]
    parts += ["", "## Mô tả", p["description"].strip(), "", "## Tag", ", ".join(p["tags"]), ""]
    if (c := (p.get("pinned_comment") or "").strip()):
        parts += ["## Bình luận ghim", c, ""]
    if (pl := (p.get("playlist") or "").strip()):
        parts += ["## Playlist", pl, ""]
    return "\n".join(parts)


def _clean(data: dict) -> dict:
    out = {}
    for k, lim in FIELDS.items():
        v = data.get(k, "")
        if not isinstance(v, str) or len(v) > lim:
            raise ProjectError(f"Trường {k} không hợp lệ hoặc quá dài")
        out[k] = v.replace("\r\n", "\n")
    for k, n, lim in (("alts", 10, 300), ("tags", 60, 100)):
        v = data.get(k, [])
        if not isinstance(v, list) or len(v) > n or any(not isinstance(x, str) or len(x) > lim for x in v):
            raise ProjectError(f"Trường {k} không hợp lệ")
        out[k] = [x.strip() for x in v if x.strip()]
    out["title"] = out["title"].strip()
    return out


def _load(project: str) -> dict | None:
    try:
        s = json.loads((state_dir(project) / "publish.json").read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else None
    except (OSError, ValueError):
        return None


def _md_text(d: Path) -> str | None:
    try:
        return (d / "publish.md").read_text(encoding="utf-8")
    except OSError:
        return None


# ---------- API ----------
def is_wide(d: Path) -> bool:
    """Video ngang 16:9 (tập dài, story.json length = "long") thì thumbnail cũng ngang; Shorts thì dọc 9:16."""
    try:
        story = json.loads((d / "story.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(story, dict) and story.get("length") == "long"


def thumb_shape(d: Path) -> str:
    return "16:9" if is_wide(d) else "9:16"


def info(project: str) -> dict:
    d = project_dir(project)
    md = _md_text(d)
    saved = _load(project)
    if saved:
        data, source = {k: saved.get(k, "" if k in FIELDS else []) for k in (*FIELDS, "alts", "tags")}, "studio"
    elif md is not None:
        data, source = parse_md(md) | {"thumb_prompt": ""}, "publish.md"
    else:
        data, source = {"heading": project, "title": "", "alts": [], "description": "", "tags": [],
                        "thumb_prompt": "", "pinned_comment": "", "playlist": ""}, "new"
    n, fdir = frames_gc.max_frame(d)  # frames/*.png, hoặc frames_small/*.jpg khi đã dọn
    files = {rel: _stat(d / rel) for rel in [*REFS, STRIP, THUMB, "publish.md"]}
    thumb = files[THUMB]
    if thumb:
        try:
            with Image.open(d / THUMB) as im:
                thumb |= {"w": im.width, "h": im.height}
        except OSError:
            pass
    return {"data": data, "source": source, "saved_at": (saved or {}).get("saved_at"),
            "md": {"exists": md is not None, "same": md is not None and md.replace("\r\n", "\n") == render_md(data)},
            "files": files, "frames": n, "frames_dir": fdir, "refs_meta": (saved or {}).get("refs_meta"),
            "backups": {rel: s["mtime"] for rel in [*REFS, STRIP, THUMB, "publish.md"]
                        if (s := _stat(state_dir(project) / "backup" / rel))},
            "title_max": TITLE_MAX, "thumb_shape": thumb_shape(d)}


def save(project: str, data: dict) -> dict:
    project_dir(project)
    clean = _clean(data)
    with LOCK:
        s = _load(project) or {}
        s |= clean | {"saved_at": time.time()}
        _write_atomic(state_dir(project) / "publish.json", json.dumps(s, ensure_ascii=False, indent=1).encode())
    return info(project)


def export_md(project: str) -> dict:
    d = project_dir(project)
    with LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Chưa lưu bản soạn nào trong studio")
        data = {k: s.get(k, "" if k in FIELDS else []) for k in (*FIELDS, "alts", "tags")}
        if not data["title"]:
            raise ProjectError("Chưa có tiêu đề")
        _backup(project, d, ["publish.md"])
        _write_atomic(d / "publish.md", render_md(data).encode("utf-8"))
    return info(project)


def make_refs(project: str, frames: list[int]) -> dict:
    d = project_dir(project)
    if len(frames) != 3 or any(not isinstance(n, int) or not 1 <= n <= 9999 for n in frames):
        raise ProjectError("Cần đúng 3 số khung")
    srcs = [frames_gc.frame_file(d, n) for n in frames]
    miss = [f"{n:04d}" for n, s in zip(frames, srcs) if s is None]
    if miss:
        raise ProjectError("Không có khung: " + ", ".join(miss))
    outs = []
    for s in srcs:
        with Image.open(s) as im:
            im = im.convert("RGB")
            h = round(im.height * REF_W / im.width)
            outs.append(im.resize((REF_W, h), Image.LANCZOS))
    # dải ghép ngang 3 ảnh, mỗi ảnh rộng 300 (như thumb/_refs3.jpg đang có)
    sw = 300
    small = [o.resize((sw, round(o.height * sw / o.width)), Image.LANCZOS) for o in outs]
    strip = Image.new("RGB", (sw * 3, max(x.height for x in small)), "black")
    for i, x in enumerate(small):
        strip.paste(x, (i * sw, 0))
    with LOCK:
        _backup(project, d, [*REFS, STRIP])
        for rel, im in zip([*REFS, STRIP], [*outs, strip]):
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=88)
            _write_atomic(d / rel, buf.getvalue())
        s = _load(project) or {}
        s["refs_meta"] = {"frames": frames, "at": time.time()}
        _write_atomic(state_dir(project) / "publish.json", json.dumps(s, ensure_ascii=False, indent=1).encode())
    return info(project)


def save_thumbnail(project: str, data: bytes) -> dict:
    d = project_dir(project)
    if not data or len(data) > MAX_THUMB:
        raise ProjectError("Ảnh rỗng hoặc quá 20 MB")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("PNG", "JPEG", "WEBP"):
                raise ProjectError("Chỉ nhận PNG, JPEG hoặc WebP")
            im.load()
            if im.format == "PNG":
                out = data
            else:
                buf = io.BytesIO()
                im.convert("RGB").save(buf, "PNG")
                out = buf.getvalue()
    except ProjectError:
        raise
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ProjectError("Không đọc được ảnh")
    with LOCK:
        _backup(project, d, [THUMB])
        _write_atomic(d / THUMB, out)
    return info(project)


THUMB_GEN = "thumb_gen.png"  # trong state dir; chỉ chép vào thumb/thumbnail.png khi tạo xong


def _thumb_line(job, line: str) -> None:
    if line.startswith("## "):
        job.message = line[3:]
    elif line.startswith("!!! "):
        job.message = line[4:]


def _thumb_end(job) -> None:
    out = state_dir(job.project) / THUMB_GEN
    if job.status != "done":
        if job.status == "error" and job.log and job.log[-1].startswith("!!! "):
            job.message = "Lỗi: " + job.log[-1][4:]
        return
    if not out.is_file():
        job.status, job.message = "error", "Không thấy ảnh tạo ra"
        return
    try:
        save_thumbnail(job.project, out.read_bytes())
    except ProjectError as e:
        job.status, job.message = "error", str(e)
        return
    job.message = "Đã lưu thumb/thumbnail.png (bản cũ đã sao lưu)"


def start_thumb(project: str, prompt: str):
    """Job AI tạo thumbnail qua Antigravity CLI (agy): xem ảnh ref + prompt user, viết prompt vẽ rồi vẽ (thumbgen.py)."""
    import sys
    import uuid

    import jobs

    d = project_dir(project)
    prompt = (prompt or "").strip()
    if not prompt:
        raise ProjectError("Prompt thumbnail trống")
    if len(prompt) > FIELDS["thumb_prompt"]:
        raise ProjectError("Prompt thumbnail quá dài")
    if not any((d / r).is_file() for r in REFS):
        raise ProjectError("Chưa có thumb/ref_*.jpg: bấm Xuất ảnh tham chiếu trước")
    sd = state_dir(project)
    with jobs.LOCK:
        if j := jobs._running(lambda j: j.project == project and j.kind == "thumb"):
            raise jobs.Busy("Đang tạo thumbnail")
        (sd / "thumb_prompt.txt").write_text(prompt + "\n", encoding="utf-8")
        (sd / THUMB_GEN).unlink(missing_ok=True)
        job = jobs.Job(uuid.uuid4().hex[:10], project, "thumb", {"prompt": prompt[:200]})
        job.on_end = _thumb_end
        return jobs._start(job, [sys.executable, str(Path(__file__).with_name("thumbgen.py")), str(d),
                                 str(sd / "thumb_prompt.txt"), str(sd / THUMB_GEN), thumb_shape(d)], d, _thumb_line)
