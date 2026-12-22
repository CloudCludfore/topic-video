"""Cắt video dài thành nhiều Short dọc 9:16.

analyze_long: video ─► Whisper nghe một lần (mốc từng chữ, lưu words.json)
   ─► có lời gốc (thơ, kịch bản): ghép lời gốc vào mốc của Whisper để phụ đề đúng chữ; mỗi phần lời gốc
      (cách nhau bằng một dòng '---') là một Short
   ─► không có lời gốc: chia ở các khoảng lặng dài, mỗi đoạn từ LONG_MIN_SEGMENT_SEC tới SHORT_MAX_SEC
   (job ở trạng thái "segments": người dùng xem, nghe, sửa mốc, xoá đoạn, rồi bấm Tạo các Short)
create_segment_shorts: mỗi đoạn ─► một thư mục Short bình thường (short.json source="video", cues.json có mốc
   từng chữ, audio.m4a để nghe lại) ─► dùng lại bước sửa phụ đề và dựng của Short (render_short ─► render_clip).

Máy chỉ đề xuất chỗ cắt; người dùng xác nhận. Chưa có bước để Claude tự chọn đoạn hay.
"""

import bisect
import difflib
import functools
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from .config import LONG_MAX_SEC, LONG_MAX_SEGMENTS, LONG_MIN_SEGMENT_SEC, LONG_REFINE_BOUNDARIES, SHORT_MAX_SEC
from .render import FFMPEG, extract_audio, media_info
from .short import CUES_FILE, SHORT_FILE, ShortError
from .transcribe import speech_regions, transcribe_words

LONG_FILE = "long.json"
WORDS_FILE = "words.json"
ALIGNED_FILE = "aligned.json"
MAX_SCRIPT_CHARS = 100_000
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
# Thêm chút lặng trước chữ đầu và sau chữ cuối của đoạn để không cắt cụt hơi
PAD_BEFORE, PAD_AFTER = 0.3, 0.5
# Ghép từng chữ (quy hoạch động) chỉ khi bảng nhỏ hơn chừng này ô; lớn hơn thì tìm neo trước (ghép cả video
# 1 giờ ≈ 9.000 x 9.000 ô bằng Python thì quá chậm)
MAX_GAP_CELLS = 250_000
# Chữ nghe sai ở đầu hoặc cuối dòng chỉ được ghép với chữ lời gốc khi giống nhau ít nhất chừng này (0–1);
# giống ít hơn thì coi như chữ lời gốc không được đọc, chữ Whisper giữ lại ở dòng riêng
EDGE_MIN_SIMILARITY = 0.5
# Cửa sổ nghe lại quanh chỗ cắt (giây trước, giây sau); bỏ chữ nằm sát mép cửa sổ vì có thể bị cắt đôi
REFINE_BEFORE, REFINE_AFTER, REFINE_EDGE, REFINE_MAX_WINDOW = 6.0, 8.0, 0.5, 40.0
# Âm thanh nhỏ dần ở hai đầu Short, nhưng không phủ lên chữ đầu và chữ cuối
FADE_IN_MAX, FADE_OUT_MAX, FADE_MIN = 0.3, 0.8, 0.05

Progress = Callable[[float, str], None]


# ---------- Lời gốc ----------

def parse_script(text: str) -> list[list[str]]:
    """Lời gốc thành các phần, mỗi phần là danh sách dòng. Phần cách nhau bằng dòng chỉ có '---' (3 gạch trở lên)."""
    if len(text) > MAX_SCRIPT_CHARS:
        raise ShortError(f"Lời gốc dài quá {MAX_SCRIPT_CHARS:,} ký tự")
    sections, cur = [], []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if re.fullmatch(r"-{3,}", line):
            if cur:
                sections.append(cur)
            cur = []
        elif line:
            cur.append(line)
    if cur:
        sections.append(cur)
    return sections


def _key(w: str) -> str:
    return re.sub(r"[^\w]", "", w.lower())


@functools.lru_cache(maxsize=200_000)
def _similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


def _sub_cost(a: str, b: str) -> float:
    """0 nếu trùng; chữ nghe gần giống (ước/ướp) rẻ hơn chữ khác hẳn, để ghép đúng cặp chỗ lời gốc lệch."""
    if a == b:
        return 0.0
    return 1.0 - 0.6 * _similarity(a, b)


def _align_gap(ref: list[str], hyp: list[str]) -> list[tuple[str, int | None, int | None]]:
    """Khoảng cách sửa giữa hai dãy chữ (đã chuẩn hoá). Trả về các bước M (trùng), S (thay), D (lời gốc thừa),
    I (Whisper thừa) với chỉ số trong dãy con."""
    n, m = len(ref), len(hyp)
    if n == 0 or m == 0:
        return [("D", i, None) for i in range(n)] + [("I", None, j) for j in range(m)]
    d = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = float(i)
    for j in range(m + 1):
        d[0][j] = float(j)
    for i in range(1, n + 1):
        ri, row, prev = ref[i - 1], d[i], d[i - 1]
        for j in range(1, m + 1):
            row[j] = min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + _sub_cost(ri, hyp[j - 1]))
    ops, i, j = [], n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and math.isclose(d[i][j], d[i - 1][j - 1] + _sub_cost(ref[i - 1], hyp[j - 1])):
            ops.append(("M" if ref[i - 1] == hyp[j - 1] else "S", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i > 0 and math.isclose(d[i][j], d[i - 1][j] + 1):
            ops.append(("D", i - 1, None))
            i -= 1
        else:
            ops.append(("I", None, j - 1))
            j -= 1
    return ops[::-1]


def _anchors(rk: list[str], hk: list[str], n: int) -> list[tuple[int, int]]:
    """Neo kiểu patience diff: cụm n chữ chỉ xuất hiện đúng một lần ở cả hai bên, giữ dãy cặp dài nhất tăng dần
    ở cả hai bên. Đoạn điệp khúc (lặp lại) không thành neo nên không bị ghép nhầm sang lần lặp khác."""
    def unique(seq):
        pos: dict[tuple, list[int]] = {}
        for i in range(len(seq) - n + 1):
            pos.setdefault(tuple(seq[i:i + n]), []).append(i)
        return {g: p[0] for g, p in pos.items() if len(p) == 1}
    a, b = unique(rk), unique(hk)
    pairs = sorted((a[g], b[g]) for g in a.keys() & b.keys())
    # Dãy con tăng dài nhất theo vị trí bên Whisper (patience sorting, O(k log k))
    tails, tail_idx, back = [], [], [-1] * len(pairs)
    for k, (_, j) in enumerate(pairs):
        p = bisect.bisect_left(tails, j)
        if p == len(tails):
            tails.append(j)
            tail_idx.append(k)
        else:
            tails[p], tail_idx[p] = j, k
        back[k] = tail_idx[p - 1] if p else -1
    chain, k = [], tail_idx[-1] if tail_idx else -1
    while k >= 0:
        chain.append(pairs[k])
        k = back[k]
    out, li, lj = [], -1, -1
    for i, j in reversed(chain):
        for d in range(n):
            if i + d > li and j + d > lj:
                out.append((i + d, j + d))
                li, lj = i + d, j + d
    return out


def _align_range(rk: list[str], hk: list[str], i0: int, i1: int, j0: int, j1: int, n: int) -> list[tuple]:
    if (i1 - i0) * (j1 - j0) <= MAX_GAP_CELLS:
        return [(op, None if ri is None else ri + i0, None if hj is None else hj + j0)
                for op, ri, hj in _align_gap(rk[i0:i1], hk[j0:j1])]
    anchors = [(i + i0, j + j0) for i, j in _anchors(rk[i0:i1], hk[j0:j1], n)] if n >= 2 else []
    if not anchors:
        if n > 2:
            return _align_range(rk, hk, i0, i1, j0, j1, n - 1)
        # Không còn neo mà bảng vẫn lớn: không ghép được chỗ này, giữ chữ Whisper
        return [("D", i, None) for i in range(i0, i1)] + [("I", None, j) for j in range(j0, j1)]
    ops, pi, pj = [], i0, j0
    for i, j in anchors:
        ops += _align_range(rk, hk, pi, i, pj, j, n)
        ops.append(("M", i, j))
        pi, pj = i + 1, j + 1
    return ops + _align_range(rk, hk, pi, i1, pj, j1, n)


def align_words(ref: list[str], hyp: list[str]) -> list[tuple[str, int | None, int | None]]:
    """Ghép hai dãy chữ. Ngắn thì ghép từng chữ luôn; dài (cả video) thì tìm neo trước rồi ghép từng chữ giữa các neo."""
    rk, hk = [_key(w) for w in ref], [_key(w) for w in hyp]
    return _align_range(rk, hk, 0, len(rk), 0, len(hk), 4)


def _line_word_times(n_words: int, ref_idx: list[int], pair_of: dict[int, int], hyp: list[dict]) -> list[list[float]]:
    """Mốc từng chữ của một dòng lời gốc: chữ có cặp lấy giờ chữ Whisper; chữ không nghe thấy chia đều khoảng trống."""
    t: list[list[float] | None] = [None] * n_words
    for k, ri in enumerate(ref_idx):
        if ri in pair_of:
            h = hyp[pair_of[ri]]
            t[k] = [h["start"], h["end"]]
    known = [k for k in range(n_words) if t[k]]
    for k in range(n_words):
        if t[k]:
            continue
        prev = max((j for j in known if j < k), default=None)
        nxt = min((j for j in known if j > k), default=None)
        a = t[prev][1] if prev is not None else t[nxt][0] - 0.3
        b = t[nxt][0] if nxt is not None else t[prev][1] + 0.3
        gap = list(range(prev + 1 if prev is not None else 0, nxt if nxt is not None else n_words))
        step = (b - a) / max(len(gap), 1)
        i = gap.index(k)
        t[k] = [a + i * step, a + (i + 1) * step]
    return t  # type: ignore[return-value]


def align_script(sections: list[list[str]], hyp: list[dict]) -> tuple[list[dict], dict]:
    """Ghép lời gốc vào chữ Whisper. Dòng lời gốc được dùng khi ít nhất nửa số chữ khớp y hệt, hoặc khi nó nằm
    liền một khối đúng vị trí (thiếu nhiều nhất 1 chữ); không thì giữ chữ Whisper ở chỗ đó và ghi vào báo cáo.
    Trả về (phụ đề, báo cáo). Mỗi dòng phụ đề: start, end, text, src ('script' hoặc 'whisper'), section, words."""
    lines = [(si, line) for si, sec in enumerate(sections) for line in sec]
    ref, line_of = [], []
    for li, (_, line) in enumerate(lines):
        for w in line.split():
            ref.append(w)
            line_of.append(li)
    ops = align_words(ref, [h["text"] for h in hyp])
    # Chữ lời gốc ở đầu/cuối dòng bị "thay" bằng một chữ Whisper khác hẳn thường là chữ không được đọc
    # (chữ Whisper đó thuộc câu khác): bỏ cặp đó, chữ lời gốc tính là không nghe thấy
    first_of, last_of = {}, {}
    for ri, li in enumerate(line_of):
        first_of.setdefault(li, ri)
        last_of[li] = ri
    by_ref = {ri: k for k, (op, ri, hj) in enumerate(ops) if ri is not None}
    for li in first_of:
        for order in (range(first_of[li], last_of[li] + 1), range(last_of[li], first_of[li] - 1, -1)):
            for ri in order:
                op, _, hj = ops[by_ref[ri]]
                if op == "M" or (op == "S" and _similarity(_key(ref[ri]), _key(hyp[hj]["text"])) >= EDGE_MIN_SIMILARITY):
                    break
                if op == "S":
                    ops[by_ref[ri]] = ("D", ri, None)
                    ops.append(("I", None, hj))
    pair_of = {ri: hj for op, ri, hj in ops if op in "MS"}
    per_line = {li: {"M": [], "S": [], "D": 0} for li in range(len(lines))}
    for op, ri, hj in ops:
        if op == "D":
            per_line[line_of[ri]]["D"] += 1
        elif op in "MS":
            per_line[line_of[ri]][op].append(hj)
    refs_of: dict[int, list[int]] = {li: [] for li in range(len(lines))}
    for ri, li in enumerate(line_of):
        refs_of[li].append(ri)

    used, cues, not_heard, partial = set(), [], [], []
    matched: dict[int, dict] = {}
    for li, (si, line) in enumerate(lines):
        p, n = per_line[li], len(line.split())
        hs = sorted(p["M"] + p["S"])
        by_pos = bool(hs) and hs[-1] - hs[0] + 1 == len(hs) and (
            (p["D"] == 0 and len(p["M"]) >= 1) or (p["D"] == 1 and len(p["M"]) >= 2))
        if hs and (len(p["M"]) * 2 >= n or by_pos):
            times = _line_word_times(n, refs_of[li], pair_of, hyp)
            words = [[w, s, e] for w, (s, e) in zip(line.split(), times)]
            cues.append({"start": words[0][1], "end": words[-1][2], "text": line, "src": "script",
                         "section": si, "words": words})
            matched[li] = cues[-1]
            used.update(hs)
            if len(p["M"]) * 2 < n or p["D"]:
                partial.append(line)
        else:
            not_heard.append(line)
    # Chữ Whisper không thuộc dòng lời gốc nào: giữ nguyên, gom thành dòng ở dấu câu hoặc mỗi 9 chữ
    rest = [h for h in range(len(hyp)) if h not in used]
    runs, cur = [], []
    for h in rest:
        if cur and (h != cur[-1] + 1 or len(cur) >= 9 or hyp[cur[-1]]["text"].endswith((",", ".", "!", "?"))):
            runs.append(cur)
            cur = []
        cur.append(h)
    if cur:
        runs.append(cur)
    left = [{"start": hyp[r[0]]["start"], "end": hyp[r[-1]]["end"],
             "text": " ".join(hyp[h]["text"] for h in r), "src": "whisper", "section": None,
             "words": [[hyp[h]["text"], hyp[h]["start"], hyp[h]["end"]] for h in r]} for r in runs]

    # Dòng lời gốc không ghép được nhưng nằm lọt giữa hai dòng đã ghép, và đúng chỗ đó Whisper nghe ra một cụm
    # chữ dài tương đương (ví dụ "Chim ca trên đồi cao" nghe thành "Chim ra trên đầu"): dùng chữ lời gốc,
    # mốc chia đều trong khoảng của cụm chữ Whisper
    filled = []
    for li, (si, line) in enumerate(lines):
        a, b = matched.get(li - 1), matched.get(li + 1)
        if li in matched or not a or not b or a["section"] != si or b["section"] != si:
            continue
        gap = [c for c in left if c["start"] >= a["end"] - 0.05 and c["end"] <= b["start"] + 0.05]
        n, k = len(line.split()), sum(len(c["words"]) for c in gap)
        if not gap or not n / 2 <= k <= n * 2:
            continue
        s, e = gap[0]["start"], gap[-1]["end"]
        step = (e - s) / n
        words = [[w, round(s + i * step, 3), round(s + (i + 1) * step, 3)] for i, w in enumerate(line.split())]
        cue = {"start": s, "end": e, "text": line, "src": "script", "section": si, "words": words}
        cues.append(cue)
        matched[li] = cue
        left = [c for c in left if c not in gap]
        not_heard.remove(line)
        partial.append(line)
        filled.append(line)
    # Một hai chữ Whisper lọt giữa hai dòng của cùng một phần thường là tiếng vọng, tiếng nhạc nghe nhầm thành
    # chữ: bỏ, để phụ đề không loé lên một chữ lạ
    script_sorted = sorted((c for c in cues if c["src"] == "script"), key=lambda c: c["start"])
    starts = [c["start"] for c in script_sorted]
    dropped = 0
    for c in left:
        k = bisect.bisect_right(starts, c["start"])
        before = script_sorted[k - 1] if k else None
        after = script_sorted[k] if k < len(script_sorted) else None
        if len(c["words"]) <= 2 and before and after and before["section"] == after["section"]:
            dropped += 1
            continue
        cues.append(c)
    cues.sort(key=lambda c: c["start"])
    for a, b in zip(cues, cues[1:]):
        a["end"] = max(a["start"], min(a["end"], b["start"]))
    report = {"script_lines": len(lines), "lines_from_script": len(lines) - len(not_heard),
              "lines_not_heard": not_heard, "lines_partial": partial, "lines_filled": filled,
              "whisper_dropped": dropped}
    return cues, report


def whisper_cues(hyp: list[dict]) -> list[dict]:
    """Không có lời gốc: chữ Whisper gom thành dòng ở dấu câu, chỗ ngừng dài hoặc mỗi 9 chữ."""
    cues, cur = [], []
    for k, h in enumerate(hyp):
        if cur and (len(cur) >= 9 or cur[-1]["text"].endswith((",", ".", "!", "?"))
                    or h["start"] - cur[-1]["end"] > 0.7):
            cues.append(cur)
            cur = []
        cur.append(h)
    if cur:
        cues.append(cur)
    return [{"start": c[0]["start"], "end": c[-1]["end"], "text": " ".join(h["text"] for h in c), "src": "whisper",
             "section": None, "words": [[h["text"], h["start"], h["end"]] for h in c]} for c in cues]


# ---------- Đề xuất chỗ cắt ----------

def _title_of(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def propose_from_script(sections: list[list[str]], cues: list[dict], total: float) -> tuple[list[dict], list[str]]:
    """Mỗi phần lời gốc là một đoạn: từ chữ đầu tới chữ cuối của các dòng thuộc phần đó, thêm chút lặng hai đầu
    (không lấn sang đoạn bên cạnh). Trả về (các đoạn, cảnh báo)."""
    segs, warnings = [], []
    for si, sec in enumerate(sections):
        mine = [c for c in cues if c["section"] == si]
        if not mine:
            warnings.append(f"Phần {si + 1} ({_title_of(sec[0], 40)}): không nghe thấy trong video, bỏ qua")
            continue
        segs.append({"start": mine[0]["start"], "end": mine[-1]["end"], "title": _title_of(sec[0])})
    for k, s in enumerate(segs):
        lo = segs[k - 1]["end"] if k else 0.0
        hi = segs[k + 1]["start"] if k + 1 < len(segs) else total
        s["start"] = round(max(lo, s["start"] - PAD_BEFORE, 0.0), 2)
        s["end"] = round(min(hi, s["end"] + PAD_AFTER, total), 2)
        if s["end"] - s["start"] > SHORT_MAX_SEC:
            warnings.append(f"Đoạn {k + 1} dài {s['end'] - s['start']:.0f} giây, quá {SHORT_MAX_SEC:.0f} giây "
                            "của Short: hãy chia phần đó trong lời gốc hoặc sửa mốc")
    return segs, warnings


def propose_by_pauses(hyp: list[dict], total: float, min_sec: float = LONG_MIN_SEGMENT_SEC,
                      max_sec: float = SHORT_MAX_SEC) -> list[dict]:
    """Không có lời gốc: đi từ đầu video, mỗi đoạn cắt ở chỗ ngừng dài nhất trong khoảng [min_sec, max_sec]
    tính từ đầu đoạn (chỗ ngừng sau dấu chấm được cộng điểm). Đoạn cuối quá ngắn thì gộp vào đoạn trước."""
    if not hyp:
        return []
    segs, i = [], 0
    while i < len(hyp):
        s = hyp[i]["start"]
        best, best_score = None, -1.0
        j = i
        while j < len(hyp) and hyp[j]["end"] - s <= max_sec:
            if hyp[j]["end"] - s >= min_sec:
                gap = (hyp[j + 1]["start"] - hyp[j]["end"]) if j + 1 < len(hyp) else 10.0
                score = gap + (0.5 if hyp[j]["text"].endswith((".", "!", "?")) else 0.0)
                if score > best_score:
                    best, best_score = j, score
            j += 1
        if best is None:  # không có chỗ nào trong khoảng: lấy chữ cuối còn vừa max_sec (ít nhất 1 chữ)
            best = max(i, j - 1)
        segs.append([i, best])
        i = best + 1
    if len(segs) > 1:
        a, b = segs[-2], segs[-1]
        if hyp[b[1]]["end"] - hyp[b[0]]["start"] < min_sec and hyp[b[1]]["end"] - hyp[a[0]]["start"] <= max_sec:
            segs[-2:] = [[a[0], b[1]]]
    out = []
    for a, b in segs:
        prev_end = hyp[a - 1]["end"] if a else 0.0
        next_start = hyp[b + 1]["start"] if b + 1 < len(hyp) else total
        start = max(prev_end, hyp[a]["start"] - PAD_BEFORE, 0.0)
        end = min(next_start, hyp[b]["end"] + PAD_AFTER, total)
        out.append({"start": round(start, 2), "end": round(end, 2),
                    "title": _title_of(" ".join(h["text"] for h in hyp[a:min(b + 1, a + 14)]))})
    return out


def validate_segments(items, total: float) -> list[dict]:
    """Đoạn người dùng gửi lên sau khi sửa: mỗi đoạn 1 giây tới SHORT_MAX_SEC, nằm trong video."""
    if not isinstance(items, list) or not 1 <= len(items) <= LONG_MAX_SEGMENTS:
        raise ShortError(f"Cần từ 1 đến {LONG_MAX_SEGMENTS} đoạn")
    out = []
    for k, it in enumerate(items, 1):
        try:
            start, end = float(it["start"]), float(it["end"])
            title = " ".join(str(it.get("title", "")).split())[:200]
        except (KeyError, TypeError, ValueError):
            raise ShortError(f"Đoạn {k} thiếu giờ bắt đầu/kết thúc")
        if not (0 <= start < end <= total + 0.05):
            raise ShortError(f"Đoạn {k} có giờ không hợp lệ ({start:g}s → {end:g}s, video dài {total:.1f}s)")
        if end - start < 1:
            raise ShortError(f"Đoạn {k} ngắn quá (dưới 1 giây)")
        if end - start > SHORT_MAX_SEC:
            raise ShortError(f"Đoạn {k} dài {end - start:.0f} giây, quá {SHORT_MAX_SEC:.0f} giây của Short")
        out.append({"start": round(start, 3), "end": round(min(end, total), 3), "title": title})
    return out


def refine_windows(segs: list[dict], total: float) -> list[tuple[float, float]]:
    """Các khoảng cần nghe lại: quanh mỗi chỗ nối giữa hai đoạn liền nhau, gộp khoảng chồng nhau."""
    wins: list[list[float]] = []
    for a, b in zip(segs, segs[1:]):
        lo, hi = min(a["end"], b["start"]), max(a["end"], b["start"])
        w0, w1 = max(0.0, lo - REFINE_BEFORE), min(total, hi + REFINE_AFTER)
        if w1 - w0 > REFINE_MAX_WINDOW:  # hai đoạn cách xa nhau: nghe quanh đầu đoạn sau là đủ
            w0, w1 = max(0.0, b["start"] - REFINE_BEFORE), min(total, b["start"] + REFINE_AFTER)
        if wins and w0 <= wins[-1][1]:
            wins[-1][1] = max(wins[-1][1], w1)
        else:
            wins.append([w0, w1])
    return [(round(a, 3), round(b, 3)) for a, b in wins]


def _cut_wav(video: Path, start: float, duration: float, out: Path) -> None:
    r = subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i",
                        str(video), "-vn", "-ac", "1", "-ar", "16000", str(out)], capture_output=True, text=True)
    if r.returncode != 0:
        raise ShortError(f"Không tách được âm thanh để nghe lại: {r.stderr[-300:]}")


def refine_hyp(video: Path, hyp: list[dict], windows: list[tuple[float, float]], keywords: list[str],
               total: float) -> tuple[list[dict], int]:
    """Whisper nghe cả video hay dồn chữ đầu tiên sau đoạn nhạc dài sát vào chữ trước (ví dụ tên bài thơ ghi ở
    84,56 giây trong khi thật ra đọc ở 88,57), làm Short sau dính chữ của Short trước. Nghe lại từng cửa sổ ngắn
    và thay mốc chữ trong cửa sổ bằng mốc nghe lại. Trả về (chữ đã sửa, số cửa sổ đã thay)."""
    changed = 0
    with tempfile.TemporaryDirectory() as td:
        for k, (w0, w1) in enumerate(windows):
            wav = Path(td) / f"w{k}.wav"
            _cut_wav(video, w0, w1 - w0, wav)
            local = [{"text": w.text, "start": round(w.start + w0, 3), "end": round(w.end + w0, 3)}
                     for w in transcribe_words(wav, keywords)]
            lo = w0 if w0 <= 0 else w0 + REFINE_EDGE
            hi = w1 if w1 >= total else w1 - REFINE_EDGE
            inner = [w for w in local if w["start"] >= lo and w["end"] <= hi]
            if not inner:  # nghe lại không ra chữ nào: giữ nguyên mốc cũ
                continue
            hyp = [w for w in hyp if not lo <= w["start"] <= hi] + inner
            hyp.sort(key=lambda w: w["start"])
            changed += 1
    return hyp, changed


def fix_line_starts(cues: list[dict], regions: list[tuple[float, float]]) -> int:
    """Chữ đầu dòng lời gốc mà Whisper dồn vào cuối đoạn nói trước (kết thúc giữa đoạn nhạc, chữ thứ hai nằm
    sau đoạn nhạc) được dời tới chỗ giọng nói bắt đầu lại. Chỉ xét chữ đầu dòng: chữ cuối dòng kéo dài là bình
    thường. Trả về số dòng đã sửa."""
    if not regions:
        return 0
    starts = [r[0] for r in regions]

    def in_speech(t: float) -> bool:
        k = bisect.bisect_right(starts, t + 0.15) - 1
        return k >= 0 and regions[k][1] + 0.15 >= t

    fixed = 0
    for c in cues:
        w = c.get("words") or []
        if c.get("src") != "script" or len(w) < 2:
            continue
        first, second = w[0], w[1]
        if in_speech(first[2]):
            continue
        k = bisect.bisect_right(starts, first[2])
        if k >= len(regions) or regions[k][0] > second[1] + 0.3:
            continue
        s = round(min(regions[k][0], second[1] - 0.05), 3)
        if s <= first[1] + 0.5:
            continue
        first[1], first[2] = s, round(max(s + 0.05, min(s + min(first[2] - first[1], 0.6), second[1])), 3)
        c["start"] = s
        fixed += 1
    return fixed


def clip_fades(cues: list[dict], duration: float) -> list[float]:
    """Độ dài nhỏ dần đầu/cuối (giây) cho một đoạn, không phủ lên chữ đầu và chữ cuối."""
    times = [(w[1], w[2]) for c in cues for w in (c.get("words") or [[c["text"], c["start"], c["end"]]])]
    if not times:
        return [FADE_IN_MAX, FADE_OUT_MAX]
    first, last = min(t[0] for t in times), max(t[1] for t in times)
    return [round(min(FADE_IN_MAX, max(FADE_MIN, first)), 3),
            round(min(FADE_OUT_MAX, max(FADE_MIN, duration - last)), 3)]


def segment_cues(cues: list[dict], start: float, end: float) -> list[dict]:
    """Phụ đề của một đoạn, giờ tính từ đầu đoạn. Dòng nằm vắt qua mép đoạn chỉ giữ các chữ nằm trong đoạn."""
    out = []
    for c in cues:
        words = [w for w in c["words"] if w[1] >= start - 0.05 and w[2] <= end + 0.05]
        if not words:
            continue
        whole = len(words) == len(c["words"])
        text = c["text"] if whole else " ".join(w[0] for w in words)
        s = max(words[0][1], start) - start
        e = min(words[-1][2], end) - start
        out.append({"start": round(max(s, 0.0), 3), "end": round(max(e, s + 0.1), 3), "text": text,
                    "words": [[w[0], round(max(w[1] - start, 0.0), 3), round(min(w[2], end) - start, 3)]
                              for w in words]})
    return out


# ---------- Lưu trạng thái ----------

def long_info(work_dir: Path) -> dict:
    try:
        return json.loads((work_dir / LONG_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ShortError("Không tìm thấy thông tin video dài trong thư mục job")


def save_long_info(work_dir: Path, info: dict) -> None:
    (work_dir / LONG_FILE).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")


def is_long(work_dir: Path) -> bool:
    return (work_dir / LONG_FILE).exists()


def check_video(path: Path) -> dict:
    """Video phải có cả hình và tiếng, không dài quá LONG_MAX_SEC."""
    meta = media_info(path)
    if not meta["has_video"]:
        raise ShortError("File không có hình (cần một video)")
    if not meta["has_audio"]:
        raise ShortError("Video không có tiếng nên không làm phụ đề hay tìm chỗ cắt được")
    if not meta["duration"]:
        raise ShortError("Không đọc được độ dài video")
    if meta["duration"] > LONG_MAX_SEC:
        raise ShortError(f"Video dài {meta['duration'] / 60:.0f} phút, quá giới hạn {LONG_MAX_SEC / 60:.0f} phút")
    return meta


# ---------- Hai bước chính ----------

def analyze_long(work_dir: Path, video: Path, title: str, script: str, keywords: list[str], metadata: bool,
                 sub_style: str, progress: Progress = lambda p, m: None) -> dict:
    """Bước 1: nghe video, ghép lời gốc (nếu có), đề xuất chỗ cắt. Lưu long.json ở trạng thái 'segments'."""
    meta = check_video(video)
    total = float(meta["duration"])
    sections = parse_script(script) if script.strip() else []
    info = {"title": title, "video": str(video.resolve()), "video_sec": round(total, 3), "width": meta["width"],
            "height": meta["height"], "keywords": keywords, "metadata": metadata, "sub_style": sub_style,
            "has_script": bool(sections), "stage": "analyzing", "segments": [], "children": [], "report": {}}
    save_long_info(work_dir, info)

    cache = work_dir / WORDS_FILE
    if cache.exists():
        hyp = json.loads(cache.read_text(encoding="utf-8"))
    else:
        progress(0.05, f"Whisper đang nghe video ({total / 60:.0f} phút), có thể lâu...")
        hyp = [{"text": w.text, "start": round(w.start, 3), "end": round(w.end, 3)}
               for w in transcribe_words(video, keywords)]
        cache.write_text(json.dumps(hyp, ensure_ascii=False), encoding="utf-8")
    if not hyp:
        raise ShortError("Whisper không nghe thấy lời nào trong video")

    def propose(words: list[dict]) -> tuple[list[dict], dict, list[dict], list[str]]:
        if sections:
            cues, report = align_script(sections, words)
            segs, warnings = propose_from_script(sections, cues, total)
            return cues, report, segs, warnings
        return whisper_cues(words), {}, propose_by_pauses(words, total), []

    progress(0.8, "Đang ghép lời và đề xuất chỗ cắt...")
    cues, report, segs, warnings = propose(hyp)
    refined = 0
    if LONG_REFINE_BOUNDARIES and len(segs) > 1:
        progress(0.85, f"Đang nghe lại {len(segs) - 1} chỗ cắt cho chính xác...")
        hyp, refined = refine_hyp(video, hyp, refine_windows(segs, total), keywords, total)
        if refined:
            cues, report, segs, warnings = propose(hyp)
    fixed = 0
    if sections:
        progress(0.92, "Đang dò chỗ có giọng nói để chỉnh đầu dòng...")
        fixed = fix_line_starts(cues, speech_regions(video))
        if fixed:
            segs, warnings = propose_from_script(sections, cues, total)
    report["line_starts_fixed"] = fixed
    (work_dir / ALIGNED_FILE).write_text(json.dumps(cues, ensure_ascii=False), encoding="utf-8")
    report["warnings"] = warnings
    report["words"] = len(hyp)
    report["boundaries_refined"] = refined
    info.update(segments=segs[:LONG_MAX_SEGMENTS], report=report, stage="segments")
    if len(segs) > LONG_MAX_SEGMENTS:
        report["warnings"].append(f"Chỉ giữ {LONG_MAX_SEGMENTS} đoạn đầu")
    save_long_info(work_dir, info)
    progress(1.0, "Xem các đoạn, sửa mốc nếu cần, rồi bấm Tạo các Short")
    return info


def create_segment_shorts(work_dir: Path, segments: list[dict], output_dir: Path, new_id: Callable[[], str],
                          progress: Progress = lambda p, m: None) -> list[dict]:
    """Bước 2: mỗi đoạn thành một thư mục Short ở trạng thái 'review' (chờ sửa phụ đề rồi dựng).
    Trả về [{id, title}]. Video gốc không bị chép, Short trỏ tới nó bằng đường dẫn."""
    info = long_info(work_dir)
    video = Path(info["video"])
    cues = json.loads((work_dir / ALIGNED_FILE).read_text(encoding="utf-8"))
    created = []
    for k, seg in enumerate(segments):
        progress(k / len(segments), f"Đang tách đoạn {k + 1}/{len(segments)}...")
        cid = new_id()
        d = output_dir / cid
        d.mkdir(parents=True)
        dur = seg["end"] - seg["start"]
        extract_audio(video, seg["start"], dur, d / "audio.m4a")
        title = seg["title"] or f"{info['title'] or 'Video dài'} – phần {k + 1}"
        seg_cues = segment_cues(cues, seg["start"], seg["end"])
        (d / CUES_FILE).write_text(json.dumps(seg_cues, ensure_ascii=False), encoding="utf-8")
        short = {"title": title, "audio": "audio.m4a", "audio_sec": round(dur, 3), "source": "video",
                 "video": info["video"], "clip": [seg["start"], seg["end"]], "fades": clip_fades(seg_cues, dur),
                 "sub_style": info["sub_style"],
                 "keywords": info["keywords"], "metadata": info["metadata"], "parent": work_dir.name,
                 "subtitles": "aligned" if info.get("has_script") else "whisper", "stage": "review"}
        (d / SHORT_FILE).write_text(json.dumps(short, ensure_ascii=False, indent=2), encoding="utf-8")
        created.append({"id": cid, "title": title})
    info["segments"] = segments
    info["children"] = info.get("children", []) + [c["id"] for c in created]
    info["stage"] = "shorts"
    save_long_info(work_dir, info)
    progress(1.0, f"Đã tạo {len(created)} Short, chờ sửa phụ đề")
    return created
