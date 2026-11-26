"""Thumbnail dọc 9:16 cho Shorts/Reels/TikTok: ảnh nền AI kịch tính + chữ hook to, viền dày, từ khóa tô màu."""

import re
from pathlib import Path

from typing import Literal

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

from .images import _fit_to, fetch_image
from .render import run_ffmpeg
from .script_gen import VideoScript

THUMB_SIZE = (1080, 1920)
THUMB_STYLE_SUFFIX = (", viral youtube thumbnail style, dramatic cinematic lighting, high contrast, "
                      "saturated colors, shallow depth of field, close-up, no text")
# Game/phim: ép giữ đúng kiểu render của ảnh chụp, tránh Gemini vẽ lại thành tranh sơn dầu/hoạt hình
FOOTAGE_STYLE_SUFFIX = (", photorealistic, identical rendering style, textures and lighting to the reference screenshots, "
                        "looks like a real in-game capture or film still, cinematic close-up, high contrast, sharp focus, "
                        "not a painting, not an illustration, no brush strokes, no text")
ThumbMode = Literal["ai", "frame"]  # ai: Gemini tạo ảnh nền; frame: dùng nguyên khung hình thật từ video
# Font đậm có đủ dấu tiếng Việt (Impact thiếu dấu nên không dùng)
BOLD_FONTS = [
    Path("C:/Windows/Fonts/arialbd.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSans-Black.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSans-ExtraBold.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/Library/Fonts/Arial Bold.ttf"),
]
WHITE, YELLOW, BLACK, RED = (255, 255, 255), (255, 221, 0), (0, 0, 0), (230, 30, 45)
# TikTok/Reels phủ caption + nút ở đáy và cạnh phải: giữ chữ trong vùng an toàn
SAFE_X, SAFE_TOP, TEXT_MAX_W = 70, 300, 1080 - 2 * 70 - 60
SAFE_BOTTOM = 420  # caption + nút tương tác ở đáy màn hình
BADGE_H = 84
MAX_FONT, MAX_LINES = 112, 3  # khối chữ gọn để chừa chỗ cho chủ thể
# Không co chữ nhỏ hơn mức này: hook dài quá thì cắt bớt từ thay vì thu nhỏ cả khối
MIN_FONT = 80
MAX_HOOK_WORDS = 6
# Khung hình tham chiếu có độ nét (phương sai cạnh) dưới mức này là khung mờ/vỡ hạt, bỏ đi
MIN_REF_SHARPNESS = 80
# Gợi ý bố cục cho model ảnh: chủ thể ở nửa dưới, nửa trên thoáng để đặt chữ
COMPOSITION_HINT = (" Composition: keep the main subject and its face sharp, in focus and clearly visible, "
                    "placed slightly below the center of the vertical frame, with some simple background above it.")
# Số khung hình cắt từ footage gửi kèm Gemini làm tham chiếu (game/phim)
MAX_REF_FRAMES = 3
# Clip footage dọc có video gốc ở giữa cao ~47% khung (xem footage._cut), phần còn lại là nền mờ
FOOTAGE_FG_RATIO = 0.47


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = next((p for p in BOLD_FONTS if p.exists()), None)
    return ImageFont.truetype(str(path), size) if path else ImageFont.load_default()


def _background(script: VideoScript, work_dir: Path, video: Path | None,
                mode: ThumbMode = "ai", variant: int = 0) -> Image.Image:
    """Ảnh nền: tạo riêng cho thumbnail, lỗi thì dùng ảnh cảnh đầu, cuối cùng là khung hình từ video.
    variant > 0 khi tạo lại: đổi bộ khung hình tham chiếu để ra kết quả khác."""
    out = work_dir / "thumbnail_bg.jpg"
    # Video tổng hợp không có footage_subject chung: lấy tên tác phẩm của cảnh đầu tiên có footage
    subject = script.footage_subject or next((s.footage_subject for s in script.scenes if s.footage_subject), None)
    refs = _reference_frames(work_dir, variant) if subject else []
    if mode == "frame":
        if refs:
            return Image.open(refs[0]).convert("RGB")
        if frame := _video_frame(video, out, 3 + (variant % 6) * 5):
            return frame
    thumb = script.thumbnail
    prompt = thumb.image_prompt if thumb else (script.scenes[0].image_prompt if script.scenes else script.title)
    style = THUMB_STYLE_SUFFIX
    if refs:
        # Game/phim: sửa trên nền ảnh chụp thật thay vì vẽ mới, để nhân vật lẫn bối cảnh giữ đúng kiểu render gốc
        prompt = (f"The attached images are real screenshots from {subject}. "
                  f"Use the FIRST image as the base frame and edit it into a vertical thumbnail: keep its characters, "
                  f"faces, outfits, environment and rendering exactly as captured, do not repaint or stylize anything. "
                  f"Only reframe it as a tighter dramatic close-up, extend the scene naturally to fill the vertical frame "
                  f"in the same style, and boost lighting and contrast. You may borrow elements from the other "
                  f"screenshots. Remove all text, logos, subtitles and HUD/UI.{COMPOSITION_HINT} "
                  f"Thumbnail idea: {prompt}")
        style = FOOTAGE_STYLE_SUFFIX
    else:
        prompt += "." + COMPOSITION_HINT
    if fetch_image(prompt, out, 7777 + variant, 2, style, THUMB_SIZE, refs):
        return Image.open(out).convert("RGB")
    if refs:
        return Image.open(refs[0]).convert("RGB")  # khung hình thật vẫn hợp hơn ảnh minh họa cảnh
    for cand in sorted(work_dir.glob("scene_*.jpg")):
        return _cover(Image.open(cand).convert("RGB"))
    # Lấy khung hình sau intro để có nội dung thay vì màn hình tiêu đề
    return _video_frame(video, out, 3) or Image.new("RGB", THUMB_SIZE, (20, 20, 40))


def _video_frame(video: Path | None, out: Path, at: float) -> Image.Image | None:
    if not video or not video.exists():
        return None
    try:
        run_ffmpeg(["-ss", f"{at:.1f}", "-i", str(video), "-frames:v", "1", str(out)], out.parent)
        _fit_to(out, THUMB_SIZE)
        return Image.open(out).convert("RGB")
    except (RuntimeError, OSError):
        return None


def _sharpness(img: Image.Image) -> float:
    return ImageStat.Stat(img.convert("L").filter(ImageFilter.FIND_EDGES)).var[0]


def _reference_frames(work_dir: Path, variant: int = 0) -> list[Path]:
    """Lấy vài khung hình rải đều từ các clip footage đã cắt, chỉ giữ phần video gốc ở giữa.
    Xếp ảnh nét nhất lên đầu (tránh khung chuyển cảnh mờ); variant đổi clip và thời điểm lấy khung."""
    clips = sorted(work_dir.glob("footage_*.mp4"))
    if not clips:
        return []
    step = max(1, len(clips) // MAX_REF_FRAMES)
    at = (1.0, 0.4, 1.6)[variant % 3]
    picked = clips[variant % step::step][:MAX_REF_FRAMES] or clips[:MAX_REF_FRAMES]
    scored: list[tuple[float, Path]] = []
    for k, clip in enumerate(picked):
        out = work_dir / f"thumbnail_ref_{k}.jpg"
        out.unlink(missing_ok=True)
        try:
            run_ffmpeg(["-ss", f"{at}", "-i", clip.name, "-frames:v", "1", out.name], work_dir)
            img = Image.open(out).convert("RGB")
        except (RuntimeError, OSError):
            continue
        w, h = img.size
        fg_h = int(h * FOOTAGE_FG_RATIO)
        top = (h - fg_h) // 2
        img = img.crop((0, top, w, top + fg_h))
        img.save(out, quality=90)
        scored.append((_sharpness(img), out))
    scored.sort(key=lambda t: -t[0])
    sharp = [p for score, p in scored if score >= MIN_REF_SHARPNESS]
    # Nếu tất cả đều mờ vẫn giữ khung nét nhất, còn hơn không có tham chiếu
    return sharp or [p for _, p in scored[:1]]


def _cover(img: Image.Image) -> Image.Image:
    w, h = img.size
    scale = max(THUMB_SIZE[0] / w, THUMB_SIZE[1] / h)
    img = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    left, top = (img.width - THUMB_SIZE[0]) // 2, (img.height - THUMB_SIZE[1]) // 2
    return img.crop((left, top, left + THUMB_SIZE[0], top + THUMB_SIZE[1]))


def _grade(img: Image.Image) -> Image.Image:
    """Tăng tương phản/bão hòa, phủ vignette và tối nhẹ phía đáy."""
    img = ImageEnhance.Contrast(img).enhance(1.18)
    img = ImageEnhance.Color(img).enhance(1.3)
    img = ImageEnhance.Sharpness(img).enhance(1.4)
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    for y in range(int(h * 0.75), h):  # tối nhẹ phía đáy
        d.line([(0, y), (w, y)], fill=int(120 * (y - h * 0.75) / (h * 0.25)))
    img = Image.composite(Image.new("RGB", (w, h), BLACK), img, mask)
    vignette = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vignette).ellipse((-w * 0.25, -h * 0.1, w * 1.25, h * 1.1), fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(img, Image.new("RGB", (w, h), BLACK), vignette)


def _wrap(words: list[str], font, max_w: int, draw: ImageDraw.ImageDraw) -> list[list[str]]:
    lines: list[list[str]] = [[]]
    for word in words:
        trial = " ".join([*lines[-1], word])
        if lines[-1] and draw.textlength(trial, font=font) > max_w:
            lines.append([word])
        else:
            lines[-1].append(word)
    return lines


def _fits(words: list[str], font, draw: ImageDraw.ImageDraw) -> int | None:
    """Số dòng nếu hook vừa tối đa MAX_LINES dòng trong vùng an toàn, ngược lại None."""
    lines = _wrap(words, font, TEXT_MAX_W, draw)
    if len(lines) <= MAX_LINES and all(draw.textlength(" ".join(l), font=font) <= TEXT_MAX_W for l in lines):
        return len(lines)
    return None


def _layout(text: str, draw: ImageDraw.ImageDraw) -> tuple[ImageFont.FreeTypeFont, list[list[str]]]:
    """Chọn cỡ chữ lớn nhất (không nhỏ hơn MIN_FONT) mà hook vừa tối đa MAX_LINES dòng.
    Hook quá dài thì cắt bớt từ cuối và thêm dấu "…" để chữ luôn to, đồng đều giữa các thumbnail."""
    words = text.split()
    for size in range(MAX_FONT, MIN_FONT - 1, -8):
        font = _font(size)
        if n := _fits(words, font, draw):
            return font, _balance(words, font, n, draw)
    font = _font(MIN_FONT)
    while len(words) > 1:
        words = words[:-1]
        cut = [*words[:-1], words[-1].rstrip(",.:;!?") + "…"]
        if n := _fits(cut, font, draw):
            return font, _balance(cut, font, n, draw)
    return font, [words]


def _balance(words: list[str], font, n: int, draw: ImageDraw.ImageDraw) -> list[list[str]]:
    """Giữ nguyên số dòng nhưng thu hẹp bề rộng để các dòng đều nhau, tránh dòng cuối chỉ còn 1 từ."""
    lo, hi = 1, TEXT_MAX_W
    while lo < hi:
        mid = (lo + hi) // 2
        if len(_wrap(words, font, mid, draw)) <= n:
            hi = mid
        else:
            lo = mid + 1
    return _wrap(words, font, lo, draw)


def _norm(word: str) -> str:
    return "".join(ch for ch in word.upper() if ch.isalnum())


def _draw_hook(img: Image.Image, text: str, highlight: str | None, top: int) -> int:
    draw = ImageDraw.Draw(img)
    font, lines = _layout(text, draw)
    hi = {_norm(w) for w in (highlight or "").split()} - {""}
    size = font.size if hasattr(font, "size") else 72
    stroke = max(5, size // 14)
    line_h = int(size * 1.12)
    y = top
    for line in lines:
        space = draw.textlength(" ", font=font)
        widths = [draw.textlength(w, font=font) for w in line]
        x = (img.width - (sum(widths) + space * (len(line) - 1))) / 2
        for word, w in zip(line, widths):
            fill = YELLOW if _norm(word) in hi else WHITE
            # Bóng đổ lệch xuống dưới cho cảm giác nổi khối
            draw.text((x + stroke, y + stroke * 1.4), word, font=font, fill=BLACK,
                      stroke_width=stroke, stroke_fill=BLACK)
            draw.text((x, y), word, font=font, fill=fill, stroke_width=stroke, stroke_fill=BLACK)
            x += w + space
        y += line_h
    return y


def _hook_height(img: Image.Image, text: str) -> int:
    font, lines = _layout(text, ImageDraw.Draw(img))
    size = font.size if hasattr(font, "size") else 72
    return int(size * 1.12) * len(lines)


def _row_busyness(img: Image.Image) -> list[float]:
    """Độ "rối" của từng hàng pixel (mật độ cạnh): mặt, nhân vật, chi tiết cao; trời, bóng tối, nền mờ thấp."""
    small = img.convert("L").resize((img.width // 10, img.height // 10)).filter(ImageFilter.FIND_EDGES)
    w, h = small.size
    px = small.load()
    return [sum(px[x, y] for x in range(w)) / w for y in range(h)]


def _pick_text_top(img: Image.Image, block_h: int) -> int:
    """Chọn vị trí dọc cho khối chữ trong vùng an toàn sao cho đè lên ít chi tiết nhất (thường là tránh được mặt)."""
    rows = _row_busyness(img)
    lo, hi = SAFE_TOP, max(SAFE_TOP, img.height - SAFE_BOTTOM - block_h)
    best, best_score = lo, float("inf")
    for top in range(lo, hi + 1, 20):
        band = rows[top // 10:(top + block_h) // 10 + 1]
        # Ưu tiên nhẹ phía trên (thói quen đọc), chỉ chọn thấp hơn khi phía trên thật sự rối hơn
        score = sum(band) / max(1, len(band)) * (1 + 0.35 * (top - lo) / max(1, hi - lo))
        if score < best_score:
            best, best_score = top, score
    return best


def _darken_band(img: Image.Image, top: int, bottom: int, strength: int = 85, fade: int = 120) -> Image.Image:
    """Phủ tối mềm quanh khối chữ thay vì cả nửa trên ảnh."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    for y in range(max(0, top - fade), min(h, bottom + fade)):
        dist = max(top - y, y - bottom, 0) / fade
        d.line([(0, y), (w, y)], fill=int(strength * (1 - dist) ** 1.6))
    return Image.composite(Image.new("RGB", (w, h), BLACK), img, mask)


def _draw_badge(img: Image.Image, text: str, y: int) -> int:
    draw = ImageDraw.Draw(img)
    font = _font(50)
    tw = draw.textlength(text, font=font)
    pad_x, h = 30, BADGE_H
    x0 = (img.width - tw) / 2 - pad_x
    box = (x0, y, x0 + tw + 2 * pad_x, y + h)
    draw.rounded_rectangle((box[0] + 8, box[1] + 10, box[2] + 8, box[3] + 10), radius=22, fill=BLACK)
    draw.rounded_rectangle(box, radius=22, fill=RED, outline=WHITE, width=5)
    draw.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, font=font, fill=WHITE, anchor="mm")
    return int(box[3])


def _short_title(title: str) -> str:
    """Kịch bản thiếu thumbnail: lấy vế ngắn gọn của tiêu đề (tách theo ':' '|' ' - ') làm hook."""
    parts = [p for p in re.split(r"\s*[:|]\s*|\s+[-–—]\s+", title) if p.strip()]
    short = [p for p in parts if 2 <= len(p.split()) <= MAX_HOOK_WORDS]
    if short:
        return max(short, key=lambda p: len(p.split()))
    return " ".join(title.split()[:MAX_HOOK_WORDS])


def _hook_parts(script: VideoScript) -> tuple[str, str, str | None]:
    """(hook, từ tô vàng, badge) theo cùng một template: luôn có từ nhấn mạnh màu vàng."""
    thumb = script.thumbnail
    hook = (thumb.hook_text if thumb and thumb.hook_text.strip() else _short_title(script.title)).strip().upper()
    words = hook.split()
    highlight = (thumb.highlight or "").upper() if thumb else ""
    if not {_norm(w) for w in highlight.split()} & {_norm(w) for w in words}:
        # Model không chọn (hoặc chọn từ không có trong hook): tô 1-2 từ cuối, thường là phần "đắt" nhất
        highlight = " ".join(words[-2:] if len(words) >= 4 else words[-1:])
    badge = thumb.badge.strip().upper() if thumb and thumb.badge and thumb.badge.strip() else None
    return hook, highlight, badge


def render_thumbnail(script: VideoScript, work_dir: Path, video: Path | None = None,
                     mode: ThumbMode = "ai", variant: int = 0) -> Path:
    """Dựng thumbnail.jpg trong work_dir và trả về đường dẫn."""
    hook, highlight, badge = _hook_parts(script)
    img = _grade(_cover(_background(script, work_dir, video, mode, variant)))
    block_h = (BADGE_H + 28 if badge else 0) + _hook_height(img, hook)
    y = _pick_text_top(img, block_h)
    img = _darken_band(img, y, y + block_h)
    if badge:
        y = _draw_badge(img, badge, y) + 28
    _draw_hook(img, hook, highlight, y)
    out = work_dir / "thumbnail.jpg"
    img.save(out, quality=93, optimize=True)
    return out
