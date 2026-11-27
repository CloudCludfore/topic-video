"""Tách câu + kiểm kịch bản, dùng chung cho pipeline và tts_worker (không import gì của runner)."""

import re

SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")  # giống vieneu/synth.py
END_RE = re.compile(r"[.!?]$")
WORDS_PER_SEC = 4.5  # khong_trong_luc: 284 chữ / 62.9 s (đã gồm nghỉ giữa câu)
SEC_MIN, SEC_MAX = 15, 300  # độ dài người dùng được nhập (mặc định 40 s; trên 180 s không còn là Shorts)
MAX_SENT_CHARS = 400  # VieNeu nhận tối đa 1000 ký tự, câu dài đọc cũng dở


def tts_sentences(text: str) -> list[str]:
    """Câu gửi VieNeu: tách như vieneu/synth.py."""
    return [s for s in SENT_SPLIT_RE.split(text.strip()) if s.strip()]


def fit_sentences(text: str) -> list[list[str]]:
    """Câu theo cách vieneu/fit.py đọc script.txt: chữ kết thúc bằng . ! ? là hết câu."""
    out, cur = [], []
    for t in text.split():
        cur.append(t)
        if END_RE.search(t):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def estimate_seconds(text: str) -> float:
    return round(len(text.split()) / WORDS_PER_SEC, 1)


def sec_range(target: float | None = None) -> tuple[int, int]:
    """Khoảng độ dài ước tính chấp nhận: quanh độ dài mục tiêu, hoặc rộng khi không biết mục tiêu."""
    if not target:
        return 10, round(SEC_MAX * 1.3) + 5
    return max(10, round(target * 0.7)), round(target * 1.3) + 5


def check(script: str, vieneu_script: str, target: float | None = None) -> list[str]:
    """Trả danh sách lỗi (rỗng = hợp lệ)."""
    errs = []
    lines = [l.strip() for l in script.splitlines() if l.strip()]
    if not lines:
        return ["script.txt rỗng"]
    for i, l in enumerate(lines, 1):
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


if __name__ == "__main__":  # agent WRITER tự kiểm: python scripttext.py script.txt vieneu/script.txt [giây]
    import sys
    a = open(sys.argv[1], encoding="utf-8").read()
    b = open(sys.argv[2], encoding="utf-8").read()
    problems = check(a, b, float(sys.argv[3]) if len(sys.argv) > 3 else None)
    print("\n".join(problems) if problems else
          f"OK: {len(fit_sentences(a))} câu, ước tính {estimate_seconds(a)} s")
    sys.exit(1 if problems else 0)
