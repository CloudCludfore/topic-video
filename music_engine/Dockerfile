# Dựa trên image VieNeu (yt-translate) để dùng chung lớp torch 2.8 + CUDA 12.8 (~7GB) trên ổ đĩa.
# Phải build yt-translate-vieneu trước (docker compose build vieneu trong project yt-translate).
FROM yt-translate-vieneu:latest

USER root
COPY requirements.txt /tmp/
# Giữ nguyên torch/transformers có sẵn, chỉ cài thêm phần Stable Audio cần
RUN pip freeze | grep -iE '^(torch|torchaudio|transformers|huggingface-hub|safetensors|soundfile)==' > /tmp/keep.txt \
 && pip install --no-cache-dir -r /tmp/requirements.txt -c /tmp/keep.txt

WORKDIR /music
COPY server.py .
USER app
# Model nằm trong HF_HOME, mount từ music_engine/hf-cache trên máy host
ENV HF_HOME=/hf HF_HUB_DISABLE_XET=1 MUSIC_PORT=8770 PYTHONUNBUFFERED=1
CMD ["python", "server.py"]
