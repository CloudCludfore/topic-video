"""Series (thế giới cố định, ví dụ "Chuyện nhà Bá Thước"): bible nhân vật / bối cảnh / gag dùng chung giữa các tập.

- Bible lưu ở ROBO_ROOT/refs/series/<name>.json; lần đầu chép từ robo_runner/series_seed/.
- Số tập (`episode`) là số của tập KẾ TIẾP; chỉ tăng khi một tập xong bước đăng (bump), tập huỷ không làm nhảy số.
"""

import json
import os
import re
import shutil
import threading
import unicodedata
from pathlib import Path

from projects import ROBO_ROOT, ProjectError

SEED = Path(__file__).resolve().parent / "series_seed"
NAME_RE = re.compile(r"[a-z0-9_]{1,40}", re.ASCII)
KEY_RE = re.compile(r"[a-z0-9_]{1,30}", re.ASCII)
CHAR_RE = re.compile(r"^char\(name, loc, rotz[,)]")
MAX_CAST, MAX_PLACES, MAX_GAGS = 12, 10, 12
MAX_TEXT = 600
LOCK = threading.Lock()


def _dir() -> Path:
    return ROBO_ROOT / "refs" / "series"


def _file(name: str) -> Path:
    if not NAME_RE.fullmatch(name or ""):
        raise ProjectError("Tên series không hợp lệ")
    return _dir() / f"{name}.json"


def _seed() -> None:
    """Chép bible mẫu sang refs/series nếu chưa có (không bao giờ ghi đè bản user đã sửa)."""
    if not SEED.is_dir():
        return
    for f in SEED.glob("*.json"):
        dst = _dir() / f.name
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)


def _text(v, what: str, limit: int = MAX_TEXT, required: bool = True) -> str:
    if not isinstance(v, str):
        if required:
            raise ProjectError(f"Thiếu {what}")
        return ""
    v = v.strip()
    if required and not v:
        raise ProjectError(f"Thiếu {what}")
    if len(v) > limit:
        raise ProjectError(f"{what} dài quá {limit} ký tự")
    return v


def validate(data, name: str) -> dict:
    """Kiểm + chuẩn hoá bible. Ném ProjectError kèm lý do nếu sai."""
    if not isinstance(data, dict):
        raise ProjectError("Bible phải là object JSON")
    out = {"name": name, "title": _text(data.get("title"), "title", 60),
           "premise": _text(data.get("premise"), "premise")}
    ep = data.get("episode", 1)
    if not isinstance(ep, int) or isinstance(ep, bool) or not 1 <= ep <= 9999:
        raise ProjectError("episode phải là số nguyên 1–9999")
    out["episode"] = ep
    cast = data.get("cast")
    if not isinstance(cast, list) or not 1 <= len(cast) <= MAX_CAST:
        raise ProjectError(f"cast phải có 1–{MAX_CAST} nhân vật")
    seen = set()
    out["cast"] = []
    for i, c in enumerate(cast, 1):
        if not isinstance(c, dict):
            raise ProjectError(f"cast[{i}] phải là object")
        key = _text(c.get("key"), f"cast[{i}].key", 30)
        if not KEY_RE.fullmatch(key) or key in seen:
            raise ProjectError(f"cast[{i}].key không hợp lệ hoặc trùng: {key}")
        seen.add(key)
        call = _text(c.get("char"), f"cast[{i}].char", 400)
        if not CHAR_RE.match(call) or not call.endswith(")") or "\n" in call:
            raise ProjectError(f"cast[{i}].char phải là một dòng bắt đầu bằng char(name, loc, rotz…)")
        item = {"key": key, "name": _text(c.get("name"), f"cast[{i}].name", 40),
                "role": _text(c.get("role"), f"cast[{i}].role", 120),
                "personality": _text(c.get("personality"), f"cast[{i}].personality"),
                "char": call, "look": _text(c.get("look"), f"cast[{i}].look", required=False)}
        if c.get("voice") is not None:
            v = _text(c.get("voice"), f"cast[{i}].voice", 60, required=False)
            if v:
                item["voice"] = v
        if c.get("pitch") is not None:
            pt = c.get("pitch")
            if not isinstance(pt, (int, float)) or isinstance(pt, bool) or not -6.0 <= float(pt) <= 6.0:
                raise ProjectError(f"cast[{i}].pitch phải trong -6..6 (semitones)")
            item["pitch"] = round(float(pt), 2)
        if c.get("color") is not None:
            col = _text(c.get("color"), f"cast[{i}].color", 12, required=False)
            if col:
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", col):
                    raise ProjectError(f"cast[{i}].color phải là mã màu #RRGGBB")
                item["color"] = col.upper()
        if c.get("three") is not None:
            item["three"] = _three(c["three"], i)
        out["cast"].append(item)
    places = data.get("places")
    if not isinstance(places, list) or not 1 <= len(places) <= MAX_PLACES:
        raise ProjectError(f"places phải có 1–{MAX_PLACES} bối cảnh")
    out["places"] = []
    for i, p in enumerate(places, 1):
        if not isinstance(p, dict):
            raise ProjectError(f"places[{i}] phải là object")
        key = _text(p.get("key"), f"places[{i}].key", 30)
        if not KEY_RE.fullmatch(key):
            raise ProjectError(f"places[{i}].key không hợp lệ: {key}")
        out["places"].append({"key": key, "name": _text(p.get("name"), f"places[{i}].name", 80),
                              "desc": _text(p.get("desc"), f"places[{i}].desc")})
    gags = data.get("gags", [])
    if not isinstance(gags, list) or len(gags) > MAX_GAGS:
        raise ProjectError(f"gags phải là danh sách tối đa {MAX_GAGS} dòng")
    out["gags"] = [_text(g, f"gags[{i}]", 300) for i, g in enumerate(gags, 1)]
    out["rules"] = _text(data.get("rules"), "rules", required=False)
    return out


def list_series() -> list[dict]:
    _seed()
    out = []
    for f in sorted(_dir().glob("*.json")) if _dir().is_dir() else []:
        if not NAME_RE.fullmatch(f.stem):
            continue
        try:
            b = load(f.stem)
        except ProjectError:
            continue
        out.append({"name": b["name"], "title": b["title"], "episode": b["episode"]})
    return out


def load(name: str) -> dict:
    _seed()
    f = _file(name)
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except OSError:
        raise ProjectError(f"Không có series {name}")
    except ValueError as e:
        raise ProjectError(f"Bible {name} hỏng JSON: {e}")
    return validate(data, name)


def save(name: str, data) -> dict:
    b = validate(data, name)
    f = _file(name)
    with LOCK:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, f)
    return b


def bump(name: str, done: int) -> None:
    """Tập `done` đã đăng xong: số tập kế tiếp = max(hiện tại, done + 1)."""
    with LOCK:
        b = load(name)
        if b["episode"] <= done:
            b["episode"] = done + 1
            f = _file(name)
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            os.replace(tmp, f)


def names(b: dict) -> list[str]:
    """Tên nhân vật (để bỏ khỏi phép so trùng: tên lặp lại giữa các tập là chủ ý)."""
    return [c["name"] for c in b["cast"]]


def place_keys(b: dict) -> list[str]:
    return [p["key"] for p in b["places"]]


def hashtag(b: dict) -> str:
    """Hashtag series từ tiêu đề: bỏ dấu, viết liền, chữ thường ("Chuyện nhà Bá Thước" -> #chuyennhabathuoc)."""
    t = unicodedata.normalize("NFD", b.get("title", "").replace("đ", "d").replace("Đ", "D"))
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    return "#" + re.sub(r"[^a-z0-9]", "", t.lower())


THREE_KEYS = {"look", "scale", "acc"}
MAX_THREE = 1500


def _three(v, i: int) -> dict:
    """Tạo hình cho engine three.js: {"look": {...Look}, "scale": 0.8, "acc": {...}} (props của <Actor>)."""
    if not isinstance(v, dict) or not isinstance(v.get("look"), dict) or set(v) - THREE_KEYS:
        raise ProjectError(f"cast[{i}].three phải là object {{look, scale?, acc?}}")
    sc = v.get("scale", 1)
    if not isinstance(sc, (int, float)) or isinstance(sc, bool) or not 0.3 <= sc <= 1.5:
        raise ProjectError(f"cast[{i}].three.scale phải trong 0.3–1.5")
    if "acc" in v and not isinstance(v["acc"], dict):
        raise ProjectError(f"cast[{i}].three.acc phải là object")
    if len(json.dumps(v, ensure_ascii=False)) > MAX_THREE:
        raise ProjectError(f"cast[{i}].three dài quá {MAX_THREE} ký tự")
    return v


def three_call(c: dict, cine: bool = False) -> str:
    """Lời gọi <Actor> (JSX) của một vai, dựng từ trường "three" của bible; cine = chế độ Điện ảnh:
    <CineActor style="roblox" …> cùng look/scale/acc (CineActor nhận đúng props của Actor)."""
    t = c["three"]
    parts = [f"look={{{json.dumps(t['look'], ensure_ascii=False)}}}"]
    if "scale" in t:
        parts.append(f"scale={{{t['scale']:g}}}")
    if t.get("acc"):
        parts.append(f"acc={{{json.dumps(t['acc'], ensure_ascii=False)}}}")
    return ('<CineActor style="roblox" ' if cine else "<Actor ") + " ".join(parts) + " … />"


def block(b: dict, episode: int, who: str, engine: str = "blender", renderer: str = "") -> str:
    """Đoạn dặn agent: who = WRITER | DIRECTOR | PUBLISHER; engine của project (DIRECTOR three.js dùng cast three);
    renderer "cine" (three.js Điện ảnh): cast là <CineActor style="roblox" …>."""
    cine = renderer == "cine"
    cast = "\n".join(f"- {c['name']} ([{c['key'].upper()}], {c['role']}): {c['personality']}" for c in b["cast"])
    places = "\n".join(f"- {p['key']}: {p['name']} — {p['desc']}" for p in b["places"])
    gags = "\n".join(f"- {g}" for g in b["gags"]) or "- (none yet)"
    head = f"## Series \"{b['title']}\" — episode {episode}\n{b['premise']}\n"
    if who == "WRITER":
        return (head + "This video is one episode of a recurring family sitcom. Returning viewers must recognise the "
                "same family, the same home and the same running gags. This section OVERRIDES every other rule in "
                "this brief about inventing new characters, a new place or avoiding recently used settings.\n"
                f"Fixed cast (use ONLY these characters, with these exact names and personalities; an extra "
                f"one-off character is allowed only if the story truly needs it):\n{cast}\n"
                f"Fixed places (the setting must be one of these keys):\n{places}\n"
                f"Running gags (use at most ONE per episode, in a fresh variation, never as the whole story):\n{gags}\n"
                + (f"Series rules: {b['rules']}\n" if b.get("rules") else "")
                + "- The episode is a complete story on its own: a new viewer must understand it without any "
                "earlier episode.\n- The story must be new: never retell the plot of an earlier episode.\n\n")
    if who == "DIRECTOR" and engine == "three":
        calls = "\n".join(
            f"- **{c['name']}** (key `{c['key']}`): "
            + (f"`{three_call(c, cine)}`" if c.get("three") else
               "(no three.js look yet: build a Look from the description"
               + (', wrap it in <CineActor style="roblox" …>)' if cine else ")"))
            + (f" — {c['look']}" if c.get("look") else "") for c in b["cast"])
        wrap = ("Cinematic mode: every cast component wraps `<CineActor style=\"roblox\" …>` from \"@robo3d\" "
                "(never the plain <Actor>), with `name=\"<tên vai>\"` before `{...p}`.\n" if cine else "")
        return ("\n## Series cast (fixed between episodes)\n"
                f"This video is episode {episode} of the series \"{b['title']}\". Viewers must recognise the same "
                "characters in every episode, so three/cast.tsx MUST export one component per character built from "
                "EXACTLY these props (same look, scale and accessories); only an outfit change the script itself "
                f"asks for is allowed, and it must be written in the cast section of shotlist.md.\n{wrap}{calls}\n"
                f"Fixed places (build them the same way in every episode):\n{places}\n")
    if who == "DIRECTOR":
        calls = "\n".join(f"- **{c['name']}**: `{c['char']}`" + (f" — {c['look']}" if c.get("look") else "")
                          for c in b["cast"])
        return ("\n## Series cast (fixed between episodes)\n"
                f"This video is episode {episode} of the series \"{b['title']}\". Viewers must recognise the same "
                "characters in every episode, so the cast section of shotlist.md MUST copy these helper calls "
                "EXACTLY (same colours, hair, size); only an outfit change the script itself asks for is allowed, "
                "and it must be written in the cast section. Repeat these calls in agents/brief_common.md for "
                f"the scene agents.\n{calls}\nFixed places (build them the same way in every episode):\n{places}\n")
    return (f"- This video is episode {episode} of the series \"{b['title']}\". End the title with "
            f"\" | {b['title']} #{episode}\" (the whole title must still fit the length limit), and mention the "
            f"series in the first line of the description. Use the series hashtag {hashtag(b)} in the "
            "description and tags.\n"
            "- Also write \"pinned_comment\": one short question in Vietnamese that invites viewers to comment "
            "about this episode (for example which character they side with), and \"playlist\": "
            f"\"{b['title']}\".\n")
