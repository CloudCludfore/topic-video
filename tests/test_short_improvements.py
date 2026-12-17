"""Kiểm thử 3 cải tiến cho Short: sửa phụ đề trước khi dựng + từ khoá Whisper, âm lượng/vị trí phụ đề chuẩn Shorts,
Claude viết tiêu đề/mô tả/hashtag. Chạy: python -m unittest discover -s tests -t . -v

Không cần mạng, không cần model Whisper, không gọi Claude thật (thay bằng hàm giả).
"""

import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from app import short_meta, transcribe as tr
from app.render import FFMPEG, measure_loudness, write_ass
from app.short import (ShortError, cues_from_json, draft_cues, prepare_short, render_short, short_info, short_stage,
                       write_short_meta)
from app.short_meta import MetaError, generate_meta, parse_meta, write_meta
from app.transcribe import apply_keywords, parse_keywords
from app.tts import Cue
from tests.test_short import SRT, make_image

META_JSON = json.dumps({
    "title": "Mở hộp iPhone 17 Pro: có đáng tiền?",
    "description": "Mình mở hộp iPhone 17 Pro.\n\nNói nhanh về camera và pin.",
    "hashtags": {"caption": "Mở hộp nhanh iPhone 17 Pro 📦", "tiktok": ["#iphone17pro", "review dien thoai"],
                 "youtube": ["#iphone17pro", "#reviewdienthoai"], "instagram": ["#iphone"]},
}, ensure_ascii=False)


def make_tone(path: Path, sec: float, volume: float = 1.0) -> None:
    """Âm thanh mẫu, volume < 1 để giả giọng thu nhỏ từ điện thoại."""
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={sec}",
                    "-af", f"volume={volume}", "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)


def parse_tag_blocks(text: str) -> dict[str, str]:
    """Đọc hashtags.txt giống hàm parseTags của web UI (tách khối theo dòng trống)."""
    import re
    out = {}
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        m = re.match(r"^\[(.+?)\]\n([\s\S]*)$", block.strip())
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


class TestKeywords(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_keywords(" iPhone 17  Pro, Snapdragon;\nxiaomi ,, iphone 17 pro"),
                         ["iPhone 17 Pro", "Snapdragon", "xiaomi"])
        self.assertEqual(parse_keywords(""), [])

    def test_apply_fixes_case_and_spacing_only_whole_words(self):
        kws = ["iPhone 17 Pro", "Xiaomi"]
        self.assertEqual(apply_keywords("chiếc iphone 17  pro và xiaomi", kws), "chiếc iPhone 17 Pro và Xiaomi")
        # Không thay giữa một từ khác
        self.assertEqual(apply_keywords("xiaomifan", kws), "xiaomifan")

    def test_hotwords_passed_to_whisper(self):
        calls = {}

        class FakeModel:
            def transcribe(self, audio, **kw):
                calls.update(kw)
                words = [SimpleNamespace(word=" chiếc", start=0.0, end=0.3),
                         SimpleNamespace(word=" iphone", start=0.3, end=0.7),
                         SimpleNamespace(word=" 17", start=0.7, end=0.9),
                         SimpleNamespace(word=" pro.", start=0.9, end=1.2)]
                return [SimpleNamespace(words=words)], None

        with mock.patch.object(tr, "whisper_available", return_value=True), \
                mock.patch.object(tr, "_model", return_value=FakeModel()), \
                mock.patch.object(tr, "_decode_16k", return_value=b""):
            cues = tr.transcribe(Path("x.wav"), ["iPhone 17 Pro"])
        self.assertEqual(calls["hotwords"], "iPhone 17 Pro")
        self.assertEqual(cues[0].text, "chiếc iPhone 17 Pro.")
        with mock.patch.object(tr, "whisper_available", return_value=True), \
                mock.patch.object(tr, "_model", return_value=FakeModel()), \
                mock.patch.object(tr, "_decode_16k", return_value=b""):
            tr.transcribe(Path("x.wav"))
        self.assertIsNone(calls["hotwords"])


class TestReviewedCues(unittest.TestCase):
    def test_valid_and_blank_lines_dropped(self):
        cues = cues_from_json([{"start": 2, "end": 3, "text": " Câu  hai "},
                               {"start": 0, "end": 1.5, "text": "Câu một"},
                               {"start": 1.5, "end": 2, "text": "   "},
                               {"start": 4, "end": 99, "text": "Quá đuôi"}], total=5)
        self.assertEqual([c.text for c in cues], ["Câu một", "Câu hai", "Quá đuôi"])
        self.assertEqual(cues[-1].end, 5)

    def test_errors(self):
        for bad in ([{"start": 2, "end": 1, "text": "a"}], [{"start": 6, "end": 7, "text": "a"}],
                    [{"end": 1, "text": "a"}], [{"start": 0, "end": 1, "text": "a" * 301}], "abc"):
            with self.assertRaises(ShortError, msg=bad):
                cues_from_json(bad, total=5)


class TestSafeZone(unittest.TestCase):
    def test_margins(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.ass"
            write_ass([Cue("a", 0, 1)], p, size=(1080, 1920), margin_v=700, margin_lr=150)
            style = next(l for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("Style:"))
            self.assertTrue(style.endswith(",2,150,150,700,1"), style)
            # Mặc định cũ giữ nguyên cho chỗ khác đang dùng
            write_ass([Cue("a", 0, 1)], p)
            style = next(l for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("Style:"))
            self.assertTrue(style.endswith(",2,80,80,50,1"), style)


class TestMeta(unittest.TestCase):
    def test_parse_with_prose_around(self):
        meta = parse_meta("Đây là kết quả:\n" + META_JSON + "\nHết.")
        self.assertEqual(meta.title, "Mở hộp iPhone 17 Pro: có đáng tiền?")
        with self.assertRaises(MetaError):
            parse_meta("không có json")
        with self.assertRaises(MetaError):
            parse_meta('{"title": ""}')

    def test_generate_retries_once_and_no_web(self):
        replies = iter(["xin lỗi, không có JSON", META_JSON])
        calls = []

        def fake(backend, system, user, web=True):
            calls.append((user, web))
            return next(replies)

        with mock.patch.object(short_meta, "_write_text", fake), \
                mock.patch.object(short_meta, "_resolve_backend", return_value="api"):
            meta = generate_meta([Cue("mở hộp iphone 17 pro", 0, 1)], ["iPhone 17 Pro"], "Review")
        self.assertEqual(meta.hashtags.youtube[0], "#iphone17pro")
        self.assertEqual(len(calls), 2)
        self.assertFalse(calls[0][1])  # không tra web
        self.assertIn("iPhone 17 Pro", calls[0][0])
        self.assertIn("mở hộp iphone 17 pro", calls[0][0])

    def test_backend_error_becomes_meta_error(self):
        def fake(*a, **kw):
            raise RuntimeError("ANTHROPIC_API_KEY missing")

        with mock.patch.object(short_meta, "_write_text", fake), \
                mock.patch.object(short_meta, "_resolve_backend", return_value="api"):
            with self.assertRaises(MetaError):
                generate_meta([Cue("a", 0, 1)])
        with self.assertRaises(MetaError):
            generate_meta([])

    def test_write_meta_blocks_readable_by_ui(self):
        with tempfile.TemporaryDirectory() as d:
            write_meta(parse_meta(META_JSON), Path(d))
            text = (Path(d) / "hashtags.txt").read_text(encoding="utf-8")
            blocks = parse_tag_blocks(text)
            self.assertEqual(list(blocks), ["Tiêu đề YouTube", "Mô tả YouTube", "TikTok", "YouTube Shorts",
                                            "Instagram Reels"])
            self.assertEqual(blocks["Tiêu đề YouTube"], "Mở hộp iPhone 17 Pro: có đáng tiền?")
            self.assertIn("Nói nhanh về camera và pin.", blocks["Mô tả YouTube"])
            self.assertIn("#Shorts", blocks["Mô tả YouTube"])
            self.assertIn("#reviewdienthoai", blocks["TikTok"])
            self.assertTrue((Path(d) / "metadata.json").exists())


def _job_dir(d: str, sec: float = 4.0, volume: float = 1.0) -> tuple[Path, Path, list[Path], Path]:
    work = Path(d)
    audio, srt = work / "audio.mp3", work / "input.srt"
    make_tone(audio, sec, volume)
    srt.write_text(SRT, encoding="utf-8")
    imgs = []
    for i, size in enumerate([(1600, 900), (900, 1600)]):
        p = work / f"image_{i:02d}.png"
        make_image(p, size, (40 * i, 120, 200))
        imgs.append(p)
    return work, audio, imgs, srt


class TestTwoStepRender(unittest.TestCase):
    def test_review_then_render_with_loudness_and_meta(self):
        with tempfile.TemporaryDirectory() as d:
            work, audio, imgs, srt = _job_dir(d, sec=4.0, volume=0.05)
            cues = prepare_short(work, audio, imgs, [None, None], srt, "auto", "", ["iPhone"], metadata=True)
            self.assertEqual(short_stage(work), "review")
            self.assertFalse((work / "video.mp4").exists())
            draft = draft_cues(work)
            self.assertEqual([c["text"] for c in draft], [c.text for c in cues])
            draft[1]["text"] = "Hôm nay mình đánh giá iPhone"
            fixed = cues_from_json(draft, short_info(work)["audio_sec"])

            with mock.patch.object(short_meta, "_write_text", return_value=META_JSON), \
                    mock.patch.object(short_meta, "_resolve_backend", return_value="cli"):
                video = render_short(work, fixed)
            self.assertTrue(video.exists())
            self.assertEqual(short_stage(work), "done")
            self.assertIn("Hôm nay mình đánh giá iPhone", (work / "subtitles.srt").read_text(encoding="utf-8"))
            ass = (work / "subtitles.ass").read_text(encoding="utf-8")
            self.assertIn(",2,150,150,700,1", ass)
            # Tiêu đề Claude viết dùng làm tên video khi người dùng không đặt tên
            self.assertEqual(json.loads((work / "script.json").read_text(encoding="utf-8"))["title"],
                             "Mở hộp iPhone 17 Pro: có đáng tiền?")
            self.assertTrue((work / "hashtags.txt").exists())
            # Audio vào rất nhỏ, ra gần -14 LUFS
            before, after = measure_loudness(audio), measure_loudness(video)
            self.assertLess(before["input_i"], -30)
            self.assertAlmostEqual(after["input_i"], -14, delta=1.5)
            self.assertLessEqual(after["input_tp"], -0.5)

    def test_meta_failure_keeps_video(self):
        with tempfile.TemporaryDirectory() as d:
            work, audio, imgs, srt = _job_dir(d, sec=3.0)
            cues = prepare_short(work, audio, imgs, [None, None], srt, "srt", "Tên của tôi", metadata=True)

            def boom(*a, **kw):
                raise RuntimeError("không có mạng")

            with mock.patch.object(short_meta, "_write_text", boom), \
                    mock.patch.object(short_meta, "_resolve_backend", return_value="api"):
                render_short(work, cues)
            info = short_info(work)
            self.assertEqual(info["stage"], "done")
            self.assertIn("không có mạng", info["metadata_error"])
            self.assertTrue((work / "video.mp4").exists())
            self.assertFalse((work / "hashtags.txt").exists())
            self.assertEqual(json.loads((work / "script.json").read_text(encoding="utf-8"))["title"], "Tên của tôi")
            # Viết lại sau (nút trên web) đọc lời thoại từ subtitles.srt
            with mock.patch.object(short_meta, "_write_text", return_value=META_JSON), \
                    mock.patch.object(short_meta, "_resolve_backend", return_value="api"):
                meta = write_short_meta(work)
            self.assertEqual(meta.hashtags.caption, "Mở hộp nhanh iPhone 17 Pro 📦")
            self.assertTrue((work / "hashtags.txt").exists())


class TestApi(unittest.TestCase):
    """Luồng qua web API: tạo Short có bước sửa phụ đề, sửa, dựng, viết lại hashtag."""

    def setUp(self):
        from fastapi.testclient import TestClient
        from app import main
        self.main = main
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(main, "OUTPUT_DIR", Path(self.tmp.name))
        self.patch.start()
        self.client = TestClient(main.app)
        self.src, self.audio, self.imgs, self.srt = None, None, None, None
        src = Path(self.tmp.name) / "_src"
        src.mkdir()
        _, self.audio, self.imgs, self.srt = _job_dir(str(src), sec=3.0)

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def _wait(self, job_id: str, statuses=("review", "done", "error")) -> dict:
        for _ in range(240):
            job = self.client.get(f"/api/jobs/{job_id}").json()
            if job["status"] in statuses:
                return job
            time.sleep(0.25)
        self.fail("job không xong")

    def _create(self, **form) -> str:
        files = [("audio", ("a.mp3", self.audio.read_bytes(), "audio/mpeg")),
                 ("subtitles", ("s.srt", self.srt.read_bytes(), "application/x-subrip"))]
        files += [("images", (p.name, p.read_bytes(), "image/png")) for p in self.imgs]
        res = self.client.post("/api/shorts", files=files, data=form)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["id"]

    def test_review_flow(self):
        job_id = self._create(review="true", metadata="true", keywords="iPhone 17 Pro, Xiaomi")
        job = self._wait(job_id)
        self.assertEqual(job["status"], "review", job)
        data = self.client.get(f"/api/jobs/{job_id}/cues").json()
        self.assertEqual(data["keywords"], ["iPhone 17 Pro", "Xiaomi"])
        self.assertEqual(data["cues"][0]["text"], "Xin chào các bạn")
        self.assertEqual(self.client.get(f"/api/jobs/{job_id}/review-audio").status_code, 200)

        # Server khởi động lại giữa chừng: job vẫn ở bước sửa phụ đề
        self.main.JOBS.pop(job_id)
        self.assertEqual(self.client.get(f"/api/jobs/{job_id}").json()["status"], "review")

        bad = self.client.post(f"/api/jobs/{job_id}/cues", json={"cues": [{"start": 9, "end": 1, "text": "x"}]})
        self.assertEqual(bad.status_code, 400)

        cues = data["cues"]
        cues[0]["text"] = "Chào cả nhà"
        with mock.patch.object(short_meta, "_write_text", return_value=META_JSON), \
                mock.patch.object(short_meta, "_resolve_backend", return_value="cli"):
            res = self.client.post(f"/api/jobs/{job_id}/cues", json={"cues": cues})
            self.assertEqual(res.status_code, 200, res.text)
            job = self._wait(job_id, ("done", "error"))
        self.assertEqual(job["status"], "done", job)
        self.assertIsNone(job["notice"])
        self.assertEqual(job["title"], "Mở hộp iPhone 17 Pro: có đáng tiền?")
        self.assertIn("Chào cả nhà", self.client.get(f"/api/jobs/{job_id}/subtitles.srt").text)
        tags = self.client.get(f"/api/jobs/{job_id}/hashtags.txt")
        self.assertEqual(tags.status_code, 200)
        # Gửi phụ đề lần nữa khi đã dựng xong thì bị từ chối
        self.assertEqual(self.client.post(f"/api/jobs/{job_id}/cues", json={"cues": cues}).status_code, 409)

    def test_no_review_and_meta_error_notice_then_retry(self):
        def boom(*a, **kw):
            raise RuntimeError("Không tìm thấy lệnh claude")

        with mock.patch.object(short_meta, "_write_text", boom), \
                mock.patch.object(short_meta, "_resolve_backend", return_value="cli"):
            job_id = self._create(metadata="true")
            job = self._wait(job_id, ("done", "error"))
        self.assertEqual(job["status"], "done", job)
        self.assertIn("Không tìm thấy lệnh claude", job["notice"])
        with mock.patch.object(short_meta, "_write_text", return_value=META_JSON), \
                mock.patch.object(short_meta, "_resolve_backend", return_value="cli"):
            res = self.client.post(f"/api/jobs/{job_id}/metadata")
        self.assertEqual(res.status_code, 200, res.text)
        self.assertIsNone(self.client.get(f"/api/jobs/{job_id}").json()["notice"])
        self.assertEqual(self.client.get(f"/api/jobs/{job_id}/hashtags.txt").status_code, 200)


if __name__ == "__main__":
    unittest.main()
