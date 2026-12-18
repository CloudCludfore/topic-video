"""Đăng video robo thẳng lên YouTube (YouTube Data API v3): kết nối kênh bằng OAuth một lần, upload, đặt thumbnail, hẹn giờ.

- Client ID/secret lấy từ .env (YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET). Refresh token lưu ở output/youtube/token.json
  (ngoài repo, không route nào phục vụ file này), không bao giờ trả về trình duyệt hay ghi log.
- Upload dạng resumable trong thread. Trạng thái từng project ở output/robo/<p>/youtube.json, gồm cả phiên upload, nên app
  khởi động lại thì gửi tiếp đúng phiên cũ (không tạo video trùng).
- Thumbnail của Shorts chỉ ăn khi YouTube xử lý xong video, nên thứ tự là: gửi mp4 -> chờ xử lý -> thumbnails.set.
"""

import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode, urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel

from . import robo
from .config import (OUTPUT_DIR, ROBO_MOUNT, YOUTUBE_CATEGORY_ID, YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET,
                     YOUTUBE_REDIRECT_URI)

router = APIRouter(prefix="/api/robo")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://youtube.googleapis.com/youtube/v3"
UPLOAD = "https://youtube.googleapis.com/upload/youtube/v3"
SCOPE_UPLOAD = "https://www.googleapis.com/auth/youtube.upload"
SCOPE_READ = "https://www.googleapis.com/auth/youtube.readonly"  # tên kênh + trạng thái xử lý video

TOKEN_FILE = OUTPUT_DIR / "youtube" / "token.json"
COOKIE = "yt_oauth"
COOKIE_PATH = "/api/robo/youtube"
CHUNK = 8 * 1024 * 1024  # bội của 256 KiB theo giao thức resumable
RETRIES = 6
POLL_SEC = 15
PROCESS_TIMEOUT = 2 * 3600
MIN_LEAD = timedelta(minutes=15)  # hẹn giờ tối thiểu, để kịp upload + xử lý + thumbnail
ACTIVE = ("uploading", "processing", "thumbnail")
TRANSPORT: httpx.BaseTransport | None = None  # test thay bằng MockTransport

_lock = threading.RLock()
_threads: dict[str, threading.Thread] = {}
_cancel: set[str] = set()
_access = {"token": "", "until": 0.0}


class YtError(Exception):
    """Lỗi hiện được cho người dùng (không chứa token)."""


class Cancelled(Exception):
    pass


def _client(timeout: float = 60) -> httpx.Client:
    return httpx.Client(timeout=timeout, transport=TRANSPORT)


def _write_json(f: Path, data: dict, private: bool = False) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f".{f.name}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if private else 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        json.dump(data, h, ensure_ascii=False, indent=1)
    os.replace(tmp, f)


def _read_json(f: Path) -> dict | None:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _google_error(r: httpx.Response) -> str:
    """Câu lỗi ngắn từ phản hồi của Google."""
    try:
        e = r.json().get("error")
    except (ValueError, AttributeError):
        e = None
    if isinstance(e, dict):
        reason = next((x.get("reason", "") for x in e.get("errors") or [] if isinstance(x, dict)), "")
        known = {"quotaExceeded": "Hết hạn mức YouTube API hôm nay (đặt lại lúc 0 giờ giờ Thái Bình Dương)",
                 "uploadLimitExceeded": "Kênh đã hết lượt đăng video trong ngày",
                 "youtubeSignupRequired": "Tài khoản Google này chưa có kênh YouTube",
                 "accessNotConfigured": "Chưa bật YouTube Data API v3 trong project Google Cloud"}
        return known.get(reason) or f"YouTube báo lỗi {r.status_code}: {str(e.get('message', ''))[:300]} {f'({reason})' if reason else ''}".strip()
    return f"Google báo lỗi {r.status_code}" + (f": {e}" if isinstance(e, str) else "")


# ---------- kết nối kênh ----------
def configured() -> bool:
    return bool(YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET)


def _access_token(force: bool = False) -> str:
    with _lock:
        if not force and _access["token"] and time.time() < _access["until"]:
            return _access["token"]
        saved = _read_json(TOKEN_FILE)
        if not saved or not saved.get("refresh_token") or saved.get("invalid"):
            raise YtError("Chưa kết nối kênh YouTube (hoặc kết nối đã hết hạn): bấm Kết nối lại")
        try:
            with _client(30) as c:
                r = c.post(TOKEN_URL, data={"client_id": YOUTUBE_CLIENT_ID, "client_secret": YOUTUBE_CLIENT_SECRET,
                                            "refresh_token": saved["refresh_token"], "grant_type": "refresh_token"})
        except httpx.HTTPError as e:
            raise YtError(f"Không gọi được Google ({type(e).__name__})")
        if r.status_code != 200:
            if "invalid_grant" in r.text:  # bị thu hồi, hoặc app OAuth còn ở chế độ Testing (token sống 7 ngày)
                _write_json(TOKEN_FILE, saved | {"invalid": True}, private=True)
                raise YtError("Kết nối YouTube đã hết hạn hoặc bị thu hồi: bấm Kết nối lại")
            raise YtError(_google_error(r))
        t = r.json()
        _access.update(token=t["access_token"], until=time.time() + int(t.get("expires_in", 3600)) - 120)
        return _access["token"]


def _api(c: httpx.Client, method: str, url: str, **kw) -> httpx.Response:
    """Gọi API kèm access token; 401 thì làm mới token một lần."""
    headers = kw.pop("headers", {})
    for force in (False, True):
        r = c.request(method, url, headers={**headers, "Authorization": f"Bearer {_access_token(force)}"}, **kw)
        if r.status_code != 401:
            break
    return r


def _page(title: str, msg: str, status: int = 200) -> HTMLResponse:
    r = HTMLResponse(f"""<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{html.escape(title)}</title><body style="font:16px system-ui;background:#0b0f16;color:#e8edf5;display:grid;place-items:center;min-height:90vh">
<main style="max-width:34rem;padding:1.5rem"><h1 style="font-size:1.4rem">{html.escape(title)}</h1><p>{html.escape(msg)}</p>
<p><a style="color:#8db7ff" href="/#/robo">Về Robo Videos</a></p></main></body></html>""", status_code=status,
                     headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    r.delete_cookie(COOKIE, path=COOKIE_PATH)
    return r


def _json_only(request: Request) -> None:
    """Chỉ nhận application/json: trang lạ không gửi được kiểu này nếu không qua preflight CORS (chống CSRF)."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Cần Content-Type: application/json")


@router.get("/youtube")
def status():
    t = _read_json(TOKEN_FILE) or {}
    u = urlsplit(YOUTUBE_REDIRECT_URI)
    return {"configured": configured(), "connected": bool(t.get("refresh_token")) and not t.get("invalid"),
            "expired": bool(t.get("invalid")), "channel": t.get("channel"), "connected_at": t.get("connected_at"),
            "redirect_uri": YOUTUBE_REDIRECT_URI,
            # cookie OAuth phải đặt đúng tên miền của redirect URI, kể cả khi đang mở app qua localhost
            "connect_url": f"{u.scheme}://{u.netloc}{COOKIE_PATH}/connect"}


@router.get("/youtube/connect")
def connect():
    if not configured():
        return _page("Chưa cấu hình YouTube", "Thiếu YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET trong .env của server.", 503)
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    r = RedirectResponse(f"{AUTH_URL}?" + urlencode({
        "client_id": YOUTUBE_CLIENT_ID, "redirect_uri": YOUTUBE_REDIRECT_URI, "response_type": "code",
        "scope": f"{SCOPE_UPLOAD} {SCOPE_READ}", "access_type": "offline", "prompt": "consent select_account",
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}), 302,
        headers={"Cache-Control": "no-store"})
    r.set_cookie(COOKIE, f"{state}.{verifier}", max_age=600, path=COOKIE_PATH, httponly=True, samesite="lax",
                 secure=YOUTUBE_REDIRECT_URI.startswith("https://"))
    return r


@router.get("/youtube/callback")
def callback(request: Request, state: str = "", code: str = "", error: str = ""):
    want, _, verifier = request.cookies.get(COOKIE, "").partition(".")
    if not want or not hmac.compare_digest(want.encode(), state.encode()):
        return _page("Không kết nối được", "Phiên kết nối không khớp hoặc quá 10 phút. Hãy bấm Kết nối lại từ tab Đăng.", 400)
    if error or not code:
        return _page("Chưa kết nối", "Bạn đã từ chối cấp quyền trên trang của Google." if error == "access_denied"
                     else f"Google trả về lỗi: {error[:100] or 'thiếu mã'}", 400)
    try:
        with _client(30) as c:
            r = c.post(TOKEN_URL, data={"client_id": YOUTUBE_CLIENT_ID, "client_secret": YOUTUBE_CLIENT_SECRET,
                                        "code": code, "code_verifier": verifier, "grant_type": "authorization_code",
                                        "redirect_uri": YOUTUBE_REDIRECT_URI})
            if r.status_code != 200:
                return _page("Không kết nối được", _google_error(r), 502)
            t = r.json()
            granted = t.get("scope", "").split()
            if SCOPE_UPLOAD not in granted or SCOPE_READ not in granted:
                return _page("Thiếu quyền", "Cần tick đủ cả hai quyền YouTube (tải video lên và xem tài khoản). Hãy kết nối lại.", 400)
            if not t.get("refresh_token"):
                return _page("Không kết nối được", "Google không trả refresh token. Hãy kết nối lại.", 502)
            ch = c.get(f"{API}/channels", params={"part": "snippet", "mine": "true"},
                       headers={"Authorization": f"Bearer {t['access_token']}"})
    except httpx.HTTPError as e:
        return _page("Không kết nối được", f"Không gọi được Google ({type(e).__name__})", 502)
    if ch.status_code != 200:
        return _page("Không kết nối được", _google_error(ch), 502)
    items = ch.json().get("items") or []
    if not items:
        return _page("Không kết nối được", "Tài khoản này chưa có kênh YouTube.", 400)
    channel = {"id": items[0]["id"], "title": items[0]["snippet"]["title"]}
    with _lock:
        if _busy():
            return _page("Chưa đổi được kênh", "Đang có video tải lên; đợi xong rồi kết nối lại.", 409)
        _write_json(TOKEN_FILE, {"refresh_token": t["refresh_token"], "channel": channel, "connected_at": time.time()},
                    private=True)
        _access.update(token=t["access_token"], until=time.time() + int(t.get("expires_in", 3600)) - 120)
    return _page("Đã kết nối YouTube", f"Kênh: {channel['title']}. Bạn có thể đóng tab này và quay lại tab Đăng.")


@router.post("/youtube/disconnect", dependencies=[Depends(_json_only)])
def disconnect():
    with _lock:
        if _busy():
            raise HTTPException(409, "Đang có video tải lên, đợi xong rồi ngắt kết nối")
        saved = _read_json(TOKEN_FILE) or {}
        TOKEN_FILE.unlink(missing_ok=True)
        _access.update(token="", until=0.0)
    if saved.get("refresh_token"):
        try:
            with _client(15) as c:
                c.post(REVOKE_URL, data={"token": saved["refresh_token"]})
        except httpx.HTTPError:
            pass  # token đã xoá ở đây; có thể gỡ quyền thêm tại myaccount.google.com/permissions
    return status()


# ---------- trạng thái upload của project ----------
def _state_file(p: str) -> Path:
    return robo.STATE_DIR / p / "youtube.json"


def _alive(p: str) -> bool:
    t = _threads.get(p)
    return bool(t and t.is_alive())


def _busy() -> bool:
    return any(t.is_alive() for t in _threads.values())


def _update(p: str, **kw) -> dict:
    with _lock:
        s = (_read_json(_state_file(p)) or {}) | kw | {"updated": time.time()}
        _write_json(_state_file(p), s, private=True)
        return s


def _mp4(p: str) -> Path:
    return Path(ROBO_MOUNT) / p / f"{p}.mp4"


def _stat(f: Path) -> dict | None:
    try:
        s = f.stat()
    except OSError:
        return None
    return {"size": s.st_size, "mtime": s.st_mtime}


def _public(p: str) -> dict:
    s = _read_json(_state_file(p)) or {}
    if s.get("status") in ACTIVE and not _alive(p):
        s |= {"status": "error", "message": "Bị ngắt giữa chừng (app khởi động lại)"}
    s["can_retry"] = s.get("status") == "error" and bool(s.get("video_id") or s.get("session")) \
        or s.get("status") == "done" and bool(s.get("thumb_error"))
    s.pop("session", None)  # URL phiên upload dùng được như mật khẩu, không đưa ra ngoài
    return {"upload": s if s.get("status") else None, "mp4": _stat(_mp4(p))}


@router.get("/projects/{p}/youtube")
def upload_state(p: str):
    return _public(robo._project(p))


# ---------- upload ----------
class UploadReq(BaseModel):
    privacy: Literal["private", "unlisted", "public"] = "private"
    publish_at: datetime | None = None  # có giá trị -> private + publishAt
    made_for_kids: bool  # bắt buộc người dùng tự khai (COPPA), không có mặc định
    again: bool = False  # đăng thêm lần nữa dù project đã có video trên YouTube


def tags_length(tags: list[str]) -> int:
    """Cách YouTube đếm: cộng dấu phân cách, tag có dấu cách thêm 2 ký tự ngoặc kép."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)


def metadata(d: dict, req: UploadReq, now: datetime | None = None) -> dict:
    """Body cho videos.insert từ bản soạn đăng; sai giới hạn của YouTube thì YtError."""
    title, desc = d.get("title", "").strip(), d.get("description", "").strip()
    tags = [t.strip() for t in d.get("tags", []) if t.strip()]
    if not title:
        raise YtError("Chưa có tiêu đề: điền ở mục 1 rồi bấm Lưu")
    if len(title) > 100:
        raise YtError(f"Tiêu đề dài {len(title)} ký tự, YouTube chỉ nhận tối đa 100")
    if len(desc) > 5000:
        raise YtError("Mô tả dài quá 5000 ký tự")
    if any(x in title + desc for x in "<>"):
        raise YtError("YouTube không nhận ký tự < hoặc > trong tiêu đề và mô tả")
    if tags_length(tags) > 500:
        raise YtError(f"Tổng độ dài tag là {tags_length(tags)}, YouTube chỉ nhận tối đa 500")
    st = {"privacyStatus": req.privacy, "selfDeclaredMadeForKids": req.made_for_kids}
    if req.publish_at:
        if req.publish_at.tzinfo is None:
            raise YtError("Giờ hẹn đăng thiếu múi giờ")
        at = req.publish_at.astimezone(timezone.utc)
        if at < (now or datetime.now(timezone.utc)) + MIN_LEAD:
            raise YtError("Giờ hẹn phải cách hiện tại ít nhất 15 phút (để kịp tải lên và xử lý)")
        st |= {"privacyStatus": "private", "publishAt": at.strftime("%Y-%m-%dT%H:%M:%SZ")}
    return {"snippet": {"title": title, "description": desc, "tags": tags, "categoryId": YOUTUBE_CATEGORY_ID,
                        "defaultLanguage": "vi", "defaultAudioLanguage": "vi"}, "status": st}


async def _runner_json(path: str, params: dict | None = None):
    r = await robo._runner("GET", path, params=params)
    body = json.loads(r.body)
    if r.status_code != 200:
        raise HTTPException(r.status_code, body.get("detail", "Runner lỗi") if isinstance(body, dict) else "Runner lỗi")
    return body


@router.post("/projects/{p}/youtube", dependencies=[Depends(_json_only)])
async def upload(p: str, req: UploadReq):
    robo._project(p)
    tok = _read_json(TOKEN_FILE) or {}
    if not configured() or not tok.get("refresh_token") or tok.get("invalid"):
        raise HTTPException(409, "Chưa kết nối kênh YouTube")
    jobs = await _runner_json("/jobs", {"project": p})
    if any(j.get("status") == "running" and j.get("kind") in ("compose", "full") for j in jobs):
        raise HTTPException(409, "Project đang render/ghép video, đợi xong rồi đăng")
    pub = await _runner_json(f"/projects/{p}/publish")
    mp4 = _stat(_mp4(p))
    if not mp4 or not mp4["size"]:
        raise HTTPException(400, f"Chưa có {p}.mp4: ghép video ở tab Ghép trước")
    try:
        body = metadata(pub["data"], req)
    except YtError as e:
        raise HTTPException(400, str(e))
    with _lock:
        if _alive(p):
            raise HTTPException(409, "Video này đang được tải lên")
        old = _read_json(_state_file(p)) or {}
        # phiên dở có thể đã tạo video trên kênh: cũng phải xác nhận rồi mới tạo phiên mới
        if (old.get("video_id") or old.get("session")) and not req.again:
            raise HTTPException(428, "Project này đã đăng (hoặc đang đăng dở) lên YouTube; xác nhận nếu muốn đăng thêm bản nữa")
        history = old.get("history", []) + ([old["video_id"]] if old.get("video_id") else [])
        _write_json(_state_file(p), {"status": "uploading", "message": "Đang chuẩn bị tải lên", "sent": 0, "size": mp4["size"],
                                     "mtime": mp4["mtime"], "body": body, "channel": tok.get("channel"),
                                     "history": history, "started": time.time(), "updated": time.time()}, private=True)
        _spawn(p)
    return _public(p)


@router.post("/projects/{p}/youtube/retry", dependencies=[Depends(_json_only)])
def retry(p: str):
    """Chạy tiếp từ chỗ dở: phiên upload cũ, hoặc chỉ còn chờ xử lý/đặt thumbnail."""
    robo._project(p)
    with _lock:
        if _alive(p):
            raise HTTPException(409, "Video này đang được tải lên")
        if not _public(p)["upload"] or not _public(p)["upload"]["can_retry"]:
            raise HTTPException(409, "Không có lượt đăng nào để chạy tiếp")
        s = _read_json(_state_file(p))
        tok = _read_json(TOKEN_FILE) or {}
        if (tok.get("channel") or {}).get("id") != (s.get("channel") or {}).get("id"):
            raise HTTPException(409, "Lượt đăng dở thuộc kênh khác với kênh đang kết nối")
        _update(p, status="processing" if s.get("video_id") else "uploading", message="Đang chạy tiếp", thumb_error=None)
        _spawn(p)
    return _public(p)


@router.post("/projects/{p}/youtube/cancel", dependencies=[Depends(_json_only)])
def cancel(p: str):
    robo._project(p)
    with _lock:
        if not _alive(p) or (_read_json(_state_file(p)) or {}).get("status") != "uploading":
            raise HTTPException(409, "Chỉ hủy được khi đang gửi file")
        _cancel.add(p)
    return _public(p)


def _spawn(p: str) -> None:
    _cancel.discard(p)
    t = threading.Thread(target=_work, args=(p,), name=f"yt-{p}", daemon=True)
    _threads[p] = t
    t.start()


def resume_pending() -> None:
    """Gọi khi app khởi động: chạy tiếp các lượt đăng người dùng đã bấm mà bị ngắt do app khởi động lại."""
    tok = _read_json(TOKEN_FILE) or {}
    if not configured() or not tok.get("refresh_token") or tok.get("invalid"):
        return
    with _lock:
        for f in robo.STATE_DIR.glob("*/youtube.json"):
            s = _read_json(f) or {}
            same = (tok.get("channel") or {}).get("id") == (s.get("channel") or {}).get("id")
            if s.get("status") in ACTIVE and (s.get("session") or s.get("video_id")) and same and not _alive(f.parent.name):
                _spawn(f.parent.name)


def _work(p: str) -> None:
    try:
        s = _read_json(_state_file(p))
        if not s.get("video_id"):
            vid = _send(p, s)
            _update(p, video_id=vid, session=None, sent=s["size"], status="processing",
                    message="Đã tải lên, chờ YouTube xử lý")
        else:
            vid = s["video_id"]
        _wait_processed(p, vid)
        err = _set_thumb(p, vid)
        _update(p, status="done", thumb_error=err, finished=time.time(),
                message="Đã đăng, nhưng chưa đặt được thumbnail" if err else "Đã đăng xong")
    except Cancelled:
        _update(p, status="cancelled", session=None, message="Đã hủy tải lên")
    except YtError as e:
        _update(p, status="error", message=str(e))
    except Exception as e:  # không đưa nội dung lỗi lạ ra ngoài: có thể chứa URL phiên upload
        _update(p, status="error", message=f"Lỗi không mong đợi: {type(e).__name__}")


def _retrying(fn, what: str):
    """Gọi fn() -> Response, thử lại khi rớt mạng / 5xx / 429 với thời gian chờ tăng dần."""
    last = ""
    for i in range(RETRIES):
        if i:
            time.sleep(min(60, 2 ** i))
        try:
            r = fn()
        except httpx.HTTPError as e:
            last = type(e).__name__
            continue
        if r.status_code < 500 and r.status_code != 429:
            return r
        last = f"mã {r.status_code}"
    raise YtError(f"{what} không được sau {RETRIES} lần thử ({last})")


def _offset(r: httpx.Response) -> int:
    """Số byte server đã nhận, theo header Range: bytes=0-N của phản hồi 308."""
    rng = r.headers.get("range", "")
    return int(rng.rsplit("-", 1)[1]) + 1 if "-" in rng else 0


def _send(p: str, s: dict) -> str:
    """Gửi mp4 theo phiên resumable, trả về id video."""
    f, size = _mp4(p), s["size"]
    done = lambda r: r.status_code in (200, 201)

    def unchanged() -> None:
        now = _stat(f)
        if not now or now["size"] != size or now["mtime"] != s["mtime"]:
            _update(p, session=None)
            raise YtError(f"{p}.mp4 đã thay đổi trong lúc tải lên: đăng lại từ đầu")

    with _client(300) as c:
        unchanged()
        url = s.get("session")

        def query():
            return _retrying(lambda: c.put(url, headers={"Content-Range": f"bytes */{size}"}), "Hỏi tiến độ tải lên")

        if url:
            r = query()
        else:
            r = _retrying(lambda: _api(c, "POST", f"{UPLOAD}/videos", params={"uploadType": "resumable", "part": "snippet,status"},
                                       headers={"X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
                                       json=s["body"]), "Tạo phiên tải lên")
            if r.status_code != 200 or not r.headers.get("location"):
                raise YtError(_google_error(r))
            url = r.headers["location"]
            _update(p, session=url, message="Đang tải lên")
            r = None
        pos, stuck, tried = 0, 0, False
        with f.open("rb") as h:
            while True:
                if r is not None:
                    if done(r):
                        return r.json()["id"]
                    if r.status_code != 308:
                        _update(p, session=None)
                        raise YtError("Phiên tải lên đã hết hạn: kiểm tra YouTube Studio xem đã có video chưa rồi mới đăng lại"
                                      if r.status_code in (404, 410) else _google_error(r))
                    new = _offset(r)
                    stuck = stuck + 1 if tried and new <= pos else 0
                    if stuck >= RETRIES:
                        raise YtError("YouTube không nhận thêm dữ liệu, thử Chạy tiếp sau")
                    pos = new
                    _update(p, sent=pos, message="Đang tải lên")
                if p in _cancel:
                    try:
                        c.delete(url)
                    except httpx.HTTPError:
                        pass
                    raise Cancelled
                unchanged()
                h.seek(pos)
                data = h.read(CHUNK)
                tried = True
                try:
                    r = c.put(url, content=data, headers={"Content-Type": "video/mp4",
                                                          "Content-Range": f"bytes {pos}-{pos + len(data) - 1}/{size}"})
                    if r.status_code >= 500 or r.status_code == 429:
                        time.sleep(2)
                        r = query()
                except httpx.HTTPError:
                    time.sleep(2)
                    r = query()  # mất phản hồi: hỏi server đã nhận tới đâu, kể cả khi video đã tạo xong


def _wait_processed(p: str, vid: str) -> None:
    _update(p, status="processing", message="Đã tải lên, chờ YouTube xử lý")
    end = time.time() + PROCESS_TIMEOUT
    with _client() as c:
        while True:
            r = _retrying(lambda: _api(c, "GET", f"{API}/videos", params={"part": "status,processingDetails", "id": vid}),
                          "Hỏi trạng thái xử lý")
            if r.status_code != 200:
                raise YtError(_google_error(r))
            items = r.json().get("items") or []
            if items:
                up = items[0].get("status", {})
                if up.get("uploadStatus") in ("failed", "rejected", "deleted"):
                    raise YtError(f"YouTube không nhận video: {up.get('failureReason') or up.get('rejectionReason') or up['uploadStatus']}")
                proc = items[0].get("processingDetails", {}).get("processingStatus")
                if proc == "succeeded" or up.get("uploadStatus") == "processed":
                    return
                if proc in ("failed", "terminated"):
                    raise YtError("YouTube xử lý video không thành công, xem trong YouTube Studio")
            if time.time() > end:
                raise YtError("YouTube xử lý quá lâu; video đã ở trên kênh, bấm Chạy tiếp sau để đặt thumbnail")
            time.sleep(POLL_SEC)


def _set_thumb(p: str, vid: str) -> str | None:
    """Đặt thumbnail; lỗi thì trả câu lỗi (video vẫn đã đăng)."""
    f = Path(ROBO_MOUNT) / p / "thumb" / "thumbnail.png"
    if not f.is_file():
        return "Chưa có thumb/thumbnail.png"
    _update(p, status="thumbnail", message="Đang đặt thumbnail")
    try:
        data = f.read_bytes()
        with _client(120) as c:
            r = _retrying(lambda: _api(c, "POST", f"{UPLOAD}/thumbnails/set", params={"videoId": vid, "uploadType": "media"},
                                       headers={"Content-Type": "image/png"}, content=data), "Đặt thumbnail")
    except (YtError, OSError) as e:
        return str(e) if isinstance(e, YtError) else "Không đọc được thumbnail.png"
    if r.status_code == 200:
        return None
    if r.status_code == 403:
        return f"{_google_error(r)}. Kênh cần xác minh số điện thoại (youtube.com/verify) mới dùng được thumbnail riêng"
    return _google_error(r)
