"""Worker TTS chạy trong venv Python 3.12 riêng (PyTorch CUDA): F5-TTS tiếng Việt + faster-whisper.

Gọi: python engine.py job.json result.json
job.json:    {"ref_audio": "...wav", "ref_text": "..." | null, "speed": 1.0,
              "items": [{"text": "...", "out": "...wav"}]}
result.json: {"ref_text": "...", "items": [{"out": "...", "words": [{"text", "start", "end"}]}]}

Nạp model một lần cho cả video. Mốc thời gian từng từ lấy bằng faster-whisper trên audio vừa tạo,
rồi căn lại theo đúng các token của lời thoại gốc (giữ nguyên chính tả + dấu câu cho phụ đề).
"""

import difflib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CKPT = HERE / "models" / "vi" / "model_last.pt"
VOCAB = HERE / "models" / "vi" / "vocab.txt"
WHISPER_MODEL = "large-v3-turbo"
PUNCT = ".,;:!?\"'()…“”«»-–"


def norm(token: str) -> str:
    return token.strip(PUNCT).lower()


def post_process(text: str) -> str:
    """Chuẩn hóa như repo F5-TTS-Vietnamese: gộp dấu câu lặp, bỏ ngoặc kép, viết thường."""
    text = text.replace('"', "").replace("“", "").replace("”", "")
    for a, b in ((". .", "."), ("..", "."), (", ,", ","), (",,", ",")):
        text = text.replace(a, b)
    text = " ".join(text.split())
    if text and text[-1] not in ".!?…":
        text += "."  # F5-TTS hay nuốt từ cuối nếu câu không có dấu kết thúc
    return text.lower()


def align(narration: str, heard: list[tuple[str, float, float]], total: float) -> list[dict]:
    """Gán thời gian cho từng token của narration dựa trên các từ whisper nghe được."""
    tokens = narration.split()
    times: list[tuple[float, float] | None] = [None] * len(tokens)
    a = [norm(t) for t in tokens]
    b = [norm(w) for w, _, _ in heard]
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = heard[j1 + k][1:]
        elif op == "replace":
            # vd số "90" whisper nghe thành "chín mươi": chia đều khoảng thời gian cho các token
            s, e = heard[j1][1], heard[j2 - 1][2]
            step = (e - s) / (i2 - i1)
            for k in range(i2 - i1):
                times[i1 + k] = (s + k * step, s + (k + 1) * step)

    # Token whisper bỏ sót: nội suy giữa hai token lân cận đã có thời gian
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
    return [{"text": t, "start": round(s, 3), "end": round(e, 3)} for t, (s, e) in zip(tokens, times)]


def main() -> None:
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result_path = Path(sys.argv[2])

    import soundfile as sf
    from f5_tts.api import F5TTS
    from faster_whisper import WhisperModel

    whisper = WhisperModel(WHISPER_MODEL, device="cuda", compute_type="float16")

    def transcribe(path: str) -> list[tuple[str, float, float]]:
        segments, _ = whisper.transcribe(path, language="vi", word_timestamps=True, beam_size=5,
                                         vad_filter=False, condition_on_previous_text=False)
        return [(w.word.strip(), w.start, w.end) for seg in segments for w in (seg.words or [])
                if w.word.strip()]

    ref_text = (job.get("ref_text") or "").strip()
    if not ref_text:
        ref_text = " ".join(w for w, _, _ in transcribe(job["ref_audio"]))
    tts = F5TTS(model="F5TTS_Base", ckpt_file=str(CKPT), vocab_file=str(VOCAB))

    out_items = []
    for item in job["items"]:
        wav, sr, _ = tts.infer(job["ref_audio"], post_process(ref_text), post_process(item["text"]),
                               speed=float(job.get("speed", 1.0)), show_info=lambda *a: None,
                               progress=None, seed=1234)
        sf.write(item["out"], wav, sr)
        words = align(item["text"], transcribe(item["out"]), len(wav) / sr)
        out_items.append({"out": item["out"], "words": words})
        print(f"done {Path(item['out']).name}", flush=True)

    result_path.write_text(json.dumps({"ref_text": ref_text, "items": out_items}, ensure_ascii=False),
                           encoding="utf-8")


if __name__ == "__main__":
    main()
