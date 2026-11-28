"""Ghép nhiều tập Shorts của một series thành một video dài 16:9 (bản tổng hợp).

- Mỗi Short 9:16 đặt giữa khung 1280×720, nền là chính video đó phóng to + làm mờ.
- Trước mỗi tập là thẻ 2 s "Tập N — <tiêu đề>" (ảnh PNG vẽ bằng Pillow).
- Âm thanh chuẩn hoá loudnorm (-14 LUFS) sau khi nối.
- Kết quả ở STATE_ROOT/<comp_id>/<comp_id>.mp4, kèm compile.json (danh sách tập, mốc chương, tiêu đề/mô tả gợi ý).
Lệnh ffmpeg chỉ dựng từ danh sách project đã kiểm (tập series có mp4 final); không nhận tham số tự do.
"""

import json
import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import jobs
import pipeline
import series
from projects import FPS, PROJECT_RE, ROBO_ROOT, STATE_ROOT, ProjectError, project_dir, state_dir

W, H = 1280, 720
CARD_SEC = 2.0
MIN_EP, MAX_EP = 2, 10  # UI khuyên 6–10 tập; cho phép từ 2 để ghép thử
FONTS = [os.getenv("ROBO_CARD_FONT", ""), r"C:\Windows\Fonts\seguibl.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
DUR_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
LOCK = threading.Lock()


# ---------- tập có thể ghép ----------
def _title(project: str) -> str:
    """Tiêu đề đã soạn (publish.json) bỏ đuôi " | <series> #N"; không có thì meta.json; không có nữa thì tên."""
    for f in ("publish.json", "meta.json"):
        try:
            t = json.loads((state_dir(project) / f).read_text(encoding="utf-8")).get("title")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(t, str) and t.strip():
            return re.sub(r"\s*\|[^|]*#\d+\s*$", "", t.strip())[:90]
    return project


def probe(path: Path) -> tuple[float, bool]:
    """(độ dài giây, có audio) đọc từ `ffmpeg -i` (không cần ffprobe)."""
    r = subprocess.run([jobs.FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    err = r.stderr.decode("utf-8", "replace")
    m = DUR_RE.search(err)
    if not m:
        raise ProjectError(f"Không đọc được độ dài {path.name}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s), " Audio:" in err


def candidates(name: str) -> list[dict]:
    """Các tập của series `name` đã có mp4 final, theo số tập."""
    series.load(name)  # ProjectError nếu không có series
    out = []
    for d in sorted(ROBO_ROOT.iterdir()) if ROBO_ROOT.is_dir() else []:
        if not (d.is_dir() and PROJECT_RE.fullmatch(d.name) and (d / "build2.py").is_file()):
            continue
        mp4 = d / f"{d.name}.mp4"
        if not mp4.is_file() or not (x := pipeline.series_of(d.name)) or x[0]["name"] != name:
            continue
        ep = x[1]
        out.append({"project": d.name, "episode": ep, "title": _title(d.name), "mtime": mp4.stat().st_mtime})
    out.sort(key=lambda x: (x["episode"], x["mtime"]))
    return out


# ---------- thẻ tiêu đề ----------
def _font(size: int):
    for f in FONTS:
        if f and Path(f).is_file():
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        t = f"{cur} {w}".strip()
        if cur and draw.textlength(t, font=font) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return (lines + [cur])[:3] if cur else lines[:3]


def card(path: Path, show: str, episode: int, title: str) -> None:
    im = Image.new("RGB", (W, H), (29, 27, 42))
    dr = ImageDraw.Draw(im)
    small, big, mid = _font(36), _font(110), _font(52)
    y = 150
    dr.text((W / 2, y), show, font=small, fill=(255, 196, 92), anchor="mm")
    dr.text((W / 2, y + 120), f"Tập {episode}", font=big, fill=(255, 255, 255), anchor="mm")
    for i, line in enumerate(_wrap(dr, title, mid, W - 200)):
        dr.text((W / 2, y + 250 + i * 66), line, font=mid, fill=(225, 225, 235), anchor="mm")
    im.save(path)


# ---------- lệnh ffmpeg ----------
def build_cmd(eps: list[dict], out_name: str) -> list[str]:
    """eps: [{path, has_audio, card}] theo thứ tự. Đường dẫn card tương đối (cwd = thư mục bản ghép)."""
    cmd = [jobs.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1"]
    for e in eps:
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", str(CARD_SEC), "-i", e["card"], "-i", str(e["path"])]
    parts, seq = [], []
    for i, e in enumerate(eps):
        c, v = 2 * i, 2 * i + 1
        parts.append(f"[{c}:v]fps={FPS},scale={W}:{H},setsar=1,format=yuv420p[c{i}]")
        parts.append(f"aevalsrc=0|0:c=stereo:s=48000:d={CARD_SEC}[ca{i}]")
        parts.append(f"[{v}:v]fps={FPS},split[b{i}][f{i}]")
        parts.append(f"[b{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24:2,"
                     f"eq=brightness=-0.12[bg{i}]")
        parts.append(f"[f{i}]scale=-2:{H}[fg{i}]")
        parts.append(f"[bg{i}][fg{i}]overlay=(W-w)/2:0,setsar=1,format=yuv420p[v{i}]")
        if e["has_audio"]:
            parts.append(f"[{v}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        else:
            parts.append(f"aevalsrc=0|0:c=stereo:s=48000:d={e['duration']:.3f}[a{i}]")
        seq.append(f"[c{i}][ca{i}][v{i}][a{i}]")
    parts.append("".join(seq) + f"concat=n={2 * len(eps)}:v=1:a=1[v][a0]")
    parts.append("[a0]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out_name]
    return cmd


def _ts(sec: float) -> str:
    s = int(sec)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def chapters(eps: list[dict]) -> list[dict]:
    t, out = 0.0, []
    for e in eps:
        out.append({"at": t, "ts": _ts(t), "label": f"Tập {e['episode']} — {e['title']}"})
        t += CARD_SEC + e["duration"]
    return out


def draft(b: dict, eps: list[dict], chs: list[dict]) -> dict:
    a, z = eps[0]["episode"], eps[-1]["episode"]
    title = f"{b['title']} — tổng hợp tập {a}–{z}"[:100]
    desc = "\n".join([f"Gộp {len(eps)} tập {b['title']}: {b['premise'][:200]}", "",
                      *[f"{c['ts']} {c['label']}" for c in chs], "", f"#{re.sub(r'\W', '', b['title'])} #hoathinh"])
    return {"title": title, "description": desc, "tags": [b["title"].lower(), "tổng hợp", "hoạt hình 3d", "sitcom"],
            "playlist": b["title"]}


# ---------- API ----------
def _dir(comp: str) -> Path:
    if not (PROJECT_RE.fullmatch(comp or "") and comp.startswith("comp_")):
        raise ProjectError("Tên bản ghép không hợp lệ")
    return STATE_ROOT / comp


def _write(comp: str, data: dict) -> None:
    f = _dir(comp) / "compile.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def info(comp: str) -> dict:
    try:
        x = json.loads((_dir(comp) / "compile.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ProjectError("Không có bản ghép này")
    if x.get("status") == "running" and not jobs._running(lambda j: j.kind == "compile" and j.project == comp):
        x["status"] = "error"  # runner khởi động lại giữa chừng
    return x


def list_compiles() -> list[dict]:
    out = []
    for d in sorted(STATE_ROOT.glob("comp_*"), reverse=True) if STATE_ROOT.is_dir() else []:
        try:
            x = info(d.name)
        except ProjectError:
            continue
        out.append({k: x.get(k) for k in ("id", "series", "status", "created", "duration")}
                   | {"episodes": [e["episode"] for e in x.get("episodes", [])]})
    return out[:30]


def start(name: str, projects: list[str]) -> dict:
    b = series.load(name)
    if not MIN_EP <= len(projects) <= MAX_EP or len(set(projects)) != len(projects):
        raise ProjectError(f"Chọn {MIN_EP}–{MAX_EP} tập khác nhau")
    ok = {c["project"]: c for c in candidates(name)}
    if bad := [p for p in projects if p not in ok]:
        raise ProjectError(f"Không phải tập {b['title']} đã có video: {', '.join(bad)}")
    if j := jobs._running(lambda j: j.kind == "compile"):
        raise jobs.Busy(f"Đang ghép bản khác ({j.project})")
    eps = []
    for p in sorted(projects, key=lambda p: (ok[p]["episode"], ok[p]["mtime"])):
        path = project_dir(p) / f"{p}.mp4"
        dur, has_audio = probe(path)
        eps.append({"project": p, "episode": ok[p]["episode"], "title": ok[p]["title"], "path": str(path),
                    "duration": dur, "has_audio": has_audio})
    comp = f"comp_{name}_{time.strftime('%Y%m%d_%H%M%S')}"[:64]
    d = _dir(comp)
    d.mkdir(parents=True, exist_ok=True)
    for i, e in enumerate(eps, 1):
        e["card"] = f"card_{i:02d}.png"
        card(d / e["card"], b["title"], e["episode"], e["title"])
    chs = chapters(eps)
    total = sum(CARD_SEC + e["duration"] for e in eps)
    data = {"id": comp, "series": name, "status": "running", "created": time.time(), "duration": total,
            "output": f"{comp}.mp4", "episodes": [{k: e[k] for k in ("project", "episode", "title", "duration")}
                                                  for e in eps],
            "chapters": chs, "publish": draft(b, eps, chs)}
    _write(comp, data)
    cmd = build_cmd(eps, f"{comp}.mp4")

    def end(job: jobs.Job) -> None:
        x = info(comp)
        x["status"] = "done" if job.status == "done" and (d / f"{comp}.mp4").is_file() else job.status
        x["job"] = job.id
        _write(comp, x)

    with jobs.LOCK:
        if j := jobs._running(lambda j: j.kind == "compile"):
            raise jobs.Busy(f"Đang ghép bản khác ({j.project})")
        job = jobs.Job(uuid.uuid4().hex[:10], comp, "compile",
                       {"series": name, "episodes": len(eps), "duration": total}, total=int(total * FPS))
        job.on_end = end
        jobs._start(job, cmd, d, jobs._compose_line)
    data["job"] = job.id
    return data
