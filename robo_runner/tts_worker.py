"""Tạo giọng VieNeu cho một project (chạy với cwd = thư mục project, do tts.py gọi làm job).

usage: python tts_worker.py <voice> <subdir>
  vieneu/script.txt -> vieneu/<subdir>/sNN.mp3 (mỗi câu một lần gọi VieNeu trong container yt-translate-vieneu)
  -> python vieneu/fit.py vieneu/<subdir>  (voice.m4a, words.json, vieneu/starts.json)
  -> đặt DUR trong build2.py = độ dài giọng làm tròn lên.
Hỗ trợ kịch bản đối thoại [SPEAKER]: đọc voices.json (giọng + pitch theo nhân vật), tự đổi cao độ nhẹ bằng ffmpeg
nếu pitch != 0, gỡ tạm nhãn khi chạy fit.py rồi khôi phục script.txt, và ghi thêm speakers/lines vào starts.json.
Văn bản gửi qua stdin dạng JSON, không bao giờ nằm trong dòng lệnh.
"""

import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import scripttext

CONTAINER = os.getenv("VIENEU_CONTAINER", "yt-translate-vieneu")
DOCKER = os.getenv("DOCKER_EXE", "docker")
TTS_CODE = ("import sys,urllib.request as u;"
            "r=u.Request('http://127.0.0.1:8768/tts',data=sys.stdin.buffer.read(),"
            "headers={'Content-Type':'application/json'});"
            "sys.stdout.buffer.write(u.urlopen(r,timeout=180).read())")
HEALTH_CODE = ("import json,urllib.request as u;"
               "print(json.dumps(json.load(u.urlopen('http://127.0.0.1:8768/health',timeout=10))['voices']))")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DUR_LINE_RE = re.compile(r"^DUR\s*=\s*[\d.]+.*$", re.M)
TAIL_SEC = 0.5  # giữ sau chữ cuối để câu không bị cắt cụt
AUTO_PITCHES = (0.0, 2.5, -2.0, 3.8, -3.2, 1.5, -1.2)


def say(msg: str) -> None:
    print(msg, flush=True)


def _ffmpeg() -> str:
    if env := os.getenv("FFMPEG_EXE"):
        return env
    if found := shutil.which("ffmpeg"):
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def _pitch_shift(mp3: bytes, semitones: float, tmp_dir: Path) -> bytes:
    """Đổi cao độ nhẹ (semitones trong [-6, 6]) giữ nguyên tốc độ đọc bằng ffmpeg."""
    semi = max(-6.0, min(6.0, float(semitones)))
    if abs(semi) < 0.05:
        return mp3
    factor = 2.0 ** (semi / 12.0)
    src = tmp_dir / "_pitch_in.mp3"
    dst = tmp_dir / "_pitch_out.mp3"
    src.write_bytes(mp3)
    try:
        af = f"aresample=44100,asetrate=44100*{factor:.6f},aresample=44100,atempo={1.0 / factor:.6f}"
        r = subprocess.run([_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
                            "-i", str(src), "-af", af, "-b:a", "192k", str(dst)],
                           capture_output=True, timeout=60, creationflags=FLAGS)
        if r.returncode != 0 or not dst.is_file() or dst.stat().st_size < 1000:
            return mp3  # fallback giữ nguyên nếu ffmpeg lỗi
        return dst.read_bytes()
    finally:
        src.unlink(missing_ok=True)
        dst.unlink(missing_ok=True)


def _load_voice_map(default_voice: str, available: list[str]) -> dict[str, tuple[str, float]]:
    """Đọc voices.json (nếu có) -> {speaker_key: (voice_name, pitch_semitones)}."""
    out: dict[str, tuple[str, float]] = {"ke": (default_voice, 0.0)}
    vf = Path("voices.json")
    if not vf.is_file():
        return out
    try:
        data = json.loads(vf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    spks = data.get("speakers") if isinstance(data, dict) else None
    if not isinstance(spks, dict):
        return out
    avail_set = set(available)
    for k, cfg in spks.items():
        if not isinstance(cfg, dict):
            continue
        v = str(cfg.get("voice") or "").strip()
        if not v or v not in avail_set:
            v = default_voice
        try:
            pitch = float(cfg.get("pitch", 0.0))
        except (TypeError, ValueError):
            pitch = 0.0
        out[str(k).lower()] = (v, max(-6.0, min(6.0, pitch)))
    return out


def _resolve_speaker(spk: str | None, vmap: dict[str, tuple[str, float]],
                     default_voice: str, available: list[str]) -> tuple[str, float]:
    """Chọn (voice, pitch) cho một nhân vật; nhân vật chưa khai báo tự được gán giọng/pitch khác để dễ phân biệt."""
    if not spk:
        return default_voice, 0.0
    key = spk.lower()
    if key in vmap:
        return vmap[key]
    idx = len(vmap)
    others = [v for v in available if v != default_voice]
    if others:
        v = others[(idx - 1) % len(others)]
        p = AUTO_PITCHES[(idx // max(len(others), 1)) % len(AUTO_PITCHES)]
    else:
        v = default_voice
        p = AUTO_PITCHES[idx % len(AUTO_PITCHES)]
    vmap[key] = (v, p)
    return v, p


def docker_py(code: str, stdin: bytes = b"") -> bytes:
    r = subprocess.run([DOCKER, "exec", "-i", CONTAINER, "python", "-c", code], input=stdin,
                       capture_output=True, timeout=240, creationflags=FLAGS)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip()[-500:] or f"docker exec lỗi {r.returncode}")
    return r.stdout


def video_dur(total: float, starts: list) -> float:
    """Độ dài video: hết câu cuối + TAIL_SEC (fit.py thêm ~1.2 s lặng ở cuối giọng; Shorts tự phát lại nên đuôi
    lặng/đen làm vòng lặp bị khựng). Làm tròn lên 0.1 s, không dài hơn giọng làm tròn lên."""
    full = float(math.ceil(total))
    if not starts:
        return full
    return min(full, math.ceil((float(starts[-1][1]) + TAIL_SEC) * 10) / 10)


def main() -> int:
    voice, sub = sys.argv[1], sys.argv[2]
    if not re.fullmatch(r"[a-z0-9_]{1,32}", sub):
        say("!!! thư mục giọng không hợp lệ")
        return 2
    script_path = Path("script.txt")
    script = script_path.read_text(encoding="utf-8")
    vscript = Path("vieneu/script.txt").read_text(encoding="utf-8")
    errs = scripttext.check(script, vscript)
    if errs:
        for e in errs:
            say(f"!!! {e}")
        return 2
    voices = json.loads(docker_py(HEALTH_CODE))
    if voice not in voices:
        say(f"!!! VieNeu không có giọng {voice}")
        return 2
    is_dlg = scripttext.has_speakers(script)
    parsed_script = scripttext.parse_dialogue(script) if is_dlg else []
    sents = scripttext.tts_sentences(vscript)
    speakers = [spk for spk, _ in parsed_script] if is_dlg and len(parsed_script) == len(sents) else [None] * len(sents)
    vmap = _load_voice_map(voice, voices) if is_dlg else {}
    out = Path("vieneu") / sub
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("s[0-9]*.mp3"):
        old.unlink()
    say(f"tts total {len(sents)}")
    for i, (s, spk) in enumerate(zip(sents, speakers)):
        svoice, spitch = _resolve_speaker(spk, vmap, voice, voices) if is_dlg else (voice, 0.0)
        mp3 = docker_py(TTS_CODE, json.dumps({"text": s, "voice": svoice}, ensure_ascii=False).encode("utf-8"))
        if len(mp3) < 1000:
            say(f"!!! câu {i}: VieNeu trả về dữ liệu quá ngắn")
            return 1
        if abs(spitch) >= 0.05:
            mp3 = _pitch_shift(mp3, spitch, out)
        (out / f"s{i:02d}.mp3").write_bytes(mp3)
        tag = f" [{spk.upper()}:{svoice}{spitch:+.1f}st]" if spk else ""
        say(f"tts {i + 1}/{len(sents)} {len(mp3) // 1024}KB{tag}")
    say("fit start")
    if is_dlg:
        # fit.py đọc script.txt trực tiếp: tạm bỏ nhãn [SPEAKER] để words.json không chứa nhãn, luôn khôi phục lại.
        script_path.write_text(scripttext.strip_speakers(script), encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, "vieneu/fit.py", f"vieneu/{sub}"], creationflags=FLAGS)
    finally:
        if is_dlg:
            script_path.write_text(script, encoding="utf-8")
    if r.returncode:
        say(f"!!! fit.py lỗi (mã {r.returncode})")
        return 1
    st_path = Path("vieneu/starts.json")
    st = json.loads(st_path.read_text(encoding="utf-8"))
    if is_dlg and isinstance(st.get("starts"), list) and len(st["starts"]) == len(parsed_script):
        st["speakers"] = [spk or "ke" for spk, _ in parsed_script]
        st["lines"] = [
            {"i": idx + 1, "speaker": spk or "ke", "t0": round(float(span[0]), 3),
             "t1": round(float(span[1]), 3), "text": body}
            for idx, ((spk, body), span) in enumerate(zip(parsed_script, st["starts"]))
        ]
        st_path.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    total = st["total"]
    dur = video_dur(total, st.get("starts") or [])
    b = Path("build2.py")
    text, n = DUR_LINE_RE.subn(f"DUR = {dur:.1f}  # video length in seconds (voice {total} s)",
                               b.read_text(encoding="utf-8"), count=1)
    if n != 1:
        say("!!! build2.py không có dòng DUR = ...")
        return 1
    b.write_text(text, encoding="utf-8", newline="")
    say(f"DUR {dur:.1f} voice {total}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # stdout là pipe: mặc định theo codepage Windows
    try:
        sys.exit(main())
    except Exception as e:  # in lỗi gọn cho log job
        say(f"!!! {type(e).__name__}: {e}")
        sys.exit(1)
