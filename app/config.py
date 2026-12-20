import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5")
# "cli": gọi Claude Code (`claude -p`), tính vào gói Claude Pro/Max, không cần API key
# "api": gọi Anthropic API bằng ANTHROPIC_API_KEY
# "auto": có API key thì dùng api, không thì cli
SCRIPT_BACKEND = os.getenv("SCRIPT_BACKEND", "auto").lower()
# Viết kịch bản 3 bước (dàn ý -> nháp -> tự review); "0" để chỉ gọi Claude 1 lần (nhanh hơn ~3 lần)
SCRIPT_MULTISTEP = os.getenv("SCRIPT_MULTISTEP", "1") != "0"
# Model cho backend cli (vd: opus, sonnet); để trống thì dùng model mặc định của Claude Code
CLAUDE_CLI_MODEL = os.getenv("CLAUDE_CLI_MODEL", "")

# Chạy Claude Code qua proxy tương thích Anthropic (vd. CLIProxyAPI). Để trống = dùng gói đăng nhập.
CLAUDE_CLI_BASE_URL = os.getenv("CLAUDE_CLI_BASE_URL", "")
# Token cho proxy; để trống thì lấy từ biến môi trường CLIPROXY_API_KEY
CLAUDE_CLI_AUTH_TOKEN = os.getenv("CLAUDE_CLI_AUTH_TOKEN", "") or os.getenv("CLIPROXY_API_KEY", "")
CLAUDE_CLI_OPUS_MODEL = os.getenv("CLAUDE_CLI_OPUS_MODEL", "claude-opus-5.5")
CLAUDE_CLI_SONNET_MODEL = os.getenv("CLAUDE_CLI_SONNET_MODEL", "claude-sonnet-5")
CLAUDE_CLI_HAIKU_MODEL = os.getenv("CLAUDE_CLI_HAIKU_MODEL", "claude-haiku-4.5")
# Template video: classic | gradient | flow | meme | hud | bauhaus | aurora | flat | lineart | isometric | render3d
# | celboil | collage | liquid | morph | hanazi | paperclip | pixel | mix (chỉ áp dụng khi RENDERER=remotion)
DEFAULT_TEMPLATE = os.getenv("DEFAULT_TEMPLATE", "classic").lower()
# Cách tạo ảnh minh họa: "gemini" (qua CLIProxyAPI) hoặc "pollinations" (miễn phí, không cần key)
IMAGE_BACKEND = os.getenv("IMAGE_BACKEND", "gemini").lower()
# Base URL Gemini-compatible; dùng chung CLIProxyAPI với backend cli của script_gen
GEMINI_IMAGE_BASE_URL = os.getenv("GEMINI_IMAGE_BASE_URL", CLAUDE_CLI_BASE_URL or "http://127.0.0.1:8317")
GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
GEMINI_IMAGE_API_KEY = os.getenv("GEMINI_IMAGE_API_KEY", "") or CLAUDE_CLI_AUTH_TOKEN

TTS_VOICE = os.getenv("TTS_VOICE", "vi-VN-HoaiMyNeural")
# VieNeu: container yt-translate-vieneu (dùng chung với yt-translate, robo-videos); app nối vào mạng yt-translate_default
VIENEU_URL = os.getenv("VIENEU_URL", "http://yt-translate-vieneu:8768").rstrip("/")
# Cách dựng video mặc định: "ffmpeg" (nhanh) hoặc "remotion" (đẹp hơn, chậm hơn)
RENDERER = os.getenv("RENDERER", "remotion").lower()
REMOTION_DIR = ROOT / "remotion"
# Remotion dựng khung dọc 9:16 cho Shorts/Reels (phải khớp WIDTH/HEIGHT trong remotion/src/Shared.tsx)
REMOTION_W, REMOTION_H = 1080, 1920
# Độ dài intro tiêu đề của bản Remotion (phải khớp INTRO = 36 frame @30fps trong remotion/src/Shared.tsx)
INTRO_SEC = 36 / 30
# Nhạc nền: bỏ file .mp3/.m4a/.wav không bản quyền vào đây, mỗi video chọn ngẫu nhiên một bài
MUSIC_DIR = ROOT / os.getenv("MUSIC_DIR", "assets/music")
MUSIC_VOLUME = float(os.getenv("MUSIC_VOLUME", "0.18"))
# Mood nhạc có sẵn: assets/music/<mood>/*.mp3, dùng khi không tạo được nhạc bằng AI
MUSIC_MOODS = ("epic", "calm", "tense", "upbeat", "lofi", "dark")
# Tạo nhạc mới bằng Stable Audio Open (container music, GPU); "0" để chỉ dùng nhạc có sẵn
MUSIC_GEN_ENABLED = os.getenv("MUSIC_GEN_ENABLED", "1") != "0"
MUSIC_GEN_SECONDS = float(os.getenv("MUSIC_GEN_SECONDS", "45"))
# Dịch vụ tạo nhạc (music_engine/, service "music" trong docker-compose); HF_TOKEN đặt cho container đó
MUSIC_URL = os.getenv("MUSIC_URL", "http://music:8770").rstrip("/")
# SFX (whoosh/pop) tự sinh bằng ffmpeg nếu chưa có; có thể thay bằng file của bạn cùng tên
SFX_DIR = ROOT / "assets" / "sfx"
# Video b-roll từ Pexels cho template classic và meme; để trống thì dùng ảnh AI như cũ
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
# Cắt cảnh thật (trailer/gameplay) từ YouTube bằng yt-dlp cho chủ đề game/phim; "0" để tắt
FOOTAGE_ENABLED = os.getenv("FOOTAGE_ENABLED", "1") != "0"
# Chấm độ khớp clip với câu thoại bằng Gemini vision trước khi dùng; "0" để tắt
RELEVANCE_ENABLED = os.getenv("RELEVANCE_ENABLED", "1") != "0"
RELEVANCE_MODEL = os.getenv("RELEVANCE_MODEL", "gemini-3-flash")
# Điểm 0-10; clip dưới mức này bị loại và tìm clip khác
RELEVANCE_MIN_SCORE = float(os.getenv("RELEVANCE_MIN_SCORE", "5"))
# Số clip bị loại tối đa cho mỗi câu trước khi bỏ cuộc (beat đó sẽ hiện ảnh AI)
RELEVANCE_MAX_TRIES = int(os.getenv("RELEVANCE_MAX_TRIES", "3"))
# Từ điển phát âm riêng: {"Elden Ring": "en đần rinh"}; ưu tiên hơn phiên âm Claude sinh ra
PRONUNCIATIONS_FILE = ROOT / os.getenv("PRONUNCIATIONS_FILE", "assets/pronunciations.json")
OUTPUT_DIR = (ROOT / os.getenv("OUTPUT_DIR", "output")).resolve()
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

VIDEO_W, VIDEO_H, FPS = 1280, 720, 25
# Khoảng lặng thêm vào cuối mỗi cảnh cho nhịp đọc tự nhiên hơn
SCENE_PADDING_SEC = 0.4

# Short từ audio + ảnh của người dùng (POST /api/shorts): khung dọc 9:16, dựng bằng ffmpeg
SHORT_W, SHORT_H, SHORT_FPS = 1080, 1920, 30
# YouTube Shorts cho tối đa 3 phút
SHORT_MAX_SEC = float(os.getenv("SHORT_MAX_SEC", "180"))
SHORT_MAX_IMAGES = int(os.getenv("SHORT_MAX_IMAGES", "30"))
SHORT_MAX_UPLOAD_MB = int(os.getenv("SHORT_MAX_UPLOAD_MB", "200"))
# Zoom chậm cho mỗi ảnh (0 = đứng yên); 0.06 = phóng to 6% trong suốt thời gian ảnh hiện
SHORT_ZOOM = float(os.getenv("SHORT_ZOOM", "0.06"))
# Nhận dạng giọng nói để làm phụ đề khi không có file SRT (cần gói faster-whisper)
# Model: tiny | base | small | medium | large-v3 | large-v3-turbo; tải từ Hugging Face lần đầu dùng
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto")  # auto | cpu | cuda
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "default")  # vd int8 cho CPU, float16 cho GPU
WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "vi")
# Âm lượng Short chuẩn hoá về mức này (LUFS, YouTube Shorts/TikTok/Reels khoảng -14); để trống hoặc "off" để tắt
_loud = os.getenv("SHORT_LOUDNESS_LUFS", "-14").strip().lower()
SHORT_LOUDNESS_LUFS = None if _loud in ("", "off", "0", "none") else float(_loud)
# Vị trí phụ đề Short: khoảng cách từ đáy khung 1920 px tới dòng dưới cùng, và lề trái/phải.
# Đáy khung (khoảng 480-670 px) là chỗ tên kênh, mô tả và nút bấm của YouTube Shorts; cột nút nằm sát mép phải.
SHORT_SUB_MARGIN_V = int(os.getenv("SHORT_SUB_MARGIN_V", "700"))
SHORT_SUB_MARGIN_LR = int(os.getenv("SHORT_SUB_MARGIN_LR", "150"))
# Claude viết tiêu đề, mô tả, hashtag cho Short từ lời nói (dùng cùng backend với kịch bản: SCRIPT_BACKEND)
SHORT_METADATA = os.getenv("SHORT_METADATA", "1") != "0"
# Kiểu phụ đề Short: "karaoke" (chữ to, tô vàng chữ đang đọc) hoặc "plain" (một màu như trước).
# Short cắt từ video dài chọn kiểu ngay trên form, không theo biến này.
SHORT_SUB_STYLE = os.getenv("SHORT_SUB_STYLE", "plain").strip().lower()
# Phụ đề karaoke: chân dòng cách đáy khung 1920 px bấy nhiêu px (phần dưới hình chính,
# trên vùng tên kênh và nút của YouTube Shorts); 2 dòng cao nhất tới khoảng y=1300
SHORT_KARAOKE_MARGIN_V = int(os.getenv("SHORT_KARAOKE_MARGIN_V", "440"))
# Một dòng karaoke tối đa bấy nhiêu chữ; dài hơn thì tách, ưu tiên ở dấu phẩy, để không quá 2 dòng
SHORT_KARAOKE_MAX_WORDS = int(os.getenv("SHORT_KARAOKE_MAX_WORDS", "8"))

# Cắt video dài thành nhiều Short (POST /api/long-shorts)
LONG_MAX_SEC = float(os.getenv("LONG_MAX_SEC", str(3 * 3600)))
LONG_MAX_UPLOAD_MB = int(os.getenv("LONG_MAX_UPLOAD_MB", "4096"))
# Thư mục được lấy video theo đường dẫn, khỏi tải lên (khi app chạy trên chính máy chứa video); trống = tắt
_long_dir = os.getenv("LONG_INPUT_DIR", "").strip()
LONG_INPUT_DIR = Path(_long_dir).expanduser().resolve() if _long_dir else None
# Tự chia theo khoảng lặng: mỗi Short dài ít nhất bấy nhiêu giây (và không quá SHORT_MAX_SEC)
LONG_MIN_SEGMENT_SEC = float(os.getenv("LONG_MIN_SEGMENT_SEC", "20"))
LONG_MAX_SEGMENTS = int(os.getenv("LONG_MAX_SEGMENTS", "60"))
# Nghe lại vài giây quanh mỗi chỗ cắt để sửa mốc chữ đầu đoạn (Whisper chạy cả video hay dồn chữ đầu tiên sau
# đoạn nhạc dài sát vào chữ trước). Mỗi chỗ cắt tốn thêm vài giây Whisper; đặt 0 để tắt.
LONG_REFINE_BOUNDARIES = os.getenv("LONG_REFINE_BOUNDARIES", "1") != "0"

# Giọng Edge TTS; giọng VieNeu (id 'vieneu:<tên>') lấy động từ /health của container
VOICES = {
    "vi-VN-HoaiMyNeural": "Hoài My (nữ)",
    "vi-VN-NamMinhNeural": "Nam Minh (nam)",
}

# Font có đủ dấu tiếng Việt, được copy vào thư mục job để libass dùng
FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/Library/Fonts/Arial.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial.ttf"),  # macOS để Arial ở đây, không ở /Library/Fonts
]
# Font đi kèm repo (Inter ExtraBold, giấy phép OFL: assets/fonts/Inter-LICENSE.txt), luôn copy vào thư mục job
# để phụ đề karaoke trông giống nhau trên Windows, Linux và Mac
BUNDLED_FONTS_DIR = ROOT / "assets" / "fonts"
KARAOKE_FONT = "Inter ExtraBold"

# Màn hình Roblox Studio: runner trên Windows host (robo_runner/start.ps1) chạy Blender/ffmpeg cho robo-videos
ROBO_RUNNER_URL = os.getenv("ROBO_RUNNER_URL", "http://127.0.0.1:8320")
ROBO_RUNNER_TOKEN = os.getenv("ROBO_RUNNER_TOKEN", "")
# Thư mục robo-videos mount read-only vào container (docker-compose.yml)
ROBO_MOUNT = os.getenv("ROBO_MOUNT", "/robo")
