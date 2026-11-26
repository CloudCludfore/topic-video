"""Sửa riêng từng cảnh sau khi render: đổi clip một beat, bỏ clip, đổi ảnh, rồi dựng lại video.

Dùng lại giọng đọc, footage, ảnh đã có trong thư mục job; chỉ tải/tạo lại phần được đổi.
Mọi thay đổi ghi vào edit.json (và props.json cho Remotion), video chỉ dựng lại khi gọi rerender().
"""

import json
from pathlib import Path

from .broll import Beat, fetch_broll
from .config import REMOTION_H, REMOTION_W, VIDEO_H, VIDEO_W
from .footage import FootageFinder
from .images import MEME_STYLE_SUFFIX, fetch_image
from .pipeline import EDIT_FILE, clip_checker, save_edit_info
from .remotion_render import PROPS_FILE, render_props
from .render import concat_and_burn, normalize_loudness, render_scene


class EditError(Exception):
    """Lỗi do người dùng (cảnh/beat không tồn tại, job cũ không có edit.json...)."""


def load_edit(work_dir: Path) -> dict:
    try:
        return json.loads((work_dir / EDIT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise EditError("Video này được tạo trước khi có tính năng sửa cảnh, không sửa được")


def _scene(info: dict, i: int) -> dict:
    if not 0 <= i < len(info["scenes"]):
        raise EditError("Cảnh không tồn tại")
    return info["scenes"][i]


def _size(info: dict) -> tuple[int, int]:
    return (REMOTION_W, REMOTION_H) if info.get("renderer") == "remotion" else (VIDEO_W, VIDEO_H)


def _mark_dirty(info: dict, i: int) -> None:
    info["dirty"] = sorted({*info.get("dirty", []), i})


def replace_beat(work_dir: Path, i: int, j: int, query: str | None = None) -> dict:
    """Tìm clip khác cho beat j của cảnh i (không lấy lại các video đã bị đổi trước đó)."""
    info = load_edit(work_dir)
    scene = _scene(info, i)
    if not 0 <= j < len(scene["beats"]):
        raise EditError("Beat không tồn tại")
    b = scene["beats"][j]
    query = (query or "").strip() or b["query"]
    kind = b.get("kind") or "broll"
    rejected = [*b.get("rejected", []), *([b["source_id"]] if b.get("source_id") is not None else [])]
    beat = Beat(b["start"], b["end"], query, text=b.get("text", ""))
    out = work_dir / f"{kind}_{i:02d}_{j:02d}.mp4"
    tmp = out.with_name("new_" + out.name)
    msgs: list[str] = []
    check = clip_checker(beat, scene.get("footage_subject") if kind == "footage" else None, msgs.append)
    if kind == "footage":
        subject = scene.get("footage_subject") or ""
        finder = FootageFinder(subject)
        finder.rejected_ids = {str(x) for x in rejected}
        # Video đang dùng ở beat khác: vẫn được lấy nhưng xếp sau
        finder.used_ids = {str(x["source_id"]) for s in info["scenes"] for x in s["beats"]
                           if x.get("kind") == "footage" and x.get("source_id")}
        got = finder.fetch(query, tmp, beat.end - beat.start, _size(info), subject, check)
    else:
        used = {x["source_id"] for s in info["scenes"] for x in s["beats"]
                if x.get("kind") == "broll" and x.get("source_id") is not None} | set(rejected)
        got = fetch_broll(query, tmp, beat.end - beat.start, used, _size(info), check)
    if got is None:
        tmp.unlink(missing_ok=True)
        raise EditError("Không tìm được clip khác phù hợp" + (f" ({msgs[-1]})" if msgs else "")
                        + ". Thử sửa truy vấn hoặc bỏ clip để dùng ảnh.")
    tmp.replace(out)
    b.update(query=query, video=out.name, video_duration=got[0], source_id=got[1],
             score=beat.score, rejected=rejected, kind=kind)
    _mark_dirty(info, i)
    save_edit_info(work_dir, info)
    return scene


def drop_beat(work_dir: Path, i: int, j: int) -> dict:
    """Bỏ clip của beat: đoạn đó hiện ảnh minh họa của cảnh (tạo ảnh nếu cảnh chưa có)."""
    info = load_edit(work_dir)
    scene = _scene(info, i)
    if not 0 <= j < len(scene["beats"]):
        raise EditError("Beat không tồn tại")
    b = scene["beats"][j]
    if b.get("source_id") is not None:
        b["rejected"] = [*b.get("rejected", []), b["source_id"]]
    b.update(video=None, video_duration=None, source_id=None, score=None)
    if not scene.get("image"):
        _make_image(work_dir, info, i, scene["image_prompt"], seed=1000 + i)
    _mark_dirty(info, i)
    save_edit_info(work_dir, info)
    return scene


def _make_image(work_dir: Path, info: dict, i: int, prompt: str, seed: int) -> None:
    out = work_dir / f"scene_{i:02d}.jpg"
    tmp = out.with_name("new_" + out.name)
    st = info["scenes"][i].get("style") or info.get("template")
    style = MEME_STYLE_SUFFIX if st == "meme" else None
    if not fetch_image(prompt, tmp, seed, 2, style, _size(info)):
        tmp.unlink(missing_ok=True)
        raise EditError("Không tạo được ảnh mới, thử lại sau")
    tmp.replace(out)
    scene = info["scenes"][i]
    scene["image"] = out.name
    scene["image_prompt"] = prompt


def replace_image(work_dir: Path, i: int, prompt: str | None = None) -> dict:
    """Tạo ảnh minh họa mới cho cảnh i (seed mới mỗi lần để ra ảnh khác)."""
    info = load_edit(work_dir)
    scene = _scene(info, i)
    prompt = (prompt or "").strip() or scene["image_prompt"]
    scene["image_version"] = scene.get("image_version", 0) + 1
    _make_image(work_dir, info, i, prompt, seed=1000 + i + 97 * scene["image_version"])
    _mark_dirty(info, i)
    save_edit_info(work_dir, info)
    return scene


def rerender(work_dir: Path, progress=lambda p, m: None) -> Path:
    """Dựng lại video.mp4 từ edit.json; video cũ chỉ bị thay khi dựng xong."""
    info = load_edit(work_dir)
    final = work_dir / "video.mp4"
    tmp = work_dir / "video_edit.mp4"
    if info.get("renderer") == "remotion":
        props_file = work_dir / PROPS_FILE
        props = json.loads(props_file.read_text(encoding="utf-8"))
        for s, e in zip(props["scenes"], info["scenes"]):
            s["image"] = e.get("image")
            broll = [{"start": b["start"], "end": b["end"], "video": b["video"],
                      "videoDuration": b.get("video_duration") or 0} for b in e["beats"] if b.get("video")]
            s["broll"] = broll or None
        props_file.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
        progress(0.2, "Đang render lại video bằng Remotion...")
        render_props(props_file, tmp, info.get("template", "classic"))
    else:
        dirty = set(info.get("dirty", []))
        clips = []
        for i, e in enumerate(info["scenes"]):
            clip = work_dir / f"scene_{i:02d}.mp4"
            if i in dirty or not clip.exists():
                progress(0.1 + 0.6 * i / len(info["scenes"]), f"Dựng lại cảnh {i + 1}")
                render_scene(work_dir / e["image"], work_dir / e["audio"], e["duration"], clip, i)
            clips.append(clip)
        progress(0.8, "Ghép video và gắn phụ đề...")
        concat_and_burn(clips, work_dir / "subtitles.ass", tmp)
    progress(0.95, "Chuẩn hóa âm lượng...")
    normalize_loudness(tmp)
    tmp.replace(final)
    info["dirty"] = []
    save_edit_info(work_dir, info)
    return final
