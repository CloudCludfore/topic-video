"""Tạo giọng VieNeu cho một project (chạy với cwd = thư mục project, do tts.py gọi làm job).

usage: python tts_worker.py <voice> <subdir>
  vieneu/script.txt -> vieneu/<subdir>/sNN.mp3 (mỗi câu một lần gọi VieNeu trong container yt-translate-vieneu)
  -> python vieneu/fit.py vieneu/<subdir>  (voice.m4a, words.json, vieneu/starts.json)
  -> đặt DUR trong build2.py = độ dài giọng làm tròn lên.
Văn bản gửi qua stdin dạng JSON, không bao giờ nằm trong dòng lệnh.
"""

import json
import math
import os
import re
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


def say(msg: str) -> None:
    print(msg, flush=True)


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
    script = Path("script.txt").read_text(encoding="utf-8")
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
    sents = scripttext.tts_sentences(vscript)
    out = Path("vieneu") / sub
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("s[0-9][0-9].mp3"):
        old.unlink()
    say(f"tts total {len(sents)}")
    for i, s in enumerate(sents):
        mp3 = docker_py(TTS_CODE, json.dumps({"text": s, "voice": voice}, ensure_ascii=False).encode("utf-8"))
        if len(mp3) < 1000:
            say(f"!!! câu {i}: VieNeu trả về dữ liệu quá ngắn")
            return 1
        (out / f"s{i:02d}.mp3").write_bytes(mp3)
        say(f"tts {i + 1}/{len(sents)} {len(mp3) // 1024}KB")
    say("fit start")
    r = subprocess.run([sys.executable, "vieneu/fit.py", f"vieneu/{sub}"], creationflags=FLAGS)
    if r.returncode:
        say(f"!!! fit.py lỗi (mã {r.returncode})")
        return 1
    st = json.loads(Path("vieneu/starts.json").read_text(encoding="utf-8"))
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
