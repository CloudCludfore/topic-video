"""Cắt cảnh thật (trailer/gameplay) từ YouTube cho chủ đề game/phim, khớp theo từng câu thoại.

yt-dlp chỉ dùng để tìm video và lấy URL luồng; ffmpeg seek thẳng vào luồng và cắt đúng đoạn cần,
không tải cả video. Clip ngang được dựng lại thành khung dọc có nền mờ.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import yt_dlp

from .config import RELEVANCE_MAX_TRIES
from .render import run_ffmpeg

# Bỏ qua video quá ngắn (khó cắt nhiều đoạn) hoặc quá dài (livestream, full playthrough)
MIN_SOURCE_SEC, MAX_SOURCE_SEC = 45, 1500
# Bỏ phần logo/intro đầu và credit cuối của trailer
SKIP_HEAD, SKIP_TAIL = 0.08, 0.1
FORMAT = "bv*[height<=1080][vcodec^=avc1]/bv*[height<=1080]/b[height<=1080]"
YDL_BASE = {
    "quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True,
    # YouTube cần chạy JS để giải mã URL; dùng Node.js có sẵn trên máy
    "js_runtimes": {"node": {}},
}


@dataclass
class Source:
    id: str
    url: str
    headers: dict[str, str]
    duration: float
    cursor: float = 0.0  # vị trí đã cắt tới, để các beat sau lấy đoạn tiếp theo, không lặp


@dataclass
class FootageFinder:
    subject: str = ""  # tên game/phim mặc định của video, vd "Elden Ring"; cảnh có thể truyền subject riêng
    sources: dict[str, Source | None] = field(default_factory=dict)  # cache theo truy vấn
    used_ids: set[str] = field(default_factory=set)
    # Video bị chấm điểm thấp (hoặc người dùng bấm đổi clip): không dùng lại trong video này
    rejected_ids: set[str] = field(default_factory=set)

    def source_for(self, query: str, subject: str) -> Source | None:
        if query not in self.sources:
            self.sources[query] = self._find(query, subject)
        src = self.sources[query]
        # Video đã cắt gần hết thì tìm video khác
        if src and src.cursor > src.duration * (1 - SKIP_TAIL) - 3:
            self.sources[query] = src = self._find(query, subject)
        return src

    def _find(self, query: str, subject: str) -> Source | None:
        try:
            with yt_dlp.YoutubeDL({**YDL_BASE, "extract_flat": "in_playlist"}) as ydl:
                entries = (ydl.extract_info(f"ytsearch8:{query}", download=False) or {}).get("entries") or []
        except yt_dlp.utils.DownloadError:
            return None
        ok = [e for e in entries if e and e.get("id") and e["id"] not in self.rejected_ids
              and not e.get("live_status") == "is_live"
              and MIN_SOURCE_SEC <= (e.get("duration") or 0) <= MAX_SOURCE_SEC]
        # Ưu tiên video có tên game/phim trong tiêu đề, rồi tới video chưa dùng
        subj = subject.lower()
        ok.sort(key=lambda e: (not _title_matches(e.get("title") or "", subj), e["id"] in self.used_ids))
        for e in ok[:4]:
            src = self._resolve(e["id"])
            if src:
                self.used_ids.add(src.id)
                src.cursor = src.duration * SKIP_HEAD
                return src
        return None

    @staticmethod
    def _resolve(video_id: str) -> Source | None:
        try:
            with yt_dlp.YoutubeDL({**YDL_BASE, "format": FORMAT}) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
        except yt_dlp.utils.DownloadError:
            return None
        fmt = (info.get("requested_formats") or [info])[0]
        if not fmt.get("url") or not info.get("duration"):
            return None
        return Source(video_id, fmt["url"], fmt.get("http_headers") or {}, float(info["duration"]))

    def fetch(self, query: str, out: Path, duration: float, size: tuple[int, int],
              subject: str | None = None, check: Callable[[Path], bool] | None = None) -> tuple[float, str] | None:
        """Cắt một đoạn dài `duration` giây thành clip dọc `out`, qua được bước chấm độ khớp `check` nếu có.
        Trả về (độ dài clip, id video YouTube), None nếu thất bại."""
        subject = subject or self.subject
        queries = (query, f"{subject} official trailer") if subject else (query,)
        rejected = 0
        for q in queries:
            while rejected < RELEVANCE_MAX_TRIES:
                src = self.source_for(q, subject)
                if not src or not _cut(src, src.cursor, duration, out, size):
                    break
                # Nhảy thêm một khoảng để hai beat liên tiếp không quá giống nhau
                src.cursor += duration + max(2.0, src.duration * 0.03)
                if check is None or check(out):
                    return duration, src.id
                # Video lệch nội dung: bỏ hẳn video này, tìm video khác cho cùng truy vấn
                out.unlink(missing_ok=True)
                rejected += 1
                self.rejected_ids.add(src.id)
                self.sources[q] = self._find(q, subject)
        return None

def _title_matches(title: str, subject: str) -> bool:
    """Tiêu đề chứa tên tác phẩm; so theo từ để "Gears of War: E-Day" khớp "Gears of War E-Day Trailer"."""
    if not subject:
        return True
    norm = lambda s: " ".join("".join(c if c.isalnum() else " " for c in s.lower()).split())
    return norm(subject) in norm(title)


def _cut(src: Source, start: float, duration: float, out: Path, size: tuple[int, int]) -> bool:
    w, h = size
    # Nền: phóng to phủ kín + làm mờ; giữa: video gốc cao ~47% khung, cắt bớt hai bên
    fg_h = round(h * 0.47 / 2) * 2
    vf = (f"[0:v]split[a][b];"
          f"[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=24:2,"
          f"eq=brightness=-0.12[bg];"
          f"[b]scale=-2:{fg_h},crop='min(iw,{w})':ih[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,fps=30,format=yuv420p[v]")
    headers = "".join(f"{k}: {v}\r\n" for k, v in src.headers.items())
    tmp = out.with_name(out.stem + "_tmp.mp4")
    try:
        run_ffmpeg([
            "-rw_timeout", "30000000", "-headers", headers,
            "-ss", f"{start:.2f}", "-t", f"{duration + 1:.2f}", "-i", src.url,
            "-filter_complex", vf, "-map", "[v]", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-movflags", "+faststart",
            tmp.name,
        ], cwd=out.parent)
    except RuntimeError:
        tmp.unlink(missing_ok=True)
        return False
    if not tmp.exists() or tmp.stat().st_size < 10_000:
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(out)
    return True

