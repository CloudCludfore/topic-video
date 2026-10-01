"""Worker tạo nhạc nền bằng Stable Audio Open (chạy trong venv tts_engine/.venv, GPU).

Gọi: python music.py job.json
job.json: {"prompt": "...", "out": "...wav", "seconds": 45, "seed": 123}

Model có giấy phép Stability AI Community License: dùng thương mại miễn phí khi doanh thu năm < 1 triệu USD.
Model là gated repo trên Hugging Face: cần chấp nhận giấy phép và đặt HF_TOKEN.
"""

import json
import sys
from pathlib import Path

MODEL_ID = "stabilityai/stable-audio-open-1.0"
MAX_SECONDS = 47.0  # giới hạn của model
NEGATIVE = "vocals, singing, speech, low quality, noise, distortion, clipping"


def main() -> None:
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))

    import soundfile as sf
    import torch
    from diffusers import StableAudioPipeline

    pipe = StableAudioPipeline.from_pretrained(MODEL_ID, torch_dtype=torch.float16).to("cuda")
    generator = torch.Generator("cuda").manual_seed(int(job.get("seed", 0)))
    audio = pipe(
        job["prompt"],
        negative_prompt=NEGATIVE,
        num_inference_steps=int(job.get("steps", 100)),
        audio_end_in_s=min(float(job.get("seconds", 45)), MAX_SECONDS),
        num_waveforms_per_prompt=1,
        generator=generator,
    ).audios
    sf.write(job["out"], audio[0].T.float().cpu().numpy(), pipe.vae.sampling_rate)
    print("done", flush=True)


if __name__ == "__main__":
    main()
