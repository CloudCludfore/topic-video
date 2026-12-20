"""Tách câu + kiểm kịch bản (1 giọng hoặc đối thoại [NHAN_VAT]), dùng chung cho pipeline và tts_worker."""

import re

SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")  # giống vieneu/synth.py
END_RE = re.compile(r"[.!?]$")
SPEAKER_RE = re.compile(r"^\[([A-Za-z0-9_]{1,24})\]\s*(.*)$")
NARRATOR_KEYS = {"ke", "narrator"}
WORDS_PER_SEC = 4.5  # khong_trong_luc: 284 chữ / 62.9 s (đã gồm nghỉ giữa câu)
SEC_MIN, SEC_MAX = 15, 300  # độ dài người dùng được nhập (mặc định 40 s; trên 180 s không còn là Shorts)
MAX_SENT_CHARS = 400  # VieNeu nhận tối đa 1000 ký tự, câu dài đọc cũng dở
MAX_NARRATOR_RATIO = 0.40  # kịch bản đối thoại: người dẫn chuyện [KE] tối đa ~40% số dòng (mục tiêu ~20%)


def parse_line(line: str) -> tuple[str | None, str]:
    """Tách nhãn [SPEAKER] đầu dòng (chuẩn hoá chữ thường, 'narrator' -> 'ke') và phần lời thoại."""
    s = line.strip()
    m = SPEAKER_RE.match(s)
    if not m:
        return None, s
    spk = m.group(1).lower()
    if spk in NARRATOR_KEYS:
        spk = "ke"
    return spk, m.group(2).strip()


def parse_dialogue(text: str) -> list[tuple[str | None, str]]:
    """Danh sách (speaker | None, lời) cho từng dòng không rỗng."""
    return [parse_line(l) for l in text.splitlines() if l.strip()]


def has_speakers(text: str) -> bool:
    """True nếu kịch bản có ít nhất một dòng gắn nhãn [SPEAKER]."""
    return any(spk is not None for spk, _ in parse_dialogue(text))


def strip_speakers(text: str) -> str:
    """Bỏ nhãn [SPEAKER] đầu mỗi dòng (trả về văn bản sạch để đưa vào fit.py, đếm chữ, so trùng)."""
    lines = [body for _, body in parse_dialogue(text) if body]
    return "\n".join(lines) + ("\n" if lines else "")


def tts_sentences(text: str) -> list[str]:
    """Câu gửi VieNeu: tách như vieneu/synth.py (đã bỏ nhãn [SPEAKER] nếu có)."""
    clean = strip_speakers(text) if has_speakers(text) else text
    return [s for s in SENT_SPLIT_RE.split(clean.strip()) if s.strip()]


def fit_sentences(text: str) -> list[list[str]]:
    """Câu theo cách vieneu/fit.py đọc script.txt: chữ kết thúc bằng . ! ? là hết câu."""
    clean = strip_speakers(text) if has_speakers(text) else text
    out, cur = [], []
    for t in clean.split():
        cur.append(t)
        if END_RE.search(t):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def estimate_seconds(text: str) -> float:
    clean = strip_speakers(text) if has_speakers(text) else text
    return round(len(clean.split()) / WORDS_PER_SEC, 1)


def sec_range(target: float | None = None) -> tuple[int, int]:
    """Khoảng độ dài ước tính chấp nhận: quanh độ dài mục tiêu, hoặc rộng khi không biết mục tiêu."""
    if not target:
        return 10, round(SEC_MAX * 1.3) + 5
    return max(10, round(target * 0.7)), round(target * 1.3) + 5


def check(script: str, vieneu_script: str, target: float | None = None, dialogue: bool = False) -> list[str]:
    """Trả danh sách lỗi (rỗng = hợp lệ). dialogue=True bắt buộc định dạng đối thoại [SPEAKER]."""
    errs = []
    raw_lines = [l.strip() for l in script.splitlines() if l.strip()]
    if not raw_lines:
        return ["script.txt rỗng"]
    use_dialogue = dialogue or has_speakers(script)
    parsed_a = [parse_line(l) for l in raw_lines]
    parsed_b = parse_dialogue(vieneu_script)
    if use_dialogue:
        for i, (spk, body) in enumerate(parsed_a, 1):
            if not spk:
                errs.append(f"script.txt dòng {i} thiếu nhãn nhân vật [NHAN_VAT] (ví dụ [KE], [BO], [TUN])")
            if not body:
                errs.append(f"script.txt dòng {i} không có lời sau nhãn [{(spk or '').upper()}]")
                continue
            if not END_RE.search(body):
                errs.append(f"script.txt dòng {i} không kết thúc bằng . ! ?")
            if len(fit_sentences(body)) != 1:
                errs.append(f"script.txt dòng {i} chứa nhiều hơn một câu")
        speakers_a = [spk for spk, _ in parsed_a if spk]
        distinct_chars = {spk for spk in speakers_a if spk != "ke"}
        if dialogue and len(distinct_chars) < 2:
            errs.append("Kịch bản đối thoại cần ít nhất 2 nhân vật đối đáp nhau (ngoài [KE])")
        if dialogue and speakers_a:
            ke_ratio = sum(1 for spk in speakers_a if spk == "ke") / len(speakers_a)
            if ke_ratio > MAX_NARRATOR_RATIO:
                errs.append(f"Lời dẫn [KE] chiếm {round(ke_ratio * 100)}% (> {round(MAX_NARRATOR_RATIO * 100)}%); "
                            "cần tăng đối thoại giữa các nhân vật")
        if has_speakers(vieneu_script):
            if len(parsed_a) == len(parsed_b):
                for i, ((sa, _), (sb, _)) in enumerate(zip(parsed_a, parsed_b), 1):
                    if sa != sb:
                        errs.append(f"Dòng {i}: nhãn nhân vật lệch giữa script.txt ([{(sa or '').upper()}]) "
                                    f"và vieneu/script.txt ([{(sb or '').upper()}])")
                        break
    else:
        for i, l in enumerate(raw_lines, 1):
            if not END_RE.search(l):
                errs.append(f"script.txt dòng {i} không kết thúc bằng . ! ?")
            if len(fit_sentences(l)) != 1:
                errs.append(f"script.txt dòng {i} chứa nhiều hơn một câu")
    a, b = fit_sentences(script), tts_sentences(vieneu_script)
    if len(a) != len(b):
        errs.append(f"script.txt có {len(a)} câu, vieneu/script.txt có {len(b)} câu (phải bằng nhau)")
    if any(len(s) > MAX_SENT_CHARS for s in b):
        errs.append(f"vieneu/script.txt có câu dài quá {MAX_SENT_CHARS} ký tự")
    sec = estimate_seconds(script)
    lo, hi = sec_range(target)
    if not lo <= sec <= hi:
        errs.append(f"Độ dài ước tính {sec} s, ngoài khoảng {lo}–{hi} s")
    return errs


if __name__ == "__main__":  # agent WRITER tự kiểm: python scripttext.py script.txt vieneu/script.txt [giây] [--dialogue]
    import sys
    args = [x for x in sys.argv[1:] if x != "--dialogue"]
    is_dlg = "--dialogue" in sys.argv[1:]
    a = open(args[0], encoding="utf-8").read()
    b = open(args[1], encoding="utf-8").read()
    target = float(args[2]) if len(args) > 2 else None
    problems = check(a, b, target, dialogue=is_dlg)
    print("\n".join(problems) if problems else
          f"OK: {len(fit_sentences(a))} câu, ước tính {estimate_seconds(a)} s")
    sys.exit(1 if problems else 0)
