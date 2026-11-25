"""Tạo thumbnail bằng AI qua CLIProxyAPI (chạy như job con của runner).

    python thumbgen.py <project_dir> <prompt_file> <out_png>

Bước 1: model chữ (THUMB_PROMPT_MODEL, mặc định gemini-4-neon-xhigh) xem 3 ảnh ref + prompt của user,
viết lại thành prompt vẽ chi tiết (giữ nguyên chữ tiêu đề tiếng Việt).
Bước 2: model ảnh (THUMB_IMAGE_MODEL, mặc định gemini-3.1-flash-image) nhận cùng ảnh ref + prompt đó, vẽ ảnh dọc 9:16.
Ảnh ra được cắt về 9:16 và lưu PNG ở <out_png>; runner sẽ chép vào thumb/thumbnail.png (sao lưu bản cũ).
Key lấy từ biến môi trường CLIPROXY_API_KEY, chỉ gửi tới proxy (mặc định localhost), không in ra.
"""

import base64
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

PROXY = os.getenv("CLIPROXY_URL", "http://127.0.0.1:8317").rstrip("/")
PROMPT_MODEL = os.getenv("THUMB_PROMPT_MODEL", "gemini-4-neon-xhigh")
IMAGE_MODEL = os.getenv("THUMB_IMAGE_MODEL", "gemini-3.1-flash-image")
REFS = ["thumb/ref_1.jpg", "thumb/ref_2.jpg", "thumb/ref_3.jpg"]
RATIO = 9 / 16
TIMEOUT = 600

DIRECTOR = (
    "You are an art director for YouTube Shorts thumbnails. The attached images are frames from the video "
    "(Roblox-style 3D render). Rewrite the user's request below into ONE detailed prompt for an image-generation "
    "model that will receive the same reference images. Describe: subject and pose, facial expression, camera angle "
    "and framing for a VERTICAL 9:16 image, background, lighting, colors, and the exact art style of the references. "
    "If the request asks for title text, copy that text EXACTLY, character by character, keeping every Vietnamese "
    "diacritic, inside double quotes, and describe its placement, size, font weight, outline and color. "
    "Respect every constraint in the request (e.g. empty areas). Output only the final prompt, no preamble, "
    "no markdown.\n\nUser request:\n")


def say(msg: str) -> None:
    print(msg, flush=True)


def _post(model: str, body: dict) -> dict:
    req = urllib.request.Request(
        f"{PROXY}/v1beta/models/{model}:generateContent", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.getenv('CLIPROXY_API_KEY', '')}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.load(r)


def _err(e: urllib.error.HTTPError) -> str:
    try:
        return json.loads(e.read())["error"]["message"]
    except Exception:
        return e.reason or str(e.code)


def _parts(resp: dict) -> list[dict]:
    return [p for c in resp.get("candidates") or [] for p in (c.get("content") or {}).get("parts") or []]


def _ref_parts(d: Path) -> list[dict]:
    return [{"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode((d / r).read_bytes()).decode()}}
            for r in REFS if (d / r).is_file()]


def write_prompt(refs: list[dict], request: str) -> str:
    say(f"## Bước 1/2: {PROMPT_MODEL} viết prompt vẽ ({len(refs)} ảnh ref)")
    t = time.time()
    resp = _post(PROMPT_MODEL, {"contents": [{"role": "user", "parts": [*refs, {"text": DIRECTOR + request}]}]})
    text = "".join(p.get("text", "") for p in _parts(resp) if not p.get("thought")).strip()
    if not text:
        raise RuntimeError(f"{PROMPT_MODEL} không trả prompt")
    say(f"Xong sau {time.time() - t:.0f} s. Prompt vẽ:")
    for line in text.splitlines():
        say("  " + line)
    return text


def draw(refs: list[dict], prompt: str) -> bytes:
    say(f"## Bước 2/2: {IMAGE_MODEL} vẽ ảnh 9:16")
    body = {"contents": [{"role": "user", "parts": [*refs, {"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
    t = time.time()
    for attempt in range(3):
        try:
            resp = _post(IMAGE_MODEL, body)
        except urllib.error.HTTPError as e:
            msg = _err(e)
            if e.code == 400 and "imageConfig" in body["generationConfig"]:
                say(f"Model không nhận imageConfig ({msg}); thử lại không có (sẽ tự cắt về 9:16)")
                body["generationConfig"].pop("imageConfig")
                continue
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                say(f"Lỗi {e.code}: {msg}; thử lại sau 10 s")
                time.sleep(10)
                continue
            raise RuntimeError(f"{IMAGE_MODEL} lỗi {e.code}: {msg}")
        for p in _parts(resp):
            if (inline := p.get("inlineData")) and inline.get("data"):
                say(f"Xong sau {time.time() - t:.0f} s")
                return base64.b64decode(inline["data"])
        note = " ".join(p.get("text", "") for p in _parts(resp)).strip()[:300]
        if attempt < 2:
            say(f"Không có ảnh trong kết quả{': ' + note if note else ''}; thử lại")
            continue
        raise RuntimeError(f"{IMAGE_MODEL} không trả ảnh{': ' + note if note else ''}")
    raise RuntimeError(f"{IMAGE_MODEL} không trả ảnh")


def to_png(data: bytes) -> tuple[bytes, tuple[int, int]]:
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("RGB")
        w, h = im.size
        if abs(w / h - RATIO) > 0.01:  # cắt giữa về đúng 9:16
            if w / h > RATIO:
                nw = round(h * RATIO)
                im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
            else:
                nh = round(w / RATIO)
                im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return buf.getvalue(), im.size


def main() -> int:
    d, prompt_file, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    if not os.getenv("CLIPROXY_API_KEY"):
        say("!!! Thiếu biến môi trường CLIPROXY_API_KEY cho runner")
        return 2
    request = prompt_file.read_text(encoding="utf-8").strip()
    refs = _ref_parts(d)
    if not refs:
        say("!!! Chưa có thumb/ref_1..3.jpg: xuất ảnh tham chiếu trước")
        return 2
    try:
        prompt = write_prompt(refs, request)
        png, size = to_png(draw(refs, prompt))
    except (RuntimeError, OSError, ValueError) as e:
        msg = _err(e) if isinstance(e, urllib.error.HTTPError) else str(e)
        say(f"!!! {msg}")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(png)
    out.with_suffix(".txt").write_text(prompt + "\n", encoding="utf-8")
    say(f"Đã tạo ảnh {size[0]}×{size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
