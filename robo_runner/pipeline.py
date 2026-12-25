"""Quy trình tự động: ý tưởng → WRITER viết kịch bản → duyệt → giọng → DIRECTOR → agent cảnh → test → duyệt hình.

Trạng thái lưu ở STATE_ROOT/<p>/pipeline.json nên khởi động lại runner vẫn còn. Chuyển bước bằng callback khi job
kết thúc (agents.start_agent(after=...), tts.start(on_end=...), jobs.start_test(on_end=...)), không có vòng poll;
riêng hàng đợi agent cảnh có thêm hẹn giờ nhẹ khi phải chờ chỗ trống do agent của project khác. Mỗi callback kiểm job
id để bỏ qua job cũ (đã hủy / chạy lại).
"""

import ast
import json
import os
import re
import shutil
import string
import sys
import threading
import time
import unicodedata
import zlib
from pathlib import Path

import agents
import audio
import film_kho
import film_sets
import frames_gc
import jobs
import publish
import scaffold
import scripttext
import series
import studio
import three_api
import tts
from jobs import Busy, Full, Job
from projects import (ENGINES, PROJECT_RE, ROBO_ROOT, ProjectError, duration, engine, load_test_status, project_dir, renderer, shot_file,
                      shots, state_dir)
from sheet import make_sheet

TEMPLATES = Path(__file__).resolve().parent / "templates"
CHECKER = (Path(__file__).resolve().parent / "scripttext.py").as_posix()
WRITER = "WRITER"
WRITER_TRIES = 2
MAX_IDEA = 2000
MAX_MOOD = 200
DEFAULT_MOOD = "hài hước, nhẹ nhàng, có cú bất ngờ ở cuối"
N_IDEAS = 5
MAX_NOTE = 600
VOICES = {"giong-cua-toi": "giongtoi", "Trúc Ly": "trucly"}  # tên giọng VieNeu -> thư mục vieneu/<sub>
DEFAULT_VOICE = "Trúc Ly"  # giọng VieNeu mặc định; "giong-cua-toi" là giọng clone của user (chọn trong form)
# Hình thức kể chuyện / kiểu kết: xoay vòng giữa các video để kênh không bị một khuôn lặp lại.
FORMS = {
    "tinh_huong": "Everyday sitcom / moral comedy: a relatable family, school or neighbourhood conflict (a white lie, "
                  "broken promise, pride, shortcut or misunderstanding) escalates through funny back-and-forth "
                  "dialogue across 3 acts until a genuine life/moral value lands naturally through action, never a lecture.",
    "neu_thi_sao": "Strange world: in \"this dimension\" one strange law of nature or society is simply normal for everyone (it rains watermelons instead of water; gravity switches off for five minutes every noon…). The script's first words are exactly \"Thế giới ở chiều không gian này,\" (the channel's signature opener) followed by the rule; then show how the whole village lives with it through concrete, funny everyday consequences.",
    "hanh_trinh": "Journey: one character wants one specific thing and tries step by step; obstacles grow; "
                  "it ends at (or just misses) the goal.",
    "nhat_ky": "Diary / first person: an object, toy or animal tells its own day in its own voice (\"Tôi là…\").",
    "phong_van": "Mock news report: a reporter covers one odd local event and interviews funny witnesses.",
    "giai_thich": "Explainer: a real everyday phenomenon (why bread rises, why cats purr…) explained in a fun way. "
                  "Every fact must be TRUE and checkable; the humour is in the examples, not in made-up facts.",
    "dem_nguoc": "Countdown: five numbered things about one theme, from number five down to number one (best last).",
    "so_sanh": "Comparison: two sides compared round by round (then vs now, cat vs dog, summer vs winter…), "
               "with a surprising winner.",
    "thu_thach": "Challenge: a character tries something for one day or one week; time marks (giờ thứ nhất, "
                 "ngày thứ ba…) show the progress.",
    "che_vibe": "Vibe parody: a funny remake of the FEEL of a viral moment or a famous kind of game / film scene, "
                "acted out by original blocky characters in an everyday setting. Viewers should recognise the vibe "
                "(the situation, its rhythm, its tropes) without the source ever being named or copied. The first "
                "sentence drops the viewer straight into the familiar situation; it does NOT use the neu_thi_sao "
                "signature opener.",
}
# Kiểu chế vibe: chỉ dùng khi user điền "Nguồn cảm hứng"; không nằm trong vòng xoay hình thức thường.
VIBE_FORM = "che_vibe"
MAX_AVOID = 300  # ô "Tên cần giấu" (phân cách bằng dấu phẩy)
VIBE_MIN_ENDINGS = 2  # 5 ý tưởng chế vibe: ít nhất N kiểu kết khác nhau
VIBE_REWRITES = 1  # bản soạn đăng nhắc tên nguồn -> cho PUBLISHER viết lại tối đa N lần
ENDINGS = {
    "dao_luat": "flip: the situation turns back on itself / the rule reverses in the last line",
    "lo_nguoi_ke": "reveal: the last line reveals who the narrator really is",
    "am_ap": "warm: a small kind moment, a gentle smile instead of a big joke",
    "vong_lap": "loop: the last line echoes the first line with a new meaning",
    "ket_mo": "open: ends on one short question that invites viewers to answer in the comments",
    "hai_huoc": "punchline: one short, plain joke",
}
OLD_STORY = {"form": "neu_thi_sao", "ending": "dao_luat"}  # khuôn cũ của kênh (project chưa có story.json)
RECENT = 3  # số video gần nhất để tránh lặp hình thức / kiểu kết
MIN_ENDINGS = 3  # 5 ý tưởng phải dùng ít nhất N kiểu kết khác nhau
STALE_FORMS = 1  # 5 ý tưởng phải gồm N hình thức lâu chưa dùng nhất -> các hình thức khác vẫn được xoay tới
# Luôn có trong 5 ý tưởng (kênh thích kiểu "Thế giới ở chiều không gian này" như mua_dua, khong_trong_luc),
# không bị tính là "vừa dùng nên tránh" khi gợi ý.
ALWAYS_FORMS = ("neu_thi_sao",)
# Công thức Shorts (analytics 11/2026: các video "thế giới kỳ lạ" xem nhiều nhất): ít nhất N trong 5 ý tưởng là
# neu_thi_sao và ý tưởng 1 là neu_thi_sao; các hình thức còn lại chỉ để thử nghiệm.
STRANGE_MIN = 3
# Kiểu kết nối được về câu đầu (Shorts tự phát lại): ít nhất N ý tưởng dùng, không bị tính là "vừa dùng nên tránh".
LOOP_ENDINGS = ("vong_lap", "ket_mo")
LOOP_MIN = 2
# Bối cảnh: xoay vòng để kênh không lặp "cùng nhân vật, cùng chỗ, cùng kiểu" (chính sách nội dung lặp lại của
# YouTube xét cả kênh). Ý tưởng 1 không được trùng bối cảnh video gần nhất; các ý tưởng neu_thi_sao khác bối cảnh nhau.
SETTINGS = {
    "nha": "home / family (kitchen, living room, bedroom, dinner table)",
    "truong": "school (classroom, school yard, canteen, exam room)",
    "xom": "neighbourhood (street, alley, neighbours, apartment block)",
    "cho": "market / shop / supermarket",
    "cong_vien": "park / playground / outdoor fun",
    "giao_thong": "roads, traffic, bus, train, travel",
    "thi_tran": "the whole town or city at once",
    "thien_nhien": "nature (farm, forest, beach, river, mountain)",
    "khac": "somewhere unusual (space, underwater, inside an object…)",
}
SIM_SCRIPT = 0.2  # tỉ lệ cụm 3 chữ trùng với kịch bản cũ -> coi là quá giống
SIM_IDEA = 0.3
DUP_REWRITES = 2  # chế độ tự động: kịch bản quá giống / sai câu mở thì tự cho WRITER viết lại tối đa N lần, rồi chạy tiếp

STEPS = ["ideas", "pick", "script", "approve_script", "tts", "sets", "approve_sets", "bake", "direct", "scenes", "test", "sheet",
         "approve_shots", "full", "sound", "audio", "captions", "compose", "publish"]
FILM_STEPS = ("sets", "approve_sets", "bake")  # dựng bối cảnh mới: chỉ chế độ Phim (renderer film)
GATES = {"pick", "approve_script", "approve_sets", "approve_shots"}
RUNNABLE = {"ideas", "script", "tts", "sets", "bake", "direct", "scenes", "test", "sheet",
            "full", "sound", "audio", "captions", "compose", "publish"}  # bước chạy / chạy lại được
SKIPPABLE = {"sets", "bake", "sound", "audio", "captions", "publish"}  # lỗi thì cho bỏ qua, đi tiếp bước sau
AFTER_SHOTS = STEPS[STEPS.index("full"):]

DIRECTOR = "DIRECTOR"
DIRECTOR_TRIES = 2
SCENE_TRIES = 3
SCENE_PROXY_RELAUNCH = 2  # agent hỏng vì proxy (400 orphaned tool_result) sau đủ số lần thử: tự chạy lại tối đa N lần
SCENE_RELAUNCH = 2  # agent báo xong nhưng thiếu file shot (thường do bị ngắt rồi chỉ phân tích): tự chạy lại tối đa N lần
SETS = "SETS"  # agent chọn / dựng bối cảnh (chế độ Phim)
SETS_TRIES = 2
SETS_RELAUNCH = 2  # agent báo xong nhưng bối cảnh chưa đạt kiểm tự động: tự giao lại kèm danh sách lỗi tối đa N lần
SOUND = "SOUND"
SOUND_TRIES = 2
PUBLISHER = "PUBLISHER"
PUBLISHER_TRIES = 2
RESERVED = {WRITER, SETS, DIRECTOR, SOUND, PUBLISHER}  # brief không phải agent cảnh
EFFORT = {WRITER: "medium", DIRECTOR: "medium", SOUND: "medium", PUBLISHER: "medium"}
SCENE_EFFORT = "high"
FULL_RES = 100
KEY_RE = re.compile(r"^KEY\s*=\s*\{", re.M)
MAX_SHOTS_PER_AGENT = 6
TEST_RES = 40
# QC trước render full (engine three.js): kiểm cả video mỗi 0,5 s; lỗi nặng thì giao lại agent cảnh của shot đó
# một vòng sửa (chế độ tự động), còn lỗi thì vẫn chạy tiếp nhưng ghi vào cảnh báo cuối. ROBO_QC=0 tắt hẳn.
QC_ON = os.getenv("ROBO_QC", "1") != "0"
QC_FIX_ROUNDS = max(0, int(os.getenv("ROBO_QC_FIX_ROUNDS", "1")))
QC_MAX_ITEMS = 6  # số lỗi mỗi shot ghi vào brief sửa / hiện ở giao diện
QC_BEGIN, QC_END = "<!-- QC_FIX:BEGIN -->", "<!-- QC_FIX:END -->"
WAIT_RETRY = 30  # giây: thử xếp lượt lại khi agent của project khác chiếm hết chỗ
ROW_RE = re.compile(r"^\|\s*(\d{1,3})\s*\|", re.M)
SHOT_FILE_RE = re.compile(r"shots/(s\d{2})\.py")
SHOT_FILE_THREE_RE = re.compile(r"three/(s\d{2})\.tsx")

_LOCK = threading.RLock()


# ---------- trạng thái ----------

def _file(project: str) -> Path:
    return state_dir(project) / "pipeline.json"


def _load(project: str) -> dict | None:
    try:
        s = json.loads(_file(project).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(s, dict):
        return None
    late = s.get("step") in STEPS[STEPS.index("direct"):]
    for n in FILM_STEPS:  # pipeline.json ghi trước khi có các bước dựng bối cảnh
        s.setdefault("steps", {}).setdefault(n, {"status": "skipped" if late else "pending", "job": None, "started": None,
                                                 "ended": None, "error": None})
    return s


def _save(project: str, s: dict) -> None:
    s["updated"] = time.time()
    f = _file(project)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def _new(mode: str, text: str, mood: str, seconds: int, note: str = "", voice: str = DEFAULT_VOICE,
         vibe: str = "", avoid: list[str] | None = None, series_name: str = "", episode: int = 0,
         length: str = "short", eng: str = "blender", dialogue: bool = False) -> dict:
    return {"mode": mode, "input": {"text": text, "mood": mood, "seconds": seconds, "note": note,
                                    "vibe": vibe, "avoid": list(avoid or []),
                                    "series": series_name, "episode": episode, "length": length, "engine": eng,
                                    "dialogue": bool(dialogue)},
            "voice": voice, "ideas": [], "idea": "",
            "step": STEPS[0], "status": "idle", "message": "", "created": time.time(),
            "steps": {n: {"status": "pending", "job": None, "started": None, "ended": None, "error": None}
                      for n in STEPS}}


def _set(s: dict, step: str, status: str, error: str | None = None, job: str | None = None) -> None:
    st = s["steps"][step]
    st["status"] = status
    st["error"] = error
    st.pop("wait", None)
    if status == "running":
        st["started"], st["ended"], st["job"] = time.time(), None, job
    elif status in ("ok", "failed", "skipped", "cancelled"):
        st["ended"] = time.time()
    if status in ("running", "waiting", "failed", "cancelled"):
        s["step"] = step
        s["status"] = status


def _reset_from(s: dict, step: str) -> None:
    for n in STEPS[STEPS.index(step):]:
        s["steps"][n] = {"status": "pending", "job": None, "started": None, "ended": None, "error": None}


def _require(s: dict | None, step: str, statuses: tuple[str, ...]) -> dict:
    if not s:
        raise ProjectError("Project chưa có quy trình")
    if s["step"] != step or s["steps"][step]["status"] not in statuses:
        raise ProjectError(f"Quy trình đang ở bước {s['step']} ({s['status']}), không phải {step}")
    return s


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _clean(text: str, limit: int, what: str) -> str:
    text = (text or "").replace("\r\n", "\n").strip()
    if len(text) > limit:
        raise ProjectError(f"{what} dài quá {limit} ký tự")
    if "\x00" in text:
        raise ProjectError(f"{what} có ký tự NUL")
    return text


# ---------- brief WRITER ----------

def _story_time(d: Path) -> float:
    for f in ("story.json", "script.txt", "idea.md", "build2.py"):
        try:
            return (d / f).stat().st_mtime
        except OSError:
            continue
    return 0.0


def _others(project: str) -> list[Path]:
    """Các project khác đã dựng (có build2.py), mới làm gần nhất trước."""
    out = [d for d in ROBO_ROOT.iterdir() if d.name != project and PROJECT_RE.fullmatch(d.name)
           and (d / "build2.py").is_file()]
    return sorted(out, key=_story_time, reverse=True)


def read_story(d: Path) -> dict:
    """story.json của project: {form, ending, voice}; thiếu / hỏng -> {}."""
    try:
        x = json.loads((d / "story.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(x, dict):
        return {}
    out = {k: x[k] for k in ("form", "ending", "voice", "setting", "series", "length", "engine", "renderer", "film_nguoi")
           if isinstance(x.get(k), str)}
    if isinstance(x.get("episode"), int) and not isinstance(x.get("episode"), bool):
        out["episode"] = x["episode"]
    if isinstance(x.get("dialogue"), bool) and x["dialogue"]:
        out["dialogue"] = True
    if isinstance(x.get("avoid"), list):  # tên nguồn cảm hứng WRITER tự liệt kê (kiểu che_vibe)
        out["avoid"] = [str(t).strip()[:60] for t in x["avoid"] if isinstance(t, str) and t.strip()][:30]
    if isinstance(x.get("look"), dict):  # nét tạo hình na ná kiểu chế (che_vibe): vai -> 2–3 nét chung
        out["look"] = {str(k).strip()[:40]: v.strip()[:200] for k, v in list(x["look"].items())[:6]
                       if isinstance(v, str) and v.strip() and str(k).strip()}
    return out


def _story_of(d: Path) -> tuple[str, str]:
    st = read_story(d)
    return (st["form"] if st.get("form") in FORMS else OLD_STORY["form"],
            st["ending"] if st.get("ending") in ENDINGS else OLD_STORY["ending"])


def _write_story(project: str, **values) -> None:
    d = project_dir(project)
    story = read_story(d)
    story.update({k: v for k, v in values.items() if v})
    _write_text(d / "story.json", json.dumps(story, ensure_ascii=False, indent=1) + "\n")


def recent_story(project: str) -> tuple[list[str], list[str]]:
    """Hình thức / kiểu kết của RECENT video gần nhất, gần nhất trước."""
    pairs = [_story_of(d) for d in _others(project)[:RECENT]]
    return [f for f, _ in pairs], [e for _, e in pairs]


def recent_settings(project: str) -> list[str]:
    """Bối cảnh của RECENT video gần nhất (bỏ video cũ chưa ghi bối cảnh), gần nhất trước."""
    out = [read_story(d).get("setting", "") for d in _others(project)[:RECENT]]
    return [x for x in out if x in SETTINGS]


def last_setting(project: str) -> str:
    """Bối cảnh của video gần nhất ('' nếu video đó chưa ghi)."""
    others = _others(project)
    st = read_story(others[0]) if others else {}
    return st.get("setting", "") if st.get("setting") in SETTINGS else ""


def recent_endlines(project: str, n: int = 5) -> list[str]:
    """Câu cuối kịch bản của n video gần nhất: WRITER không lặp lại cách khép / nối vòng của chúng."""
    out = []
    for d in _others(project)[:n]:
        try:
            lines = [l.strip() for l in (d / "script.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
        except OSError:
            continue
        if lines:
            out.append(scripttext.parse_line(lines[-1])[1][:160])
    return out


def recent_openlines(project: str, n: int = 8) -> list[str]:
    """Câu mở kịch bản của n video gần nhất: WRITER không mở video mới bằng cùng cụm từ (chống "lặp khuôn")."""
    out = []
    for d in _others(project)[:n]:
        try:
            lines = [l.strip() for l in (d / "script.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
        except OSError:
            continue
        if lines:
            out.append(scripttext.parse_line(lines[0])[1][:160])
    return out


# Câu mở đặc trưng của kênh (người dùng chọn giữ): kiểu neu_thi_sao luôn mở bằng nó; phần SAU nó phải đổi mỗi video.
SIGNATURE = "Thế giới ở chiều không gian này"
OPEN_WORDS = 3  # phần sau câu đặc trưng trùng N từ đầu với video gần đây = lặp khuôn


def _words(s: str) -> list[str]:
    return re.findall(r"\w+", s.lower())


def _after_signature(line: str) -> list[str]:
    w, sig = _words(line), _words(SIGNATURE)
    return w[len(sig):] if w[:len(sig)] == sig else w


def opening_clash(first: str, previous: list[str], form: str = "") -> str:
    """Lý do câu mở bị coi là lỗi / lặp khuôn ("" = ổn). Câu đặc trưng không tính là lặp; chỉ so phần sau nó.
    Kiểu neu_thi_sao bắt buộc mở bằng câu đặc trưng."""
    if form == "neu_thi_sao" and _words(first)[:len(_words(SIGNATURE))] != _words(SIGNATURE):
        return f"Kiểu thế giới lạ phải mở đúng câu đặc trưng \"{SIGNATURE},\""
    if form == VIBE_FORM and _words(first)[:len(_words(SIGNATURE))] == _words(SIGNATURE):
        return "Kiểu chế vibe mở bằng tình huống quen thuộc, không dùng câu đặc trưng của kiểu thế giới lạ"
    w = _after_signature(first)
    for p in previous:
        if len(w) >= OPEN_WORDS and w[:OPEN_WORDS] == _after_signature(p)[:OPEN_WORDS]:
            return f"Câu mở trùng {OPEN_WORDS} từ đầu (sau câu đặc trưng) với video trước: \"{p[:70]}\""
    return ""


def recent_titles(project: str, n: int = 8) -> list[str]:
    """Tiêu đề đã soạn của n video gần nhất (publish_draft.json), để PUBLISHER không lặp khuôn tiêu đề."""
    out = []
    for d in _others(project)[:n]:
        try:
            t = json.loads((d / "publish_draft.json").read_text(encoding="utf-8")).get("title")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(t, str) and t.strip():
            out.append(t.strip()[:120])
    return out


def form_ages(project: str) -> dict[str, int | None]:
    """Mỗi hình thức: số video kể từ lần cuối dùng (0 = video gần nhất), None = chưa video nào dùng."""
    age: dict[str, int | None] = dict.fromkeys(FORMS)
    for i, d in enumerate(_others(project)):
        f, _ = _story_of(d)
        if age[f] is None:
            age[f] = i
    return age


def required_forms(project: str) -> list[str]:
    """STALE_FORMS hình thức lâu chưa dùng nhất (chưa dùng lần nào trước). Hoà thì xoay vòng theo tên project
    (cố định trong một project để brief và lúc kiểm ideas.json ra cùng kết quả, khác nhau giữa các video)."""
    age, keys = form_ages(project), list(FORMS)
    shift = zlib.crc32(project.encode())
    rest = sorted((f for f in keys if f not in ALWAYS_FORMS and f != VIBE_FORM),
                  key=lambda f: (-(10 ** 9 if age[f] is None else age[f]), (keys.index(f) + shift) % len(keys)))
    return list(ALWAYS_FORMS) + rest[:STALE_FORMS]


def _forms_block(project: str, *, dialogue: bool = False) -> str:
    forms, endings = recent_story(project)
    age = form_ages(project)
    skip = {VIBE_FORM, ALWAYS_FORMS[0]} if dialogue else {VIBE_FORM}
    lines = ["Story forms (key: description; how many videos ago it was last used):"]
    lines += [f"- {k}: {v} [{'never used' if age[k] is None else f'{age[k]} videos ago' if age[k] else 'latest video'}]"
              for k, v in FORMS.items() if k not in skip]
    lines.append("Ending types (key: description):")
    lines += [f"- {k}: {v}" for k, v in ENDINGS.items()]
    forms = [f for f in forms if f not in skip and (dialogue or f not in ALWAYS_FORMS)]
    endings = [e for e in endings if dialogue or e not in LOOP_ENDINGS]
    lines.append("Recently used forms, newest first (avoid them): " + (", ".join(dict.fromkeys(forms)) or "none"))
    lines.append("Recently used endings, newest first (avoid them): " + (", ".join(dict.fromkeys(endings)) or "none"))
    lines.append("Settings (key: description):")
    lines += [f"- {k}: {v}" for k, v in SETTINGS.items()]
    lines.append("Recently used settings, newest first (avoid them; idea 1 must NOT use the first one): "
                 + (", ".join(dict.fromkeys(recent_settings(project))) or "none"))
    return "\n".join(lines)


def _note_block(note: str) -> str:
    if not note:
        return ""
    return ("Creator's own angle (written by the channel owner; build the story around it and keep its point of "
            "view, lesson or detail clearly recognisable):\n" + note + "\n")


# ---------- chế vibe: nguồn cảm hứng không bao giờ được nêu tên ----------

QUOTED_RE = re.compile(r"[\"“”«»]([^\"“”«»\n]{2,60})[\"“”«»]")


def parse_avoid(text: str) -> list[str]:
    """Ô "Tên cần giấu": phân cách bằng dấu phẩy / chấm phẩy / xuống dòng."""
    return list(dict.fromkeys(t.strip()[:60] for t in re.split(r"[,;\n]", text or "") if len(t.strip()) >= 2))[:30]


def _fold(text: str) -> str:
    """Bỏ dấu, chữ thường, chỉ giữ chữ/số cách nhau bằng một dấu cách (để so tên không phân biệt dấu, hoa thường)."""
    t = unicodedata.normalize("NFD", (text or "").replace("đ", "d").replace("Đ", "D"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").lower()
    return " ".join(re.findall(r"[a-z0-9]+", t))


def avoid_terms(project: str, s: dict | None = None) -> list[str]:
    """Các tên không được xuất hiện: user điền + cụm trong ngoặc kép của ô nguồn cảm hứng + WRITER liệt kê."""
    try:
        s = s if s is not None else (_load(project) or {})
        story = read_story(project_dir(project))
    except (ProjectError, OSError, ValueError):
        s, story = s or {}, {}
    inp = s.get("input") or {}
    terms = list(inp.get("avoid") or []) + QUOTED_RE.findall(inp.get("vibe") or "")
    terms += story.get("avoid", [])
    out = {}
    for t in terms:
        if len(f := _fold(t)) >= 2:
            out.setdefault(f, t.strip())
    return list(out.values())


def vibe_leaks(text: str, terms: list[str]) -> list[str]:
    """Các tên trong `terms` có mặt trong `text` (nguyên cụm từ, không phân biệt dấu / hoa thường)."""
    hay = f" {_fold(text)} "
    return [t for t in terms if (f := _fold(t)) and f" {f} " in hay]


def _vibe_block(s: dict) -> str:
    vibe = (s.get("input") or {}).get("vibe") or ""
    if not vibe:
        return ""
    avoid = (s.get("input") or {}).get("avoid") or []
    return ("## Vibe parody (form che_vibe)\n"
            "Inspiration from the channel owner (PRIVATE: for you only; it never appears in any output):\n"
            f"{vibe}\n"
            "- First pick 2–3 vibe markers from it: the situation, its rhythm or escalation, and the generic tropes "
            "people know it by (an NPC who repeats the tutorial, a boss with three health bars, the villain's long "
            "speech, an endless loading screen, the hero walking slowly away from an explosion, a viral challenge "
            "everyone suddenly does…). Rebuild those markers with blocky characters: either re-enact the "
            "recognisable beats of the scene in a look-alike place and twist them for comedy, or move them into an "
            "everyday family / school / neighbourhood setting and make the gap between the epic vibe and the "
            "ordinary setting the joke.\n"
            "- The characters may be a playful blocky caricature of the source's cast so viewers connect them: "
            "their roles and a few broad look cues (see \"look\" in story.json), but their names, lines and jokes "
            "are your own.\n"
            "- NEVER name the source: no title of a game, film, show, song, meme, trend, platform, creator, real "
            "person, brand or character, not even misspelled, translated, abbreviated or hinted by a famous name. "
            "No quoted or paraphrased famous lines, catchphrases or lyrics; no named characters from the source.\n"
            "- Dialogue, names and jokes are your own; only the shape of the scene and the broad look are borrowed.\n"
            "- Also write every name you would have to avoid (titles, character names, people, trends, in any "
            "spelling) as a list under the key \"avoid\" in story.json, keeping its other keys; the runner checks "
            "the script, title, description and tags against that list.\n"
            + (f"- Names that must never appear: {', '.join(avoid)}\n" if avoid else "") + "\n")


def _vibe_note(project: str, s: dict, who: str) -> str:
    """Đoạn dặn DIRECTOR / PUBLISHER khi video là chế vibe ("" nếu không)."""
    if not (s.get("input") or {}).get("vibe"):
        return ""
    terms = avoid_terms(project, s)
    names = f" Never write any of these names: {', '.join(terms)}." if terms else ""
    if who == DIRECTOR:
        look = read_story(project_dir(project)).get("look") or {}
        cues = "".join(f"- {k}: {v}\n" for k, v in look.items())
        cues = f"Look cues chosen by the WRITER (role: cues):\n{cues}" if cues else ""
        return ("\n## Vibe parody\nThis video is a comic parody of a well-known kind of scene, played by blocky "
                "characters. The characters may look like a playful blocky caricature of the cast people will think "
                "of, so they connect it at a glance: give each one at most 3 broad cues (hair colour and length, "
                "main outfit colour or a long coat, an oversized generic prop such as a sword far too long), and "
                "exaggerate or twist each cue for comedy. Never reproduce exact details: costume patterns, emblems, "
                "logos, a faithful copy of a specific weapon, mask or accessory, real posters or title cards. "
                "Re-enact the recognisable beats of the scene, but stage and frame the shots your own way, with a "
                "comic twist. Put the cues in the cast section of shotlist.md and repeat this rule in "
                f"agents/brief_common.md for the scene agents.{names}\n{cues}")
    return ("- This video is a vibe parody: title, alts, description, hashtags and tags must hint at the familiar "
            "situation only in generic words (e.g. \"trùm cuối\", \"NPC\", \"màn hình chờ\"), never name the game, film, "
            f"trend, person or character it reminds of, and never use those names as tags.{names}\n")


def _existing(project: str) -> str:
    """Tên + hình thức + dòng đầu ý tưởng/kịch bản các project khác, để WRITER tránh trùng."""
    out = []
    for d in _others(project):
        first = ""
        for f in ("idea.md", "script.txt"):
            try:
                first = next((l.strip() for l in (d / f).read_text(encoding="utf-8", errors="replace").splitlines()
                              if l.strip()), "")
            except OSError:
                continue
            if first:
                break
        form, ending = _story_of(d)
        out.append(f"- {d.name} [{form}/{ending}]: {first[:120] or '(chưa có)'}")
    return "\n".join(out) or "- (chưa có)"


# ---------- series (thế giới cố định: cast / bối cảnh / gag lặp lại giữa các tập) ----------

def series_of(project: str) -> tuple[dict, int] | None:
    """(bible, số tập) nếu project là một tập series, không thì None. Đọc story.json; nếu agent lỡ ghi đè mất
    khoá series thì lấy lại từ trạng thái quy trình."""
    try:
        st = read_story(project_dir(project))
    except ProjectError:
        return None
    name, ep = st.get("series"), st.get("episode")
    if not name:
        inp = (_load(project) or {}).get("input", {})
        name, ep = inp.get("series"), inp.get("episode")
    if not name or not isinstance(name, str):
        return None
    try:
        return series.load(name), int(ep or 1)
    except (ProjectError, ValueError, TypeError):
        return None


def next_episode(project: str, name: str) -> int:
    """Số tập cho video mới: max(bộ đếm bible, tập lớn nhất của project khác cùng series + 1), để hai tập làm
    song song không trùng số."""
    ep = series.load(name)["episode"]
    for d in _others(project):
        st = read_story(d)
        if st.get("series") == name and isinstance(st.get("episode"), int):
            ep = max(ep, st["episode"] + 1)
    return ep


def _series_block(project: str, who: str) -> str:
    x = series_of(project)
    d = project_dir(project)
    return series.block(x[0], x[1], who, engine(d), renderer(d)) if x else ""


# ---------- tập dài (3–5 phút, khung ngang 16:9) ----------
LONG_SEC = (180, 300)
LONG_SHOT_SEC = 3.5  # shot dài hơn Short (2.2 s): 240 s -> ~69 shot thay vì ~109
RES_VERT_RE = re.compile(r"resolution_x\s*=\s*720\s*;\s*SC\.render\.resolution_y\s*=\s*1280")
RES_WIDE = "resolution_x = 1280; SC.render.resolution_y = 720"
CAP_WIDE = [("'PlayResX: 540', 'PlayResY: 960'", "'PlayResX: 960', 'PlayResY: 540'"),
            ("Cap,Segoe UI Black,72,", "Cap,Segoe UI Black,48,"), ("pos(270,640)", "pos(480,450)")]


def is_long(project: str) -> bool:
    inp = ((_load(project) or {}).get("input") or {})
    return (inp.get("length") or read_story(project_dir(project)).get("length")) == "long"


def is_dialogue(project: str) -> bool:
    """Chế độ kịch bản tình huống đối thoại (nhiều nhân vật, giá trị cuộc sống qua hài hước)."""
    inp = ((_load(project) or {}).get("input") or {})
    return bool(inp.get("dialogue") or read_story(project_dir(project)).get("dialogue"))


def n_shots(project: str, dur: float) -> int:
    return max(4, round(dur / (LONG_SHOT_SEC if is_long(project) else 2.2)))


def make_wide(project: str, strict: bool = True) -> list[str]:
    """Đổi bản sao lib.py / make_captions.py của project (không đụng template) sang khung 1280×720.
    Chạy lại nhiều lần không sao. strict: lib.py không nhận ra dòng độ phân giải thì báo lỗi."""
    d = project_dir(project)
    done = []
    lib = d / "lib.py"
    t = lib.read_text(encoding="utf-8") if lib.is_file() else ""
    if engine(d) == "three":  # three.js tự đặt khung 1280x720 theo story.json; lib.py (Blender) không dùng
        t = RES_WIDE
    if RES_VERT_RE.search(t):
        _write_text(lib, RES_VERT_RE.sub(RES_WIDE, t))
        done.append("lib.py")
    elif RES_WIDE not in t and strict:
        raise ProjectError("lib.py của project mẫu không có dòng resolution 720x1280; chưa hỗ trợ tập dài khung ngang")
    cap = d / "make_captions.py"
    if cap.is_file():
        t0 = t = cap.read_text(encoding="utf-8")
        for a, b in CAP_WIDE:
            t = t.replace(a, b)
        if t != t0:
            _write_text(cap, t)
            done.append("make_captions.py")
    return done


def _long_block(project: str, who: str) -> str:
    if not is_long(project):
        return ""
    sec = ((_load(project) or {}).get("input") or {}).get("seconds") or 240
    head = (f"\n\n## OVERRIDES — LONG EPISODE (these win over every Shorts rule above)\n"
            f"This is NOT a Short: a horizontal 16:9 (1280x720) episode of about {sec} s (~{sec / 60:.0f} min) "
            "for regular YouTube.\n")
    if who == WRITER:
        return head + (
            "- Ignore Shorts-only rules: vertical frame, the loop ending that leads back to sentence 1. "
            "The first sentence still states the main incident (what happened / what went wrong) so viewers know "
            "the story within 3 s; the following sentences form a 10–15 s cold open around it.\n"
            "- Structure in 3 acts — setup (the problem appears), complications (2–3 escalating beats), "
            "resolution — split into 3–5 chapters of 40–80 s. Each chapter ends with its own small punchline or "
            "surprise so viewers keep watching. Mark nothing in script.txt (it is read aloud); just make each chapter "
            "start with a clear transition sentence.\n"
            "- An idea must be able to carry the full length: a clear problem, escalating complications, a payoff.\n")
    if who == DIRECTOR:
        return head + (
            "- The renderer already outputs 1280x720. Compose for a WIDE frame: characters side by side, wider "
            "establishing shots, fewer extreme close-ups; keep important action inside the centre 80 %. Camera "
            "framing notes in the shotlist must say horizontal.\n"
            "- Shots are longer (~3.5 s each). Group consecutive shots by chapter (follow the script's transition "
            "sentences) and give each scene agent a contiguous block of shots from the same chapter.\n"
            "- Opening: shot 1 (the first 3 s) shows the main incident of sentence 1 in a medium shot — the "
            "characters doing it, main character at least ~1/3 of the frame height. Do NOT open on a wide shot of "
            "the set, a fence or a prop; the establishing wide comes after the hook.\n"
            "- The 16:9 frame is short: keep 10 % headroom above the tallest head in every row (lower the camera "
            "target or step back), and put fences / hedges / furniture behind the speakers, never in front.\n")
    if who == PUBLISHER:
        return head + (
            "- Regular YouTube video: no #shorts hashtag and no Shorts wording.\n"
            "- In the description add YouTube chapters, one line each `M:SS Chapter name`: first line 0:00, at least "
            "3 chapters, each at least 10 s long, in order. Take each chapter's start from words.json (a list of "
            "[start_seconds, word, end_seconds]) at the first word of that chapter's first sentence.\n")
    return ""


def _dialogue_block(project: str, who: str) -> str:
    if not is_dialogue(project):
        return ""
    sec = ((_load(project) or {}).get("input") or {}).get("seconds") or 240
    head = "\n\n## OVERRIDES — SITCOM DIALOGUE MODE (multi-character banter + moral/life values)\n"
    if who == WRITER:
        x = series_of(project)
        cast_hint = (", ".join(f"[{c['key'].upper()}]" for c in x[0]["cast"])
                     if x else "short uppercase ASCII keys per character, e.g. [BO], [ME], [NAM], [CHU_BA]")
        return head + (
            "- Override the single-narrator rule. This episode is driven by **back-and-forth character dialogue**.\n"
            "- CREATIVE DIRECTION (Moral & Life Values through Humor): Carry a genuine, memorable life or moral "
            "value (honesty, keeping promises, gratitude, empathy, owning mistakes, fairness, kindness, patience, "
            "family love, respecting others…) woven into a funny, relatable everyday situation where a character's "
            "shortcut, white lie, pride or misunderstanding escalates comically. "
            "SHOW, NEVER PREACH: never write a lecture or textbook summary like 'Qua câu chuyện này chúng ta rút ra "
            "bài học…'. Let the value land naturally through a funny consequence, a quiet kind action, or a warm/witty "
            "closing exchange.\n"
            "- DIALOGUE FORMAT (~80% character dialogue + ~20% narrator [KE]):\n"
            "  * Prefix EVERY line in BOTH script.txt and vieneu/script.txt with [SPEAKER] followed by one space and "
            f"one sentence. Use [KE] for the narrator, and {cast_hint} for characters.\n"
            "  * Around 80% of lines must be snappy, natural Vietnamese back-and-forth dialogue between 2–4 characters "
            "(5–16 words per line: teasing, excuses, reactions, misunderstandings, witty comebacks). "
            "Use [KE] for only ~20% of lines (scene setup, chapter transitions, or brief dry comic asides; never >40%).\n"
            f"- When checking script.txt, ALWAYS include --dialogue: "
            f"`python \"{CHECKER}\" script.txt vieneu/script.txt {sec} --dialogue`.\n")
    if who == DIRECTOR:
        return head + (
            "- DIALOGUE STAGING & LIP-SYNC: This is a multi-character dialogue episode (~80% dialogue + ~20% [KE] "
            "narrator). Read `vieneu/starts.json`: it contains `speakers` and `lines` (`{i, speaker, t0, t1, text}`) "
            "giving the exact speaker and [t0, t1] window of every sentence.\n"
            "  * Direct conversations with 2-shots and shot / reverse-shot cuts: frame the speaker talking, and cut "
            "to the listener's reaction (`shock`, `annoyed`, `laugh`, `embarrassed`, `nod`, `shrug`) for comic timing "
            "and emotional beats.\n"
            "  * Sync talking animations (`{ do: \"talk\", from: t0, to: t1 }` in @robo3d `act`) strictly to the "
            "exact [t0, t1] of that character's lines in `vieneu/starts.json`. During `[KE]` narrator lines, show "
            "action, establishing shots or silent comic pantomime — never animate a character lip-syncing to `[KE]`.\n")
    if who == PUBLISHER:
        return head + (
            "- Frame the title and description around the funny situation and relatable life moment (warm and "
            "inviting, never preachy).\n")
    return ""


def _extra_block(project: str, who: str) -> str:
    return _series_block(project, who) + _long_block(project, who) + _dialogue_block(project, who)


def _avoid_setting(project: str) -> str:
    """Bối cảnh không được lặp lại; tập series thì không xoay vòng (nhà cố định là chủ ý)."""
    return "" if series_of(project) else last_setting(project)


def strip_names(text: str, names: list[str]) -> str:
    """Bỏ tên nhân vật series trước khi so trùng: tên lặp lại giữa các tập là chủ ý, không phải chép."""
    for n in sorted(names, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)", " ", text, flags=re.IGNORECASE)
    return text


# ---------- kiểm trùng ----------

WORD_RE = re.compile(r"\w+")


def _grams(text: str, n: int = 3) -> set[tuple[str, ...]]:
    w = WORD_RE.findall(text.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def similarity(a: str, b: str) -> float:
    """Tỉ lệ cụm 3 chữ của văn bản ngắn hơn có mặt trong văn bản kia (0..1)."""
    ga, gb = _grams(a), _grams(b)
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / min(len(ga), len(gb))


def similar_to(project: str, text: str, files: tuple[str, ...], limit: float) -> list[tuple[str, float]]:
    """Project khác có nội dung (ghép các `files`) giống `text` từ ngưỡng `limit`, giống nhất trước.
    Tập series: bỏ tên nhân vật cố định khỏi cả hai bên trước khi so."""
    x = series_of(project)
    names = series.names(x[0]) if x else []
    if names:
        text = strip_names(text, names)
    hits = []
    for d in _others(project):
        other = ""
        for f in files:
            try:
                other += (d / f).read_text(encoding="utf-8", errors="replace") + "\n"
            except OSError:
                pass
        if names:
            other = strip_names(other, names)
        if (r := similarity(text, other)) >= limit:
            hits.append((d.name, round(r, 2)))
    return sorted(hits, key=lambda h: -h[1])


def _same_as_last(project: str, form: str, ending: str) -> bool:
    forms, endings = recent_story(project)
    return bool(forms) and (form, ending) == (forms[0], endings[0])


def idea_warnings(project: str, idea: dict) -> list[str]:
    text = " ".join(idea.get(k, "") for k in ("title", "premise", "pitch"))
    warn = [f"Giống {n} ({round(r * 100)}% cụm từ trùng)"
            for n, r in similar_to(project, text, ("idea.md", "script.txt"), SIM_IDEA)]
    if _same_as_last(project, idea.get("form", ""), idea.get("ending", "")):
        warn.append("Cùng hình thức và kiểu kết với video gần nhất")
    if (st := idea.get("setting")) and st == _avoid_setting(project):
        warn.append(f"Cùng bối cảnh ({st}) với video gần nhất")
    if leak := vibe_leaks(text, avoid_terms(project)):
        warn.append("Nhắc tên nguồn cảm hứng: " + ", ".join(leak))
    return warn


def script_warnings(project: str) -> list[str]:
    """Cảnh báo trùng lặp (duyệt tay vẫn được; chế độ tự động thì dừng ở cổng)."""
    d = project_dir(project)
    try:
        text = (d / "script.txt").read_text(encoding="utf-8")
    except OSError:
        return []
    clean = scripttext.strip_speakers(text) if scripttext.has_speakers(text) else text
    warn = [f"Kịch bản giống {n} ({round(r * 100)}% cụm từ trùng)"
            for n, r in similar_to(project, clean, ("script.txt",), SIM_SCRIPT)]
    form, ending = _story_of(d)
    first = next((l.strip() for l in clean.splitlines() if l.strip()), "")
    if first and (why := opening_clash(first, recent_openlines(project), form)):
        warn.append(why)
    if _same_as_last(project, form, ending):
        warn.append(f"Cùng hình thức và kiểu kết với video gần nhất ({form}/{ending})")
    try:
        text += "\n" + (d / "vieneu" / "script.txt").read_text(encoding="utf-8")
    except OSError:
        pass
    if leak := vibe_leaks(text, avoid_terms(project)):
        warn.append("Kịch bản nhắc tên nguồn cảm hứng (chế vibe không được nêu tên): " + ", ".join(leak))
    return warn


def _agent(project: str, name: str, tries: int, after, read: tuple = ()) -> jobs.Job:
    """Chạy agent với effort theo loại: agent lên kế hoạch/viết chữ dùng medium (nhanh hơn nhiều), agent dựng cảnh
    giữ high vì phải render, xem ảnh và sửa nhiều vòng."""
    agents.patch_runner(project)
    return agents.start_agent(project, name, tries, after=after, effort=EFFORT.get(name, SCENE_EFFORT), **({"read": read} if read else {}))


def _brief(project: str, template: str, name: str = WRITER, **values) -> None:
    tpl = string.Template((TEMPLATES / template).read_text(encoding="utf-8"))
    text = tpl.substitute(workdir=project_dir(project).as_posix(), **values)
    _write_text(project_dir(project) / "agents" / f"brief_{name}.md", text)


def _run_ideas(project: str, s: dict) -> None:
    if s["input"].get("vibe"):
        return _run_vibe_ideas(project, s)
    kw = s["input"]["text"]
    dlg = is_dialogue(project)
    block = (f"Keywords from the user (all 5 ideas must clearly build on them): {kw}" if kw else
             "No keywords given: choose 5 clearly different everyday moral/life situations yourself, set in family, "
             "school or neighbourhood life (honesty, keeping promises, gratitude, empathy, owning mistakes, chores, "
             "pocket money, helping neighbours, smartphones at dinner, friendship…)." if dlg else
             "No keywords given: choose 5 clearly different everyday topics yourself, set in family, school or "
             "neighbourhood life (homework, exams, school canteen, chores, dinner, pocket money, pets, weather, "
             "the market, holidays, small science at home…).")
    (project_dir(project) / "ideas.json").unlink(missing_ok=True)
    if dlg:
        dlg_forms = [k for k in FORMS if k not in (VIBE_FORM, ALWAYS_FORMS[0])]
        _brief(project, "writer_ideas_long.md", seconds=s["input"]["seconds"], keywords_block=block,
               note_block=_note_block(s["input"].get("note", "")) + _extra_block(project, WRITER),
               forms_block=_forms_block(project, dialogue=True), mood=s["input"]["mood"], existing=_existing(project),
               forms=",".join(dlg_forms), endings=",".join(ENDINGS), min_endings=MIN_ENDINGS,
               settings=",".join(SETTINGS), avoid_setting=_avoid_setting(project) or "none")
    else:
        _brief(project, "writer_ideas.md", seconds=s["input"]["seconds"], keywords_block=block,
               note_block=_note_block(s["input"].get("note", "")) + _extra_block(project, WRITER),
               forms_block=_forms_block(project), mood=s["input"]["mood"], existing=_existing(project),
               forms=",".join(FORMS), endings=",".join(ENDINGS), required=",".join(required_forms(project)),
               min_endings=MIN_ENDINGS, strange=ALWAYS_FORMS[0], strange_min=STRANGE_MIN,
               loop_endings=",".join(LOOP_ENDINGS), loop_min=LOOP_MIN, settings=",".join(SETTINGS),
               avoid_setting=_avoid_setting(project) or "none")
    job = _agent(project, WRITER, WRITER_TRIES, lambda j: _ideas_end(project, j))
    _set(s, "ideas", "running", job=job.id)
    s["message"] = "WRITER đang nghĩ 5 ý tưởng tình huống đối thoại" if dlg else "WRITER đang nghĩ 5 ý tưởng"


def _run_vibe_ideas(project: str, s: dict) -> None:
    kw = s["input"]["text"]
    (project_dir(project) / "ideas.json").unlink(missing_ok=True)
    _brief(project, "writer_ideas_vibe.md", seconds=s["input"]["seconds"],
           keywords_block=f"Keywords from the user (build on them too): {kw}" if kw else "",
           vibe_block=_vibe_block(s), note_block=_note_block(s["input"].get("note", "")), mood=s["input"]["mood"],
           existing=_existing(project), form=VIBE_FORM, form_desc=FORMS[VIBE_FORM],
           endings_list="\n".join(f"- {k}: {v}" for k, v in ENDINGS.items()), endings=",".join(ENDINGS),
           settings_list="\n".join(f"- {k}: {v}" for k, v in SETTINGS.items()), settings=",".join(SETTINGS),
           min_endings=VIBE_MIN_ENDINGS)
    job = _agent(project, WRITER, WRITER_TRIES, lambda j: _ideas_end(project, j))
    _set(s, "ideas", "running", job=job.id)
    s["message"] = "WRITER đang nghĩ 5 ý tưởng chế vibe"


def _story_block(project: str) -> str:
    st = read_story(project_dir(project))
    if st.get("form") == VIBE_FORM and st.get("ending") not in ENDINGS:
        return (f"Story form: {VIBE_FORM} — {FORMS[VIBE_FORM]} (fixed; already in story.json)\n"
                "Ending types (key: description):\n" + "\n".join(f"- {k}: {v}" for k, v in ENDINGS.items()) +
                "\nChoose the ONE ending that fits best (hai_huoc or dao_luat usually suit a parody) and add it to "
                "story.json as \"ending\", keeping its other keys.")
    if st.get("form") in FORMS and st.get("ending") in ENDINGS:
        return (f"Story form: {st['form']} — {FORMS[st['form']]}\n"
                f"Ending type: {st['ending']} — {ENDINGS[st['ending']]}\n"
                "(Already saved in story.json; do not change it.)")
    return (_forms_block(project) + "\nChoose the ONE form and ONE ending that fit this idea best (prefer ones not "
            "recently used) and write them to story.json, keeping any other keys in it: "
            "{\"form\": \"<form key>\", \"ending\": \"<ending key>\"}.")


def _run_script(project: str, s: dict) -> None:
    sec = s["input"]["seconds"]
    fb = s.pop("feedback", "")
    _brief(project, "writer_script.md", idea=s["idea"], mood=s["input"]["mood"], seconds=sec,
           words=round(sec * scripttext.WORDS_PER_SEC), checker=CHECKER,
           lines=f"{round(sec * scripttext.WORDS_PER_SEC / 14)}–{round(sec * scripttext.WORDS_PER_SEC / 8)}", story_block=_story_block(project),
           note_block=_note_block(s["input"].get("note", "")) + _vibe_block(s) + _extra_block(project, WRITER),
           endlines="\n".join(f"- {l}" for l in recent_endlines(project)) or "- (none yet)",
           openlines="\n".join(f"- {l}" for l in recent_openlines(project)) or "- (none yet)",
           feedback=f"## Feedback on the previous draft (fix this)\n{fb}\n\n" if fb else "")
    job = _agent(project, WRITER, WRITER_TRIES, lambda j: _script_end(project, j))
    _set(s, "script", "running", job=job.id)
    s["message"] = "WRITER đang viết kịch bản"


SPEAKER_COLORS = ("#FFE066", "#74C0FC", "#FFA8A8", "#8CE99A", "#D0BFFF", "#FFC078")
SPEAKER_PITCHES = (0.0, -1.8, 1.8, 3.5, -2.8, 2.8)


def write_voices(project: str, default_voice: str) -> dict:
    """Ghi voices.json cho project đối thoại: gán giọng VieNeu, pitch (semitones) và màu phụ đề cho từng nhân vật."""
    d = project_dir(project)
    speakers: dict[str, dict] = {
        "ke": {"name": "", "voice": default_voice, "pitch": 0.0, "color": "#FFFFFF"},
    }
    x = series_of(project)
    idx = 0
    if x:
        for c in x[0]["cast"]:
            key = c["key"].lower()
            speakers[key] = {
                "name": c.get("name", key.upper()),
                "voice": c.get("voice") or default_voice,
                "pitch": float(c.get("pitch", SPEAKER_PITCHES[(idx + 1) % len(SPEAKER_PITCHES)])),
                "color": c.get("color") or SPEAKER_COLORS[idx % len(SPEAKER_COLORS)],
            }
            idx += 1
    script_file = d / "script.txt"
    if script_file.is_file():
        for spk, _ in scripttext.parse_dialogue(script_file.read_text(encoding="utf-8", errors="replace")):
            if spk and spk not in speakers:
                speakers[spk] = {
                    "name": spk.replace("_", " ").title(),
                    "voice": default_voice,
                    "pitch": SPEAKER_PITCHES[(idx + 1) % len(SPEAKER_PITCHES)],
                    "color": SPEAKER_COLORS[idx % len(SPEAKER_COLORS)],
                }
                idx += 1
    data = {"default": default_voice, "speakers": speakers}
    _write_text(d / "voices.json", json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return data


def _run_tts(project: str, s: dict) -> None:
    voice = s.get("voice") or DEFAULT_VOICE
    d = project_dir(project)
    if is_dialogue(project) or ((d / "script.txt").is_file()
                                and scripttext.has_speakers((d / "script.txt").read_text(encoding="utf-8", errors="replace"))):
        write_voices(project, voice)
    job = tts.start(project, voice, VOICES.get(voice, VOICES[DEFAULT_VOICE]), on_end=lambda j: _tts_end(project, j))
    _write_story(project, voice=voice)
    _set(s, "tts", "running", job=job.id)
    s["message"] = f"Đang tạo giọng VieNeu ({voice})"


# ---------- bối cảnh mới (chế độ Phim): agent SETS -> user duyệt ảnh -> nướng ----------

def is_film(project: str) -> bool:
    return engine(project_dir(project)) == "three" and renderer(project_dir(project)) == "film"


def _run_sets(project: str, s: dict) -> None:
    d = project_dir(project)
    if not (d / "script.txt").is_file():
        raise ProjectError("Thiếu script.txt")
    out = d / "agents" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEMPLATES / "film_canh" / "canh_mau.py", out / "canh_mau.py")
    shutil.copyfile(film_sets.ROOT / "sets" / "ngo_pho_sang_som" / "canh.py", out / "canh_mau_ngoai.py")
    for f in sorted((film_sets.ROOT / "mau").glob("*.jpg")):
        shutil.copyfile(f, out / f.name)
    film_kho.anh_danh_muc(out / "kho_do.jpg")
    _write_text(d / "agents" / "SETS_API.md", film_sets.api_text() + "\n")
    (d / "sets").mkdir(exist_ok=True)
    lib = []
    for n, c in film_sets.ready().items():
        mine = " (built earlier for THIS video: may be edited in sets/%s/)" % n if film_sets.owner(n) == project else ""
        lib.append(f"- `{n}`{mine}: {c['title']}. {c['about']} Spots: " + "; ".join(f"{k} ({v['note']})" for k, v in c["spots"].items()))
    fb = s.get("sets_feedback") or ""
    wide = is_long(project)
    _brief(project, "sets_film.md", name=SETS, max_new=film_sets.MAX_NEW, library="\n".join(lib) or "(empty)",
           python=sys.executable.replace("\\", "/"), tool=Path(film_sets.__file__).resolve().as_posix(),
           wide_flag=" --ngang" if wide else "", aspect="horizontal 16:9" if wide else "vertical 9:16",
           framing=("Fill the whole width of the back wall and give the side walls something to look at." if wide else
                    "The frame is narrow and tall: every 1.5 m of wall must be a complete picture (something low, something at eye "
                    "level, something high on the wall)."),
           feedback_block="" if not fb else
           "\n## This is a REVISION\nsets.json and sets/ already exist from the previous round. Keep what is good, change only what is "
           "asked here, then do the look-fix rounds and the final full preview again:\n" + fb + "\n")
    job = _agent(project, SETS, SETS_TRIES, lambda j: _sets_end(project, j),
                 read=(film_sets.ROOT, Path(film_sets.__file__).resolve()))
    _set(s, "sets", "running", job=job.id)
    s["message"] = "Agent đang sửa bối cảnh theo góp ý" if fb else "Agent đang chọn bối cảnh cho kịch bản và dựng phòng còn thiếu"


def _sets_end(project: str, job: Job) -> None:
    with _LOCK:
        if s := _current(project, "sets", job):
            _accept_sets(project, s)


def _sets_sig(project: str) -> dict:
    """Dấu vân tay mã của các bối cảnh trong project: biết agent có sửa thật theo góp ý hay không."""
    root = project_dir(project) / "sets"
    return {c.parent.name: film_sets.source_hash(c.parent) for c in sorted(root.glob("*/canh.py"))}


def _sets_check(project: str, s: dict) -> tuple[dict, list[str]]:
    """Kiểm bối cảnh; có góp ý của user mà mã y nguyên thì chưa xong (agent hay viết kế hoạch rồi dừng)."""
    plan, probs = film_sets.plan(project_dir(project), project=project)
    if s.get("sets_before") and s["sets_before"] == _sets_sig(project):
        probs = ["the user's request above is NOT done: no canh.py was changed in your last run. Make the edits in canh.py now, "
                 "in this run; a description or a plan of the edits does not count", *probs]
    return plan, probs


def _accept_sets(project: str, s: dict) -> bool:
    plan, probs = _sets_check(project, s)
    if probs:
        if s.get("sets_tries", 0) < SETS_RELAUNCH:
            s["sets_tries"] = s.get("sets_tries", 0) + 1
            s["sets_feedback"] = ((s.get("sets_feedback") or "") + "\nThe automatic check after your last run still reports:\n"
                                  + "\n".join("- " + p for p in probs)).strip()
            _advance(project, s, "sets")
            return False
        _set(s, "sets", "failed", error="; ".join(probs[:6]))
        s["message"] = "Bối cảnh chưa đạt: " + "; ".join(probs[:3]) + ". Bấm Chạy lại để agent sửa tiếp, hoặc Bỏ qua để dùng bối cảnh có sẵn"
        _save(project, s)
        return False
    _set(s, "sets", "ok")
    for k in ("sets_feedback", "sets_tries", "sets_before", "sets_note"):
        s.pop(k, None)
    if not plan["todo"]:
        for n in ("approve_sets", "bake"):
            _set(s, n, "skipped")
        _advance(project, s, "direct")
        return True
    _set(s, "approve_sets", "waiting")
    s["message"] = f"Xem ảnh {len(plan['todo'])} bối cảnh mới rồi bấm Duyệt để nướng (~6 phút mỗi bối cảnh), hoặc ghi chỗ cần sửa"
    _save(project, s)
    _auto_gate(project, s)
    return True


def _do_approve_sets(project: str, s: dict) -> None:
    plan, probs = film_sets.plan(project_dir(project), project=project)
    if probs:
        raise ProjectError("Bối cảnh chưa hợp lệ: " + "; ".join(probs[:4]))
    _set(s, "approve_sets", "ok")
    s["bake_sets"] = plan["todo"]
    _launch(project, s, "bake")


def approve_sets(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        _do_approve_sets(project, _require(_reconcile(project, s) if s else None, "approve_sets", ("waiting",)))
    return view(project)


def revise_sets(project: str, note: str) -> dict:
    """Ở cổng duyệt bối cảnh: giao agent sửa theo góp ý của user rồi quay lại cổng."""
    note = _clean(note, MAX_NOTE, "Góp ý")
    if not note:
        raise ProjectError("Ghi chỗ cần sửa trước khi giao lại agent")
    with _LOCK:
        s = _load(project)
        s = _require(_reconcile(project, s) if s else None, "approve_sets", ("waiting",))
        s["sets_note"] = "The user looked at the pictures and asks (Vietnamese): " + note
        s["sets_feedback"] = s["sets_note"]
        s["sets_before"] = _sets_sig(project)
        s.pop("sets_tries", None)
        prog = project_dir(project) / "agents" / f"progress_{SETS}.md"
        if prog.is_file():  # agent đọc thấy "Xong" của vòng trước thì hay dừng luôn
            with open(prog, "a", encoding="utf-8") as f:
                f.write("\n- NEW ROUND: the user asked for changes (see REVISION in the brief); everything above is about the old version.\n")
        _reset_from(s, "sets")
        _launch(project, s, "sets")
    return view(project)


def _run_bake(project: str, s: dict) -> None:
    d = project_dir(project)
    names = s.get("bake_sets") or []
    if not names:
        raise ProjectError("Không có bối cảnh nào chờ nướng")
    jobs._check_blender_free()  # đang bận thì báo ngay, chưa đụng tới kho bối cảnh
    for n in names:
        try:
            film_sets.install(d / "sets" / n, project)
        except ValueError as e:
            raise ProjectError(str(e)) from None
    todo = [n for n in names if film_sets.missing(n)]
    job = jobs.start_bake(project, todo or names, on_end=_on(project, "bake", _bake_end))
    _set(s, "bake", "running", job=job.id)
    s["message"] = f"Đang nướng bối cảnh {', '.join(todo or names)} (~6 phút mỗi bối cảnh)"


def _bake_end(project: str, s: dict, job: Job) -> None:
    if lack := [n for n in s.get("bake_sets") or [] if film_sets.missing(n)]:
        _set(s, "bake", "failed", error="Nướng chưa đủ dữ liệu: " + ", ".join(lack))
        s["message"] = "Nướng bối cảnh chưa xong; bấm Chạy lại"
        _save(project, s)
        return
    _set(s, "bake", "ok")
    _advance(project, s, "direct")


def _sets_block(project: str) -> str:
    """Bối cảnh đã chốt cho từng địa điểm, đưa vào brief DIRECTOR; rỗng nếu bước này bị bỏ qua / không phải Phim."""
    plan, _ = film_sets.plan(project_dir(project), project=project)
    ok = film_sets.ready()
    if not plan["places"] or not any(x["set"] in ok for x in plan["places"]):
        return ""
    return "- Sets already chosen for this video (the set designer picked or built them for this script; use exactly these):\n" + "".join(
        f"  - {_one(x['place'], 120)} (sentences {_one(x['sentences'], 60) or '?'}): "
        + (f"`<FilmSet name=\"{x['set']}\" …>`" if x["set"] in ok else "no baked set, build from blocks") + "\n" for x in plan["places"])


# ---------- DIRECTOR ----------

def _samples(project: str) -> None:
    """Chép mẫu định dạng (shotlist, brief, 2 file shot) từ project mẫu vào agents/samples/ (chỉ đọc project mẫu)."""
    src = ROBO_ROOT / scaffold.TEMPLATE
    out = project_dir(project) / "agents" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    for rel in ("shotlist.md", "agents/brief_common.md", "agents/brief_A.md"):
        if (src / rel).is_file():
            shutil.copyfile(src / rel, out / Path(rel).name)
    sh = shots(src) if (src / "shots").is_dir() else []
    for x in dict.fromkeys(sh[:1] + sh[len(sh) // 2:len(sh) // 2 + 1]):
        shutil.copyfile(src / "shots" / f"{x}.py", out / f"shot_{x}.py")


THREE_SAMPLES = TEMPLATES / "three"


def _samples_three(project: str) -> None:
    """Mẫu định dạng cho engine three.js (shotlist, brief, cast.tsx, vài file shot .tsx) vào agents/samples/."""
    out = project_dir(project) / "agents" / "samples"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(THREE_SAMPLES.glob("*")):
        if f.is_file():
            shutil.copyfile(f, out / f.name)
    if renderer(project_dir(project)) == "cine":  # shot mẫu đã duyệt của chế độ Điện ảnh: agents/samples/cine_sNN….tsx
        for f in sorted((THREE_SAMPLES / "cine_sample").glob("*.tsx")):
            shutil.copyfile(f, out / f"cine_{f.name}")
    if renderer(project_dir(project)) == "film":  # shot mẫu của chế độ Phim: agents/samples/film_sNN….tsx
        for f in sorted((THREE_SAMPLES / "film_sample").glob("*.tsx")):
            shutil.copyfile(f, out / f"film_{f.name}")


FILM_BLOCK = (
    "## Film mode (renderer \"film\") — these rules OVERRIDE the Room/DayLights and shot-length rules above\n"
    "- Library: agents/API3D.md, section \"Baked film sets\" first. Example shots: agents/samples/film_s01.tsx (baked "
    "set) and agents/samples/film_s02.tsx (own set built from blocks). Format reference only: do not reuse the story.\n"
    "- Sets: a baked set is `<FilmSet name=\"…\" keyAt={[x, y, z]} />`: a whole room with real textures, sun, bounced "
    "light, sun beams, dust and steam. It looks far better than anything built from blocks, so stage every scene that can "
    "plausibly happen there in a baked set, and write in the sets section of shotlist.md which one each place uses. Its "
    "furniture cannot be moved, recoloured or removed, except the items listed under \"Furniture that can MOVE\" of that set.\n"
    "- Moving furniture: when the story spins or pushes a listed item, write it in the row as one shared angle: "
    "`deg = keys(t, …)`, `<FilmSet … move={{ ghe: { rotz: deg } }} />` and `rotz={deg}` for whoever sits in it, and repeat "
    "the angle that is in force in EVERY later row (cuts do not reset the story). If the script moves something that is not listed, "
    "stage it without showing the move.\n"
    "- Haircut cape: `acc={{ barberCape: { on, color } }}` on the seated actor (simulated cloth). Never design capes, robes or blankets "
    "from cones or boxes in cast.tsx. While it is worn the arms and body rest under the cloth: give that person head and face acting only.\n"
    "- Never put DayLights, NightLights, Room, floors or walls in a shot that has a FilmSet. Exactly one FilmSet per shot, "
    "with keyAt = chest/face of the main character of that shot.\n"
    "- Places with no baked set: build them from the plain blocks (Room, Yard, …) with DayLights as usual, plus one "
    "`<FilmArea>` as a soft key light. They render softly lit but simpler: keep them to the shots that need them.\n"
    "- Cast: plain `<Actor>` in three/cast.tsx (no CineActor, no gpu.tsx blocks). Only when the story calls for a character listed under "
    "\"Custom characters\" in agents/API3D.md, wrap `<NhanVat id=\"…\" …>` in cast.tsx instead and pass `t`.\n"
    "- Looks: the engine itself turns every Actor into woven clothes, matte warm skin and strand hair, and softens the colours. Write normal "
    "clear `look` colours with a good difference between the characters; do not pre-mute them and do not model clothes, hair or faces in cast.tsx. "
    "Extra worn items: `acc` first; one you build yourself (scarf, apron) goes in the Actor's `body` / `hip` prop and becomes cloth by itself.\n"
    "- Staging: put people with `filmSpot(set, spot)` or on the free floor area listed for the set, never inside a listed "
    "solid. Keep the camera inside the camera bounds listed for the set, for its whole move: outside there is only the "
    "back of a wall.\n"
    "- Camera: the engine has real depth of field and motion blur. Prefer lenses 28–50 mm and one slow move per shot.\n"
    "- Fill the frame. In a tall frame a whole standing person leaves half of the picture to bare floor and ceiling, which looks empty. "
    "In a baked set write every normal row as `filmCam(\"<set>\", [{ at, h, sit, rotz }, …], { from })` (API3D.md): it searches the room for "
    "the camera that sees every face with the least bare floor and ceiling. Plan positions for it: people 1.5–2.2 apart and one a little behind the "
    "other, not spread across the room; cut at thigh or chest instead of showing shoes; tell a scene with singles and pairs, not with repeated "
    "group shots from far away. An orbit or other special move starts from the numbers filmCam would give, so it is as close. The automatic check "
    "rejects a shot whose frame is more than half bare floor + ceiling. One shot that shows off the room may be `wide: true` (long videos: one in eight); never the "
    "first shot.\n"
    "- Every shot shows a face. Someone who enters walks toward the camera or across the frame, not away from it, above all in the first shot; a chair or "
    "desk that faces a wall is shot from the side or through a mirror. Give filmCam the same rotz as the actor. A shot of only backs is rejected.\n"
    "- Mirrors: a set with \"Mirrors\" in API3D.md reflects the room and the people for real. When someone looks into one, use it: the camera behind their "
    "shoulder, the face in the glass (`filmMirror`), only that one person as the subject. Write in the row what the mirror shows.\n"
    "- Shot length: 2.5–5 s; fewer, richer shots.\n"
    "- In agents/brief_common.md tell scene agents to read agents/SKILLS.md and to clear every ROBO_CHECK / \"! bố cục\" "
    "line, including \"camera nằm trong tường\".\n\n")


def _cine_block(project: str) -> str:
    """Đoạn dặn DIRECTOR cho chế độ "three.js Điện ảnh" (cine) và "three.js Phim" (film); rỗng với renderer khác."""
    if renderer(project_dir(project)) == "film":
        return FILM_BLOCK.rstrip("\n") + "\n" + _sets_block(project) + "\n"
    if renderer(project_dir(project)) != "cine":
        return ""
    return (
        "## Cinematic mode (renderer \"cine\") — these rules OVERRIDE the plain-Actor/Room rules above\n"
        "- Library: PART 1 of agents/API3D.md (lib/cine). Approved example shots: agents/samples/cine_s01.tsx and "
        "agents/samples/cine_s02_roblox.tsx (format and quality reference; do not reuse their story).\n"
        "- Cast: three/cast.tsx wraps `<CineActor style=\"roblox\" …>` from \"@robo3d\" for EVERY character (same props "
        "as <Actor>: look, scale, acc, name before {...p}). Never the plain <Actor>.\n"
        "- Sets: use a ready Cine set (CineLivingRoom with `hour` morning/afternoon/night; any other Cine* set listed "
        "in API3D.md). Place people and props on the layout constants (CINE_LIVING.seats.L/R, .table, .window, "
        "CINE_TEA). The set carries its own light: no DayLights/NightLights. Outdoors: SkyDome + SunLight at "
        "CINE_SUN[hour] + Grass/LeafyTree.\n"
        "- Effects (all sway with the shared WIND): Curtain, LightShafts, Dust, CineSteam, WaterSurface, Clutter. "
        "Name them in the shotlist rows where they add mood; do not stack many in one shot.\n"
        "- Camera: write each row's camera as a cine/camera.ts helper call (establishing, dollyIn, dollyOut, "
        "pushInFace, overShoulder, twoShot, truck, orbitAround, crane, dollyZoom, whipPan…) with its numbers, or a "
        "Cam path like the samples. One move per shot.\n"
        "- Framing: every row with 2–4 people uses frameGroup([A, B, …], {h, fill}) (it picks the camera side so nobody "
        "blocks anybody and fits the whole group, eyes on the upper third); indoors wrap it in safeCam(cam, {ceil, "
        "bounds}) so the camera stays inside the room. Plan positions so people stand side by side across the frame, "
        "not one behind another on the camera axis. Test renders print \"! bố cục sNN …\" lines (head cut, person "
        "hidden, people overlapping on screen, subject too small, at the edge) with the fix; scene agents must clear "
        "them.\n"
        "- Shot length: 2.5–5 s (a cinematic cut breathes longer than the 1.5–3 s rule above); fewer, richer shots. "
        "Hook and punchline still get a special move (pushInFace / orbitAround / dollyZoom).\n"
        "- In agents/brief_common.md tell scene agents: priority (1) existing components, (2) compose existing "
        "components and style helpers, (3) only if unavoidable a small custom TSL material via style.ts helpers, "
        "noted as \"hiệu ứng mới: …\" in their progress file. No three.js skill loading in this mode.\n\n")


def kit_catalogue(d: Path) -> str:
    """Danh mục hàm/hằng của shots/kit_*.py (chữ ký + dòng đầu docstring) để DIRECTOR khỏi phải đọc/grep từng kit."""
    out = ["# shots/kit_*.py + cam.py catalogue (auto-extracted; `from shots.kit_x import name`, `import cam`). Private helpers (_x) omitted.",
           "Use these names as-is; read a kit file only if you need the exact geometry of one helper.", ""]
    files = sorted((d / "shots").glob("kit_*.py")) + [f for f in [d / "cam.py"] if f.is_file()]
    for f in files:
        rel = f.relative_to(d).as_posix()
        try:
            tree = ast.parse(f.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as e:
            out += [f"## {rel}", f"(không đọc được: {e})", ""]
            continue
        out.append(f"## {rel}" + (" (`import cam` inside build())" if rel == "cam.py" else ""))
        if doc := ast.get_docstring(tree):
            out.append(_one(doc, 400))
        consts = [n.id for x in tree.body if isinstance(x, ast.Assign) for n in x.targets
                  if isinstance(n, ast.Name) and n.id.isupper() and not n.id.startswith("_")]
        if consts:
            out.append("Constants/materials: " + ", ".join(dict.fromkeys(consts)))
        for x in tree.body:
            if isinstance(x, (ast.FunctionDef, ast.ClassDef)) and not x.name.startswith("_"):
                sig = f"class {x.name}" if isinstance(x, ast.ClassDef) else f"def {x.name}({ast.unparse(x.args)})"
                doc = ast.get_docstring(x)
                out.append(f"- `{sig}`" + (f" — {_one(doc, 200)}" if doc else ""))
        out.append("")
    return "\n".join(out)


def _one(s: str, n: int) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1] + "…"


def write_kits(project: str) -> None:
    d = project_dir(project)
    _write_text(d / "agents" / "KITS.md", kit_catalogue(d))


def _scene_briefs(project: str) -> list[Path]:
    ad = project_dir(project) / "agents"
    return [b for b in sorted(ad.glob("brief_*.md"))
            if agents.NAME_RE.fullmatch(b.stem[6:]) and b.stem[6:] not in RESERVED]


def _run_direct(project: str, s: dict) -> None:
    d = project_dir(project)
    for f in ("script.txt", "words.json", "vieneu/starts.json"):
        if not (d / f).is_file():
            raise ProjectError(f"Thiếu {f} (chạy lại bước tạo giọng)")
    dur = duration(d)
    if not dur:
        raise ProjectError("Không đọc được DUR trong build2.py")
    for b in _scene_briefs(project):  # brief cũ của lần DIRECTOR trước
        b.unlink()
    three = engine(d) == "three"
    if three:
        _samples_three(project)
        (d / "three").mkdir(exist_ok=True)
        rend = renderer(d)
        _write_text(d / "agents" / "API3D.md", three_api.catalogue(renderer=rend) + "\n")
        # hướng dẫn dùng skill three.js: run_agent.sh đưa vào system prompt của DIRECTOR và mọi agent cảnh
        shutil.copyfile(TEMPLATES / f"skills_three_{rend}.md", d / "agents" / "SKILLS.md")
    else:
        _samples(project)
        write_kits(project)
    if is_long(project):
        make_wide(project)
    do_dang = ""
    if three and (d / "three" / "cast.tsx").is_file() and not (d / "shotlist.md").exists():  # lần trước bị dừng giữa chừng: làm tiếp
        do_dang = ("\n## An earlier run was stopped half way\nthree/cast.tsx is already written by it (see agents/progress_DIRECTOR.md). Read it, keep it, "
                   "fix only what is wrong, and go on with shotlist.md, agents/brief_common.md and the scene briefs.\n")
    w, h = (1280, 720) if is_long(project) else (720, 1280)
    _brief(project, "director_three.md" if three else "director.md", name=DIRECTOR, seconds=f"{dur:g}",
           n_shots=n_shots(project, dur), blender=str(jobs.BLENDER).replace("\\", "/"),
           node=str(jobs.NODE).replace("\\", "/"), render=str(jobs.THREE_RENDER).replace("\\", "/"),
           frame=f"{w}x{h}", aspect="horizontal 16:9" if is_long(project) else "vertical 9:16",
           safe=("the upper 55% of the frame (captions sit at 60–72% height)" if not is_long(project) else
                 "the upper 70% of the frame (captions sit near 78–90% height)"),
           cine_block=_cine_block(project) if three else "",
           vibe_block=_vibe_note(project, s, DIRECTOR) + _extra_block(project, DIRECTOR) + do_dang)
    job = _agent(project, DIRECTOR, DIRECTOR_TRIES, lambda j: _direct_end(project, j))
    _set(s, "direct", "running", job=job.id)
    s["steps"]["direct"]["invalid"] = False
    s["message"] = "DIRECTOR đang viết shotlist và chia việc cho agent cảnh"


def direction_problems(project: str) -> tuple[list[str], dict[str, list[str]]]:
    """Kiểm shotlist.md + brief agent cảnh. Trả (lỗi, {agent: [sNN…]} theo thứ tự shot)."""
    d = project_dir(project)
    try:
        text = (d / "shotlist.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ["Thiếu shotlist.md"], {}
    probs = []
    nums = [int(n) for n in ROW_RE.findall(text)]
    if not nums:
        probs.append("shotlist.md không có bảng shot (dòng dạng | 1 | …)")
    elif nums != list(range(1, len(nums) + 1)):
        probs.append("Số thứ tự shot trong shotlist.md phải liên tục 1, 2, 3, …")
    elif len(nums) > 99:
        probs.append("Quá 99 shot")
    want = [f"s{n:02d}" for n in nums if n <= 99]
    if not (d / "agents" / "brief_common.md").is_file():
        probs.append("Thiếu agents/brief_common.md")
    three = engine(d) == "three"
    rx, pat = (SHOT_FILE_THREE_RE, "three/sNN.tsx") if three else (SHOT_FILE_RE, "shots/sNN.py")
    if three and not (d / "three" / "cast.tsx").is_file():
        probs.append("Thiếu three/cast.tsx (DIRECTOR phải viết dàn diễn viên dùng chung)")
    owner: dict[str, str] = {}
    plan: dict[str, list[str]] = {}
    for b in _scene_briefs(project):
        name = b.stem[6:]
        files = agents.brief_files(agents._title(b))
        if not files:
            probs.append(f"brief_{name}.md: tiêu đề thiếu '(create ONLY these {pat} files)' hoặc danh sách shot")
            continue
        if bad := [f for f in files if not rx.fullmatch(f)]:
            probs.append(f"brief_{name}.md: file không phải shot: {', '.join(bad)}")
        sh = [m.group(1) for f in files if (m := rx.fullmatch(f))]
        if len(sh) > MAX_SHOTS_PER_AGENT:
            probs.append(f"brief_{name}.md: {len(sh)} shot (tối đa {MAX_SHOTS_PER_AGENT})")
        for x in sh:
            if x in owner:
                probs.append(f"{x} nằm trong cả brief_{owner[x]}.md và brief_{name}.md")
            else:
                owner[x] = name
        if sh:
            plan[name] = sh
    if not plan:
        probs.append("Không có brief agent cảnh nào (agents/brief_A.md …)")
    if missing := [x for x in want if x not in owner]:
        probs.append(f"Shot chưa giao cho agent nào: {', '.join(missing)}")
    if extra := sorted(set(owner) - set(want)):
        probs.append(f"Brief giao shot không có trong shotlist.md: {', '.join(extra)}")
    plan = dict(sorted(plan.items(), key=lambda kv: min(kv[1])))
    return probs, plan


def _restamp_script(project: str) -> None:
    """DIRECTOR ghi shotlist.md làm duyệt kịch bản (theo dõi cả shotlist) hiện "đã đổi"; kịch bản không đổi thì
    ghi lại mốc duyệt (user đã cho phép chạy tự động sau khi duyệt)."""
    appr = studio.state(project)["approvals"]["script"]
    if appr and "script.txt" not in appr["changed"]:
        studio.approve(project, "script", True)


def _accept_direction(project: str, s: dict) -> bool:
    probs, plan = direction_problems(project)
    if probs:
        _set(s, "direct", "failed", error="; ".join(probs[:8]) + (" …" if len(probs) > 8 else ""))
        s["steps"]["direct"]["invalid"] = True
        s["message"] = (f"Shotlist/brief chưa hợp lệ ({len(probs)} lỗi). Sửa tay ở tab Kịch bản/Agent rồi bấm "
                        "Chạy lại (hợp lệ thì đi tiếp, không chạy lại DIRECTOR), hoặc xoá shotlist.md để DIRECTOR viết lại")
        _save(project, s)
        return False
    _set(s, "direct", "ok")
    _restamp_script(project)
    s["scenes"] = {"order": list(plan), "wait": "", "cancel": False,
                   "agents": {n: {"shots": sh, "status": "pending", "job": None, "error": None,
                                  "started": None, "ended": None} for n, sh in plan.items()}}
    _advance(project, s, "scenes")
    return True


def _direct_end(project: str, job: Job) -> None:
    with _LOCK:
        if s := _current(project, "direct", job):
            _accept_direction(project, s)


# ---------- agent cảnh: hàng đợi tối đa agents.MAX_AGENTS ----------

_TIMERS: dict[str, threading.Timer] = {}


def _wake_later(project: str) -> None:
    t = _TIMERS.get(project)
    if t and t.is_alive():
        return
    t = threading.Timer(WAIT_RETRY, _tick, (project,))
    t.daemon = True
    _TIMERS[project] = t
    t.start()


def _tick(project: str) -> None:
    if _TIMERS.get(project) is threading.current_thread():
        _TIMERS.pop(project)  # cho phép _wake_later hẹn lượt mới ngay trong lượt này
    with _LOCK:
        s = _load(project)
        if not s or s["status"] != "running":
            return
        if s["step"] == "scenes" and s["steps"]["scenes"]["status"] == "running":
            _fill(project, s)
            _save(project, s)
        elif s["steps"][s["step"]].get("wait"):  # bước agent đang chờ chỗ trống: thử chạy lại
            try:
                _launch(project, s, s["step"])
            except (Busy, ProjectError, OSError):
                return
            _auto_gate(project, s)


def _run_scenes(project: str, s: dict) -> None:
    sc = s.get("scenes")
    if not sc or not sc.get("agents"):
        raise ProjectError("Chưa có kế hoạch agent cảnh (chạy lại DIRECTOR)")
    d = project_dir(project)
    for a in sc["agents"].values():
        if a["status"] == "ok":
            continue
        if all(shot_file(d, x).is_file() for x in a["shots"]) and not a.get("qc_fix"):
            # đã có đủ file shot (agent lỗi sau khi ghi xong, hoặc user chạy tay ở tab Agent): không chạy đè
            a.update(status="ok", job=None, error=None, relaunch=0,
                     note="Đã có đủ file shot → coi như xong (không chạy lại)")
            continue
        a.update(status="pending", job=None, error=None, started=None, ended=None, relaunch=0, proxy_relaunch=0,
                 note=a.get("note") if a.get("qc_fix") else None)
    sc["cancel"] = False
    _set(s, "scenes", "running")
    _fill(project, s)


def _fill(project: str, s: dict) -> None:
    """Chạy các agent đang chờ khi còn chỗ. Một agent lỗi không chặn các agent khác (shot của chúng độc lập);
    chỉ dừng xếp lượt khi đang hủy."""
    sc = s["scenes"]
    sc["wait"] = ""
    stop = bool(sc.get("cancel"))
    for name in sc["order"]:
        a = sc["agents"][name]
        if stop or a["status"] != "pending":
            continue
        try:
            job = _agent(project, name, SCENE_TRIES, lambda j, n=name: _scene_end(project, n, j))
        except Busy as e:
            sc["wait"] = str(e)
            break
        except (ProjectError, OSError) as e:
            a.update(status="failed", error=str(e), ended=time.time())
            continue
        a.update(status="running", job=job.id, error=None, started=time.time(), ended=None)
    _scenes_status(project, s)


def _scenes_status(project: str, s: dict) -> None:
    sc = s["scenes"]
    items = list(sc["agents"].values())
    n = len(items)
    count = {k: sum(a["status"] == k for a in items) for k in ("ok", "running", "pending", "failed", "cancelled")}
    if count["running"]:
        s["message"] = (f"Agent cảnh: {count['ok']}/{n} xong, {count['running']} đang chạy, {count['pending']} chờ"
                        + (f", {count['failed']} lỗi (chạy lại sau khi các agent khác xong)" if count["failed"] else "")
                        + (f" ({sc['wait']})" if sc.get("wait") and count["pending"] else ""))
        return
    if count["ok"] == n:
        _set(s, "scenes", "ok")
        s["message"] = f"{n} agent cảnh đã xong"
        _advance(project, s, "test")
        return
    if count["pending"] and not sc.get("cancel"):
        # còn agent chờ nhưng không có agent nào của project này chạy: chỗ bị project khác chiếm
        s["message"] = (f"Agent cảnh: {count['ok']}/{n} xong" + (f", {count['failed']} lỗi" if count["failed"] else "")
                        + f", đang chờ chỗ trống ({sc.get('wait') or 'đang xếp lượt'})")
        _wake_later(project)
        return
    if count["failed"]:
        errs = [f"{name}: {a['error']}" for name, a in sc["agents"].items() if a["status"] == "failed"]
        _set(s, "scenes", "failed", error="; ".join(errs)[:1500])
        s["message"] = (f"{count['failed']} agent cảnh lỗi. Xem log ở tab Agent; Chạy lại sẽ chạy lại các agent "
                        "chưa xong (agent đã xong giữ nguyên)")
        return
    if count["cancelled"] or sc.get("cancel"):
        _set(s, "scenes", "cancelled", error="Đã hủy")
        s["message"] = "Đã hủy các agent cảnh; Chạy lại sẽ chạy tiếp các agent chưa xong"
        return
    # còn agent chờ nhưng không có agent nào của project này chạy: chỗ bị project khác chiếm
    s["message"] = f"Agent cảnh: {count['ok']}/{n} xong, đang chờ chỗ trống ({sc.get('wait') or 'đang xếp lượt'})"
    _wake_later(project)


def _scene_end(project: str, name: str, job: Job) -> None:
    with _LOCK:
        s = _load(project)
        if not s or s["step"] != "scenes" or s["steps"]["scenes"]["status"] != "running":
            return
        a = s.get("scenes", {}).get("agents", {}).get(name)
        if not a or a["job"] != job.id or a["status"] != "running":
            return
        d = project_dir(project)
        if job.status == "cancelled":
            a.update(status="cancelled", error="Đã hủy")
        elif a.get("qc_fix") and all(shot_file(d, x).is_file() for x in a["shots"]):
            # vòng sửa QC: shot đã có từ trước; agent lỗi giữa chừng thì giữ bản hiện tại (QC lần sau sẽ báo lại)
            a.pop("qc_fix", None)
            _clear_qc_notes(d, [name])
            a.update(status="ok", error=None, note=(a.get("note") or "") + (
                "" if job.status == "done" else f" · agent sửa QC không xong ({job.message}); giữ bản hiện tại"))
        elif job.status != "done":
            res = agents._result(d / "agents", name) or {}
            n = a.get("proxy_relaunch", 0)
            if (res.get("problem") or {}).get("code") == "orphaned" and n < SCENE_PROXY_RELAUNCH and not sc_cancelled(s):
                a.update(status="pending", job=None, error=None, proxy_relaunch=n + 1,
                         note=f"Proxy báo 400 orphaned tool_result ở cả {SCENE_TRIES} lần thử → tự chạy lại phiên mới "
                              f"({n + 1}/{SCENE_PROXY_RELAUNCH})")
                _fill(project, s)
                _save(project, s)
                return
            if job.params.get("agy_out") and not a.get("agy_relaunch") and not sc_cancelled(s):
                a.update(status="pending", job=None, error=None, agy_relaunch=1,
                         note="agy hết hạn mức giữa chừng → tự chạy tiếp phần dở qua cliproxy")
                _fill(project, s)
                _save(project, s)
                return
            a.update(status="failed", error=job.message + (f" (đã tự chạy lại {n} lần vì lỗi proxy)" if n else ""))
        elif missing := [x for x in a["shots"] if not shot_file(d, x).is_file()]:
            n = a.get("relaunch", 0)
            if n < SCENE_RELAUNCH and not sc_cancelled(s):
                a.update(status="pending", job=None, error=None, relaunch=n + 1,
                         note=f"Lần trước agent dừng khi còn thiếu {', '.join(missing)} → tự chạy lại ({n + 1}/{SCENE_RELAUNCH})")
                _fill(project, s)
                _save(project, s)
                return
            a.update(status="failed", error=f"Agent xong nhưng thiếu {', '.join(missing)}"
                     + (f" (đã tự chạy lại {n} lần)" if n else ""))
        else:
            a.update(status="ok", error=None)
        a["ended"] = time.time()
        _fill(project, s)
        _save(project, s)


def sc_cancelled(s: dict) -> bool:
    return bool(s.get("scenes", {}).get("cancel"))


def _cancel_scenes(project: str, s: dict) -> None:
    sc = s["scenes"]
    sc["cancel"] = True
    for a in sc["agents"].values():
        if a["status"] != "running":
            continue
        job = jobs.JOBS.get(a["job"] or "")
        if job and job.status == "running":
            jobs.cancel(job.id)  # callback ghi "cancelled"
        else:
            a.update(status="cancelled", error="Đã hủy", ended=time.time())
    _scenes_status(project, s)


# ---------- render test + contact sheet ----------

def _plan_shots(s: dict) -> list[str]:
    return sorted(x for a in (s.get("scenes") or {}).get("agents", {}).values() for x in a["shots"])


def _run_test(project: str, s: dict) -> None:
    job = jobs.start_test(project, _plan_shots(s), TEST_RES, on_end=lambda j: _test_end(project, j))
    _set(s, "test", "running", job=job.id)
    s["message"] = "Đang render test các shot"


def _test_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "test", job)):
            return
        s["test_failed"] = sorted(job.failed)
        s.pop("qc", None)
        if QC_ON and engine(project_dir(project)) == "three":
            try:
                qj = jobs.start_qc(project, on_end=lambda j: _qc_end(project, j))
            except (Busy, ProjectError, OSError) as e:
                s["qc"] = {"error": f"Không chạy được QC: {e}"}
            else:
                # QC là phần cuối của bước test: bước vẫn "running", job đổi sang job QC
                _set(s, "test", "running", job=qj.id)
                s["message"] = ("Đang kiểm chất lượng cả video (QC): xuyên vật/người, cắt đầu, che người đang nói, "
                                "3 giây đầu")
                _save(project, s)
                return
        _set(s, "test", "ok")
        _advance(project, s, "sheet")


def qc_summary(project: str) -> dict:
    """Tóm tắt qc.json cho state: số lỗi + các lỗi nặng theo shot (tối đa QC_MAX_ITEMS mỗi shot)."""
    r = jobs.load_qc(project)
    if not r:
        return {"error": "QC không ra báo cáo (xem log job QC)"}
    heavy: dict[str, list[str]] = {}
    for shot, items in (r.get("shots") or {}).items():
        bad = [it for it in items if isinstance(it, dict) and it.get("serious")]
        if bad:
            heavy[shot] = [_qc_line(it) for it in bad[:QC_MAX_ITEMS]]
    return {"heavy": int(r.get("heavy") or 0), "light": int(r.get("light") or 0), "shots": heavy,
            "failed": list(r.get("failed") or []), "at": time.time()}


def _qc_line(it: dict) -> str:
    t0, t1 = float(it.get("t0") or 0), float(it.get("t1") or 0)
    span = f"t={t0:.2f}" if t0 == t1 else f"t={t0:.2f}–{t1:.2f}"
    return f"{span} [{it.get('kind', '?')}] {str(it.get('msg', ''))[:400]}"


def _qc_end(project: str, job: Job) -> None:
    """QC xong (kể cả lỗi): ghi tóm tắt rồi đi tiếp sang contact sheet. QC hỏng không chặn quy trình."""
    with _LOCK:
        s = _load(project)
        if not s or s["steps"]["test"]["job"] != job.id or s["steps"]["test"]["status"] != "running":
            return
        if job.status == "cancelled":
            _set(s, "test", "cancelled", error="Đã hủy")
            s["message"] = "Đã hủy"
            _save(project, s)
            return
        s["qc"] = qc_summary(project) if job.status == "done" else {"error": f"QC lỗi: {job.message}"}
        _set(s, "test", "ok")
        _advance(project, s, "sheet")


def _qc_text(qc: dict | None) -> str:
    if not qc:
        return ""
    if qc.get("error"):
        return f" · {qc['error']}"
    if not qc.get("heavy"):
        return f" · QC: không có lỗi nặng ({qc.get('light', 0)} lỗi nhẹ)"
    shots = ", ".join(sorted(qc.get("shots") or {}))
    return f" · QC: {qc['heavy']} lỗi nặng ở {shots} ({qc.get('light', 0)} lỗi nhẹ)"


def _qc_brief_note(rnd: int, items: dict[str, list[str]]) -> str:
    lines = [QC_BEGIN, f"## QC FIX ROUND {rnd} — do this first, nothing else",
             "The shots of this task ALREADY EXIST and were rendered. An automatic check over the whole video "
             "(sampled every 0.5 s) found the problems below. Edit ONLY the listed shot files to remove every problem; "
             "keep the story, timing (a/b), cast, set and acting unchanged except where a fix needs it (move a person "
             "off an object, move or re-aim the camera, change the lens). Then run your test command for these shots "
             "and make sure none of these lines comes back. Rules: nobody walks or stands through furniture, fences, "
             "plants or other people; no head cut by the frame edge; nothing between the camera and the face of the "
             "person who is speaking; in the first 3 s of the video the main event is clearly visible with the main "
             f"character large in frame. Append \"QC round {rnd} done\" to your progress file when finished.",
             ""]
    for shot in sorted(items):
        lines += [f"- {shot}: {x}" for x in items[shot]]
    return "\n".join(lines + [QC_END, ""])


def _write_qc_note(d: Path, name: str, note: str) -> None:
    """Chèn (thay) mục QC FIX ngay sau dòng tiêu đề của brief (dòng tiêu đề giữ nguyên: runner đọc nó)."""
    bf = d / "agents" / f"brief_{name}.md"
    text = bf.read_text(encoding="utf-8")
    text = re.sub(re.escape(QC_BEGIN) + r".*?" + re.escape(QC_END) + r"\n?", "", text, flags=re.S)
    head, _, rest = text.partition("\n")
    _write_text(bf, f"{head}\n{note}{rest}")
    prog = d / "agents" / f"progress_{name}.md"
    with open(prog, "a", encoding="utf-8") as f:
        f.write("\n- QC fix round started: shots already exist; only fix the problems in the QC FIX section of the brief.\n")


def _clear_qc_notes(d: Path, names) -> None:
    for name in names:
        bf = d / "agents" / f"brief_{name}.md"
        try:
            text = bf.read_text(encoding="utf-8")
        except OSError:
            continue
        if QC_BEGIN in text:
            _write_text(bf, re.sub(re.escape(QC_BEGIN) + r".*?" + re.escape(QC_END) + r"\n?", "", text, flags=re.S))


USER_ASK = "THE USER WATCHED THIS SHOT AND ASKS (do exactly this, also when it changes acting, staging, props or camera; story and timing stay): "


def _user_notes(project: str) -> dict[str, str]:
    """{shot: ý user} từ tab Chấm hình: shot chấm Lỗi, hoặc có ghi chú mà chưa chấm Được."""
    return {k: v.get("note") or "chấm Lỗi, không ghi lý do: xem lại kỹ hình test rồi tự sửa chỗ kém nhất"
            for k, v in studio.state(project)["review"].items() if v.get("ok") is False or v.get("ok") is None and v.get("note")}


def _to_fix(project: str, s: dict) -> dict[str, list[str]]:
    """{shot: lỗi} phải giao agent sửa: ghi chú của user ở tab Chấm hình + lỗi QC nặng + shot dựng lỗi (sai kiểu, sai thuộc tính, ném lỗi lúc chạy)."""
    out = {k: list(v) for k, v in ((s.get("qc") or {}).get("shots") or {}).items()}
    for k, v in _user_notes(project).items():
        out.setdefault(k, []).insert(0, USER_ASK + " ".join(v.split()))
    if bad := s.get("test_failed"):
        st = load_test_status(project)
        for x in bad:
            why = " ".join(str((st.get(x) or {}).get("traceback") or "no detail").split())[-900:]
            out.setdefault(x, []).insert(0, "DOES NOT BUILD, the whole video stops until this is fixed: " + why)
    return out


def _qc_fix(project: str, s: dict) -> bool:
    """Giao lại agent cảnh của các shot dựng lỗi hoặc có lỗi QC nặng một vòng sửa. False nếu không có gì để giao."""
    heavy, noted = _to_fix(project, s), _user_notes(project)
    sc = s.get("scenes") or {}
    by_agent = {name: [x for x in a["shots"] if x in heavy] for name, a in (sc.get("agents") or {}).items()}
    by_agent = {k: v for k, v in by_agent.items() if v}
    if not by_agent:
        return False
    d = project_dir(project)
    rnd = s.get("qc_rounds", 0) + 1
    for name, shots in by_agent.items():
        _write_qc_note(d, name, _qc_brief_note(rnd, {x: heavy[x] for x in shots}))
        sc["agents"][name].update(status="pending", qc_fix=True, note=f"QC vòng {rnd}: sửa lỗi nặng ở {', '.join(shots)}")
        for x in shots:  # đã giao: shot sẽ có hình mới, user chấm lại từ đầu
            if x in noted:
                studio.review(project, x, None, "")
    s["qc_rounds"] = rnd
    _reset_from(s, "scenes")
    _launch(project, s, "scenes")
    s["message"] = (f"QC vòng {rnd}: giao lại {len(by_agent)} agent sửa lỗi nặng ở "
                    + ", ".join(x for v in by_agent.values() for x in v))
    _save(project, s)
    return True


def qc_fix(project: str) -> dict:
    """Nút "Giao agent sửa" ở cổng duyệt hình: ghi chú của user + lỗi QC nặng (dùng tay, không giới hạn số vòng)."""
    with _LOCK:
        s = _load(project)
        s = _require(_reconcile(project, s) if s else None, "approve_shots", ("waiting",))
        if not _to_fix(project, s):
            raise ProjectError("Không có ghi chú, shot dựng lỗi hay lỗi QC nặng nào để giao sửa")
        if not _qc_fix(project, s):
            raise ProjectError("Không tìm thấy agent cảnh của các shot lỗi (chạy lại agent ở tab Agent)")
    return view(project)


def _run_sheet(project: str, s: dict) -> None:
    s["sheet"] = make_sheet(project)
    _set(s, "sheet", "ok")
    _set(s, "approve_shots", "waiting")
    bad = s.get("test_failed") or []
    s["message"] = ("Chấm từng shot ở tab Chấm hình rồi bấm Duyệt hình" if not bad else
                    f"{len(bad)} shot lỗi khi dựng ({', '.join(bad[:8])}): chạy lại agent của shot đó ở tab Agent, "
                    "render test lại ở tab Chấm hình, rồi chấm và duyệt hình") + _qc_text(s.get("qc"))


# ---------- GĐ6c: sau duyệt hình tự chạy full → SOUND → âm thanh → phụ đề → ghép → soạn đăng ----------

_HANDOFF: set[str] = set()  # job đã thoát, đang chờ chuyển sang bước sau (reconcile không coi là mất job)
HANDOFF_WAIT = 60  # giây


def _on(project: str, step: str, fn):
    """Callback on_end cho một bước: kiểm job còn là job của bước, rồi fn(project, s, job) dưới _LOCK.

    on_end chạy khi job còn `finishing` (jobs._running vẫn tính là đang chạy) nên job bước sau (cùng loại Blender /
    audio / compose) sẽ báo Busy; khi đó chuyển bước trong thread riêng, chờ job cũ xong hẳn."""
    def go(job: Job) -> None:
        try:
            with _LOCK:
                if s := _current(project, step, job):
                    fn(project, s, job)
        finally:
            _HANDOFF.discard(job.id)

    def cb(job: Job) -> None:
        _HANDOFF.add(job.id)
        if not job.finishing:
            go(job)
            return

        def wait() -> None:
            end = time.time() + HANDOFF_WAIT
            while job.finishing and time.time() < end:
                time.sleep(0.05)
            go(job)
        threading.Thread(target=wait, daemon=True).start()
    return cb


def _run_full(project: str, s: dict) -> None:
    job = jobs.start_full(project, FULL_RES, "frames", on_end=_on(project, "full", _full_end))
    _set(s, "full", "running", job=job.id)
    s["message"] = "Đang render full (" + ("three.js" if engine(project_dir(project)) == "three" else "Blender") + ")"


def _full_end(project: str, s: dict, job: Job) -> None:
    _set(s, "full", "ok")
    _advance(project, s, "sound")


SOUND_REDO = """## THIS IS A NEW ROUND — do this, the task is NOT finished yet
audio/make_audio.py exists from an earlier round, but the shots were changed and rendered again after it was written.
Keep its music and helpers. Go through the SFX part shot by shot, compare every cue with the shot as it is now, move / remove
the cues that no longer match and add cues for the new moves (falls, kicks, collisions, things that fly or break). You MUST
save audio/make_audio.py again in this round (also add the line `# round: re-timed` at its top) and run it.

"""


def _run_sound(project: str, s: dict) -> None:
    d = project_dir(project)
    dur = duration(d)
    if not dur:
        raise ProjectError("Không đọc được DUR trong build2.py")
    for f in ("make_captions.py", "words.json", "vieneu/starts.json", "voice.m4a"):
        if not (d / f).is_file():
            raise ProjectError(f"Thiếu {f}")
    src = ROBO_ROOT / scaffold.TEMPLATE / "audio" / "make_audio.py"
    if src.is_file():
        (d / "agents" / "samples").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, d / "agents" / "samples" / "make_audio.py")
    (d / "audio").mkdir(exist_ok=True)
    redo = ""
    if (d / "audio" / "make_audio.py").is_file():  # render lại sau khi sửa shot: agent hay tưởng việc cũ đã xong rồi dừng
        redo = SOUND_REDO
        with open(d / "agents" / f"progress_{SOUND}.md", "a", encoding="utf-8") as f:
            f.write("\n- NEW ROUND: the shots were changed and rendered again; everything above is about the old picture. Re-time the SFX now.\n")
    _brief(project, "sound.md", name=SOUND, seconds=f"{dur:g}", redo=redo,
           python=str(audio.PYTHON).replace("\\", "/"))
    job = _agent(project, SOUND, SOUND_TRIES, _on(project, "sound", _sound_end))
    _set(s, "sound", "running", job=job.id)
    s["message"] = "SOUND đang soạn nhạc nền, SFX và từ khoá phụ đề"


def sound_problems(project: str, since: float) -> list[str]:
    d = project_dir(project)
    probs = []
    f = d / "audio" / "make_audio.py"
    if not f.is_file():
        probs.append("SOUND không ghi audio/make_audio.py")
    elif f.stat().st_mtime < since:
        probs.append("audio/make_audio.py không được ghi lại trong lần chạy này")
    try:
        if not KEY_RE.search((d / "make_captions.py").read_text(encoding="utf-8", errors="replace")):
            probs.append("make_captions.py chưa có dòng KEY = {...}")
    except OSError:
        probs.append("Thiếu make_captions.py")
    return probs


def _sound_end(project: str, s: dict, job: Job) -> None:
    if probs := sound_problems(project, (s["steps"]["sound"].get("started") or 0) - 1):
        _set(s, "sound", "failed", error="; ".join(probs))
        s["message"] = "SOUND chưa xong: " + "; ".join(probs) + " (Chạy lại, hoặc sửa tay rồi Bỏ qua)"
        _save(project, s)
        return
    _set(s, "sound", "ok")
    _advance(project, s, "audio")


AUDIO_SUBS = ("make", "mix")


def _audio_sub(project: str, s: dict, sub: str) -> None:
    job = audio.start(project, sub, after=_on(project, "audio", _audio_end))
    st = s["steps"]["audio"]
    if st["status"] != "running":
        _set(s, "audio", "running", job=job.id)
    st["job"] = job.id
    s["audio_sub"] = sub
    s["message"] = "Âm thanh: " + ("tạo nhạc nền + SFX" if sub == "make" else "trộn giọng + nhạc + SFX, đo LUFS")


def _run_audio(project: str, s: dict) -> None:
    _audio_sub(project, s, "make")


def _audio_end(project: str, s: dict, job: Job) -> None:
    if s.get("audio_sub") == "make":
        try:
            _audio_sub(project, s, "mix")
        except (Busy, ProjectError, OSError) as e:
            _set(s, "audio", "failed", error=str(e))
            s["message"] = f"Không trộn được âm thanh: {e}"
        _save(project, s)
        return
    _set(s, "audio", "ok")
    lufs = (audio._load(project).get("lufs") or {}).get("mix") or {}
    s["lufs"] = {k: lufs.get(k) for k in ("i", "lra", "tp")}
    try:
        off = abs(float(lufs.get("i")) - audio.LUFS_TARGET) > audio.LUFS_TOL
    except (TypeError, ValueError):
        off = True
    s["warnings"] = [w for w in s.get("warnings", []) if "LUFS" not in w]
    if off:
        s["warnings"].append(f"Độ to {lufs.get('i')} LUFS lệch mục tiêu {audio.LUFS_TARGET:g}; kiểm ở tab Âm thanh")
    _advance(project, s, "captions")


def _run_captions(project: str, s: dict) -> None:
    if is_long(project):
        make_wide(project, strict=False)  # SOUND có thể đã viết lại make_captions.py
    job = audio.start(project, "captions", after=_on(project, "captions", _captions_end))
    _set(s, "captions", "running", job=job.id)
    s["message"] = "Đang tạo phụ đề"


def _captions_end(project: str, s: dict, job: Job) -> None:
    _set(s, "captions", "ok")
    _advance(project, s, "compose")


def _run_compose(project: str, s: dict) -> None:
    job = jobs.start_compose(project, "frames", False, on_end=_on(project, "compose", _compose_end))
    _set(s, "compose", "running", job=job.id)
    s["message"] = "Đang ghép mp4"


def _compose_end(project: str, s: dict, job: Job) -> None:
    _set(s, "compose", "ok")
    _advance(project, s, "publish")


def _title_of(project: str) -> str:
    try:
        t = json.loads((state_dir(project) / "meta.json").read_text(encoding="utf-8")).get("title")
        return t.strip() if isinstance(t, str) and t.strip() else project
    except (OSError, ValueError, AttributeError):
        return project


def set_title(project: str, title: str) -> None:
    """Ghi tiêu đề vào meta.json nếu project chưa có (tạo không tên → lấy tên ý tưởng được chọn)."""
    title = " ".join((title or "").split())[:120]
    f = state_dir(project) / "meta.json"
    try:
        meta = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(meta, dict):
            meta = {}
    except (OSError, ValueError):
        meta = {}
    if not title or (isinstance(meta.get("title"), str) and meta["title"].strip()):
        return
    meta["title"] = title
    _write_text(f, json.dumps(meta, ensure_ascii=False))


def _run_publish(project: str, s: dict) -> None:
    d = project_dir(project)
    (d / "publish_draft.json").unlink(missing_ok=True)
    fb = s.pop("pub_feedback", "")
    _brief(project, "publisher.md", name=PUBLISHER, title_max=publish.TITLE_MAX,
           previous_titles="\n".join(f"- {t}" for t in recent_titles(project)) or "- (none yet)",
           vibe_block=_vibe_note(project, s, PUBLISHER) + _extra_block(project, PUBLISHER),
           feedback=f"\n## Feedback on the previous draft (fix this)\n{fb}\n" if fb else "")
    job = _agent(project, PUBLISHER, PUBLISHER_TRIES, _on(project, "publish", _publish_end))
    _set(s, "publish", "running", job=job.id)
    s["message"] = "PUBLISHER đang soạn tiêu đề, mô tả, tag"


def parse_draft(raw: str, heading: str) -> dict:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("publish_draft.json phải là object")
    title = str(data.get("title") or "").strip()
    if not title:
        raise ValueError("thiếu title")

    def strs(v, n, lim):
        return [str(x).strip()[:lim] for x in v if str(x).strip()][:n] if isinstance(v, list) else []
    return {"heading": heading[:publish.FIELDS["heading"]], "title": title[:publish.FIELDS["title"]],
            "alts": strs(data.get("alts"), 10, 300),
            "description": str(data.get("description") or "").strip()[:publish.FIELDS["description"]],
            "tags": [t.lstrip("#").strip() for t in strs(data.get("tags"), 60, 100) if t.lstrip("#").strip()],
            "thumb_prompt": "",
            "pinned_comment": str(data.get("pinned_comment") or "").strip()[:publish.FIELDS["pinned_comment"]],
            "playlist": str(data.get("playlist") or "").strip()[:publish.FIELDS["playlist"]]}


def _publish_end(project: str, s: dict, job: Job) -> None:
    try:
        raw = (project_dir(project) / "publish_draft.json").read_text(encoding="utf-8")
        draft = parse_draft(raw, _title_of(project))
        publish.save(project, draft)
    except (OSError, ValueError, ProjectError) as e:
        _set(s, "publish", "failed", error=f"Bản soạn đăng không hợp lệ: {e}")
        s["message"] = "PUBLISHER không ghi được bản soạn đăng hợp lệ (Chạy lại hoặc Bỏ qua)"
        _save(project, s)
        return
    pub = " ".join([draft["title"], draft["description"], draft["pinned_comment"], *draft["alts"], *draft["tags"]])
    if leak := vibe_leaks(pub, avoid_terms(project, s)):
        if s.get("pub_rewrites", 0) < VIBE_REWRITES:
            s["pub_rewrites"] = s.get("pub_rewrites", 0) + 1
            s["pub_feedback"] = ("The draft names the inspiration source, which this vibe parody must never do: "
                                 + ", ".join(leak) + ". Remove those names everywhere (title, alts, description, "
                                 "hashtags, tags) and hint at the situation in generic words instead.")
            try:
                _launch(project, s, "publish")
            except (Busy, ProjectError, OSError):
                pass
            return
        s.setdefault("warnings", []).append("Bản soạn đăng còn nhắc tên nguồn cảm hứng (" + ", ".join(leak)
                                            + "); xoá ở tab Đăng trước khi đăng")
    _set(s, "publish", "ok")
    if len(draft["title"]) > publish.TITLE_MAX:
        s.setdefault("warnings", []).append(f"Tiêu đề dài hơn {publish.TITLE_MAX} ký tự; sửa ở tab Đăng")
    _finish(project, s)


def _finish(project: str, s: dict) -> None:
    s["step"], s["status"] = "publish", "done"
    s.pop("pause", None)
    s["message"] = (f"Xong: {project}.mp4 đã ghép. Xem lại ở tab Ghép, sửa bản soạn đăng ở tab Đăng rồi bấm Xuất "
                    "publish.md" + (". Lưu ý: " + " ".join(s["warnings"]) if s.get("warnings") else ""))
    _save(project, s)
    if x := series_of(project):  # tập này xong: bộ đếm bible sang tập kế (tập huỷ giữa chừng không làm nhảy số)
        try:
            series.bump(x[0]["name"], x[1])
        except (ProjectError, OSError):
            pass
    if frames_gc.enabled():
        frames_gc.shrink_async(project)  # PNG frames/ -> ảnh nhỏ frames_small/ (mp4 đã ghép xong)


RUNNERS = {"ideas": _run_ideas, "script": _run_script, "tts": _run_tts, "sets": _run_sets, "bake": _run_bake, "direct": _run_direct,
           "scenes": _run_scenes, "test": _run_test, "sheet": _run_sheet, "full": _run_full,
           "sound": _run_sound, "audio": _run_audio, "captions": _run_captions, "compose": _run_compose,
           "publish": _run_publish}


def _launch(project: str, s: dict, step: str) -> None:
    """Chạy job của một bước; lỗi khởi động (Busy, thiếu file…) ghi vào bước rồi ném lại cho API."""
    try:
        RUNNERS[step](project, s)
    except Full as e:
        # agent của project khác chiếm hết chỗ: không coi là lỗi, chờ rồi tự chạy (_tick)
        _set(s, step, "running")
        s["steps"][step]["wait"] = str(e)
        s["message"] = f"Bước {step} đang chờ chỗ trống agent ({e}); tự chạy khi có chỗ"
        _save(project, s)
        _wake_later(project)
        return
    except (Busy, ProjectError, OSError) as e:
        _set(s, step, "failed", error=str(e))
        s["message"] = f"Không chạy được bước {step}: {e}"
        _save(project, s)
        raise
    _save(project, s)


def _advance(project: str, s: dict, step: str) -> None:
    """Đi tiếp từ trong callback: lỗi khởi động đã được _launch ghi vào bước. Đang có yêu cầu tạm dừng thì dừng
    trước bước này (bấm Tiếp tục để chạy)."""
    if s.get("pause"):
        s.pop("pause")
        s["step"], s["status"] = step, "paused"
        s["message"] = f"Đã tạm dừng trước bước {step}; bấm Tiếp tục để chạy"
        _save(project, s)
        return
    try:
        _launch(project, s, step)
    except (Busy, ProjectError, OSError):
        return
    _auto_gate(project, s)


def auto_choice(ideas: list[dict]) -> int:
    """Chế độ tự động chọn ý tưởng đầu tiên không có cảnh báo trùng (không có thì ý tưởng 1)."""
    return next((i for i, it in enumerate(ideas) if not it.get("warn")), 0)


def _auto_gate(project: str, s: dict) -> None:
    """Chế độ tự động: tự qua cổng đang chờ (chọn ý tưởng 1, duyệt kịch bản, duyệt hình). Kịch bản còn lỗi hoặc
    có shot dựng lỗi thì dừng ở cổng, chờ user."""
    if not s.get("auto") or s["status"] != "waiting" or s["step"] not in GATES:
        return
    step = s["step"]
    try:
        if step == "pick":
            _do_pick(project, s, auto_choice(s["ideas"]), "")
        elif step == "approve_script":
            if probs := script_problems(project):
                s["message"] = (f"Tự động dừng: kịch bản còn {len(probs)} lỗi; sửa rồi Duyệt kịch bản "
                                "(hoặc chạy lại WRITER)")
                _save(project, s)
                return
            if warn := script_warnings(project):
                # Tự sửa: cho WRITER viết lại kèm lý do; hết lượt mà vẫn còn cảnh báo thì vẫn chạy tiếp (không dừng),
                # ghi cảnh báo lại trong state để user xem sau.
                if s.get("dup_rewrites", 0) < DUP_REWRITES:
                    s["dup_rewrites"] = s.get("dup_rewrites", 0) + 1
                    s["feedback"] = ("The draft was too close to earlier videos of the channel, broke the opener "
                                     "rule or named the inspiration source: " + "; ".join(warn) + ". Fix exactly that: "
                                     "rewrite the opening (keeping the signature phrase for neu_thi_sao), any repeated "
                                     "situations, wording or ending, and remove every name of the inspiration source.")
                    _reset_from(s, "script")
                    _launch(project, s, "script")
                    return
                s["auto_warnings"] = warn
            _do_approve(project, s)
        elif step == "approve_sets":
            _do_approve_sets(project, s)
        elif step == "approve_shots":
            if bad := s.get("test_failed"):
                # shot dựng lỗi thì không ghép được video: thêm một vòng ngoài hạn mức QC rồi mới dừng chờ user
                if s.get("qc_rounds", 0) < QC_FIX_ROUNDS + 1 and _qc_fix(project, s):
                    return
                s["message"] = (f"Tự động dừng: {len(bad)} shot dựng lỗi ({', '.join(bad[:8])}); sửa ở tab Agent / "
                                "Chấm hình rồi Duyệt hình")
                _save(project, s)
                return
            qc = s.get("qc") or {}
            if qc.get("shots") and s.get("qc_rounds", 0) < QC_FIX_ROUNDS and _qc_fix(project, s):
                return
            if qc.get("shots"):
                s.setdefault("warnings", []).append(
                    f"QC còn {qc.get('heavy', 0)} lỗi nặng sau {s.get('qc_rounds', 0)} vòng sửa ở "
                    + ", ".join(sorted(qc["shots"])) + "; xem lại các shot đó trong video")
            studio.approve(project, "shots", True)
            _set(s, "approve_shots", "ok")
            _reset_from(s, "full")
            _launch(project, s, "full")
    except (Busy, ProjectError, OSError) as e:
        if s["status"] == "waiting":  # lỗi trước khi chạy bước sau (vd. còn shot chấm Lỗi): ở lại cổng
            s["message"] = f"Tự động dừng ở {step}: {e}"
            _save(project, s)


# ---------- callback khi job xong ----------

def _current(project: str, step: str, job: Job) -> dict | None:
    """Trạng thái nếu job này vẫn là job của bước đang chạy, ngược lại None (job cũ)."""
    s = _load(project)
    if not s or s["steps"][step]["job"] != job.id or s["steps"][step]["status"] != "running":
        return None
    if job.status == "cancelled":
        _set(s, step, "cancelled", error="Đã hủy")
        s["message"] = "Đã hủy"
        _save(project, s)
        return None
    if job.status != "done":
        _set(s, step, "failed", error=job.message)
        s["message"] = f"Bước {step} lỗi: {job.message}"
        _save(project, s)
        return None
    return s


def parse_ideas(raw: str, required: list[str] | tuple[str, ...] = (), avoid_setting: str = "",
                vibe: bool = False, dialogue: bool = False) -> list[dict]:
    """required = các hình thức bắt buộc có mặt (required_forms của project); avoid_setting = bối cảnh video gần
    nhất, ý tưởng 1 không được dùng lại. vibe=True: cả 5 ý là chế vibe; dialogue=True: kịch bản tình huống đối thoại
    đời thường (không ép neu_thi_sao / kết vòng lặp Shorts)."""
    data = json.loads(raw)
    if not isinstance(data, list) or len(data) != N_IDEAS:
        raise ValueError(f"ideas.json phải là mảng {N_IDEAS} ý tưởng")
    out = []
    for x in data:
        if not isinstance(x, dict):
            raise ValueError("Mỗi ý tưởng phải là object")
        item = {k: str(x.get(k) or "").strip()[:600] for k in ("title", "premise", "pitch")}
        if not all(item.values()):
            raise ValueError("Ý tưởng thiếu title/premise/pitch")
        item["form"], item["ending"] = str(x.get("form") or "").strip(), str(x.get("ending") or "").strip()
        if item["form"] not in FORMS:
            raise ValueError(f"form phải là một trong: {', '.join(FORMS)}")
        if item["ending"] not in ENDINGS:
            raise ValueError(f"ending phải là một trong: {', '.join(ENDINGS)}")
        item["setting"] = str(x.get("setting") or "").strip()
        if item["setting"] not in SETTINGS:
            raise ValueError(f"setting phải là một trong: {', '.join(SETTINGS)}")
        if (item["form"] == VIBE_FORM) != vibe:
            raise ValueError(f"cả 5 ý tưởng phải dùng hình thức {VIBE_FORM}" if vibe
                             else f"hình thức {VIBE_FORM} chỉ dùng khi có nguồn cảm hứng chế vibe")
        out.append(item)
    if vibe:
        if len({x["ending"] for x in out}) < VIBE_MIN_ENDINGS:
            raise ValueError(f"5 ý tưởng phải dùng ít nhất {VIBE_MIN_ENDINGS} kiểu kết (ending) khác nhau")
        return out
    strange = ALWAYS_FORMS[0]
    if dialogue:
        if any(x["form"] == strange for x in out):
            raise ValueError(f"kịch bản tình huống đối thoại không dùng hình thức {strange}")
        if avoid_setting and out[0]["setting"] == avoid_setting:
            raise ValueError(f"ý tưởng đầu tiên không được dùng lại bối cảnh {avoid_setting} của video gần nhất")
        if len({x["form"] for x in out}) < 2:
            raise ValueError("5 ý tưởng tình huống đối thoại phải dùng ít nhất 2 hình thức (form) khác nhau")
        if len({x["ending"] for x in out}) < MIN_ENDINGS:
            raise ValueError(f"5 ý tưởng phải dùng ít nhất {MIN_ENDINGS} kiểu kết (ending) khác nhau")
        return out
    if sum(x["form"] == strange for x in out) < STRANGE_MIN:
        raise ValueError(f"ít nhất {STRANGE_MIN} trong 5 ý tưởng phải dùng hình thức {strange}")
    if out[0]["form"] != strange:
        raise ValueError(f"ý tưởng đầu tiên phải dùng hình thức {strange}")
    st = [x["setting"] for x in out if x["form"] == strange]
    if len(set(st)) != len(st):
        raise ValueError(f"các ý tưởng {strange} phải ở bối cảnh (setting) khác nhau")
    if avoid_setting and out[0]["setting"] == avoid_setting:
        raise ValueError(f"ý tưởng đầu tiên không được dùng lại bối cảnh {avoid_setting} của video gần nhất")
    others = [x["form"] for x in out if x["form"] != strange]
    if len(set(others)) != len(others):
        raise ValueError(f"các ý tưởng không phải {strange} phải dùng hình thức (form) khác nhau")
    if sum(x["ending"] in LOOP_ENDINGS for x in out) < LOOP_MIN:
        raise ValueError(f"ít nhất {LOOP_MIN} ý tưởng phải kết kiểu {' hoặc '.join(LOOP_ENDINGS)}")
    if len({x["ending"] for x in out}) < MIN_ENDINGS:
        raise ValueError(f"5 ý tưởng phải dùng ít nhất {MIN_ENDINGS} kiểu kết (ending) khác nhau")
    if missing := [f for f in required if f not in {x["form"] for x in out}]:
        raise ValueError(f"thiếu hình thức lâu chưa dùng: {', '.join(missing)}")
    return out


def _with_warnings(project: str, ideas: list[dict]) -> list[dict]:
    for it in ideas:
        it["warn"] = idea_warnings(project, it)
    return ideas


def _ideas_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "ideas", job)):
            return
        try:
            s["ideas"] = _with_warnings(project, parse_ideas(
                (project_dir(project) / "ideas.json").read_text(encoding="utf-8"), required_forms(project),
                _avoid_setting(project), vibe=bool(s["input"].get("vibe")), dialogue=is_dialogue(project)))
        except (OSError, ValueError) as e:
            _set(s, "ideas", "failed", error=f"ideas.json không hợp lệ: {e}")
            s["message"] = "WRITER không ghi được 5 ý tưởng hợp lệ"
            _save(project, s)
            return
        _set(s, "ideas", "ok")
        _set(s, "pick", "waiting")
        s["message"] = "Chọn một ý tưởng (sửa được) rồi bấm Viết kịch bản"
        _save(project, s)
        _auto_gate(project, s)


def _accept_ideas(project: str, s: dict) -> bool:
    """ideas.json hợp lệ, ghi sau lúc bước ideas bắt đầu -> nhận luôn, chuyển sang chọn ý tưởng."""
    f = project_dir(project) / "ideas.json"
    started = s["steps"]["ideas"].get("started") or 0
    try:
        if f.stat().st_mtime < started:
            return False
        ideas = parse_ideas(f.read_text(encoding="utf-8"), required_forms(project), _avoid_setting(project),
                            vibe=bool(s["input"].get("vibe")), dialogue=is_dialogue(project))
    except (OSError, ValueError):
        return False
    s["ideas"] = _with_warnings(project, ideas)
    _set(s, "ideas", "ok")
    _set(s, "pick", "waiting")
    s["message"] = "Chọn một ý tưởng (sửa được) rồi bấm Viết kịch bản"
    _save(project, s)
    _auto_gate(project, s)
    return True


def script_problems(project: str) -> list[str]:
    d = project_dir(project)
    try:
        a = (d / "script.txt").read_text(encoding="utf-8")
        b = (d / "vieneu" / "script.txt").read_text(encoding="utf-8")
    except OSError as e:
        return [f"Thiếu file kịch bản: {e.filename}"]
    target = ((_load(project) or {}).get("input") or {}).get("seconds")
    return scripttext.check(a, b, target, dialogue=is_dialogue(project))


def _script_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "script", job)):
            return
        if not (project_dir(project) / "script.txt").is_file():
            _set(s, "script", "failed", error="WRITER không ghi script.txt")
            s["message"] = "WRITER không ghi script.txt"
            _save(project, s)
            return
        _set(s, "script", "ok")
        _set(s, "approve_script", "waiting")
        probs = script_problems(project)
        warn = script_warnings(project)
        s["message"] = (f"Kịch bản còn {len(probs)} lỗi; sửa rồi duyệt, hoặc chạy lại WRITER" if probs else
                        f"Cảnh báo trùng lặp: {warn[0]}; nên viết lại hoặc sửa trước khi duyệt" if warn else
                        "Đọc, sửa nếu cần, rồi bấm Duyệt kịch bản")
        _save(project, s)
        _auto_gate(project, s)


def _tts_end(project: str, job: Job) -> None:
    with _LOCK:
        if not (s := _current(project, "tts", job)):
            return
        _set(s, "tts", "ok")
        s["dur"] = job.params.get("dur")
        if is_film(project):
            for k in ("sets_feedback", "sets_tries", "sets_before", "sets_note"):
                s.pop(k, None)
            _advance(project, s, "sets")
            return
        for n in FILM_STEPS:
            _set(s, n, "skipped")
        _advance(project, s, "direct")


# ---------- API ----------

def _alive(job: Job | None) -> bool:
    return job is not None and (job.status == "running" or job.finishing or job.id in _HANDOFF)


def _reconcile(project: str, s: dict) -> dict:
    """Sửa trạng thái lệch: job mất do runner khởi động lại, kịch bản bị sửa sau khi duyệt."""
    changed = False
    st = s["steps"].get(s["step"], {})
    if st.get("status") == "running" and s["step"] == "scenes":
        for a in s.get("scenes", {}).get("agents", {}).values():
            job = jobs.JOBS.get(a.get("job") or "")
            if a["status"] == "running" and not _alive(job):
                a.update(status="failed", error="Mất job (runner khởi động lại)", ended=time.time())
                changed = True
        if changed:
            _scenes_status(project, s)
    elif st.get("status") == "running" and st.get("wait"):
        _wake_later(project)  # timer mất khi runner khởi động lại
    elif st.get("status") == "running":
        if not _alive(jobs.JOBS.get(st.get("job") or "")):
            _set(s, s["step"], "failed", error="Mất job (runner khởi động lại hoặc lỗi callback)")
            s["message"] = "Job của bước này không còn; bấm Chạy lại"
            changed = True
    if s["steps"]["approve_script"]["status"] == "ok" and s["status"] != "running":
        appr = studio.state(project)["approvals"]["script"]
        if not appr or "script.txt" in appr["changed"]:
            _reset_from(s, "approve_script")
            _set(s, "approve_script", "waiting")
            s["message"] = "Kịch bản đã sửa sau khi duyệt: duyệt lại để chạy tiếp"
            changed = True
    if s["step"] == "approve_shots" and s["status"] == "waiting":
        if studio.shots_approved(project):
            _set(s, "approve_shots", "ok")
            _reset_from(s, "full")
            _advance(project, s, "full")  # tự lưu
            return s
    elif s["steps"]["approve_shots"]["status"] == "ok" and s["status"] != "running":
        if not studio.shots_approved(project):
            _reset_from(s, "approve_shots")
            _set(s, "approve_shots", "waiting")
            s["message"] = "Shot đã sửa sau khi duyệt hình (hoặc bỏ duyệt): chấm và duyệt lại"
            changed = True
    if changed:
        _save(project, s)
    return s


def view(project: str) -> dict:
    project_dir(project)
    with _LOCK:
        s = _load(project)
        if s:
            s = _reconcile(project, s)
    hide = () if s and is_film(project) else FILM_STEPS
    out = {"pipeline": s, "steps": [n for n in STEPS if n not in hide], "gates": sorted(GATES - set(hide)), "skippable": sorted(SKIPPABLE - set(hide))}
    if s:
        jid = s["steps"][s["step"]].get("job") if s["step"] in s["steps"] else None
        job = jobs.JOBS.get(jid or "")
        out["job"] = agents._job_view(job)
        if job and job.kind == "agent":
            out["activity"] = agents.activity(project, job.params["name"], job)
        if s["step"] == "approve_script":
            out["script_problems"] = script_problems(project)
            out["script_warnings"] = script_warnings(project)
        if s["step"] == "approve_sets":
            plan, probs = film_sets.plan(project_dir(project), project=project)
            out["sets"] = {"places": plan["places"], "problems": probs,
                           "new": [film_sets.preview(project_dir(project), n) for n in plan["todo"]]}
        if sc := s.get("scenes"):
            out["scenes"] = [{"name": n, **{k: a[k] for k in ("shots", "status", "error", "started", "ended")},
                              "note": a.get("note"),
                              "job": agents._job_view(jobs.JOBS.get(a["job"] or "")),
                              "activity": agents.activity(project, n, jobs.JOBS.get(a["job"] or ""))}
                             for n, a in sc["agents"].items()]
        if s["step"] == "direct" and s["status"] == "failed":
            out["direction_problems"] = direction_problems(project)[0]
    return out


CINE_ENGINE = "three_cine"  # lựa chọn "three.js Điện ảnh" ở form (story.json: engine three + renderer cine)
FILM_ENGINE = "three_film"  # lựa chọn "three.js Phim" (engine three + renderer film)
THREE_RENDERER = {CINE_ENGINE: "cine", FILM_ENGINE: "film"}  # lựa chọn khác: webgpu
START_ENGINES = (*ENGINES, CINE_ENGINE, FILM_ENGINE)
# người trong video Phim làm mới: dáng Roblox nhưng vải, da, tóc thật (remotion/src/three/lib/nguoi.tsx). Ghi vào story.json
# lúc tạo, nên video Phim làm trước đó (không có khoá này) render lại vẫn ra nhân vật cũ.
FILM_NGUOI = "chat_lieu"


def start(project: str, mode: str, text: str, mood: str, seconds: int, auto: bool = False, note: str = "",
          voice: str = DEFAULT_VOICE, vibe: str = "", avoid: str = "", series_name: str = "",
          length: str = "short", eng: str = "blender", dialogue: bool = False) -> dict:
    d = project_dir(project)
    if eng not in START_ENGINES:
        raise ProjectError("Engine phải là " + " hoặc ".join(START_ENGINES))
    if eng == FILM_ENGINE and not film_sets.ready():  # báo ngay ở form, đừng để tới bước render mới hỏng
        raise ProjectError("Chế độ Phim chưa có bối cảnh nào được nướng; chạy một lần: "
                           "python -m robo_runner.film_sets build bep_viet")
    if mode not in ("idea", "suggest"):
        raise ProjectError("Chế độ phải là idea hoặc suggest")
    if voice not in VOICES:
        raise ProjectError("Giọng phải là một trong: " + ", ".join(VOICES))
    note = _clean(note, MAX_NOTE, "Ý của bạn")
    vibe = _clean(vibe, MAX_NOTE, "Nguồn cảm hứng")
    avoid_list = parse_avoid(_clean(avoid, MAX_AVOID, "Tên cần giấu"))
    text = _clean(text, MAX_IDEA, "Ý tưởng")
    mood = _clean(mood, MAX_MOOD, "Mood") or DEFAULT_MOOD
    if not scripttext.SEC_MIN <= int(seconds) <= scripttext.SEC_MAX:
        raise ProjectError(f"Độ dài phải trong {scripttext.SEC_MIN}–{scripttext.SEC_MAX} s")
    if mode == "idea" and not text:
        raise ProjectError("Nhập ý tưởng")
    if length not in ("short", "long"):
        raise ProjectError("Độ dài phải là short hoặc long")
    if length == "long" and not LONG_SEC[0] <= int(seconds) <= LONG_SEC[1]:
        raise ProjectError(f"Tập dài phải {LONG_SEC[0]}–{LONG_SEC[1]} s")
    series_name = (series_name or "").strip()
    if series_name and vibe:
        raise ProjectError("Video series không dùng kiểu chế vibe; bỏ một trong hai")
    if series_name:
        series.load(series_name)  # ném ProjectError nếu không có series / bible hỏng
    with _LOCK:
        old = _load(project)
        if not old and (shots(d) or (d / "shotlist.md").exists()):
            raise ProjectError("Project đã có shot/shotlist; quy trình tự động chỉ chạy trên video mới tạo")
        if old and old["status"] == "running":
            raise Busy("Quy trình đang chạy; hủy trước khi bắt đầu lại")
        if old and old["steps"]["approve_script"]["status"] == "ok":
            raise ProjectError("Kịch bản đã duyệt; không bắt đầu lại trên project này (tạo video mới)")
        episode = next_episode(project, series_name) if series_name else 0
        s = _new(mode, text, mood, int(seconds), note, voice, vibe, avoid_list, series_name, episode, length, eng,
                 dialogue=dialogue)
        s["auto"] = bool(auto)
        (d / "story.json").unlink(missing_ok=True)  # hình thức / kiểu kết chọn lại cho lần chạy mới
        if eng != "blender":
            # ghi trước: make_wide / series / brief đọc engine từ story.json; project three.js mới render bằng WebGPU
            # three_cine = "three.js Điện ảnh": engine three, renderer cine (WebGPU + hậu kỳ điện ảnh + lib/cine)
            _write_story(project, engine="three", renderer=THREE_RENDERER.get(eng, "webgpu"),
                         film_nguoi=FILM_NGUOI if eng == FILM_ENGINE else "")
        if series_name:
            _write_story(project, series=series_name, episode=episode)
        if length == "long":
            make_wide(project)  # lỗi (mẫu không nhận ra) thì dừng trước khi tốn agent
            _write_story(project, length="long")
        if dialogue:
            _write_story(project, dialogue=True)
        if mode == "idea" and vibe:
            _write_story(project, form=VIBE_FORM)
        if mode == "idea":
            s["idea"] = text
            _write_text(d / "idea.md", text + "\n")
            set_title(project, text.splitlines()[0][:80])
            _set(s, "ideas", "skipped")
            _set(s, "pick", "skipped")
            _launch(project, s, "script")
        else:
            _launch(project, s, "ideas")
    return view(project)


def pick(project: str, index: int, text: str) -> dict:
    with _LOCK:
        _do_pick(project, _require(_load(project), "pick", ("waiting",)), index, text)
    return view(project)


def _do_pick(project: str, s: dict, index: int, text: str) -> None:
    if not 0 <= index < len(s["ideas"]):
        raise ProjectError("Chọn ý tưởng không hợp lệ")
    text = _clean(text, MAX_IDEA, "Ý tưởng")
    if not text:
        it = s["ideas"][index]
        text = f"{it['title']}\n{it['premise']}\n{it['pitch']}"
    s["idea"] = text
    s["picked"] = index
    it = s["ideas"][index]
    if it.get("form") in FORMS and it.get("ending") in ENDINGS:
        _write_story(project, form=it["form"], ending=it["ending"], setting=it.get("setting", ""))
    set_title(project, text.splitlines()[0])  # dòng đầu = tên ý tưởng (user có thể đã sửa)
    _write_text(project_dir(project) / "idea.md", text + "\n")
    _set(s, "pick", "ok")
    _launch(project, s, "script")


def approve(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        _do_approve(project, _require(_reconcile(project, s) if s else None, "approve_script", ("waiting",)))
    return view(project)


def _do_approve(project: str, s: dict) -> None:
    if probs := script_problems(project):
        raise ProjectError("Kịch bản chưa hợp lệ: " + "; ".join(probs[:5]))
    studio.approve(project, "script", True)
    _set(s, "approve_script", "ok")
    _launch(project, s, "tts")


def set_auto(project: str, on: bool, pick: int | None = None, text: str = "") -> dict:
    """Bật/tắt chạy tự động; bật khi đang chờ ở cổng thì đi tiếp luôn. pick = ý tưởng user đã chọn trên màn hình
    (đang chờ ở cổng chọn ý tưởng) -> dùng ý đó + text đã sửa thay cho auto_choice."""
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        s["auto"] = bool(on)
        _save(project, s)
        if on and pick is not None and s["step"] == "pick" and s["status"] == "waiting":
            _do_pick(project, s, pick, text)
        elif on:
            _auto_gate(project, s)
    return view(project)


def cancel(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        if not s or s["status"] != "running":
            raise ProjectError("Quy trình không có bước nào đang chạy")
        if s["step"] == "scenes":
            _cancel_scenes(project, s)
            _save(project, s)
            return view(project)
        jid = s["steps"][s["step"]].get("job")
        job = jobs.JOBS.get(jid or "")
        if job and (job.status == "running"):
            jobs.cancel(job.id)  # callback sẽ ghi "cancelled"
        else:
            _set(s, s["step"], "cancelled", error="Đã hủy")
            s["message"] = "Đã hủy"
            _save(project, s)
    return view(project)


def retry(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        step = s["step"]
        if s["status"] not in ("failed", "cancelled") or step not in RUNNABLE:
            raise ProjectError(f"Không chạy lại được bước {step} ({s['status']})")
        if step == "direct" and s["steps"]["direct"].get("invalid"):
            _reset_from(s, "scenes")
            if _accept_direction(project, s):  # đã sửa tay cho hợp lệ: đi tiếp, không chạy lại DIRECTOR
                return view(project)
            if (project_dir(project) / "shotlist.md").exists():
                raise ProjectError("Shotlist/brief vẫn chưa hợp lệ: " + (s["steps"]["direct"]["error"] or ""))
        s.pop("pause", None)
        if step == "sets" and s["steps"]["sets"]["status"] == "failed":  # agent chạy lại phải biết lần trước hỏng ở đâu
            probs = _sets_check(project, s)[1]
            if not probs:  # lỗi ở phút chót nhưng bối cảnh đã đủ và đạt: đi tiếp
                _accept_sets(project, s)
                return view(project)
            if (project_dir(project) / "sets.json").is_file():
                s["sets_feedback"] = (s.get("sets_note", "") + "\nThe automatic check still reports:\n" + "\n".join("- " + x for x in probs)).strip()
        if step == "ideas" and _accept_ideas(project, s):  # agent báo lỗi nhưng đã ghi đủ 5 ý tưởng
            return view(project)
        if step == "scenes":  # giữ kết quả agent đã xong
            for n in STEPS[STEPS.index("test"):]:
                s["steps"][n] = {"status": "pending", "job": None, "started": None, "ended": None, "error": None}
        else:
            _reset_from(s, step)
        _launch(project, s, step)
    return view(project)


def approve_shots(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        _require(_reconcile(project, s) if s else None, "approve_shots", ("waiting",))
        studio.approve(project, "shots", True)  # còn shot chấm Lỗi -> ProjectError
    return view(project)


def rewrite(project: str) -> dict:
    """Ở cổng duyệt kịch bản: giao WRITER viết lại từ idea hiện tại (ghi đè script.txt / vieneu/script.txt)."""
    with _LOCK:
        s = _load(project)
        s = _require(_reconcile(project, s) if s else None, "approve_script", ("waiting",))
        if not s.get("idea"):
            raise ProjectError("Chưa có ý tưởng để viết lại")
        _reset_from(s, "script")
        _launch(project, s, "script")
    return view(project)


def pause(project: str) -> dict:
    """Bước đang chạy vẫn chạy xong; quy trình dừng trước bước kế tiếp."""
    with _LOCK:
        s = _load(project)
        if not s or s["status"] != "running":
            raise ProjectError("Quy trình không có bước nào đang chạy")
        s["pause"] = True
        s["message"] = (s.get("message") or "") + " · sẽ tạm dừng khi bước này xong"
        _save(project, s)
    return view(project)


def resume(project: str) -> dict:
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        if s["status"] == "running" and s.get("pause"):  # bỏ yêu cầu tạm dừng
            s.pop("pause")
            s["message"] = s.get("message", "").replace(" · sẽ tạm dừng khi bước này xong", "")
            _save(project, s)
            return view(project)
        if s["status"] != "paused" or s["step"] not in RUNNABLE:
            raise ProjectError(f"Quy trình không ở trạng thái tạm dừng ({s['step']} {s['status']})")
        s.pop("pause", None)
        _reset_from(s, s["step"])
        _launch(project, s, s["step"])
    return view(project)


def skip(project: str) -> dict:
    """Bỏ qua bước lỗi/đã hủy (chỉ các bước không bắt buộc) rồi chạy bước sau."""
    with _LOCK:
        s = _load(project)
        if not s:
            raise ProjectError("Project chưa có quy trình")
        s = _reconcile(project, s)
        step = s["step"]
        gate = step == "approve_sets" and s["status"] == "waiting"  # không lấy bối cảnh mới, dùng kho có sẵn
        if not gate and (s["status"] not in ("failed", "cancelled") or step not in SKIPPABLE):
            raise ProjectError(f"Không bỏ qua được bước {step} ({s['status']})")
        _set(s, step, "skipped", error=s["steps"][step].get("error"))
        s.pop("pause", None)
        if step == STEPS[-1]:
            _finish(project, s)
        elif step in FILM_STEPS:
            for n in FILM_STEPS[FILM_STEPS.index(step):]:
                _set(s, n, "skipped", error=s["steps"][n].get("error"))
            _launch(project, s, "direct")
        else:
            _launch(project, s, STEPS[STEPS.index(step) + 1])
    return view(project)
