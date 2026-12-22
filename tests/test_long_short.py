"""Kiểm thử cắt video dài thành nhiều Short (app/long_short.py) và phụ đề karaoke.
Chạy: python -m unittest discover -s tests -t . -v

Không cần mạng, không cần model Whisper (thay bằng danh sách chữ giả), không gọi Claude.
"""

import json
import random
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from app import long_short as ls
from app.render import FFMPEG, measure_loudness, media_info, split_karaoke, write_ass
from app.short import ShortError, cues_from_json, draft_cues, render_short, restore_words, short_info, short_stage
from app.tts import Cue, Word

POEM_A = ["Sáng nay trời trong xanh", "Gió đưa hương lúa thơm"]
POEM_B = ["Em đi học sớm mai", "Qua cánh đồng mùa gặt"]
SCRIPT = "\n".join(POEM_A) + "\n---\n" + "\n".join(POEM_B)


def words_at(text: str, start: float, step: float = 0.4) -> list[dict]:
    return [{"text": w, "start": round(start + i * step, 3), "end": round(start + i * step + step * 0.8, 3)}
            for i, w in enumerate(text.split())]


def fake_hyp() -> list[dict]:
    """Whisper giả cho video 12 giây: bài A ở 0,5–4 s, lời dẫn lạ ở 4,5 s, bài B ở 6–9,5 s.
    Có chữ nghe sai (hương -> hưởng, mùa -> màu) và một chữ không nghe thấy (thơm)."""
    return (words_at("Sáng nay trời trong xanh", 0.5) + words_at("Gió đưa hưởng lúa", 2.6)
            + words_at("xin chào", 4.5) + words_at("Em đi học sớm mai", 6.0)
            + words_at("Qua cánh đồng màu gặt", 8.1))


def make_video(path: Path, sec: float = 12.0, volume: float = 0.05) -> None:
    """Video mẫu 16:9 có tiếng nhỏ (giả video quay điện thoại, tiếng chưa chuẩn âm lượng)."""
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=size=1280x720:rate=30:duration={sec}",
                    "-f", "lavfi", "-i", f"sine=frequency=330:duration={sec}", "-af", f"volume={volume}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(path)], check=True)


class TestScriptAndAlign(unittest.TestCase):
    def test_parse_script_sections(self):
        self.assertEqual(ls.parse_script("a b\n\n  c   d \n----\n\ne\n---\n"), [["a b", "c d"], ["e"]])
        self.assertEqual(ls.parse_script(""), [])
        with self.assertRaises(ShortError):
            ls.parse_script("x" * (ls.MAX_SCRIPT_CHARS + 1))

    def test_align_uses_script_words_and_whisper_times(self):
        sections = ls.parse_script(SCRIPT)
        cues, report = ls.align_script(sections, fake_hyp())
        texts = [c["text"] for c in cues]
        # Dòng lời gốc thay chữ nghe sai; lời dẫn không có trong lời gốc vẫn giữ chữ Whisper
        self.assertEqual(texts, ["Sáng nay trời trong xanh", "Gió đưa hương lúa thơm", "xin chào",
                                 "Em đi học sớm mai", "Qua cánh đồng mùa gặt"])
        self.assertEqual([c["src"] for c in cues], ["script", "script", "whisper", "script", "script"])
        self.assertEqual([c["section"] for c in cues], [0, 0, None, 1, 1])
        self.assertEqual(report["lines_from_script"], 4)
        self.assertEqual(report["lines_not_heard"], [])
        self.assertIn("Gió đưa hương lúa thơm", report["lines_partial"])
        # Chữ nghe sai lấy đúng mốc của chữ Whisper; chữ không nghe thấy ("thơm") nằm sau chữ trước nó
        line = cues[1]["words"]
        self.assertEqual(line[2][0], "hương")
        self.assertAlmostEqual(line[2][1], 3.4)
        self.assertGreaterEqual(line[4][1], line[3][2] - 1e-6)
        for c in cues:
            self.assertLessEqual(c["start"], c["end"])

    def test_misheard_line_between_lines_uses_script_and_noise_is_dropped(self):
        # Ví dụ: "Chim ca trên đồi cao" nghe thành "Chim ra trên đầu"; giữa hai dòng có tiếng vọng "tàm"
        sections = [["Mây trôi về phía núi", "Chim ca trên đồi cao", "Sáng nay trời trong xanh",
                     "Gió đưa hương lúa thơm"]]
        hyp = (words_at("Mây trôi về phía núi", 0.0) + words_at("Chim ra trên đầu", 2.5)
               + words_at("Sáng nay trời trong xanh", 4.5) + words_at("tàm", 6.6)
               + words_at("Gió đưa hương lúa thơm", 7.2))
        cues, report = ls.align_script(sections, hyp)
        self.assertEqual([c["text"] for c in cues], sections[0])
        self.assertEqual(report["lines_filled"], ["Chim ca trên đồi cao"])
        self.assertEqual(report["lines_not_heard"], [])
        self.assertEqual(report["whisper_dropped"], 1)
        filled = cues[1]
        self.assertAlmostEqual(filled["start"], 2.5)
        self.assertEqual(len(filled["words"]), 5)

    def test_line_not_in_video_is_reported(self):
        sections = [["Sáng nay trời trong xanh"], ["một dòng hoàn toàn khác không ai đọc"]]
        cues, report = ls.align_script(sections, words_at("Sáng nay trời trong xanh", 0.0))
        self.assertEqual(report["lines_not_heard"], ["một dòng hoàn toàn khác không ai đọc"])
        segs, warnings = ls.propose_from_script(sections, cues, 5.0)
        self.assertEqual(len(segs), 1)
        self.assertTrue(any("Phần 2" in w for w in warnings))

    def test_long_alignment_is_fast_and_handles_refrains(self):
        # Khoảng 1 giờ nói (9.000 chữ từ 400 chữ hay dùng), 5% chữ nghe sai, và một điệp khúc lặp 20 lần
        rnd = random.Random(7)
        pool = [f"t{k}" for k in range(400)]
        refrain = "con ơi con ngủ cho ngoan".split()
        script = []
        while len(script) < 9000:
            script += [rnd.choice(pool) for _ in range(rnd.randint(150, 600))] + refrain
        hyp = [{"text": ("sai" if i % 20 == 7 else w), "start": i * 0.4, "end": i * 0.4 + 0.3}
               for i, w in enumerate(script)]
        lines = [" ".join(script[i:i + 8]) for i in range(0, len(script), 8)]
        t = time.time()
        cues, report = ls.align_script([lines], hyp)
        self.assertLess(time.time() - t, 30)
        self.assertEqual(report["lines_from_script"], len(lines))
        # Mỗi dòng nhận đúng mốc của chính nó, không bị ghép sang lần lặp khác của điệp khúc
        script_cues = [c for c in cues if c["src"] == "script"]
        self.assertEqual(len(script_cues), len(lines))
        for k, c in enumerate(script_cues):
            self.assertAlmostEqual(c["start"], 8 * k * 0.4, delta=0.5, msg=c["text"])


class TestProposeAndValidate(unittest.TestCase):
    def test_from_script_pads_without_overlap(self):
        sections = ls.parse_script(SCRIPT)
        cues, _ = ls.align_script(sections, fake_hyp())
        segs, warnings = ls.propose_from_script(sections, cues, 12.0)
        self.assertEqual(warnings, [])
        self.assertEqual([s["title"] for s in segs], ["Sáng nay trời trong xanh", "Em đi học sớm mai"])
        self.assertAlmostEqual(segs[0]["start"], 0.2)
        self.assertLessEqual(segs[0]["end"], segs[1]["start"])
        self.assertAlmostEqual(segs[1]["start"], 5.7)

    def test_by_pauses_cuts_at_long_pauses_within_limits(self):
        hyp, t = [], 0.0
        for k in range(40):  # 40 câu, mỗi câu 10 chữ x 0,4 s; câu thứ 5, 10, ... nghỉ 1,5 s, còn lại 0,3 s
            hyp += words_at(" ".join(["lời"] * 9 + ["hết."]), t)
            t = hyp[-1]["end"] + (1.5 if k % 5 == 4 else 0.3)
        segs = ls.propose_by_pauses(hyp, t + 1, min_sec=20, max_sec=60)
        self.assertGreater(len(segs), 3)
        for s in segs:
            self.assertLessEqual(s["end"] - s["start"], 60 + ls.PAD_AFTER + ls.PAD_BEFORE)
        for a, b in zip(segs, segs[1:]):
            self.assertLessEqual(a["end"], b["start"])
        # Chỗ cắt rơi vào khoảng nghỉ dài 1,5 s
        long_gaps = {round(hyp[i]["end"], 2) for i in range(len(hyp) - 1) if hyp[i + 1]["start"] - hyp[i]["end"] > 1}
        cut_after = [round(s["end"] - ls.PAD_AFTER, 2) for s in segs[:-1]]
        self.assertTrue(all(c in long_gaps for c in cut_after), (cut_after, sorted(long_gaps)))

    def test_by_pauses_never_empty_on_continuous_speech(self):
        hyp = [{"text": "a", "start": i * 0.3, "end": i * 0.3 + 0.3} for i in range(2000)]  # nói liền 10 phút
        segs = ls.propose_by_pauses(hyp, 600, min_sec=20, max_sec=60)
        self.assertTrue(segs)
        self.assertTrue(all(s["end"] - s["start"] <= 61 for s in segs))
        self.assertAlmostEqual(segs[-1]["end"], 600, delta=1)

    def test_validate(self):
        ok = ls.validate_segments([{"start": 1, "end": 30, "title": "  a   b "}], 100)
        self.assertEqual(ok, [{"start": 1.0, "end": 30.0, "title": "a b"}])
        for bad in ([], [{"start": 5, "end": 2}], [{"start": 0, "end": 0.5}], [{"start": 0, "end": 200}],
                    [{"start": 90, "end": 120}], [{"end": 3}], "x"):
            with self.assertRaises(ShortError, msg=bad):
                ls.validate_segments(bad, 100)

    def test_segment_cues_shift_and_clip(self):
        cues = [{"start": 1.0, "end": 3.0, "text": "một hai ba bốn", "words": [["một", 1.0, 1.4], ["hai", 1.5, 1.9],
                                                                             ["ba", 2.0, 2.4], ["bốn", 2.5, 3.0]]},
                {"start": 5.0, "end": 6.0, "text": "ngoài", "words": [["ngoài", 5.0, 6.0]]}]
        out = ls.segment_cues(cues, 1.9, 4.0)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["text"], "ba bốn")
        self.assertAlmostEqual(out[0]["start"], 0.1)
        self.assertEqual(out[0]["words"][0], ["ba", 0.1, 0.5])


class TestKaraoke(unittest.TestCase):
    def test_split_prefers_comma_near_middle(self):
        ws = [Word(t, i, i + 1) for i, t in enumerate("Ngày nào cũng đi bộ quanh hồ nhé, rồi cả nhà mình về ăn sáng thật vui".split())]
        parts = [" ".join(w.text for w in p) for p in split_karaoke(ws, 8)]
        self.assertEqual(parts[0], "Ngày nào cũng đi bộ quanh hồ nhé,")
        self.assertTrue(all(len(p.split()) <= 8 for p in parts))

    def test_ass_has_k_tags_style_and_even_split_without_words(self):
        cues = [Cue("Sáng nay trời trong xanh", 0.0, 2.0, [Word("Sáng", 0.0, 0.4), Word("nay", 0.5, 0.9),
                                                    Word("trời", 1.0, 1.3), Word("trong", 1.4, 1.6),
                                                    Word("xanh", 1.7, 2.0)]),
                Cue("không có mốc chữ", 4.0, 6.0)]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.ass"
            write_ass(cues, p, size=(1080, 1920), margin_v=440, margin_lr=150, karaoke=True)
            ass = p.read_text(encoding="utf-8")
        self.assertIn("Style: Default,Inter ExtraBold,76,&H0000D4FF,&H00FFFFFF", ass)
        self.assertIn(",2,150,150,440,1", ass)
        self.assertIn("{\\k50}Sáng {\\k50}nay {\\k40}trời {\\k30}trong {\\k30}xanh", ass)
        # Dòng không có mốc từng chữ: chia đều 2 giây cho 4 chữ
        self.assertIn("{\\k50}không {\\k50}có {\\k50}mốc {\\k50}chữ", ass)
        # Khoảng nghỉ 2 s giữa hai dòng: dòng đầu chỉ kéo thêm 0,4 s
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:02.40,", ass)

    def test_plain_style_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.ass"
            write_ass([Cue("a", 0, 1)], p, size=(1080, 1920), margin_v=700, margin_lr=150)
            self.assertIn("Style: Default,Arial,64,", p.read_text(encoding="utf-8"))

    def test_restore_words_after_review(self):
        draft = [{"start": 0.0, "end": 2.0, "text": "em đi học", "words": [["em", 0, 0.5], ["đi", 0.6, 1], ["học", 1.1, 2]]},
                 {"start": 3.0, "end": 4.0, "text": "sớm mai", "words": [["sớm", 3, 3.5], ["mai", 3.5, 4]]}]
        cues = cues_from_json([{"start": 0, "end": 2, "text": "Em đi học"},
                               {"start": 3, "end": 4, "text": "sớm mai này"}], 10)
        restore_words(cues, draft)
        self.assertEqual([(w.text, w.start) for w in cues[0].words], [("Em", 0), ("đi", 0.6), ("học", 1.1)])
        self.assertEqual(cues[1].words, [])  # số chữ đổi: lúc dựng chia đều


class TestRefineBoundaries(unittest.TestCase):
    """Whisper nghe cả video dồn chữ đầu tên bài sau sát chữ cuối bài trước (hay gặp khi giữa hai bài có nhạc dạo dài):
    nghe lại cửa sổ quanh chỗ cắt phải kéo đầu đoạn sau về đúng chỗ, và nhỏ dần không phủ chữ cuối."""

    SCRIPT2 = "Bài thơ Một\nSáng nay trời trong xanh\n---\nBài thơ Hai\nEm đi học sớm mai"

    def test_glued_title_moves_back_to_real_time(self):
        # Thật: tên bài 2 đọc ở 6,6 s sau đoạn nhạc. Whisper cả video ghi "Bài" từ 3,7 tới 6,9.
        true = words_at("Bài thơ Một Sáng nay trời trong xanh", 0.5) + words_at("Bài thơ Hai Em đi học sớm mai", 6.6)
        glued = [dict(w) for w in true]
        glued[8] = {"text": "Bài", "start": 3.7, "end": 6.9}
        windows = []

        def fake_cut(video, start, duration, out):
            windows.append((start, start + duration))

        def fake_transcribe(path, keywords=None):
            if not windows:  # lần nghe cả video
                return [Word(w["text"], w["start"], w["end"]) for w in glued]
            w0, w1 = windows[-1]
            return [Word(w["text"], w["start"] - w0, w["end"] - w0) for w in true if w0 <= w["start"] and w["end"] <= w1]

        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            video = d / "long.mp4"
            make_video(video)
            with mock.patch.object(ls, "transcribe_words", side_effect=fake_transcribe), \
                    mock.patch.object(ls, "_cut_wav", side_effect=fake_cut), \
                    mock.patch.object(ls, "speech_regions", return_value=[]):
                info = ls.analyze_long(d, video, "Thơ", self.SCRIPT2, [], False, "karaoke")
        a, b = info["segments"]
        self.assertEqual(info["report"]["boundaries_refined"], 1)
        self.assertEqual(len(windows), 1)
        self.assertAlmostEqual(b["start"], 6.3, delta=0.05)  # 6,6 s trừ khoảng lặng 0,3 s
        self.assertLess(a["end"], 4.5)  # bài 1 kết thúc ở chữ "xanh" (≈3,5 s) + 0,5 s, không dính "Bài"
        self.assertEqual(b["title"], "Bài thơ Hai")

    def test_line_start_moves_to_where_speech_resumes(self):
        # Ví dụ: "xanh" kết thúc 84,55; Whisper ghi "Bài" 84,55–85,73 trong đoạn nhạc; giọng nói lại ở 88,54
        regions = [(78.0, 85.18), (88.54, 95.0)]
        title = {"start": 84.55, "end": 90.54, "text": "Bài thơ Em đi học", "src": "script", "section": 1,
                 "words": [["Bài", 84.55, 85.73], ["thơ", 89.12, 89.48], ["Em", 89.48, 89.86],
                           ["đi", 89.86, 90.18], ["học", 90.18, 90.54]]}
        held = {"start": 80.0, "end": 85.0, "text": "Rồi ngày sau, trời xanh", "src": "script", "section": 0,
                "words": [["Rồi", 80.0, 80.3], ["ngày", 80.3, 80.6], ["sau", 80.6, 81.0], ["trời", 81.0, 81.4],
                          ["xanh", 81.4, 85.0]]}  # chữ cuối dòng kéo dài: không đụng tới
        self.assertEqual(ls.fix_line_starts([held, title], regions), 1)
        self.assertEqual(title["start"], 88.54)
        self.assertEqual(title["words"][0], ["Bài", 88.54, 89.12])
        self.assertEqual(held["words"][-1], ["xanh", 81.4, 85.0])
        self.assertEqual(ls.fix_line_starts([title], []), 0)

    def test_windows_merge_and_fades_spare_words(self):
        segs = [{"start": 0, "end": 10}, {"start": 10, "end": 20}, {"start": 22, "end": 30}]
        self.assertEqual(ls.refine_windows(segs, 30), [(4.0, 30.0)])
        far = [{"start": 0, "end": 10}, {"start": 100, "end": 110}]
        self.assertEqual(ls.refine_windows(far, 200), [(94.0, 108.0)])
        cues = [{"start": 0.1, "end": 2.0, "text": "a b", "words": [["a", 0.1, 1.0], ["b", 1.0, 2.0]]}]
        self.assertEqual(ls.clip_fades(cues, 2.3), [0.1, 0.3])  # không phủ chữ đầu (0,1 s) và chữ cuối (2,0 s)
        self.assertEqual(ls.clip_fades(cues, 9.0), [0.1, 0.8])

    def test_cut_wav_works_without_ffmpeg_on_path(self):
        """Mac, image Docker không cài ffmpeg cho cả hệ thống: tách âm thanh phải dùng ffmpeg đi kèm imageio-ffmpeg."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            video = d / "long.mp4"
            make_video(video, sec=4.0)
            out = d / "w.wav"
            with mock.patch.dict("os.environ", {"PATH": str(d)}):  # PATH không có ffmpeg nào
                ls._cut_wav(video, 1.0, 2.0, out)
            self.assertAlmostEqual(media_info(out)["duration"], 2.0, delta=0.05)


class TestRenderFromVideo(unittest.TestCase):
    """Từ đầu tới cuối không qua web: nghe (giả) ─► đề xuất ─► tạo Short ─► dựng karaoke từ đoạn video."""

    def test_analyze_create_render(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            video = d / "long.mp4"
            make_video(video)
            parent = d / "parent"
            parent.mkdir()
            with mock.patch.object(ls, "transcribe_words",
                                   return_value=[Word(h["text"], h["start"], h["end"]) for h in fake_hyp()]), \
                    mock.patch.object(ls, "LONG_REFINE_BOUNDARIES", False), \
                    mock.patch.object(ls, "speech_regions", return_value=[]):
                info = ls.analyze_long(parent, video, "Thơ", SCRIPT, [], False, "karaoke")
            self.assertEqual(info["stage"], "segments")
            self.assertEqual(len(info["segments"]), 2)
            ids = iter(["c1", "c2"])
            created = ls.create_segment_shorts(parent, info["segments"], d, lambda: next(ids))
            self.assertEqual([c["id"] for c in created], ["c1", "c2"])
            self.assertEqual(ls.long_info(parent)["stage"], "shorts")

            child = d / "c2"
            self.assertEqual(short_stage(child), "review")
            draft = draft_cues(child)
            self.assertEqual([c["text"] for c in draft], ["Em đi học sớm mai", "Qua cánh đồng mùa gặt"])
            self.assertAlmostEqual(draft[0]["start"], 0.3, delta=0.01)  # 6,0 s trong video, đoạn bắt đầu 5,7 s
            cues = restore_words(cues_from_json(draft, short_info(child)["audio_sec"]), draft)
            out = render_short(child, cues)
            meta = media_info(out)
            self.assertEqual((meta["width"], meta["height"]), (1080, 1920))
            self.assertAlmostEqual(meta["duration"], short_info(child)["audio_sec"], delta=0.15)
            self.assertIn("\\k", (child / "subtitles.ass").read_text(encoding="utf-8"))
            self.assertTrue((child / "fonts" / "Inter-ExtraBold.otf").exists())
            self.assertAlmostEqual(measure_loudness(out)["input_i"], -14, delta=1.5)
            self.assertTrue((child / "thumbnail.jpg").exists())


class TestLongApi(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from app import main
        self.main = main
        self.tmp = tempfile.TemporaryDirectory()
        out = Path(self.tmp.name)
        self.patches = [mock.patch.object(main, "OUTPUT_DIR", out),
                        mock.patch.object(main, "whisper_available", return_value=True),
                        mock.patch.object(ls, "LONG_REFINE_BOUNDARIES", False),
                        mock.patch.object(ls, "speech_regions", return_value=[]),
                        mock.patch.object(ls, "transcribe_words",
                                          return_value=[Word(h["text"], h["start"], h["end"]) for h in fake_hyp()])]
        for p in self.patches:
            p.start()
        self.client = TestClient(main.app)
        self.video = out / "_src.mp4"
        make_video(self.video)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def _wait(self, job_id, statuses):
        for _ in range(400):
            job = self.client.get(f"/api/jobs/{job_id}").json()
            if job["status"] in statuses:
                return job
            time.sleep(0.25)
        self.fail(f"job không xong: {job}")

    def test_full_flow(self):
        res = self.client.post("/api/long-shorts", files={"video": ("tho.mp4", self.video.read_bytes(), "video/mp4")},
                               data={"title": "Thơ", "script": SCRIPT, "metadata": "false", "sub_style": "karaoke"})
        self.assertEqual(res.status_code, 200, res.text)
        job_id = res.json()["id"]
        job = self._wait(job_id, ("segments", "error"))
        self.assertEqual(job["status"], "segments", job)
        self.assertEqual(job["kind"], "long")
        data = self.client.get(f"/api/jobs/{job_id}/segments").json()
        self.assertEqual(len(data["segments"]), 2)
        self.assertEqual(data["report"]["lines_from_script"], 4)
        self.assertEqual(self.client.get(f"/api/jobs/{job_id}/source").status_code, 200)

        # Server khởi động lại: vẫn ở bước duyệt chỗ cắt
        self.main.JOBS.pop(job_id)
        self.assertEqual(self.client.get(f"/api/jobs/{job_id}").json()["status"], "segments")

        bad = self.client.post(f"/api/jobs/{job_id}/segments", json={"segments": [{"start": 5, "end": 99}]})
        self.assertEqual(bad.status_code, 400)
        segs = data["segments"]
        segs[0]["title"] = "Bài một"
        res = self.client.post(f"/api/jobs/{job_id}/segments", json={"segments": segs})
        self.assertEqual(res.status_code, 200, res.text)
        self._wait(job_id, ("shorts", "error"))
        kids = self.client.get(f"/api/jobs/{job_id}/segments").json()["children"]
        self.assertEqual([k["status"] for k in kids], ["review", "review"])
        self.assertEqual(kids[0]["title"], "Bài một")
        # Gửi lại chỗ cắt khi đã tạo Short thì bị từ chối
        self.assertEqual(self.client.post(f"/api/jobs/{job_id}/segments", json={"segments": segs}).status_code, 409)

        # Short 1: sửa phụ đề rồi dựng; mốc từng chữ còn giữ (karaoke)
        k1 = kids[0]["id"]
        cues = self.client.get(f"/api/jobs/{k1}/cues").json()["cues"]
        self.assertIn("words", cues[0])
        self.assertEqual(self.client.get(f"/api/jobs/{k1}/review-audio").status_code, 200)
        posted = [{"start": c["start"], "end": c["end"], "text": c["text"]} for c in cues]
        self.assertEqual(self.client.post(f"/api/jobs/{k1}/cues", json={"cues": posted}).status_code, 200)
        self.assertEqual(self._wait(k1, ("done", "error"))["status"], "done")
        ass = (Path(self.tmp.name) / k1 / "subtitles.ass").read_text(encoding="utf-8")
        self.assertRegex(ass, r"\{\\k\d+\}Sáng \{\\k\d+\}nay")

        # Short 2: dựng luôn với phụ đề nháp
        res = self.client.post(f"/api/jobs/{job_id}/render-all")
        self.assertEqual(res.json(), {"count": 1})
        self.assertEqual(self._wait(kids[1]["id"], ("done", "error"))["status"], "done")
        self.assertEqual(self.client.post(f"/api/jobs/{job_id}/render-all").status_code, 409)
        self.assertEqual(self.client.get(f"/api/jobs/{kids[1]['id']}/video.mp4").status_code, 200)
        listed = {o["id"] for o in self.client.get("/api/outputs").json()}
        self.assertTrue({k1, kids[1]["id"]} <= listed)

    def test_input_errors(self):
        res = self.client.post("/api/long-shorts", data={"video_path": "a.mp4"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("LONG_INPUT_DIR", res.json()["detail"])
        res = self.client.post("/api/long-shorts", files={"video": ("a.txt", b"x", "text/plain")})
        self.assertEqual(res.status_code, 400)
        # config.py luôn resolve() LONG_INPUT_DIR; trên macOS thư mục tạm /var/... thực ra là /private/var/...
        with mock.patch.object(self.main, "LONG_INPUT_DIR", Path(self.tmp.name).resolve()):
            res = self.client.post("/api/long-shorts", data={"video_path": "../../etc/passwd"})
            self.assertEqual(res.status_code, 400)
            res = self.client.post("/api/long-shorts", data={"video_path": "_src.mp4", "metadata": "false"})
            self.assertEqual(res.status_code, 200, res.text)
            job = self._wait(res.json()["id"], ("segments", "error"))
            self.assertEqual(job["status"], "segments")
        # Video không có tiếng
        silent = Path(self.tmp.name) / "silent.mp4"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=320x240:duration=2",
                        "-c:v", "libx264", "-preset", "ultrafast", str(silent)], check=True)
        res = self.client.post("/api/long-shorts", files={"video": ("s.mp4", silent.read_bytes(), "video/mp4")},
                               data={"metadata": "false"})
        job = self._wait(res.json()["id"], ("segments", "error"))
        self.assertEqual(job["status"], "error")
        self.assertIn("không có tiếng", job["error"])


if __name__ == "__main__":
    unittest.main()
