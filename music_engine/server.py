"""Dịch vụ tạo nhạc nền bằng Stable Audio Open (GPU), chạy trong container riêng.

GET  /health -> {"ok": true, "loaded": bool}
POST /music  {"prompt": "...", "seconds": 45, "seed": 123, "steps": 100} -> audio/wav

Model nạp khi có yêu cầu đầu tiên, tự giải phóng VRAM sau IDLE_UNLOAD giây không dùng
(GPU dùng chung với VieNeu). Mỗi lần chỉ tạo một bài.

Model có giấy phép Stability AI Community License: dùng thương mại miễn phí khi doanh thu năm < 1 triệu USD.
Model là gated repo trên Hugging Face: cần chấp nhận giấy phép và đặt HF_TOKEN (chỉ cần lần tải đầu).
"""

import gc
import io
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL_ID = "stabilityai/stable-audio-open-1.0"
MAX_SECONDS = 47.0  # giới hạn của model
NEGATIVE = "vocals, singing, speech, low quality, noise, distortion, clipping"
IDLE_UNLOAD = float(os.getenv("IDLE_UNLOAD", "300"))
MAX_BODY = 64 * 1024

_lock = threading.Lock()
_pipe = None
_last_used = 0.0


def _load():
    global _pipe
    if _pipe is None:
        import torch
        from diffusers import StableAudioPipeline

        t = time.time()
        _pipe = StableAudioPipeline.from_pretrained(MODEL_ID, torch_dtype=torch.float16).to("cuda")
        print(f"model loaded in {time.time() - t:.1f}s", flush=True)
    return _pipe


def _unload() -> None:
    global _pipe
    if _pipe is not None:
        import torch

        _pipe = None
        gc.collect()
        torch.cuda.empty_cache()
        print("model unloaded (idle)", flush=True)


def _idle_watch() -> None:
    while True:
        time.sleep(30)
        with _lock:
            if _pipe is not None and time.time() - _last_used > IDLE_UNLOAD:
                _unload()


def generate(prompt: str, seconds: float, seed: int, steps: int) -> bytes:
    global _last_used
    import soundfile as sf
    import torch

    with _lock:
        pipe = _load()
        t = time.time()
        audio = pipe(
            prompt,
            negative_prompt=NEGATIVE,
            num_inference_steps=steps,
            audio_end_in_s=min(seconds, MAX_SECONDS),
            num_waveforms_per_prompt=1,
            generator=torch.Generator("cuda").manual_seed(seed),
        ).audios
        buf = io.BytesIO()
        sf.write(buf, audio[0].T.float().cpu().numpy(), pipe.vae.sampling_rate, format="WAV")
        _last_used = time.time()
        print(f"generated {seconds:.0f}s / {steps} steps in {_last_used - t:.1f}s", flush=True)
    return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: dict) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json")

    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(200, {"ok": True, "loaded": _pipe is not None})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/music":
            return self._json(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= MAX_BODY:
                raise ValueError("body size")
            job = json.loads(self.rfile.read(n))
            prompt = str(job["prompt"]).strip()[:1000]
            if not prompt:
                raise ValueError("empty prompt")
            seconds = max(1.0, float(job.get("seconds", 45)))
            seed = int(job.get("seed", 0)) % 2**31
            steps = min(max(int(job.get("steps", 100)), 10), 200)
        except (ValueError, KeyError, TypeError) as e:
            return self._json(400, {"error": f"bad request: {e}"})
        try:
            wav = generate(prompt, seconds, seed, steps)
        except Exception as e:  # lỗi GPU/model: trả về để app dùng nhạc có sẵn
            return self._json(500, {"error": repr(e)[:400]})
        self._send(200, wav, "audio/wav")

    def log_message(self, fmt, *args) -> None:
        print(f"{self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    threading.Thread(target=_idle_watch, daemon=True).start()
    port = int(os.getenv("MUSIC_PORT", "8770"))
    print(f"listening on :{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
