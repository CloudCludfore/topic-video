"""Sinh kịch bản video (các cảnh + lời thuyết minh + prompt ảnh) bằng Claude.

Hai backend: Claude Code CLI (dùng gói đăng nhập) hoặc Anthropic API (dùng API key).
"""

import json
import os
import re
import shutil
import subprocess

from typing import Literal

import anthropic
from pydantic import BaseModel, Field, ValidationError

from .config import (
    CLAUDE_CLI_AUTH_TOKEN, CLAUDE_CLI_BASE_URL, CLAUDE_CLI_HAIKU_MODEL, CLAUDE_CLI_MODEL,
    CLAUDE_CLI_OPUS_MODEL, CLAUDE_CLI_SONNET_MODEL, CLAUDE_MODEL, SCRIPT_BACKEND,
)


class DiagramNode(BaseModel):
    id: str = Field(description="Khóa ngắn duy nhất, vd 'a', 'b'")
    label: str = Field(description="Tên bước/thành phần, tiếng Việt, ngắn gọn")


class DiagramEdge(BaseModel):
    from_: str = Field(alias="from", description="id node bắt đầu")
    to: str = Field(description="id node kết thúc")


class Diagram(BaseModel):
    nodes: list[DiagramNode]
    edges: list[DiagramEdge]


class Scene(BaseModel):
    heading: str = Field(description="Tiêu đề ngắn của cảnh, tiếng Việt, tối đa 8 từ")
    narration: str = Field(description="Lời thuyết minh tiếng Việt cho cảnh, 2-4 câu")
    image_prompt: str = Field(
        description="Mô tả ảnh minh họa bằng tiếng Anh, cụ thể, không chứa chữ trong ảnh"
    )
    # Các field dưới đây chỉ điền khi template yêu cầu (xem TEMPLATE_PROMPTS); để null nếu không cần.
    keywords: list[str] | None = Field(
        default=None, description="2-3 từ khóa ngắn tiếng Việt nổi bật nhất của cảnh, để hiển thị bay vào màn hình"
    )
    stat: str | None = Field(
        default=None, description="Một số liệu/con số ngắn nổi bật liên quan tới cảnh, vd '90%', '10 triệu'. Null nếu không có số liệu phù hợp"
    )
    diagram: Diagram | None = Field(
        default=None, description="Sơ đồ luồng/quy trình minh họa cảnh này (3-5 node). Null nếu cảnh không mô tả một luồng/quy trình"
    )
    broll_queries: list[str] | None = Field(
        default=None, description="Truy vấn tìm video stock bằng tiếng Anh, đúng 1 truy vấn cho mỗi câu của narration, theo thứ tự"
    )
    caption_joke: str | None = Field(
        default=None, description="Một câu chêm hài hước, ngắn, liên quan tới nội dung cảnh, hiển thị dạng chữ to bật ra giữa màn hình"
    )
    keyword_emojis: list[str] | None = Field(
        default=None, description="Đúng 1 emoji cho mỗi keyword, cùng thứ tự, minh họa ý nghĩa keyword đó"
    )
    footage_queries: list[str] | None = Field(
        default=None, description="Chỉ khi có footage_subject: truy vấn tìm trên YouTube (tiếng Anh), đúng 1 truy vấn "
                                  "cho mỗi câu của narration, theo thứ tự, luôn chứa tên game/phim"
    )


Theme = Literal["tech", "nature", "science", "business", "general"]
# Phải khớp MUSIC_MOODS trong config.py (tên thư mục trong assets/music/)
MusicMood = Literal["epic", "calm", "tense", "upbeat", "lofi", "dark"]


class Pronunciation(BaseModel):
    written: str = Field(description="Từ/cụm từ đúng như viết trong narration, vd 'Elden Ring', 'Cyberpunk'")
    spoken: str = Field(description="Cách đọc phiên âm bằng chữ tiếng Việt, vd 'en đần rinh', 'sai bơ pắng'")


class Hashtags(BaseModel):
    caption: str = Field(description="Caption ngắn tiếng Việt (1-2 câu, có thể kèm 1-2 emoji) để đăng kèm video")
    tiktok: list[str] = Field(description="3-5 hashtag cho TikTok")
    youtube: list[str] = Field(description="3-5 hashtag cho YouTube Shorts (hệ thống tự thêm #Shorts)")
    instagram: list[str] = Field(description="Tối đa 5 hashtag cho Instagram Reels")


class VideoScript(BaseModel):
    refused: bool = Field(
        default=False, description="true nếu không thể viết kịch bản cho chủ đề này (không đủ thông tin đáng tin cậy, "
                                   "chủ đề không phù hợp...). Khi đó scenes để rỗng và ghi lý do vào refusal_reason"
    )
    refusal_reason: str | None = Field(default=None, description="Lý do ngắn gọn khi refused = true")
    title: str
    theme: Theme | None = Field(
        default=None, description="Nhóm chủ đề: tech (công nghệ, lập trình, AI), nature (thiên nhiên, động vật, môi trường), "
                                  "science (khoa học, sức khỏe, vũ trụ), business (kinh doanh, tài chính), general (còn lại)"
    )
    scenes: list[Scene]
    hashtags: Hashtags | None = Field(default=None, description="Caption + hashtag để đăng video")
    footage_subject: str | None = Field(
        default=None, description="Tên chính thức (tiếng Anh) của game/phim/anime/series nếu video nói về một tác phẩm "
                                  "cụ thể, vd 'Elden Ring', 'Cyberpunk 2077'. Null với chủ đề khác"
    )
    pronunciations: list[Pronunciation] | None = Field(
        default=None, description="Cách đọc cho các tên riêng, thuật ngữ tiếng Anh xuất hiện trong narration"
    )
    music_prompt: str | None = Field(
        default=None, description="Mô tả nhạc nền bằng tiếng Anh cho model tạo nhạc: thể loại, nhạc cụ, tâm trạng, tempo, "
                                  "luôn là nhạc không lời. Không nhắc tên game/phim/nhà soạn nhạc"
    )
    music_mood: MusicMood | None = Field(
        default=None, description="Mood nhạc nền gần nhất, dùng khi chọn nhạc có sẵn"
    )


BASE_SYSTEM_PROMPT = """Bạn là biên kịch video giáo dục ngắn bằng tiếng Việt.
Viết kịch bản dễ hiểu cho người mới, giọng văn tự nhiên như đang nói chuyện.
Nếu chủ đề nói về sản phẩm, công ty, mô hình AI, người, phiên bản hay sự kiện mà bạn không nhận diện rõ,
hoặc có thể là thông tin gần đây, bạn BẮT BUỘC phải gọi công cụ tìm kiếm web trước khi viết.
Không được trả lời rằng không có thông tin hay hỏi lại người dùng mà chưa tìm kiếm trước.
Lời thuyết minh sẽ được đọc bằng máy (TTS), nên:
- Viết câu hoàn chỉnh, không dùng markdown, ký hiệu, gạch đầu dòng hay emoji.
- Đọc được thành tiếng: viết thuật ngữ tiếng Anh như bình thường, tránh ký hiệu lạ và mã nguồn dài.
- Sau khi đã tra cứu (nếu cần) mà vẫn không chắc chắn, hãy nói rõ cách hiểu phổ biến nhất thay vì bịa đặt chi tiết.
Nếu sau khi tra cứu vẫn không thể viết kịch bản (không có thông tin đáng tin cậy, chủ đề không phù hợp...), đặt refused = true,
ghi lý do vào refusal_reason và để scenes rỗng. Tuyệt đối không viết lời từ chối hay lời xin lỗi vào narration.
Cảnh đầu giới thiệu chủ đề, cảnh cuối tóm tắt lại ý chính.
Với MỖI cảnh, điền keywords: 2-3 từ khóa ngắn (1-3 chữ) liên quan chủ đề, lấy NGUYÊN VĂN từ narration của cảnh đó
(để hiện thành nút đúng lúc được đọc tới), và keyword_emojis: đúng 1 emoji cho mỗi keyword, cùng thứ tự.
Nếu cảnh có một con số nổi bật được đọc trong narration, điền stat đúng như cách viết trong narration (vd "90%", "10 triệu");
không có thì để null, không bịa số. Điền theme cho cả video: tech | nature | science | business | general.
image_prompt viết bằng tiếng Anh, mô tả một hình minh họa phong cách digital illustration phù hợp nội dung cảnh, không có chữ viết trong ảnh,
kể cả khi cảnh này không dùng ảnh minh họa (vẫn phải điền, làm dự phòng).
Viết số bằng chữ số như bình thường (2027, 90%, VII), hệ thống tự đọc thành chữ.
Điền pronunciations: MỌI tên riêng và từ tiếng Anh trong narration (tên game, nhân vật, công ty, thuật ngữ),
mỗi mục gồm written (viết đúng như trong narration) và spoken (phiên âm bằng âm tiết tiếng Việt như người Việt
hay đọc, vd "Elden Ring" -> "en đần rinh", "Hollow Knight" -> "hâu lâu nai", "Zelda" -> "den đa").
Điền hashtags: caption ngắn, và hashtag cho từng nền tảng: viết liền không dấu, không khoảng trắng (vd #eldenring,
#reviewgame, #gamehay), kết hợp 1-2 tag rộng của lĩnh vực với 2-3 tag cụ thể của chủ đề; không dùng #fyp, #viral.
Nếu video nói về một game, phim, anime hay series cụ thể, điền footage_subject là tên chính thức tiếng Anh,
và với MỖI cảnh điền footage_queries: đúng 1 truy vấn YouTube cho mỗi câu của narration, theo thứ tự câu,
luôn chứa tên tác phẩm và mô tả cảnh cần cắt, vd "Elden Ring Malenia boss fight", "Elden Ring open world gameplay",
"Elden Ring official trailer". Chủ đề khác thì để footage_subject và footage_queries là null.
Điền music_prompt: mô tả nhạc nền không lời bằng tiếng Anh (thể loại, nhạc cụ, tâm trạng, tempo, BPM) cho model tạo nhạc.
Với game/phim, mô tả đúng KHÔNG KHÍ nhạc của tác phẩm đó nhưng tuyệt đối không nhắc tên tác phẩm, nhân vật hay nhà soạn nhạc,
vd game dark fantasy -> "dark epic orchestral, choir, low strings, slow, 70 BPM, instrumental",
game cyberpunk -> "dark synthwave, pulsing bass, neon, 100 BPM, instrumental".
Chủ đề kiến thức, thông tin -> nhạc nhẹ nhàng, vd "soft lofi piano, warm pads, calm, 80 BPM, instrumental".
Điền music_mood: epic | calm | tense | upbeat | lofi | dark, gần nhất với music_prompt."""

# Nối thêm vào BASE_SYSTEM_PROMPT tùy template đã chọn (xem TEMPLATE_IDS).
TEMPLATE_PROMPTS: dict[str, str] = {
    "classic": """
Video dọc cho Shorts/Reels, hình ảnh đổi theo từng câu thoại. Viết câu ngắn (dưới 20 từ mỗi câu).
Cảnh đầu mở bằng một câu hook gây tò mò. Với MỖI cảnh, điền thêm broll_queries: đúng 1 truy vấn cho mỗi câu
trong narration, theo thứ tự câu. Mỗi truy vấn 2-4 từ tiếng Anh, mô tả một cảnh quay thực tế tìm được trên
kho video stock (người, đồ vật, nơi chốn, hành động), vd "person typing laptop", "city traffic night",
"doctor looking at xray". Tránh khái niệm trừu tượng hoặc tên riêng.""",
    "gradient": """
Đây là video nền gradient động, không có ảnh minh họa. Với MỖI cảnh, hãy điền thêm:
- keywords: 2-3 từ khóa ngắn (1-3 chữ) nổi bật nhất của cảnh, để hiển thị to giữa màn hình đúng lúc được nói tới.
- stat: một số liệu/con số ngắn liên quan nếu có (vd "90%", "10 triệu"); nếu không có số liệu phù hợp thì để null, không bịa số.""",
    "flow": """
Với các cảnh mô tả một quy trình, luồng hoạt động, hoặc các bước tuần tự, hãy điền thêm trường diagram:
gồm 3-5 node (id ngắn + label tiếng Việt ngắn) và các edge nối id với id theo đúng thứ tự luồng chạy.
Cảnh nào không mô tả quy trình/luồng thì để diagram = null, không ép mọi cảnh đều có diagram.""",
    "meme": """
Đây là video hài hước, phong cách meme. Giọng văn narration dí dỏm, gần gũi, có thể đùa nhẹ nhưng vẫn đúng kiến thức.
Với những cảnh phù hợp (không nhất thiết mọi cảnh), điền thêm caption_joke: một câu chêm ngắn, hài hước, ăn theo nội dung
cảnh đó, để hiển thị chữ to bật ra giữa màn hình. Cảnh không có joke phù hợp thì để null, không gượng ép.
Với MỖI cảnh, điền thêm broll_queries: đúng 1 truy vấn cho mỗi câu trong narration, theo thứ tự câu.
Mỗi truy vấn 2-4 từ tiếng Anh, mô tả một cảnh quay thực tế hài hước hoặc biểu cảm tìm được trên kho video stock
(vd "man shocked face", "cat falling off table", "person facepalm"). Tránh khái niệm trừu tượng hoặc tên riêng.""",
}
TEMPLATE_IDS = tuple(TEMPLATE_PROMPTS.keys())


def _system_prompt(template: str) -> str:
    return BASE_SYSTEM_PROMPT + TEMPLATE_PROMPTS.get(template, "")


class ScriptError(RuntimeError):
    pass


def _user_prompt(topic: str, num_scenes: int) -> str:
    return f"Chủ đề: {topic}\n\nViết kịch bản gồm đúng {num_scenes} cảnh."


CLI_ATTEMPTS = 3
CLI_JSON_INSTRUCTION = (
    "\n\nChỉ trả về đúng một object JSON, không viết lời dẫn, ghi chú hay markdown. Dạng:\n"
    '{"title": "...", "scenes": [{"heading": "...", "narration": "...", "image_prompt": "..."}]}'
)


def _resolve_backend() -> str:
    if SCRIPT_BACKEND in ("api", "cli"):
        return SCRIPT_BACKEND
    return "api" if os.getenv("ANTHROPIC_API_KEY") else "cli"


def generate_script(topic: str, num_scenes: int = 6, template: str = "classic") -> VideoScript:
    if _resolve_backend() == "cli":
        script = _generate_via_cli(topic, num_scenes, template)
    else:
        script = _generate_via_api(topic, num_scenes, template)
    check_refusal(script)
    return script


# Dấu hiệu model viết lời từ chối vào narration thay vì đặt refused = true
REFUSAL_PATTERNS = [
    re.compile(p) for p in (
        r"tôi (không thể|chưa thể|không đủ thông tin để) (viết|tạo|soạn|làm)",
        r"(rất tiếc|xin lỗi)[,.]? tôi (không thể|chưa thể)",
        r"không thể (viết|tạo|soạn) kịch bản",
        r"bạn vui lòng cung cấp thêm",
    )
]


def check_refusal(script: VideoScript) -> None:
    """Dừng job nếu kịch bản thực chất là lời từ chối, tránh render ra video vô nghĩa."""
    if script.refused:
        raise ScriptError(f"Claude từ chối viết kịch bản: {script.refusal_reason or 'không rõ lý do'}")
    texts = [script.title, *(s.narration for s in script.scenes)]
    for text in texts:
        low = text.lower()
        if any(p.search(low) for p in REFUSAL_PATTERNS):
            raise ScriptError(f"Kịch bản bị từ chối, dừng job. Nội dung: {text[:200]}")


def _generate_via_cli(topic: str, num_scenes: int, template: str = "classic") -> VideoScript:
    """Gọi Claude Code ở chế độ headless (`claude -p`), dùng tài khoản đã đăng nhập."""
    exe = shutil.which("claude")
    if exe is None:
        raise ScriptError("Không tìm thấy lệnh `claude`. Cài Claude Code hoặc dùng SCRIPT_BACKEND=api.")

    cmd = [
        exe, "-p",
        "--output-format", "json",
        "--json-schema", json.dumps(VideoScript.model_json_schema(), ensure_ascii=False),
        "--append-system-prompt", _system_prompt(template),
        "--allowedTools", "WebSearch",
        "--no-session-persistence",
    ]
    if CLAUDE_CLI_MODEL:
        cmd += ["--model", CLAUDE_CLI_MODEL]

    env = _cli_env()
    # Qua proxy, --json-schema có thể không được áp dụng nên nhắc rõ trong prompt và thử lại
    prompt = _user_prompt(topic, num_scenes) + CLI_JSON_INSTRUCTION
    last_output = ""
    for _ in range(CLI_ATTEMPTS):
        try:
            proc = subprocess.run(
                cmd, input=prompt, capture_output=True,
                text=True, encoding="utf-8", env=env, timeout=600,
            )
        except subprocess.TimeoutExpired as e:
            raise ScriptError("Claude Code quá thời gian khi sinh kịch bản.") from e

        try:
            result = json.loads(proc.stdout)
        except json.JSONDecodeError as e:
            detail = (proc.stderr or proc.stdout).strip()[-500:]
            raise ScriptError(f"Claude Code trả về dữ liệu không hợp lệ: {detail}") from e

        if result.get("is_error") or result.get("subtype") != "success":
            raise ScriptError(f"Claude Code báo lỗi: {result.get('result') or result.get('subtype')}")

        script = _extract_script(result)
        if script is not None and (script.scenes or script.refused):
            return script
        last_output = str(result.get("structured_output") or result.get("result") or "")

    raise ScriptError(
        f"Claude Code không trả về kịch bản JSON hợp lệ sau {CLI_ATTEMPTS} lần thử. "
        f"Đầu ra cuối: {last_output[:300]}"
    )


def _extract_script(result: dict) -> VideoScript | None:
    """Lấy kịch bản từ kết quả Claude Code.

    Qua proxy, --json-schema không phải lúc nào cũng được áp dụng: structured_output có thể
    là chuỗi, hoặc model viết thêm lời dẫn trước/sau JSON. Thử lần lượt các nguồn có thể.
    """
    for candidate in (result.get("structured_output"), result.get("result")):
        if isinstance(candidate, dict):
            try:
                return VideoScript.model_validate(candidate)
            except ValidationError:
                continue
        if isinstance(candidate, str):
            start, end = candidate.find("{"), candidate.rfind("}")
            if start == -1 or end <= start:
                continue
            try:
                return VideoScript.model_validate_json(candidate[start:end + 1])
            except ValidationError:
                pass
            # Có thể JSON bị bọc trong chuỗi JSON thêm một lớp nữa
            try:
                return VideoScript.model_validate(json.loads(json.loads(candidate)))
            except (json.JSONDecodeError, TypeError, ValidationError):
                continue
    return None


def _cli_env() -> dict[str, str]:
    # Bỏ API key khỏi môi trường để Claude Code không tính tiền API trực tiếp
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    if not CLAUDE_CLI_BASE_URL:
        return env

    # Cấu hình giống file .bat chạy Claude Code qua CLIProxyAPI
    if not CLAUDE_CLI_AUTH_TOKEN:
        raise ScriptError("Thiếu token cho proxy: đặt CLAUDE_CLI_AUTH_TOKEN hoặc biến CLIPROXY_API_KEY.")
    env.update({
        "ANTHROPIC_BASE_URL": CLAUDE_CLI_BASE_URL,
        "ANTHROPIC_AUTH_TOKEN": CLAUDE_CLI_AUTH_TOKEN,
        "ANTHROPIC_DEFAULT_OPUS_MODEL": CLAUDE_CLI_OPUS_MODEL,
        "ANTHROPIC_DEFAULT_SONNET_MODEL": CLAUDE_CLI_SONNET_MODEL,
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": CLAUDE_CLI_HAIKU_MODEL,
        "CLAUDE_CODE_SUBAGENT_MODEL": CLAUDE_CLI_SONNET_MODEL,
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    })
    return env


def _generate_via_api(topic: str, num_scenes: int, template: str = "classic") -> VideoScript:
    client = anthropic.Anthropic()
    # fallbacks="default": nếu model bị safety classifier từ chối, server tự thử model khác
    response = client.beta.messages.parse(
        model=CLAUDE_MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "medium"},
        system=_system_prompt(template),
        messages=[{
            "role": "user",
            "content": _user_prompt(topic, num_scenes),
        }],
        output_format=VideoScript,
    )

    if response.stop_reason == "refusal":
        raise ScriptError("Claude từ chối tạo kịch bản cho chủ đề này.")
    if response.stop_reason == "max_tokens":
        raise ScriptError("Kịch bản bị cắt ngang do vượt giới hạn token.")

    script = response.parsed_output
    if script is None or not (script.scenes or script.refused):
        raise ScriptError("Không nhận được kịch bản hợp lệ từ Claude.")
    return script
