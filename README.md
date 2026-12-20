# Topic Video

Tạo video ngắn dọc 9:16 (Shorts/Reels/TikTok) tiếng Việt từ một chủ đề:

```
chủ đề ─► kịch bản (Claude) ─► giọng đọc (VieNeu / Edge TTS) ─► ảnh minh họa (Gemini) / b-roll (Pexels) / clip
        ─► nhạc nền (Stable Audio Open) ─► dựng video có phụ đề (Remotion hoặc ffmpeg) ─► output/<job>/final.mp4
```

Có web UI để nhập chủ đề, chọn template/giọng, theo dõi tiến độ, sửa từng cảnh, tạo thumbnail và render lại.
Ngoài ra có màn hình **Roblox Studio** điều khiển project `robo-videos` (Blender) qua `robo_runner` chạy trên Windows.

---

## Mục lục

1. [Kiến trúc](#kiến-trúc)
2. [Yêu cầu](#yêu-cầu)
3. [Cấu hình `.env`](#cấu-hình-env)
4. [Chạy bằng Docker (khuyên dùng)](#chạy-bằng-docker-khuyên-dùng)
5. [Chạy local (không Docker)](#chạy-local-không-docker)
6. [Robo runner (màn hình Roblox Studio)](#robo-runner-màn-hình-roblox-studio)
7. [Sử dụng](#sử-dụng)
8. [Biến môi trường](#biến-môi-trường)
9. [Cấu trúc thư mục](#cấu-trúc-thư-mục)
10. [Xử lý sự cố](#xử-lý-sự-cố)

---

## Kiến trúc

| Thành phần | Chạy ở đâu | Cổng | Vai trò |
|---|---|---|---|
| `app` (FastAPI + Remotion) | container `topic-video-app-1` hoặc local | `127.0.0.1:8000` | Web UI, API, toàn bộ pipeline dựng video |
| `music` (Stable Audio Open) | container `topic-video-music`, GPU | `127.0.0.1:8770` | Tạo nhạc nền theo prompt (`POST /music`) |
| VieNeu TTS | container `yt-translate-vieneu` (project **yt-translate**), GPU | `8768` (trong mạng Docker) | Giọng đọc tiếng Việt, clone giọng |
| CLIProxyAPI | trên máy host | `127.0.0.1:8317` | Proxy cho Claude Code (kịch bản) và Gemini (ảnh) |
| `robo_runner` | Windows host (venv riêng) | `127.0.0.1:8320` | Chạy Blender/ffmpeg cho robo-videos |

Ghi chú:

- Giọng **Edge TTS** (`vi-VN-HoaiMyNeural`, `vi-VN-NamMinhNeural`) chạy qua mạng, không cần GPU, luôn có sẵn.
  Giọng VieNeu chỉ hiện trong danh sách khi container VieNeu đang chạy.
- Nhạc nền AI là tuỳ chọn: nếu service `music` không chạy, app lấy nhạc có sẵn trong `assets/music/<mood>/`.
- Image `music` được build **dựa trên image `yt-translate-vieneu`** để dùng chung lớp PyTorch + CUDA (~7 GB),
  chỉ thêm khoảng 50 MB. Vì vậy phải build VieNeu trước.

---

## Yêu cầu

**Chung**

- Windows 10/11 (đã dùng chính) hoặc Linux.
- Git.
- Một cách sinh kịch bản: CLIProxyAPI (mặc định), gói đăng nhập Claude Code, hoặc `ANTHROPIC_API_KEY`.

**Chạy bằng Docker**

- Docker Desktop (WSL2 backend) với Docker Compose v2.
- GPU NVIDIA + driver mới + GPU support trong Docker Desktop (cho VieNeu và nhạc AI).
  Kiểm tra: `docker run --rm --gpus all nvidia/cuda:12.8.0-base-ubuntu24.04 nvidia-smi`.
- Project [yt-translate](../yt-translate) cạnh project này (cung cấp image và container VieNeu).
- Dung lượng: image app ~3 GB, image VieNeu ~12 GB, model Stable Audio ~9.5 GB, model VieNeu vài GB.
- VRAM: VieNeu + Stable Audio fp16 cùng chạy dùng gần 10 GB (đã chạy được trên RTX 3080 10 GB).
  Model nhạc tự giải phóng VRAM sau 5 phút không dùng.

**Chạy local**

- Python 3.12+ (đã chạy trên 3.12 và 3.14).
- Node.js 20+ và npm (cho Remotion và Claude Code CLI).
- Docker vẫn cần nếu muốn dùng giọng VieNeu hoặc nhạc AI (hai service này chỉ chạy trong container).
- ffmpeg **không** cần cài riêng: lấy từ gói `imageio-ffmpeg`.

---

## Cấu hình `.env`

```powershell
Copy-Item .env.example .env
```

Mở `.env` và điền tối thiểu:

| Biến | Bắt buộc | Ghi chú |
|---|---|---|
| `SCRIPT_BACKEND` | có | `cli` (Claude Code), `api` (Anthropic API) hoặc `auto` |
| `CLAUDE_CLI_BASE_URL` | với `cli` qua proxy | Mặc định `http://127.0.0.1:8317`; để trống để dùng gói đăng nhập Claude Code |
| `CLIPROXY_API_KEY` | với proxy | Nên đặt làm **biến môi trường Windows** thay vì ghi vào `.env` |
| `ANTHROPIC_API_KEY` | với `api` | |
| `PEXELS_API_KEY` | không | B-roll video cho template `classic`/`meme`; trống thì dùng ảnh AI |
| `HF_TOKEN` | lần đầu tạo nhạc | Token Hugging Face (quyền read), sau khi chấp nhận giấy phép [stable-audio-open-1.0](https://huggingface.co/stabilityai/stable-audio-open-1.0) |
| `ROBO_RUNNER_TOKEN` | không | `robo_runner/start.ps1` tự tạo nếu trống |

> Không commit `.env`. File đã có trong `.gitignore`.

---

## Chạy bằng Docker (khuyên dùng)

### 1. Chuẩn bị mạng Docker dùng chung

`docker-compose.yml` nối app vào hai mạng có sẵn từ project khác. Nếu chưa có, tạo trước:

```powershell
docker network create cliproxy_default
```

```powershell
docker network create yt-translate_default
```

(`cliproxy_default` là mạng của container cloudflared/CLIProxyAPI; `yt-translate_default` do project
yt-translate tạo khi `docker compose up`. Tạo tay chỉ để compose không báo lỗi khi chưa có các project đó.)

### 2. Chạy VieNeu (project yt-translate)

```powershell
cd ..\yt-translate
docker compose up -d --build vieneu
```

Lần đầu VieNeu tải model vào volume `vieneu-models` (vài phút). Kiểm tra:

```powershell
docker exec yt-translate-vieneu python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8768/health').read())"
```

Giọng clone đặt ở `yt-translate/vieneu/voices/*.wav` (ví dụ `giong-cua-toi.wav`).

### 3. Model nhạc (Stable Audio Open)

Model nằm trong `music_engine/hf-cache` (mount vào container tại `/hf`).

- Nếu đã có thư mục này: không cần làm gì.
- Nếu chưa có: chấp nhận giấy phép trên Hugging Face, đặt `HF_TOKEN` trong `.env`.
  Lần tạo nhạc đầu tiên container sẽ tự tải ~9.5 GB vào `music_engine/hf-cache`.

### 4. Build và chạy

```powershell
cd ..\topic-video
docker compose up -d --build
```

Lệnh này build và chạy hai service:

- `app`: image `topic-video:dev` (Python 3.12 + Node 22 + Chrome headless cho Remotion + Claude Code CLI).
- `music`: image `topic-video-music` (dựa trên `yt-translate-vieneu:latest`).

Mở **http://127.0.0.1:8000**.

### 5. Kiểm tra

```powershell
docker compose ps
```

```powershell
curl.exe -s http://127.0.0.1:8770/health
```

```powershell
docker compose logs -f app
```

`/health` của music trả `{"ok": true, "loaded": false}`; `loaded` thành `true` sau lần tạo nhạc đầu tiên.
Lần đầu tạo nhạc mất ~2 phút (nạp model lên GPU), các lần sau ~40 giây cho 45 giây nhạc.

### Phát triển trong Docker

- `./app`, `./remotion/src`, `./assets`, `./output` được mount trực tiếp: sửa code Python là uvicorn tự reload
  (polling, vì bind mount từ Windows không có inotify). Không cần build lại.
- Sửa `requirements.txt`, `Dockerfile` hoặc `remotion/package.json` thì build lại: `docker compose up -d --build app`.
- Sửa `music_engine/server.py` thì: `docker compose up -d --build music`.
- `node_modules` của Remotion (bản Linux) nằm trong volume `remotion_node_modules`, tách khỏi bản Windows.
- App gọi các dịch vụ trên máy host qua `host.docker.internal` (CLIProxyAPI 8317, robo_runner 8320).

### Dừng

```powershell
docker compose down
```

---

## Chạy local (không Docker)

Hướng dẫn cho Windows PowerShell; Linux/macOS tương tự (đổi đường dẫn `Scripts\` thành `bin/`).

### 1. Python

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Remotion

```powershell
cd remotion; npm ci; npx remotion browser ensure; cd ..
```

Nếu `node_modules` từng được cài từ Linux/Docker, xoá `remotion/node_modules` rồi chạy lại `npm ci`.

### 3. Claude Code CLI (khi `SCRIPT_BACKEND=cli`)

```powershell
npm install -g @anthropic-ai/claude-code
```

Dùng gói đăng nhập: chạy `claude` một lần để đăng nhập, để trống `CLAUDE_CLI_BASE_URL`.
Dùng CLIProxyAPI: để `CLAUDE_CLI_BASE_URL=http://127.0.0.1:8317` và đặt biến môi trường `CLIPROXY_API_KEY`.

### 4. Giọng VieNeu và nhạc AI (tuỳ chọn)

Hai dịch vụ này vẫn chạy trong Docker; app local gọi qua cổng mở trên `127.0.0.1`.

- Nhạc: chỉ chạy service `music` (đã mở `127.0.0.1:8770`):

  ```powershell
  docker compose up -d --build music
  ```

  và thêm vào `.env`: `MUSIC_URL=http://127.0.0.1:8770`.

- VieNeu: container `yt-translate-vieneu` mặc định không mở cổng ra host. Thêm vào service `vieneu`
  trong `yt-translate/docker-compose.yml`:

  ```yaml
      ports:
        - "127.0.0.1:8768:8768"
  ```

  chạy lại `docker compose up -d vieneu` trong yt-translate, rồi thêm vào `.env`: `VIENEU_URL=http://127.0.0.1:8768`.

Không cần hai dịch vụ này thì đặt `MUSIC_GEN_ENABLED=0` và chỉ dùng giọng Edge.

### 5. Chạy

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app
```

Mở **http://127.0.0.1:8000**. Nếu cổng 8000 đang bị container chiếm, dừng container hoặc đổi `--port`
(hoặc đổi `APP_PORT` cho Docker).

---

## Robo runner (màn hình Roblox Studio)

`robo_runner` là một FastAPI nhỏ chạy **trên Windows host** (không trong Docker) vì cần Blender, Git Bash,
Docker CLI và thư mục `robo-videos`. App (Docker hoặc local) gọi nó qua `ROBO_RUNNER_URL` với `ROBO_RUNNER_TOKEN`.
Runner chỉ có các thao tác cố định, không chạy lệnh tuỳ ý.

Yêu cầu:

- Blender 5.1 (mặc định `C:\Program Files\Blender Foundation\Blender 5.1\blender.exe`, đổi bằng `BLENDER_EXE`).
- Git for Windows (`GIT_BASH_EXE`), Docker CLI (dùng VieNeu cho giọng đọc).
- Thư mục project `robo-videos` (mặc định `E:\Projects\robo-videos`, đổi bằng `ROBO_ROOT`;
  trong Docker mount read-only qua `ROBO_HOST_DIR`, mặc định `../robo-videos`).

Chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\robo_runner\start.ps1
```

Script tự tạo `robo_runner/.venv`, cài `robo_runner/requirements.txt`, lấy hoặc tạo `ROBO_RUNNER_TOKEN`
(ghi vào `.env`) rồi chạy ở `127.0.0.1:8320`. Nếu token vừa được tạo mới, chạy lại `docker compose up -d`
để container app nhận token.

Biến tuỳ chọn: `ROBO_RENDER_PROCS` (số tiến trình Blender render song song, mặc định 3),
`ROBO_TEMPLATE`, `CLIPROXY_URL`, `AGENT_FWD_PORT` (8319), `ROBO_STATE_DIR`.

Test runner (dùng thư mục tạm, không đụng project thật):

```powershell
.\robo_runner\.venv\Scripts\python.exe robo_runner\test_pipeline.py
```

---

## Sử dụng

1. Mở http://127.0.0.1:8000.
2. Nhập chủ đề (hoặc chọn tin game ở mục tin tức), chọn:
   - **Template**: `classic`, `gradient`, `flow`, `meme`, `hud`, `bauhaus`, … hoặc `mix` (mỗi cảnh một style).
   - **Phong cách kịch bản**: kiến thức chung hoặc game.
   - **Giọng đọc**: VieNeu (nếu container chạy) hoặc Edge.
3. Theo dõi tiến độ. Video xong nằm ở `output/<job_id>/final.mp4` và có nút tải.
4. Sau khi xong có thể: sửa/đổi ảnh từng cảnh, bỏ hoặc thay b-roll, tạo thumbnail, render lại.

### Short từ audio + ảnh của bạn

Mục **Short từ audio + ảnh** dựng video dọc 1080×1920 từ giọng và ảnh có sẵn, không viết kịch bản, không TTS:

1. Chọn file audio (mp3/m4a/wav/aac/ogg, tối đa 3 phút) và các ảnh nền theo thứ tự hiện.
2. Số giây cho từng ảnh (tùy chọn), ví dụ `4, 6, , 3`: ô trống chia đều phần còn lại. Ghi đủ mà tổng ngắn hơn audio thì ảnh cuối kéo dài tới hết.
3. Phụ đề: có file `.srt` thì dùng nguyên, không thì Whisper (faster-whisper) tự nghe audio; hoặc chọn không phụ đề.
4. Video dài đúng bằng audio. Ảnh không đúng tỉ lệ dọc được giữ nguyên, phần trống là bản mờ của chính ảnh.

Lần đầu dùng Whisper sẽ tải model từ huggingface.co (`small` khoảng 500 MB, đổi bằng `WHISPER_MODEL`), chạy được bằng CPU.
API: `POST /api/shorts` (multipart: `audio`, `images` nhiều file, `durations`, `subtitle_mode` = auto|srt|whisper|none, `title`, `subtitles`), trả `{id}` rồi theo dõi như job thường.
Kiểm thử: `python -m unittest discover -s tests -t . -v` (không cần mạng, không cần Whisper).

### Cắt video dài thành Short

Mục **Cắt video dài thành Short** tách một video của bạn (tối đa 3 giờ) thành nhiều Short dọc 1080×1920:

1. Chọn file video, hoặc gõ đường dẫn file nằm trong thư mục `LONG_INPUT_DIR` (video lớn không phải tải lên qua trình duyệt).
2. Lời gốc (tùy chọn): dán chữ thơ hoặc kịch bản, mỗi phần cách nhau một dòng `---`. Mỗi phần thành một Short, phụ đề lấy đúng chữ lời gốc, Whisper chỉ cho biết từng chữ được đọc lúc nào. Không có lời gốc thì máy chia ở các khoảng lặng dài, mỗi đoạn 20 giây tới `SHORT_MAX_SEC`.
3. Máy đề xuất các đoạn; bạn nghe thử, sửa mốc, xoá hay thêm đoạn rồi bấm **Tạo các Short**.
4. Mỗi đoạn thành một Short bình thường chờ sửa phụ đề (dòng chữ Whisper không khớp lời gốc hiện ra để sửa), rồi **Dựng tất cả** hoặc dựng từng cái.

Hình gốc nằm giữa khung, phần trên dưới là bản mờ của chính video; phụ đề karaoke (chữ đang đọc tô vàng) nằm ở phần dưới, ngoài vùng nút của YouTube. Âm thanh chuẩn -14 LUFS, nhỏ dần ở hai đầu mà không phủ chữ.
Video 4 phút trên máy 4 nhân không GPU: nghe khoảng 1,5 phút, dựng 3 Short khoảng 1 phút.
API: `POST /api/long-shorts` (multipart: `video` hoặc `video_path`, `title`, `script`, `keywords`, `metadata`, `sub_style` = karaoke|plain) → job dừng ở `segments`; `GET`/`POST /api/jobs/{id}/segments` (`{segments:[{start,end,title}]}`); `POST /api/jobs/{id}/render-all`; `GET /api/jobs/{id}/source` (video gốc để nghe thử).

Phát âm từ khó (tên riêng, tiếng Anh) chỉnh trong `assets/pronunciations.json`.
Nhạc có sẵn theo mood bỏ vào `assets/music/<epic|calm|tense|upbeat|lofi|dark>/`.
Nhạc AI đã tạo được cache trong `assets/music/_generated/` theo prompt.

---

## Biến môi trường

Các biến chính của app (`app/config.py`); xem thêm `.env.example`.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `SCRIPT_BACKEND` | `auto` | `cli` / `api` / `auto` |
| `SCRIPT_MULTISTEP` | `1` | Kịch bản 3 bước (dàn ý → nháp → tự review); `0` = gọi Claude 1 lần, nhanh hơn ~3 lần |
| `CLAUDE_MODEL` | `claude-opus-5` | Model cho backend `api` |
| `CLAUDE_CLI_MODEL` | trống | Model cho backend `cli` |
| `CLAUDE_CLI_BASE_URL` | trống | Proxy cho Claude Code (Docker tự đặt `http://host.docker.internal:8317`) |
| `CLAUDE_CLI_AUTH_TOKEN` / `CLIPROXY_API_KEY` | trống | Token proxy |
| `CLAUDE_CLI_OPUS_MODEL` / `_SONNET_` / `_HAIKU_` | | Ánh xạ model khi đi qua proxy |
| `IMAGE_BACKEND` | `gemini` | Sinh ảnh minh họa |
| `GEMINI_IMAGE_BASE_URL` / `GEMINI_IMAGE_MODEL` / `GEMINI_IMAGE_API_KEY` | proxy | Endpoint ảnh |
| `DEFAULT_TEMPLATE` | `classic` | Template mặc định trên UI |
| `RENDERER` | `remotion` | `remotion` (đẹp) hoặc `ffmpeg` (nhanh) |
| `TTS_VOICE` | `vi-VN-HoaiMyNeural` | Giọng mặc định |
| `VIENEU_URL` | `http://yt-translate-vieneu:8768` | Dịch vụ VieNeu |
| `MUSIC_GEN_ENABLED` | `1` | `0` = chỉ dùng nhạc có sẵn |
| `MUSIC_GEN_SECONDS` | `45` | Độ dài nhạc AI (tối đa 47) |
| `MUSIC_URL` | `http://music:8770` | Dịch vụ nhạc |
| `MUSIC_DIR` / `MUSIC_VOLUME` | `assets/music` / `0.18` | Nhạc nền |
| `HF_TOKEN` | trống | Dùng bởi container `music` khi tải model |
| `PEXELS_API_KEY` | trống | B-roll |
| `FOOTAGE_ENABLED` | `1` | Chèn clip game/phim cho template hỗ trợ |
| `RELEVANCE_ENABLED` / `RELEVANCE_MODEL` / `RELEVANCE_MIN_SCORE` / `RELEVANCE_MAX_TRIES` | `1` / `gemini-3-flash` / `5` / `3` | Chấm độ khớp ảnh với lời thoại, tạo lại nếu thấp |
| `PRONUNCIATIONS_FILE` | `assets/pronunciations.json` | Bảng phát âm |
| `OUTPUT_DIR` | `output` | Thư mục kết quả |
| `SHORT_MAX_SEC` / `SHORT_MAX_IMAGES` / `SHORT_MAX_UPLOAD_MB` | `180` / `30` / `200` | Giới hạn của Short từ audio + ảnh |
| `SHORT_ZOOM` | `0.06` | Zoom chậm trên mỗi ảnh của Short, `0` = đứng yên |
| `WHISPER_MODEL` / `WHISPER_DEVICE` / `WHISPER_COMPUTE_TYPE` / `WHISPER_LANGUAGE` | `small` / `auto` / `default` / `vi` | Phụ đề tự động cho Short |
| `SHORT_SUB_STYLE` | `plain` | Kiểu phụ đề mặc định của Short từ audio + ảnh: `plain` hoặc `karaoke` |
| `LONG_INPUT_DIR` | trống | Thư mục được phép đọc video bằng đường dẫn (trống = chỉ nhận tải lên) |
| `LONG_MAX_SEC` / `LONG_MAX_UPLOAD_MB` / `LONG_MAX_SEGMENTS` | `10800` / `4096` / `60` | Giới hạn của Cắt video dài |
| `LONG_REFINE_BOUNDARIES` | `1` | Nghe lại vài giây quanh mỗi chỗ cắt để mốc đầu đoạn đúng hơn; `0` = tắt |
| `ROBO_RUNNER_URL` / `ROBO_RUNNER_TOKEN` | `http://127.0.0.1:8320` | Robo runner |
| `ROBO_MOUNT` | `/robo` | Nơi mount robo-videos trong container |
| `APP_PORT` | `8000` | Cổng host của container app |
| `MUSIC_PORT` | `8770` | Cổng host của container music |

Service `music` (`music_engine/server.py`): `IDLE_UNLOAD` (giây không dùng trước khi giải phóng VRAM, mặc định 300).

---

## Cấu trúc thư mục

```
app/                 FastAPI + pipeline (script_gen, tts, tts_vieneu, images, broll, music_gen, remotion_render, ...)
app/static/          Web UI
remotion/            Project Remotion (React) dựng video; src/ là các template
music_engine/        Dockerfile + server HTTP cho Stable Audio Open; hf-cache/ chứa model (không commit)
robo_runner/         Runner trên Windows host cho robo-videos (Blender, ffmpeg, agent)
assets/              Nhạc, sfx, phát âm, giọng mẫu
output/              Kết quả từng job (không commit)
Dockerfile           Image của app
docker-compose.yml   Service app + music
```

---

## Xử lý sự cố

| Triệu chứng | Cách xử lý |
|---|---|
| `network cliproxy_default declared as external, but could not be found` | `docker network create cliproxy_default` (tương tự với `yt-translate_default`) |
| Không thấy giọng VieNeu trên UI | Kiểm tra `docker ps` có `yt-translate-vieneu`; app phải cùng mạng `yt-translate_default`; chạy local thì cần mở cổng và đặt `VIENEU_URL` |
| `pull access denied for yt-translate-vieneu` khi build `music` | Build VieNeu trước (`docker compose build vieneu` trong yt-translate) |
| Nhạc nền không phải nhạc AI | Xem log tiến độ job ("Không tạo được nhạc AI ..."), `docker logs topic-video-music`, `curl.exe http://127.0.0.1:8770/health` |
| `CUDA out of memory` khi tạo nhạc | Hai model chia VRAM; giảm `IDLE_UNLOAD`, hoặc tạm dừng VieNeu, hoặc `MUSIC_GEN_ENABLED=0` |
| Lỗi 401/403 khi tải model nhạc | Chưa chấp nhận giấy phép trên Hugging Face hoặc `HF_TOKEN` sai |
| `Chưa cài Remotion` | `cd remotion; npm ci` (local) hoặc build lại image app |
| Code sửa mà app không reload (Docker) | Kiểm tra `WATCHFILES_FORCE_POLLING=true`; `docker compose restart app` |
| Cổng 8000 bị chiếm | Đổi `APP_PORT` trong `.env` hoặc dừng uvicorn local |
| Màn hình Roblox báo runner lỗi | Chạy `robo_runner/start.ps1`; token trong `.env` của app và runner phải giống nhau |

---

## Giấy phép model

- **Stable Audio Open 1.0**: Stability AI Community License (dùng thương mại miễn phí khi doanh thu năm < 1 triệu USD).
- **VieNeu-TTS**: xem giấy phép trong project VieNeu / yt-translate.
- Giọng Edge TTS dùng dịch vụ của Microsoft.
