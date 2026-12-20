"""Tạo thumbnail bằng AI qua Antigravity CLI (agy), chạy như job con của runner.

    python thumbgen.py <project_dir> <prompt_file> <out_png> [9:16|16:9]

Gọi một lần `agy -p ... --output-format json --json-schema ...`: agent xem 3 ảnh ref + yêu cầu của user,
tự viết prompt vẽ chi tiết (giữ nguyên chữ tiêu đề tiếng Việt), rồi dùng công cụ vẽ ảnh của nó để vẽ ảnh theo khổ
video: dọc 9:16 cho Shorts (mặc định), ngang 16:9 cho tập dài (dùng ảnh ref làm tham chiếu). Kết quả trả về
{"image_path", "prompt"}; agy lưu ảnh trong ~/.gemini/antigravity-cli/brain/<conversation_id>/. Ảnh được cắt về đúng
tỉ lệ và lưu PNG ở <out_png>;
runner sẽ chép vào thumb/thumbnail.png (sao lưu bản cũ).

agy dùng tài khoản đã đăng nhập sẵn của máy, không cần key. Không bật --dangerously-skip-permissions:
chạy --mode accept-edits --sandbox, chỉ thêm thư mục thumb/ của project vào workspace.
Biến môi trường: AGY_BIN (đường dẫn agy, mặc định ~/.gemini/bin/agy.exe hoặc agy trong PATH),
AGY_BRAIN (thư mục brain), THUMB_AGY_MODEL (model cho agent, bỏ trống = mặc định của agy).
"""

import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

HOME = Path.home()
REFS = ["thumb/ref_1.jpg", "thumb/ref_2.jpg", "thumb/ref_3.jpg"]
RATIOS = {"9:16": 9 / 16, "16:9": 16 / 9}
TIMEOUT = 900
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
SCHEMA = {"type": "object", "properties": {
    "image_path": {"type": "string", "description": "absolute path of the generated image file"},
    "prompt": {"type": "string", "description": "the exact image-generation prompt you used"}},
    "required": ["image_path", "prompt"]}

# khổ ảnh theo video: (tên loại thumbnail, mô tả khung, tỉ lệ cho công cụ vẽ)
SHAPES = {"9:16": ("YouTube Shorts thumbnails", "a VERTICAL 9:16 image", "9:16 (portrait)"),
          "16:9": ("YouTube video thumbnails (regular horizontal videos)", "a HORIZONTAL 16:9 image",
                   "16:9 (landscape)")}
TASK = (
    "You are an art director for {kind}.\n"
    "1. Look at these reference images (frames from the video, Roblox-style 3D render):\n{refs}\n"
    "2. Rewrite the user's request below into ONE detailed image-generation prompt. Describe: subject and pose, "
    "facial expression, camera angle and framing for {frame}, background, lighting, colors, and the "
    "exact art style of the references. If the request asks for title text, copy that text EXACTLY, character by "
    "character, keeping every Vietnamese diacritic, inside double quotes, and describe its placement, size, font "
    "weight, outline and color. Respect every constraint in the request (e.g. empty areas).\n"
    "3. Generate ONE image with your image generation tool from that prompt, aspect ratio {aspect}, passing "
    "the reference images above as image references so characters and style match. If generation fails with a "
    "temporary capacity error, wait briefly and retry (at most 3 attempts).\n"
    "Do not run shell commands, do not edit or create any other files. "
    "Answer with the absolute path of the generated image and the exact prompt you used.\n\n"
    "User request:\n{request}\n")


class Fatal(RuntimeError):
    """agy báo lỗi không thử lại được (vd 403 tài khoản bị khoá)."""


def say(msg: str) -> None:
    print(msg, flush=True)


def agy_cmd() -> list[str]:
    exe = os.getenv("AGY_BIN") or (str(HOME / ".gemini/bin/agy.exe") if (HOME / ".gemini/bin/agy.exe").is_file()
                                   else shutil.which("agy"))
    if not exe:
        raise RuntimeError("Không tìm thấy Antigravity CLI (agy): cài agy hoặc đặt AGY_BIN")
    return [sys.executable, exe] if exe.endswith(".py") else [exe]


def brain_dir() -> Path:
    return Path(os.getenv("AGY_BRAIN") or HOME / ".gemini/antigravity-cli/brain")


def run_agy(d: Path, refs: list[Path], request: str, shape: str = "9:16") -> dict:
    kind, frame, aspect = SHAPES[shape]
    task = TASK.format(kind=kind, frame=frame, aspect=aspect, refs="\n".join(f"- {r}" for r in refs), request=request)
    cmd = [*agy_cmd(), "-p", task,
           "--output-format", "json", "--json-schema", json.dumps(SCHEMA),
           "--mode", "accept-edits", "--sandbox", "--add-dir", str(d / "thumb")]
    if model := os.getenv("THUMB_AGY_MODEL"):
        cmd += ["--model", model]
    r = subprocess.run(cmd, cwd=d, capture_output=True, timeout=TIMEOUT, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL)
    out = r.stdout.strip()
    start = out.find("{")  # agy có thể in vài dòng trạng thái trước JSON
    try:
        res = json.loads(out[start:]) if start >= 0 else None
    except json.JSONDecodeError:
        res = None
    if not isinstance(res, dict):
        tail = (r.stderr or out).strip()[-400:]
        raise RuntimeError(f"agy lỗi (mã {r.returncode}){': ' + tail if tail else ''}")
    if res.get("status") != "SUCCESS":
        why = str(res.get("error") or res.get("response") or "").strip()[:300]
        msg = f"agy trả {res.get('status')}{': ' + why if why else ''}"
        if '"retryable":false' in (r.stderr or "").replace(" ", ""):
            raise Fatal(msg)
        raise RuntimeError(msg)
    return res


def find_image(res: dict, since: float) -> Path:
    """Ảnh agy vẽ: ưu tiên đường dẫn agent trả, chỉ chấp nhận file trong brain/<conversation_id>/."""
    conv = str(res.get("conversation_id") or "")
    if not conv or "/" in conv or "\\" in conv or conv.startswith("."):
        raise RuntimeError("agy không trả conversation_id")
    root = (brain_dir() / conv).resolve()
    got = (res.get("structured_output") or {}).get("image_path") or ""
    if got:
        p = Path(got).resolve()
        if p.is_file() and p.suffix.lower() in IMG_EXT and root in p.parents:
            return p
    # dự phòng: ảnh mới nhất ở thư mục gốc của conversation (agent con lưu ở đây)
    cands = [p for p in root.glob("*") if p.is_file() and p.suffix.lower() in IMG_EXT and p.stat().st_mtime >= since]
    if not cands:
        note = str(res.get("response") or "").strip()[:300]
        raise RuntimeError(f"agy không trả ảnh{': ' + note if note else ''}")
    return max(cands, key=lambda p: p.stat().st_mtime)


def to_png(data: bytes, shape: str = "9:16") -> tuple[bytes, tuple[int, int]]:
    ratio = RATIOS[shape]
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("RGB")
        w, h = im.size
        if abs(w / h - ratio) > 0.01:  # cắt giữa về đúng tỉ lệ
            if w / h > ratio:
                nw = round(h * ratio)
                im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
            else:
                nh = round(w / ratio)
                im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return buf.getvalue(), im.size


def generate(d: Path, refs: list[Path], request: str, shape: str = "9:16") -> tuple[bytes, str]:
    for attempt in range(2):
        say(f"## agy: xem {len(refs)} ảnh ref, viết prompt và vẽ ảnh {shape}" + (" (thử lại)" if attempt else ""))
        t = time.time()
        try:
            res = run_agy(d, refs, request, shape)
            img = find_image(res, t - 5)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            if attempt == 0 and not isinstance(e, Fatal):
                say(f"Lỗi: {e if isinstance(e, RuntimeError) else 'quá thời gian'}; thử lại sau 15 s")
                time.sleep(15)
                continue
            raise RuntimeError(str(e) if isinstance(e, RuntimeError) else "agy quá thời gian") from None
        prompt = str((res.get("structured_output") or {}).get("prompt") or "").strip()
        say(f"Xong sau {time.time() - t:.0f} s. Prompt vẽ:")
        for line in prompt.splitlines():
            say("  " + line)
        return img.read_bytes(), prompt
    raise RuntimeError("agy không trả ảnh")


def main() -> int:
    d, prompt_file, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
    shape = sys.argv[4] if len(sys.argv) > 4 else "9:16"
    if shape not in SHAPES:
        say(f"!!! Khổ ảnh lạ: {shape} (9:16 hoặc 16:9)")
        return 2
    request = prompt_file.read_text(encoding="utf-8").strip()
    refs = [d / r for r in REFS if (d / r).is_file()]
    if not refs:
        say("!!! Chưa có thumb/ref_1..3.jpg: xuất ảnh tham chiếu trước")
        return 2
    try:
        data, prompt = generate(d, refs, request, shape)
        png, size = to_png(data, shape)
    except (RuntimeError, OSError, ValueError) as e:
        say(f"!!! {e}")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(png)
    out.with_suffix(".txt").write_text(prompt + "\n", encoding="utf-8")
    say(f"Đã tạo ảnh {size[0]}×{size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
