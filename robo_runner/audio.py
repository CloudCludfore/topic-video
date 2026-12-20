"""Bước âm thanh (WORKFLOW mục 8): tạo nhạc/SFX, mix có sidechain, đo LUFS, phụ đề.

Chỉ chạy các lệnh cố định trong thư mục project. Trước khi ghi đè bgm/sfx/mix/captions, bản cũ được chép vào
output/robo/<p>/backup/ (mỗi file giữ một bản gần nhất). Kết quả đo LUFS lưu ở output/robo/<p>/audio.json.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import jobs
import scripttext
from jobs import FFMPEG, Busy, Job, LOCK, _running, _start, _tick
from projects import FPS, ProjectError, duration, project_dir, state_dir

# Python có numpy/scipy/soundfile để chạy make_audio.py (venv của runner không có)
PYTHON = os.getenv("ROBO_PYTHON") or getattr(sys, "_base_executable", "") or sys.executable
LUFS_TARGET = -15.0
LUFS_TOL = 1.5  # lệch quá mức này thì UI đánh dấu
# Nhạc nền: make_audio.py của mỗi project chỉ chuẩn hoá theo đỉnh, nên bản phối thưa/nhiều đoạn lặng ra nhỏ hơn.
# Trước khi mix, đưa bgm.wav về BGM_REF LUFS (mức bgm của khong_trong_luc) rồi giảm MUSIC_DB để nằm dưới giọng.
BGM_REF = -17.7
MUSIC_DB = -8.0  # trước đây -10 dB; nâng 2 dB vì nhạc nghe hơi nhỏ
BGM_MAX_GAIN = 8.0  # giới hạn bù để file gần như lặng không bị đẩy lên quá
STEPS = ("make", "mix", "captions")

FILES = {  # key -> đường dẫn trong project
    "voice": "voice.m4a", "words": "words.json", "script": "script.txt",
    "make_audio": "audio/make_audio.py", "bgm": "audio/bgm.wav", "sfx": "audio/sfx.wav",
    "mix": "audio/mix.m4a", "make_captions": "make_captions.py", "captions": "captions.ass",
}
SOURCES = {"bgm": ["make_audio"], "sfx": ["make_audio"], "mix": ["voice", "bgm", "sfx"],
           "captions": ["words", "script", "make_captions"]}
BACKUP = {"make": ["bgm", "sfx"], "mix": ["mix"], "captions": ["captions"]}

LUFS_RE = {"i": re.compile(r"^\s*I:\s*(-?[\d.]+|-inf) LUFS"), "lra": re.compile(r"^\s*LRA:\s*(-?[\d.]+) LU"),
           "tp": re.compile(r"^\s*Peak:\s*(-?[\d.]+|-inf) dBFS")}
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _stat(f: Path) -> dict | None:
    try:
        s = f.stat()
    except OSError:
        return None
    return {"mtime": s.st_mtime, "mtime_ns": s.st_mtime_ns, "size": s.st_size}


def _load(project: str) -> dict:
    try:
        s = json.loads((state_dir(project) / "audio.json").read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(project: str, s: dict) -> None:
    f = state_dir(project) / "audio.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def info(project: str) -> dict:
    d = project_dir(project)
    files = {k: ({"path": rel} | (_stat(d / rel) or {"missing": True})) for k, rel in FILES.items()}
    for k, srcs in SOURCES.items():
        f = files[k]
        if "missing" in f:
            continue
        newer = [s for s in srcs if "missing" not in files[s] and files[s]["mtime_ns"] > f["mtime_ns"]]
        if newer:
            f["stale"] = [FILES[s] for s in newer]
    s = _load(project)
    meas = {}
    for target in ("mix", "voice"):
        m = s.get("lufs", {}).get(target)
        if m:
            cur = files[target].get("mtime_ns")
            meas[target] = m | {"current": cur == m.get("mtime_ns")}
    st = state_dir(project)
    spec = _stat(st / "mix_spec.png")
    backups = {k: _stat(st / "backup" / Path(FILES[k]).name) for k in ("bgm", "sfx", "mix", "captions")}
    return {"files": files, "duration": duration(d), "lufs": meas, "target": LUFS_TARGET, "tol": LUFS_TOL,
            "spec": spec and {"mtime": spec["mtime"],
                              "current": s.get("spec_mix_ns") == files["mix"].get("mtime_ns")},
            "backups": {k: v["mtime"] for k, v in backups.items() if v}, "python": Path(PYTHON).name}


def _backup(project: str, d: Path, keys: list[str]) -> list[str]:
    bdir = state_dir(project) / "backup"
    bdir.mkdir(exist_ok=True)
    done = []
    for k in keys:
        src = d / FILES[k]
        if src.is_file():
            shutil.copy2(src, bdir / src.name)
            done.append(FILES[k])
    return done


def _check_free(project: str) -> None:
    if j := _running(lambda j: j.project == project and j.kind in ("audio", "compose")):
        raise Busy(f"Project đang bận ({j.kind}{' ' + j.params.get('step', '') if j.kind == 'audio' else ''})")


def _need(d: Path, keys: list[str]) -> None:
    miss = [FILES[k] for k in keys if not (d / FILES[k]).is_file()]
    if miss:
        raise ProjectError("Thiếu file: " + ", ".join(miss))


def _plain_line(job: Job, line: str) -> None:
    if line.strip():
        job.message = line.strip()[:120]


def _mix_line(job: Job, line: str) -> None:
    if m := jobs.OUT_TIME_RE.match(line):
        t = int(m.group(1)) / 1e6
        dur = job.params["duration"]
        job.done = int(t * FPS)
        job.progress = min(t / dur, 1.0) if dur else 0
        job.message = f"Mix {t:.1f}/{dur:.1f} s"
        _tick(job)


def music_gain(bgm_lufs: float | None) -> float:
    """dB áp cho bgm trong mix: chuẩn hoá về BGM_REF rồi cộng MUSIC_DB (không đo được thì chỉ MUSIC_DB)."""
    if bgm_lufs is None:
        return MUSIC_DB
    return round(MUSIC_DB + max(-BGM_MAX_GAIN, min(BGM_MAX_GAIN, BGM_REF - bgm_lufs)), 1)


def _mix_cmd(dur: float, out: Path, music_db: float = MUSIC_DB) -> list[str]:
    fc = (f"[0]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={dur},asplit=2[v][key];"
          f"[1]volume={music_db}dB[m];"
          "[m][key]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=350:makeup=1[md];"
          "[2]volume=-7dB[fx];"
          "[v][md][fx]amix=inputs=3:normalize=0,alimiter=limit=0.89[o]")
    return [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1",
            "-i", FILES["voice"], "-i", FILES["bgm"], "-i", FILES["sfx"], "-filter_complex", fc,
            "-map", "[o]", "-c:a", "aac", "-b:a", "192k", "-t", str(dur), str(out)]


ASS_TIME_RE = re.compile(r"^(\d+):(\d{1,2}):(\d{1,2})\.(\d{1,2})$")
DEFAULT_CAP_COLORS = ("#FFE066", "#74C0FC", "#FFA8A8", "#8CE99A", "#D0BFFF", "#FFC078")


def _ass_sec(ts: str) -> float | None:
    m = ASS_TIME_RE.match(ts.strip())
    if not m:
        return None
    h, mi, s, cs = (int(x) for x in m.groups())
    return h * 3600 + mi * 60 + s + cs / 100.0


def _hex_to_ass(color: str) -> str | None:
    c = (color or "").strip().lstrip("#")
    if len(c) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return None
    return f"&H{c[4:6].upper()}{c[2:4].upper()}{c[0:2].upper()}&"


def colorize_captions(d: Path) -> int:
    """Tô màu phụ đề captions.ass theo nhân vật dựa trên vieneu/starts.json (speakers) + voices.json.
    Không đụng captions.ass nếu project chỉ có 1 giọng (không có speakers). Trả về số dòng đã tô màu."""
    ass_path = d / FILES["captions"]
    st_path = d / "vieneu" / "starts.json"
    if not ass_path.is_file() or not st_path.is_file():
        return 0
    try:
        st = json.loads(st_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    starts = st.get("starts")
    speakers = st.get("speakers")
    if not isinstance(starts, list) or not isinstance(speakers, list) or len(starts) != len(speakers) or not starts:
        return 0
    colors: dict[str, str] = {}
    vf = d / "voices.json"
    if vf.is_file():
        try:
            vdata = json.loads(vf.read_text(encoding="utf-8"))
            for k, cfg in (vdata.get("speakers") or {}).items():
                if isinstance(cfg, dict) and (ac := _hex_to_ass(str(cfg.get("color", "")))):
                    colors[str(k).lower()] = ac
        except (OSError, ValueError):
            pass
    auto_i = 0
    for spk in speakers:
        k = str(spk or "ke").lower()
        if k != "ke" and k not in colors:
            colors[k] = _hex_to_ass(DEFAULT_CAP_COLORS[auto_i % len(DEFAULT_CAP_COLORS)]) or "&H66E0FF&"
            auto_i += 1
    lines = ass_path.read_text(encoding="utf-8").splitlines(keepends=True)
    styled = 0
    out_lines = []
    for line in lines:
        if not line.startswith("Dialogue:"):
            out_lines.append(line)
            continue
        parts = line.split(",", 9)
        if len(parts) < 10:
            out_lines.append(line)
            continue
        t0, t1 = _ass_sec(parts[1]), _ass_sec(parts[2])
        if t0 is None or t1 is None:
            out_lines.append(line)
            continue
        mid = (t0 + t1) / 2.0
        spk = None
        for span, s_name in zip(starts, speakers):
            if float(span[0]) - 0.05 <= mid <= float(span[1]) + 0.05:
                spk = str(s_name or "ke").lower()
                break
        if not spk or spk == "ke" or spk not in colors:
            out_lines.append(line)
            continue
        ass_col = colors[spk]
        parts[4] = spk
        text = parts[9].replace("\\c&HFFFFFF&", f"\\c{ass_col}")
        m_lead = re.match(r"^(\{[^}]*\})", text)
        if m_lead:
            text = m_lead.group(1) + f"{{\\c{ass_col}}}" + text[m_lead.end():]
        else:
            text = f"{{\\c{ass_col}}}" + text
        parts[9] = text
        out_lines.append(",".join(parts))
        styled += 1
    if styled:
        tmp = ass_path.with_suffix(".ass.tmp")
        tmp.write_text("".join(out_lines), encoding="utf-8")
        os.replace(tmp, ass_path)
    return styled


def start(project: str, step: str, after=None) -> Job:
    """after(job): gọi sau khi tiến trình kết thúc (và sau khi thay mix + đo LUFS ở bước mix)."""
    if step not in STEPS:
        raise ProjectError("Bước không hợp lệ")
    d = project_dir(project)
    params: dict = {"step": step}
    on_end = None
    if step == "make":
        _need(d, ["make_audio"])
        cmd, on_line = [PYTHON, "-u", FILES["make_audio"]], _plain_line
    elif step == "captions":
        _need(d, ["make_captions", "words", "script"])
        cmd, on_line = [PYTHON, "-u", FILES["make_captions"]], _plain_line
        sp = d / FILES["script"]
        raw_script = sp.read_text(encoding="utf-8")
        restore_script = raw_script if scripttext.has_speakers(raw_script) else None
        if restore_script is not None:
            sp.write_text(scripttext.strip_speakers(raw_script), encoding="utf-8")

        def on_end(job: Job, d=d, sp=sp, restore=restore_script):
            try:
                if restore is not None:
                    sp.write_text(restore, encoding="utf-8")
            finally:
                if job.status == "done":
                    n = colorize_captions(d)
                    if n:
                        job.log.append(f"[runner] đã tô màu phụ đề theo nhân vật ({n} dòng)")
    else:
        _need(d, ["voice", "bgm", "sfx"])
        dur = duration(d)
        if not dur:
            raise ProjectError("Không đọc được DUR trong build2.py")
        tmp = state_dir(project) / "mix.tmp.m4a"  # ghi ra tạm, xong mới thay audio/mix.m4a
        try:
            bgm_lufs = _loudness(d / FILES["bgm"])["i"]
        except ProjectError:
            bgm_lufs = None
        gain = music_gain(bgm_lufs)
        params |= {"duration": dur, "bgm_lufs": bgm_lufs, "music_db": gain}
        cmd, on_line = _mix_cmd(dur, tmp, gain), _mix_line

        def on_end(job: Job, tmp=tmp, d=d):
            if job.status != "done" or not tmp.is_file():
                tmp.unlink(missing_ok=True)
                return
            shutil.move(str(tmp), str(d / FILES["mix"]))
            job.log.append("[runner] đã thay audio/mix.m4a; đo LUFS...")
            m = measure(project, "mix")
            job.log.append(f"[runner] LUFS I={m['i']} LRA={m['lra']} TP={m['tp']}")
            job.message = f"Xong · {m['i']} LUFS"
            try:
                spectrum(project)
            except ProjectError as e:
                job.log.append(f"[runner] spectrogram lỗi: {e}")
    with LOCK:
        _check_free(project)
        saved = _backup(project, d, BACKUP[step])
        job = Job(uuid.uuid4().hex[:10], project, "audio", params,
                  total=int(params["duration"] * FPS) if step == "mix" else 0)
        if after is not None:
            def on_end(j: Job, inner=on_end):
                try:
                    if inner:
                        inner(j)
                finally:
                    after(j)
        job.on_end = on_end
        if step == "mix":
            job.log.append(f"[runner] bgm {params['bgm_lufs']} LUFS -> nhạc {params['music_db']} dB trong mix")
        if saved:
            job.log.append(f"[runner] đã sao lưu {', '.join(saved)} vào output/robo/{project}/backup/")
        return _start(job, cmd, d, on_line)


def _loudness(f: Path) -> dict:
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(f), "-af", "ebur128=peak=true:framelog=quiet",
                        "-f", "null", "-"], capture_output=True, timeout=300, creationflags=NOWIN)
    out = r.stderr.decode("utf-8", errors="replace")
    res: dict = {}
    for line in out.splitlines()[-40:]:
        for k, rx in LUFS_RE.items():
            if m := rx.match(line):
                res[k] = float(m.group(1))
    if "i" not in res or res["i"] != res["i"] or res["i"] < -70:
        last = out.strip().splitlines()[-1][:200] if out.strip() else f"mã thoát {r.returncode}"
        raise ProjectError("ffmpeg ebur128 không trả kết quả: " + last)
    return res


def measure(project: str, target: str = "mix") -> dict:
    if target not in ("mix", "voice"):
        raise ProjectError("Chỉ đo được mix hoặc voice")
    d = project_dir(project)
    f = d / FILES[target]
    st = _stat(f)
    if not st:
        raise ProjectError(f"Chưa có {FILES[target]}")
    res = _loudness(f)
    res |= {"at": time.time(), "mtime_ns": st["mtime_ns"], "path": FILES[target]}
    s = _load(project)
    s.setdefault("lufs", {})[target] = res
    _save(project, s)
    return res | {"current": True}


def spectrum(project: str) -> dict:
    d = project_dir(project)
    f = d / FILES["mix"]
    st = _stat(f)
    if not st:
        raise ProjectError("Chưa có audio/mix.m4a")
    out = state_dir(project) / "mix_spec.png"
    tmp = out.with_name("mix_spec.tmp.png")
    r = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(f), "-lavfi",
                        "showspectrumpic=s=1200x400:legend=1", str(tmp)], capture_output=True, timeout=300,
                       creationflags=NOWIN)
    if r.returncode or not tmp.is_file():
        raise ProjectError("ffmpeg showspectrumpic lỗi: " + r.stderr.decode("utf-8", "replace").strip()[-200:])
    os.replace(tmp, out)
    s = _load(project)
    s["spec_mix_ns"] = st["mtime_ns"]
    _save(project, s)
    return {"mtime": out.stat().st_mtime, "current": True}
