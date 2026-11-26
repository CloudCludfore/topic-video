"""Chuẩn hóa lời thoại trước khi đưa vào TTS: số -> chữ, số La Mã, phiên âm tiếng Anh/viết tắt.

Phụ đề vẫn hiển thị nguyên văn narration; mỗi nhóm token hiển thị được nối với các token đọc
tương ứng để gán lại mốc thời gian sau khi TTS đọc xong.
"""

import difflib
import json
import re
import unicodedata
from dataclasses import dataclass, field

from .config import PRONUNCIATIONS_FILE
from .tts import Word

PUNCT = ".,;:!?\"'()[]…“”«»‘’"
_EDGE = re.compile(rf"^([{re.escape(PUNCT)}]*)(.*?)([{re.escape(PUNCT)}]*)$", re.S)

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
MONTHS = ["", "một", "hai", "ba", "tư", "năm", "sáu", "bảy", "tám", "chín", "mười", "mười một", "mười hai"]

# Đọc chữ cái của từ viết tắt theo kiểu người Việt hay đọc tiếng Anh
LETTERS = {
    "A": "ây", "B": "bi", "C": "xi", "D": "đi", "E": "i", "F": "ép", "G": "gi", "H": "ết", "I": "ai",
    "J": "giây", "K": "cây", "L": "eo", "M": "em", "N": "en", "O": "âu", "P": "pi", "Q": "kiu", "R": "a",
    "S": "ét", "T": "ti", "U": "diu", "V": "vi", "W": "đắp bồ liu", "X": "ích", "Y": "quai", "Z": "dét",
}

# Từ điển mặc định; ưu tiên thấp nhất (sau phiên âm Claude sinh cho từng video và file người dùng)
BUILTIN_LEXICON = {
    "AI": "ây ai", "OK": "ô kê", "NASA": "na sa", "FIFA": "phi pha", "NATO": "na tô", "COVID": "cô vít",
    "YouTube": "diu túp", "TikTok": "tích tóc", "Facebook": "phây búc", "Google": "gu gồ",
    "iPhone": "ai phôn", "Apple": "áp pồ", "Microsoft": "mai crô xóp", "Windows": "uyn đâu",
    "Android": "an đroi", "ChatGPT": "chát gi pi ti", "OpenAI": "âu pừn ây ai", "Claude": "clâu",
    "PlayStation": "pờ lây xtây sần", "Xbox": "ếch bốc", "Nintendo": "nin ten đô", "Switch": "xuých",
    "Steam": "xtim", "game": "gêm", "gamer": "gêm mơ", "gameplay": "gêm pờ lây", "online": "on lai",
    "offline": "óp lai", "update": "ấp đết", "trailer": "trây lơ", "boss": "bốt", "level": "le vồ",
    "email": "i meo", "app": "áp", "website": "oép sai", "internet": "in tơ nét", "server": "xơ vơ",
    "fan": "phan", "livestream": "lai xtrim", "streamer": "xtri mơ", "open world": "âu pừn guơn",
    "remake": "ri mây", "DLC": "đi eo xi", "km": "ki lô mét", "kg": "ki lô gam", "cm": "xen ti mét",
    "mm": "mi li mét", "GHz": "ghi ga héc", "fps": "ép pi ét",
}


def _three(n: int, full: bool) -> list[str]:
    """Đọc số 0-999; full=True khi là nhóm đứng sau nhóm lớn hơn (đọc cả "không trăm", "linh")."""
    h, t, u = n // 100, n // 10 % 10, n % 10
    out: list[str] = []
    if h or full:
        out += [DIGITS[h], "trăm"]
    if t == 0:
        if u and (h or full):
            out.append("linh")
    elif t == 1:
        out.append("mười")
    else:
        out += [DIGITS[t], "mươi"]
    if u:
        if u == 1 and t >= 2:
            out.append("mốt")
        elif u == 5 and t >= 1:
            out.append("lăm")
        elif u == 4 and t >= 2:
            out.append("tư")
        else:
            out.append(DIGITS[u])
    return out


def _below_billion(n: int, full: bool) -> list[str]:
    out: list[str] = []
    for size, unit in ((10**6, "triệu"), (1000, "nghìn"), (1, "")):
        g = n // size % 1000
        if g:
            out += _three(g, full)
            if unit:
                out.append(unit)
        full = full or bool(out)
    return out


def read_int(n: int) -> list[str]:
    if n == 0:
        return ["không"]
    if n >= 10**9:
        hi, lo = divmod(n, 10**9)
        return read_int(hi) + ["tỷ"] + (_below_billion(lo, True) if lo else [])
    return _below_billion(n, False)


def _digit_by_digit(s: str) -> list[str]:
    return [DIGITS[int(c)] for c in s]


def read_number(s: str, ordinal: bool = False) -> list[str]:
    """Đọc một chuỗi số: 2027, 10.000 (dấu chấm ngăn nghìn), 3,5 / 1.5 (thập phân)."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s) or re.fullmatch(r"\d{1,3}(,\d{3}){2,}", s):
        s = s.replace(".", "").replace(",", "")
    m = re.fullmatch(r"(\d+)[.,](\d+)", s)
    if m:
        frac = m.group(2)
        frac_words = _digit_by_digit(frac) if frac.startswith("0") or len(frac) > 2 else read_int(int(frac))
        return read_number(m.group(1)) + ["phẩy"] + frac_words
    if not s.isdigit():
        return [w for part in re.findall(r"\d+", s) for w in read_number(part)]
    if (len(s) > 1 and s.startswith("0")) or len(s) > 12:
        return _digit_by_digit(s)
    n = int(s)
    if ordinal and n in (1, 4):
        return ["nhất" if n == 1 else "tư"]
    return read_int(n)


_ROMAN = re.compile(r"X{0,3}(IX|IV|V?I{0,3})")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10}
# Từ đứng trước làm số La Mã một chữ cái (I, V, X) được hiểu là số
_ROMAN_CONTEXT = {"thứ", "phần", "chương", "kỳ", "khóa", "kỷ", "tập", "mùa", "đệ"}
_ORDINAL_CONTEXT = {"thứ"}


def roman_value(s: str) -> int | None:
    if not s or not _ROMAN.fullmatch(s):
        return None
    total = 0
    for a, b in zip(s, s[1:] + " "):
        v = _ROMAN_VALUES[a]
        total += -v if b != " " and _ROMAN_VALUES[b] > v else v
    return total


def _core(token: str) -> str:
    return _EDGE.match(token).group(2) if token else ""


def _is_roman(core: str, prev: str) -> bool:
    if roman_value(core) is None:
        return False
    if len(core) >= 2:
        return True
    prev_core = _core(prev)
    if prev_core.lower() in _ROMAN_CONTEXT:
        return True
    # "Grand Theft Auto V": đứng sau một từ viết hoa (tên riêng) và không phải hết câu
    return bool(prev_core) and prev_core[0].isupper() and not prev.endswith((".", "!", "?", "…"))


def _spell(letters: str) -> list[str]:
    return " ".join(LETTERS[c] for c in letters).split()


_PIECES = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+|\S")


def _speak_core(core: str, prev: str) -> list[str] | None:
    """Cách đọc của một token (đã bỏ dấu câu hai đầu); None = giữ nguyên để TTS tự đọc."""
    prev_core = _core(prev).lower()
    if _is_roman(core, prev):
        return read_number(str(roman_value(core)), ordinal=prev_core in _ORDINAL_CONTEXT)
    if not any(c.isdigit() for c in core):
        if re.fullmatch(r"[A-Z]{2,4}", core):
            return _spell(core)
        return None

    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", core)
    if m and 1 <= int(m.group(1)) <= 31 and 1 <= int(m.group(2)) <= 12:
        out = read_int(int(m.group(1))) + ["tháng"] + MONTHS[int(m.group(2))].split()
        return out + (["năm"] + read_int(int(m.group(3))) if m.group(3) else [])
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", core)
    if m and int(m.group(1)) <= 24 and int(m.group(2)) < 60:
        return read_int(int(m.group(1))) + ["giờ"] + (read_int(int(m.group(2))) if int(m.group(2)) else [])

    currency: list[str] = []
    for sym, name in (("$", "đô la"), ("€", "ơ rô")):
        if sym in core:
            core, currency = core.replace(sym, ""), name.split()
    pieces = _PIECES.findall(core)
    out: list[str] = []
    for k, p in enumerate(pieces):
        nxt = pieces[k + 1] if k + 1 < len(pieces) else ""
        before = pieces[k - 1] if k else ""
        if p[0].isdigit():
            out += read_number(p, ordinal=prev_core in _ORDINAL_CONTEXT and len(pieces) == 1)
        elif p == "%":
            out += ["phần", "trăm"]
        elif p in ("-", "–"):
            if before[:1].isdigit() and nxt[:1].isdigit():
                out.append("đến")
        elif p == "/":
            out.append("trên")
        elif p == "+":
            out.append("cộng")
        elif p in BUILTIN_LEXICON:
            out += BUILTIN_LEXICON[p].split()
        elif re.fullmatch(r"[A-Z]{1,4}", p):
            out += _spell(p)
        elif p.isalpha():
            out.append(p)
    return (out + currency) or None


@dataclass
class Prepared:
    display: list[str]  # token hiển thị (narration.split())
    spoken: list[str]  # token đưa vào TTS
    # (d0, d1, s0, s1): token hiển thị [d0, d1) được đọc bằng token [s0, s1)
    groups: list[tuple[int, int, int, int]] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(self.spoken)


def load_user_lexicon() -> dict[str, str]:
    """assets/pronunciations.json: {"Elden Ring": "en đần rinh", ...}, ưu tiên cao nhất."""
    try:
        data = json.loads(PRONUNCIATIONS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _lexicon_entries(extra: dict[str, str] | None) -> list[tuple[list[str], list[str], bool]]:
    merged = {**BUILTIN_LEXICON, **(extra or {}), **load_user_lexicon()}
    entries = []
    for written, spoken in merged.items():
        keys, words = written.split(), spoken.split()
        if keys and words:
            # Từ viết tắt viết hoa (AI, OK) phải khớp đúng hoa/thường để không đụng từ tiếng Việt ("ai")
            entries.append((keys, words, written == written.upper()))
    return sorted(entries, key=lambda e: -len(e[0]))


def _attach(words: list[str], lead: str, trail: str) -> list[str]:
    words = list(words)
    words[0], words[-1] = lead + words[0], words[-1] + trail
    return words


def _match(entries, cores, i: int) -> tuple[int, list[str]] | None:
    for keys, words, exact in entries:
        seg = [c[1] for c in cores[i:i + len(keys)]]
        if len(seg) == len(keys) and (
                seg == keys if exact else [s.lower() for s in seg] == [k.lower() for k in keys]):
            return len(keys), words
    return None


def prepare(narration: str, lexicon: dict[str, str] | None = None) -> Prepared:
    display = narration.split()
    cores = [_EDGE.match(t).groups() for t in display]
    entries = _lexicon_entries(lexicon)
    prep = Prepared(display, [])
    i = 0
    while i < len(display):
        match = _match(entries, cores, i)
        if match:
            n, words = match
        else:
            n = 1
            words = _speak_core(cores[i][1], display[i - 1] if i else "") if cores[i][1] else None
            words = words or [cores[i][1] or display[i]]
        lead, trail = cores[i][0], cores[i + n - 1][2]
        s0 = len(prep.spoken)
        prep.spoken += _attach(words, lead, trail) if cores[i][1] else [display[i]]
        prep.groups.append((i, i + n, s0, len(prep.spoken)))
        i += n
    return prep


# Cấu trúc âm tiết tiếng Việt (đã bỏ dấu thanh): phụ âm đầu + nguyên âm + phụ âm cuối
_VI_SYLLABLE = re.compile(
    r"(ngh|ng|nh|ch|gh|gi|kh|ph|qu|th|tr|[bcdđghklmnprstvx])?[aăâeêioôơuưy]{1,3}(ch|nh|ng|[cmnpt])?")
_TONE_MARKS = {"̀", "́", "̃", "̉", "̣"}


def _strip_tones(s: str) -> str:
    return unicodedata.normalize("NFC", "".join(
        c for c in unicodedata.normalize("NFD", s) if c not in _TONE_MARKS))


def _is_foreign(core: str) -> bool:
    """Từ không đọc được như âm tiết tiếng Việt (Elden, iPhone, War); bỏ qua số và từ viết tắt (tự đánh vần)."""
    if not core or any(c.isdigit() for c in core) or re.fullmatch(r"[A-Z]{1,4}", core):
        return False
    parts = [p for p in re.split(r"[-'’]", core) if p]
    if not parts or not all(p.isalpha() for p in parts):
        return False
    return any(not _VI_SYLLABLE.fullmatch(_strip_tones(p.lower())) for p in parts)


# Từ nối nằm giữa tên riêng ("Shadow of the Erdtree", "Lord of the Rings")
_CONNECTORS = {"of", "the", "and", "a", "an", "to", "in", "on", "for", "at", "from"}


def unknown_terms(narration: str, lexicon: dict[str, str] | None = None) -> list[str]:
    """Từ/cụm tiếng Anh chưa có cách đọc (không nằm trong từ điển nào), để nhờ Claude phiên âm bổ sung.

    Các từ viết hoa liền nhau được gom thành một cụm ("Elden Ring", "Gears of War") để phiên âm cả tên.
    """
    cores = [_EDGE.match(t).groups() for t in narration.split()]
    entries = _lexicon_entries(lexicon)
    terms: list[str] = []
    run: list[str] = []
    foreign = False

    def end():
        nonlocal foreign
        while run and run[-1].lower() in _CONNECTORS:  # "Shadow of" -> "Shadow"
            run.pop()
        if run and foreign and " ".join(run) not in terms:
            terms.append(" ".join(run))
        run.clear()
        foreign = False

    i = 0
    while i < len(cores):
        match = _match(entries, cores, i)
        if match:
            end()
            i += match[0]
            continue
        lead, core, trail = cores[i]
        is_foreign = _is_foreign(core)
        # Từ thường viết hoa ("Ring", "E-Day") chỉ nối vào cụm đang mở, không tự mở cụm
        joins = run and (core[:1].isupper() or core.lower() in _CONNECTORS) and not any(c.isdigit() for c in core)
        if lead:
            end()
        if is_foreign or joins:
            run.append(core)
            foreign = foreign or is_foreign
        else:
            end()
        if trail:
            end()
        i += 1
    end()
    return terms


def _norm(token: str) -> str:
    return token.strip(PUNCT + "-–").lower()


def align(tokens: list[str], heard: list[Word], total: float) -> list[tuple[float, float]]:
    """Gán thời gian cho từng token dựa trên các từ TTS/whisper trả về (giống tts_engine/engine.py)."""
    times: list[tuple[float, float] | None] = [None] * len(tokens)
    a, b = [_norm(t) for t in tokens], [_norm(w.text) for w in heard]
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = (heard[j1 + k].start, heard[j1 + k].end)
        elif op == "replace":
            s, e = heard[j1].start, heard[j2 - 1].end
            step = (e - s) / (i2 - i1)
            for k in range(i2 - i1):
                times[i1 + k] = (s + k * step, s + (k + 1) * step)
    i = 0
    while i < len(tokens):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(tokens) and times[j] is None:
            j += 1
        s = times[i - 1][1] if i > 0 else 0.0
        e = times[j][0] if j < len(tokens) else total
        e = max(e, s + 0.05 * (j - i))
        step = (e - s) / (j - i)
        for k in range(i, j):
            times[k] = (s + (k - i) * step, s + (k - i + 1) * step)
        i = j
    return times  # type: ignore[return-value]


def display_words(prep: Prepared, heard: list[Word], total: float) -> list[Word]:
    """Căn từ TTS nghe được theo token đọc, rồi chuyển về token hiển thị (giữ chữ gốc cho phụ đề)."""
    spoken_times = align(prep.spoken, heard, total)
    out: list[Word] = []
    for d0, d1, s0, s1 in prep.groups:
        s, e = spoken_times[s0][0], spoken_times[s1 - 1][1]
        step = (e - s) / (d1 - d0)
        out += [Word(prep.display[d0 + k], s + k * step, s + (k + 1) * step) for k in range(d1 - d0)]
    return out
