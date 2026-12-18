"""Test app/youtube.py với Google và runner giả (không gọi mạng thật). Chạy: python tests/test_youtube.py"""

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

TMP = Path(tempfile.mkdtemp(prefix="yt_test_"))
os.environ.update(OUTPUT_DIR=str(TMP / "out"), ROBO_MOUNT=str(TMP / "robo"), YOUTUBE_CLIENT_ID="cid", YOUTUBE_CLIENT_SECRET="SECRET-CS",
                  YOUTUBE_REDIRECT_URI="https://testserver/api/robo/youtube/callback", ROBO_RUNNER_TOKEN="x" * 20)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import httpx
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app import main, robo, youtube as yt

N = 0


def ok(c, what):
    global N
    N += 1
    if not c:
        raise AssertionError(what)


class Google:
    def __init__(self):
        self.calls, self.data, self.meta, self.thumb = [], b"", None, None
        self.fail, self.processing, self.created, self.expired = [], 1, 0, False
        self.grant, self.thumb_status, self.stall = True, 200, False

    def __call__(self, r: httpx.Request):
        u, path = r.url, r.url.path
        self.calls.append((r.method, path, r.headers.get("content-range", "")))
        if path == "/token":
            f = {k: v[0] for k, v in parse_qs(r.content.decode()).items()}
            ok(f["client_secret"] == "SECRET-CS", "thiếu secret")
            if f["grant_type"] == "authorization_code":
                ok(f["code_verifier"] and f["redirect_uri"] == yt.YOUTUBE_REDIRECT_URI, "thiếu PKCE/redirect")
                return httpx.Response(200, json={"access_token": "AT0", "refresh_token": "RT-SECRET", "expires_in": 3600,
                                                 "scope": f"{yt.SCOPE_UPLOAD} {yt.SCOPE_READ}" if self.grant else yt.SCOPE_READ})
            if self.expired:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "AT1", "expires_in": 3600})
        if path == "/revoke":
            return httpx.Response(200)
        if path.endswith("/channels"):
            return httpx.Response(200, json={"items": [{"id": "UC1", "snippet": {"title": "Kênh <Tũn>"}}]})
        if path == "/upload/youtube/v3/videos" and r.method == "POST":
            self.meta, self.data, self.size = json.loads(r.content), b"", int(r.headers["x-upload-content-length"])
            self.created += 1
            return httpx.Response(200, headers={"location": "https://up.test/session?id=SESSION-SECRET"})
        if u.host == "up.test":
            return self.put(r)
        if path.endswith("/videos"):
            self.processing -= 1
            return httpx.Response(200, json={"items": [{"status": {"uploadStatus": "uploaded"}, "processingDetails": {
                "processingStatus": "succeeded" if self.processing < 0 else "processing"}}]})
        if path.endswith("/thumbnails/set"):
            ok(self.processing < 0, "đặt thumbnail trước khi xử lý xong")
            self.thumb = r.content
            return httpx.Response(self.thumb_status, json={"error": {"message": "no", "errors": [{"reason": "forbidden"}]}})
        raise AssertionError(f"gọi lạ {r.method} {u}")

    def put(self, r):
        if r.method == "DELETE":
            return httpx.Response(499)
        rng = r.headers["content-range"]
        if not rng.startswith("bytes */"):
            act = self.fail.pop(0) if self.fail else None
            if act == "500":
                return httpx.Response(500)
            if act == "gone":
                return httpx.Response(404)
            start = int(rng[6:].split("-")[0])
            ok(start == len(self.data), f"gửi sai chỗ {start} != {len(self.data)}")
            if not self.stall:
                self.data += r.content
            if act == "lost":  # server nhận đủ nhưng phản hồi rơi mất
                raise httpx.ReadError("rớt")
        if len(self.data) == self.size:
            return httpx.Response(201, json={"id": "VID1"})
        return httpx.Response(308, headers={"range": f"bytes=0-{len(self.data) - 1}"} if self.data else {})


RUN = {"jobs": [], "data": {"title": "Nếu mưa là kẹo? 🍬 #shorts", "description": "Mô tả\n#tun", "tags": ["hoạt hình", "tũn"]}}


async def runner(method, path, **kw):
    return JSONResponse(RUN["jobs"] if path == "/jobs" else {"data": RUN["data"]})


robo._runner = runner
real_sleep = time.sleep
yt.time.sleep = lambda s: real_sleep(0.001)
yt.CHUNK = 1000
g = Google()


def fresh(**kw):
    global g
    g = Google()
    for k, v in kw.items():
        setattr(g, k, v)
    yt.TRANSPORT = httpx.MockTransport(g)


def wait(p):
    yt._threads[p].join(20)
    ok(not yt._alive(p), "thread không kết thúc")
    return yt._read_json(yt._state_file(p))


def project(p, n=3500, thumb=True):
    d = TMP / "robo" / p
    (d / "thumb").mkdir(parents=True)
    (d / f"{p}.mp4").write_bytes(os.urandom(n))
    if thumb:
        (d / "thumb" / "thumbnail.png").write_bytes(b"PNGDATA")
    return (d / f"{p}.mp4").read_bytes()


def connect(c):
    r = c.get("/api/robo/youtube/connect", follow_redirects=False)
    ok(r.status_code == 302 and r.headers["location"].startswith(yt.AUTH_URL), "connect")
    q = parse_qs(urlsplit(r.headers["location"]).query)
    ck = r.headers["set-cookie"].lower()
    ok("httponly" in ck and "secure" in ck and "samesite=lax" in ck, "cookie thiếu cờ bảo vệ")
    ok(q["access_type"] == ["offline"] and q["code_challenge_method"] == ["S256"], "tham số OAuth")
    return q["state"][0]


BODY = {"made_for_kids": False}
with TestClient(main.app, base_url="https://testserver") as c:
    up = lambda p, **kw: c.post(f"/api/robo/projects/{p}/youtube", json=BODY | kw)
    # --- OAuth
    fresh()
    s = c.get("/api/robo/youtube").json()
    ok(s["configured"] and not s["connected"], "trạng thái đầu")
    project("a")
    ok(up("a").status_code == 409, "chưa kết nối mà cho đăng")
    ok(c.get("/api/robo/youtube/callback?state=x&code=y").status_code == 400, "state sai")
    connect(c)
    ok(c.get("/api/robo/youtube/callback?state=sai&code=y").status_code == 400 and not g.calls, "state sai vẫn gọi Google")
    fresh(grant=False)
    ok(c.get(f"/api/robo/youtube/callback?state={connect(c)}&code=y").status_code == 400 and not yt.TOKEN_FILE.exists(), "thiếu quyền upload")
    fresh()
    r = c.get(f"/api/robo/youtube/callback?state={connect(c)}&code=y")
    ok(r.status_code == 200 and "Kênh &lt;Tũn&gt;" in r.text and "RT-SECRET" not in r.text, "callback")
    r = c.get("/api/robo/youtube")
    ok(r.json()["connected"] and r.json()["channel"]["id"] == "UC1" and "SECRET" not in r.text, "trạng thái lộ token")
    # --- kiểm tra đầu vào
    ok(c.post("/api/robo/projects/a/youtube", content=json.dumps(BODY), headers={"content-type": "text/plain"}).status_code == 415, "CSRF")
    ok(c.post("/api/robo/youtube/disconnect").status_code == 415, "CSRF disconnect")
    ok(c.post("/api/robo/projects/a/youtube", json={}).status_code == 422, "thiếu khai báo trẻ em")
    ok(up("khong_co").status_code == 400, "không có mp4")
    now = datetime.now(timezone.utc)
    ok(up("a", publish_at=(now + timedelta(minutes=5)).isoformat()).status_code == 400, "hẹn quá gần")
    ok(up("a", publish_at="2099-01-01T10:00:00").status_code == 400, "thiếu múi giờ")
    good = dict(RUN["data"])
    for bad in ({"title": ""}, {"title": "x" * 101}, {"description": "a<b"}, {"description": "x" * 5001}, {"tags": ["a b" * 33] * 5}):
        RUN["data"] = good | bad
        ok(up("a").status_code == 400, f"nhận {list(bad)} sai")
    RUN["data"] = good
    RUN["jobs"] = [{"status": "running", "kind": "compose"}]
    ok(up("a").status_code == 409, "đang ghép mà cho đăng")
    RUN["jobs"] = []
    ok(yt.tags_length(["a b", "c"]) == 7 and g.created == 0, "đếm tag / đã lỡ tạo phiên")
    # --- đăng bình thường, có hẹn giờ
    fresh(processing=2)
    raw = (TMP / "robo/a/a.mp4").read_bytes()
    r = up("a", publish_at="2099-01-01T10:00:00+07:00", privacy="public")
    ok(r.status_code == 200 and "SESSION-SECRET" not in r.text, "start")
    s = wait("a")
    ok(s["status"] == "done" and s["video_id"] == "VID1" and not s["thumb_error"], f"đăng: {s}")
    ok(g.data == raw and g.thumb == b"PNGDATA", "dữ liệu gửi sai")
    ok(g.meta["status"] == {"privacyStatus": "private", "publishAt": "2099-01-01T03:00:00Z", "selfDeclaredMadeForKids": False}, "hẹn giờ")
    ok(g.meta["snippet"]["title"] == good["title"] and g.meta["snippet"]["tags"] == good["tags"], "metadata")
    ok(up("a").status_code == 428 and g.created == 1, "đăng trùng không hỏi")
    fresh()
    ok(up("a", again=True).status_code == 200 and wait("a")["history"] == ["VID1"], "đăng lần nữa")
    ok(g.meta["status"]["privacyStatus"] == "private", "mặc định phải là riêng tư")
    # --- lỗi mạng: 500, mất phản hồi giữa chừng và ở mẩu cuối -> chỉ một video
    raw = project("b")
    fresh(fail=["500", "lost", None, None, "lost"])
    up("b")
    ok(wait("b")["status"] == "done" and g.data == raw and g.created == 1, "chịu lỗi mạng")
    # --- server không nhận dữ liệu: dừng, không lặp vô tận; rồi chạy tiếp cùng phiên
    raw = project("c")
    fresh(stall=True)
    up("c")
    s = wait("c")
    ok(s["status"] == "error" and s["session"], "đứng yên")
    v = c.get("/api/robo/projects/c/youtube")
    ok(v.json()["upload"]["can_retry"] and "SESSION-SECRET" not in v.text, "can_retry / lộ phiên")
    ok(up("c").status_code == 428, "phiên dở mà tạo phiên mới không hỏi")
    g.stall = False
    ok(c.post("/api/robo/projects/c/youtube/retry", json={}).status_code == 200, "retry")
    ok(wait("c")["status"] == "done" and g.created == 1 and g.data == raw, "chạy tiếp tạo phiên mới")
    # --- phiên hết hạn
    project("d")
    fresh(fail=[None, "gone"])
    up("d")
    s = wait("d")
    ok(s["status"] == "error" and not s["session"] and not yt._public("d")["upload"]["can_retry"], "phiên hết hạn")
    # --- mp4 đổi giữa chừng
    project("e")
    fresh(stall=True)
    up("e")
    wait("e")
    (TMP / "robo/e/e.mp4").write_bytes(b"khac")
    g.stall = False
    c.post("/api/robo/projects/e/youtube/retry", json={})
    s = wait("e")
    ok(s["status"] == "error" and "thay đổi" in s["message"] and not s["session"] and not g.data, "mp4 đổi")
    # --- thumbnail lỗi: video vẫn tính là đã đăng, đặt lại được mà không upload lại
    project("f")
    fresh(thumb_status=403)
    up("f")
    s = wait("f")
    ok(s["status"] == "done" and "youtube.com/verify" in s["thumb_error"], "thumb 403")
    g.thumb_status = 200
    c.post("/api/robo/projects/f/youtube/retry", json={})
    ok(wait("f")["thumb_error"] is None and g.created == 1, "đặt lại thumbnail")
    # --- app khởi động lại giữa chừng
    raw = project("h")
    fresh(stall=True)
    up("h")
    wait("h")
    g.stall = False
    yt._update("h", status="uploading")
    ok(yt._public("h")["upload"]["status"] == "error", "không báo bị ngắt")
    yt.resume_pending()
    ok(wait("h")["status"] == "done" and g.created == 1 and g.data == raw, "resume khi khởi động")
    # --- hủy
    project("k")
    fresh()
    orig = g.put

    def put(r):
        yt._cancel.add("k")
        return orig(r)
    g.put = put
    up("k")
    ok(wait("k")["status"] == "cancelled", "hủy")
    # --- token hết hạn
    project("m")
    fresh(expired=True)
    yt._access.update(token="", until=0)
    up("m")
    ok("Kết nối lại" in wait("m")["message"] and c.get("/api/robo/youtube").json()["expired"], "invalid_grant")
    ok(up("m").status_code == 409, "hết hạn mà vẫn cho đăng")
    # --- ngắt kết nối
    ok(c.post("/api/robo/youtube/disconnect", json={}).json()["connected"] is False and not yt.TOKEN_FILE.exists(), "ngắt")
    ok(c.get("/api/robo/file/state/a/youtube.json").status_code == 404, "lộ youtube.json qua route file")
    dump = "".join(f.read_text(encoding="utf-8") for f in (TMP / "out").rglob("*.json"))
    ok("RT-SECRET" not in dump and "SECRET-CS" not in dump, "token còn trong output")
print(f"OK {N} kiểm tra")
