"""Định dạng file hashtags.txt mà web UI đọc: dòng tiêu đề, rồi các khối "[Tên]\\nnội dung" cách nhau bởi dòng trống."""

from .script_gen import Hashtags


def clean_tag(tag: str) -> str:
    tag = "".join(tag.split()).lstrip("#")
    return f"#{tag}" if tag else ""


def _tags(items: list[str], limit: int, extra: list[str] = ()) -> str:
    out: list[str] = []
    for t in [*items, *extra]:
        t = clean_tag(t)
        if t and t.lower() not in (o.lower() for o in out):
            out.append(t)
    return " ".join(out[:limit])


def youtube_tags(h: Hashtags) -> str:
    return _tags(h.youtube, 5, ["#Shorts"])


def format_hashtags(title: str, h: Hashtags, lead: list[tuple[str, str]] = ()) -> str:
    """Caption + hashtag cho từng nền tảng (Instagram tối đa 5 hashtag mỗi Reel).
    lead: các khối đặt trước, vd [("Tiêu đề YouTube", "..."), ("Mô tả YouTube", "...")]."""
    blocks = [
        *lead,
        ("TikTok", f"{h.caption}\n{_tags(h.tiktok, 5)}"),
        ("YouTube Shorts", f"{h.caption}\n{youtube_tags(h)}"),
        ("Instagram Reels", f"{h.caption}\n{_tags(h.instagram, 5)}"),
    ]
    sections = [f"[{name}]\n{body.strip()}" for name, body in blocks if body.strip()]
    return f"{title}\n\n" + "\n\n".join(sections) + "\n"
