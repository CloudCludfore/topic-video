"""Kiểm thử Short từ audio + ảnh. Chạy: python -m unittest discover -s tests -v

Không cần mạng, không cần model Whisper: phụ đề lấy từ SRT.
"""

import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from PIL import Image

from app.render import FFMPEG, audio_duration
from app.short import ShortError, compose_still, parse_durations, plan_durations, run_short
from app.transcribe import SubtitleError, parse_srt

SRT = """1
00:00:00,000 --> 00:00:01,500
Xin chào các bạn

2
00:00:01,600 --> 00:00:03,200
Hôm nay mình <i>đánh giá</i>
chiếc máy này

3
00:00:09,000 --> 00:00:12,000
Câu này quá đuôi audio
"""


def make_audio(path: Path, sec: float) -> None:
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={sec}",
                    "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)


def make_image(path: Path, size: tuple[int, int], color: tuple[int, int, int]) -> None:
    Image.new("RGB", size, color).save(path)


def probe(path: Path) -> dict:
    out = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    return {"video": next((l for l in out.splitlines() if "Video:" in l), ""),
            "audio": next((l for l in out.splitlines() if "Audio:" in l), "")}


class TestDurations(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_durations("4, 6,,3", 5), [4.0, 6.0, None, 3.0, None])
        self.assertEqual(parse_durations("", 2), [None, None])
        self.assertEqual(parse_durations("2s;3", 2), [2.0, 3.0])

    def test_parse_errors(self):
        with self.assertRaises(ShortError):
            parse_durations("1,2,3", 2)
        with self.assertRaises(ShortError):
            parse_durations("abc", 1)
        with self.assertRaises(ShortError):
            parse_durations("0.2", 1)

    def test_split_evenly(self):
        self.assertEqual(plan_durations([None, None, None], 9.0), [3.0, 3.0, 3.0])

    def test_fixed_and_free(self):
        out = plan_durations([2.0, None, None], 10.0)
        self.assertEqual(out[0], 2.0)
        self.assertAlmostEqual(out[1], 4.0)
        self.assertAlmostEqual(sum(out), 10.0, places=9)

    def test_all_given_short_extends_last(self):
        self.assertEqual(plan_durations([2.0, 3.0], 7.5), [2.0, 5.5])

    def test_errors(self):
        with self.assertRaises(ShortError):
            plan_durations([5.0, 6.0], 10.0)  # dài hơn audio
        with self.assertRaises(ShortError):
            plan_durations([9.8, None], 10.0)  # ảnh còn lại không đủ 0,5s
        with self.assertRaises(ShortError):
            plan_durations([], 10.0)


class TestSrt(unittest.TestCase):
    def test_parse(self):
        cues = parse_srt("﻿" + SRT.replace("\n", "\r\n"))
        self.assertEqual(len(cues), 3)
        self.assertEqual(cues[0].text, "Xin chào các bạn")
        self.assertEqual(cues[1].text, "Hôm nay mình đánh giá chiếc máy này")
        self.assertAlmostEqual(cues[1].start, 1.6)
        self.assertAlmostEqual(cues[1].end, 3.2)

    def test_dot_millis_and_sorting(self):
        cues = parse_srt("2\n00:00:05.000 --> 00:00:06.000\nB\n\n1\n00:00:01.000 --> 00:00:02.000\nA\n")
        self.assertEqual([c.text for c in cues], ["A", "B"])

    def test_empty(self):
        with self.assertRaises(SubtitleError):
            parse_srt("không phải srt")


class TestCompose(unittest.TestCase):
    def test_landscape_not_cropped(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "a.png", Path(d) / "a.jpg"
            make_image(src, (1600, 900), (255, 0, 0))
            compose_still(src, dst)
            with Image.open(dst) as im:
                self.assertEqual(im.size, (1080, 1920))
                # ảnh ngang được giữ nguyên, nằm giữa khung: giữa khung là đỏ, mép trên là nền mờ tối hơn
                r, g, b = im.getpixel((540, 960))
                self.assertGreater(r, 230)
                self.assertLess(im.getpixel((540, 50))[0], 200)

    def test_rgba(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "a.png", Path(d) / "a.jpg"
            Image.new("RGBA", (500, 500), (0, 255, 0, 128)).save(src)
            compose_still(src, dst)
            with Image.open(dst) as im:
                self.assertEqual(im.mode, "RGB")


class TestRender(unittest.TestCase):
    def test_short_matches_audio(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            audio = work / "audio.mp3"
            make_audio(audio, 7.3)
            imgs = []
            for i, (size, color) in enumerate([((1600, 900), (200, 40, 40)), ((900, 1600), (40, 200, 40)),
                                               ((1000, 1000), (40, 40, 200))]):
                p = work / f"image_{i:02d}.png"
                make_image(p, size, color)
                imgs.append(p)
            srt = work / "input.srt"
            srt.write_text(SRT, encoding="utf-8")
            t0 = time.time()
            video = run_short(work, audio, imgs, [2.0, None, None], srt, "auto", "Thử Short")
            elapsed = time.time() - t0
            info = probe(video)
            self.assertIn("1080x1920", info["video"])
            self.assertTrue(info["audio"])
            want = audio_duration(audio)
            self.assertAlmostEqual(audio_duration(video), want, delta=0.1)
            meta = json.loads((work / "short.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["subtitles"], "srt")
            self.assertAlmostEqual(sum(meta["durations"]), want, places=6)
            # câu quá đuôi audio bị bỏ khỏi phụ đề
            self.assertNotIn("quá đuôi", (work / "subtitles.srt").read_text(encoding="utf-8"))
            self.assertTrue((work / "thumbnail.jpg").exists())
            print(f"\n  render 7,3s audio, 3 ảnh: {elapsed:.1f}s")

    def test_no_subtitles(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            audio = work / "audio.mp3"
            make_audio(audio, 3)
            img = work / "image_00.png"
            make_image(img, (800, 600), (120, 120, 120))
            video = run_short(work, audio, [img], [None], None, "none")
            self.assertFalse((work / "subtitles.srt").exists())
            self.assertAlmostEqual(audio_duration(video), audio_duration(audio), delta=0.1)


if __name__ == "__main__":
    unittest.main()
