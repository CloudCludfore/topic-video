"""Bộ chuyển tiếp đổi tên model cho agent dự phòng (chỉ nghe trên 127.0.0.1).

Claude CLI chỉ nhận tên model Claude, nên khi Kiro lỗi run_agent.sh trỏ ANTHROPIC_BASE_URL tới
    http://127.0.0.1:<FWD_PORT>/m/<model>
Mọi request tới /m/<model>/<đường dẫn> được chuyển nguyên sang CLIProxyAPI (<CLIPROXY_URL>/<đường dẫn>), riêng
trường "model" trong body JSON đổi thành <model>. Header (cả key do agent gửi) đi thẳng sang proxy, không lưu, không in.
Các lần chạy Kiro đi qua /k/<khoá>/<đường dẫn> (khoá = tên agent + pid, mỗi lần chạy một khoá): body giữ nguyên
(trừ khi quá lớn: ảnh cũ được thay bằng dòng chữ, xem trim_images), bộ chuyển tiếp chỉ đọc mã lỗi. Khi Kiro hỏng hội thoại (400 TOOL_USE_RESULT_MISMATCH / orphaned tool_result) hoặc proxy
trả 503 "no auth available" liên tiếp, khoá đó bị đánh dấu hỏng và mọi request sau trả ngay 400 (CLI không tự thử lại
400) để run_agent.sh chuyển sang model dự phòng trong vài giây thay vì chờ CLI thử lại ~10 phút.
Không có thao tác nào khác: chỉ chuyển tiếp HTTP tới đúng một proxy cố định.
"""

import http.client
import json
import os
import re
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROXY_URL = os.getenv("CLIPROXY_URL", "http://127.0.0.1:8317").rstrip("/")
FWD_PORT = int(os.getenv("AGENT_FWD_PORT", "8319"))
MODEL_RE = re.compile(r"[a-z0-9][a-z0-9.\-]{0,63}", re.ASCII)
PATH_RE = re.compile(r"^/([mk])/([^/]+)(/[^?#]*)(\?[^#]*)?$")
KEY_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\-]{0,79}", re.ASCII)
HOP = {"host", "content-length", "connection", "keep-alive", "transfer-encoding", "proxy-connection", "upgrade", "te"}
MAX_BODY = 64 * 1024 * 1024
TIMEOUT = 900
MAX_ERR_BODY = 256 * 1024

# Theo dõi lỗi Kiro theo khoá /k/<khoá>
BROKEN_RE = re.compile(r"TOOL_USE_RESULT_MISMATCH|orphaned tool_result|unexpected tool_use_id")
NOAUTH_RE = re.compile(r"auth_unavailable|no auth available")
NOAUTH_LIMIT = 3        # số 503 "no auth" liên tiếp thì coi Kiro đang sập
NOAUTH_WINDOW = 120     # giây: các 503 phải nằm trong cửa sổ này
DOWN_FOR = 600          # giây: sau khi thấy Kiro sập, agent mới khởi động thẳng bằng model dự phòng
KEEP_KEYS = 3600        # giây: dọn trạng thái khoá cũ
_LOCK = threading.Lock()
_KEYS: dict[str, dict] = {}   # khoá -> {"t": lần cuối, "noauth": [thời điểm 503], "dead": lý do | None}
_DOWN_AT = 0.0
SLOW_FOR = 2 * 3600
_SLOW_AT = 0.0


def _key(k: str) -> dict:
    now = time.time()
    for old in [x for x, v in _KEYS.items() if now - v["t"] > KEEP_KEYS]:
        del _KEYS[old]
    st = _KEYS.setdefault(k, {"t": now, "noauth": [], "dead": None})
    st["t"] = now
    return st


def dead_reason(k: str) -> str | None:
    with _LOCK:
        return _KEYS[k]["dead"] if k in _KEYS else None


def note_result(k: str, status: int, body: bytes = b"") -> str | None:
    """Ghi nhận kết quả một request Kiro của khoá k; trả lý do nếu khoá vừa bị đánh dấu hỏng."""
    global _DOWN_AT
    text = body[:MAX_ERR_BODY].decode("utf-8", "replace")
    now = time.time()
    with _LOCK:
        st = _key(k)
        if 200 <= status < 300:
            st["noauth"] = []
            return None
        if status == 400 and BROKEN_RE.search(text):
            st["dead"] = "Kiro làm hỏng hội thoại (tool_result không khớp)"
        elif status == 503 and NOAUTH_RE.search(text):
            st["noauth"] = [t for t in st["noauth"] if now - t <= NOAUTH_WINDOW] + [now]
            if len(st["noauth"]) >= NOAUTH_LIMIT:
                st["dead"] = f"proxy hết tài khoản Kiro ({len(st['noauth'])} lần 503 liên tiếp)"
                _DOWN_AT = now
        return st["dead"]


def mark_slow() -> None:
    """Một agent vừa chạy quá giờ qua Kiro: các agent sau trong SLOW_FOR giây chạy thẳng bằng model dự phòng."""
    global _SLOW_AT
    _SLOW_AT = time.time()


_AGY_BACK = 0.0  # lúc hạn mức agy có lại
_AGY_QUOTA_RE = re.compile(r"quota (?:reached|exceeded|exhausted)", re.I)


def note_agy(text: str) -> bool:
    """Ghi nhận lỗi agy hết hạn mức ("… quota reached … Resets in 1h55m8s"); True nếu đúng là lỗi đó."""
    global _AGY_BACK
    if not _AGY_QUOTA_RE.search(text or ""):
        return False
    m = re.search(r"Resets in (?=\d)(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", text)
    wait = sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 3600
    _AGY_BACK = time.time() + wait
    return True


def agy_out() -> bool:
    """True khi agy đang hết hạn mức: agent mới phải chạy qua cliproxy (Kiro)."""
    return time.time() < _AGY_BACK


def kiro_down() -> bool:
    """True nếu vừa thấy Kiro sập (503 không còn tài khoản) trong DOWN_FOR giây, hoặc quá chậm trong SLOW_FOR giây gần đây."""
    now = time.time()
    return now - _DOWN_AT < DOWN_FOR or now - _SLOW_AT < SLOW_FOR


# Block system Claude CLI tự chèn: upstream Gemini trả 429 "Resource has been exhausted" khi thấy dòng định danh SDK
# (đã thử: cùng request bỏ dòng này thì 200). Header billing vô nghĩa với model khác nên bỏ luôn.
DROP_SYSTEM_RE = re.compile(r"^\s*(x-anthropic-billing-header:|You are a Claude agent, built on Anthropic's Claude Agent SDK)")


def rewrite(body: bytes, model: str) -> bytes:
    """Đổi trường model trong body JSON và bỏ các block system định danh CLI; body không phải JSON object thì giữ
    nguyên."""
    try:
        data = json.loads(body)
    except ValueError:
        return body
    if isinstance(data, dict) and "model" in data:
        data["model"] = model
        system = data.get("system")
        if isinstance(system, list):
            data["system"] = [b for b in system if not (isinstance(b, dict) and isinstance(b.get("text"), str)
                                                         and DROP_SYSTEM_RE.match(b["text"]))]
        return json.dumps(data, ensure_ascii=False).encode()
    return body


# Kiro: request lớn hơn ~900 KB thì phía Kiro cắt đầu hội thoại cho vừa, làm tool_result mất tool_use đi kèm
# (400 "unexpected tool_use_id"; đã thử: 850 KB qua, 950 KB lỗi, ảnh hay chữ đều vậy). Agent cảnh hay vượt ngưỡng vì
# đọc nhiều ảnh render (~200 KB/ảnh), nên khi body Kiro vượt KIRO_MAX_BODY thì thay ảnh cũ bằng một dòng chữ.
KIRO_MAX_BODY = int(os.getenv("KIRO_MAX_BODY", str(700 * 1024)))
IMG_GONE = "[ảnh đã xem ở lượt trước, đã bỏ khỏi hội thoại cho nhẹ; Read lại file nếu cần xem tiếp]"
# Tin cuối có nhiều ảnh (agent Read song song vài ảnh trong một lượt, vd hai dải test 3 khung) mà vẫn vượt ngưỡng:
# bỏ các ảnh đầu của tin cuối, luôn giữ ảnh cuối cùng; agent được nhắc đọc lại từng ảnh một.
IMG_TOO_BIG = "[ảnh này chưa gửi được vì cả lượt quá nhiều ảnh; Read lại file này riêng, mỗi lượt một ảnh]"


def _size(x) -> int:
    return len(json.dumps(x, ensure_ascii=False).encode())


def trim_images(body: bytes, limit: int = None) -> bytes:
    """Body Kiro vượt limit: thay ảnh (trong tool_result và tin user) bằng dòng chữ, cũ nhất trước, tới khi vừa limit;
    hết ảnh cũ mà vẫn vượt thì bỏ tiếp các ảnh đầu của tin cuối, luôn giữ ảnh cuối cùng. Cặp tool_use/tool_result giữ
    nguyên. Không vượt / không phải JSON thì trả nguyên body."""
    limit = KIRO_MAX_BODY if limit is None else limit
    if len(body) <= limit:
        return body
    try:
        data = json.loads(body)
    except ValueError:
        return body
    msgs = data.get("messages") if isinstance(data, dict) else None
    if not isinstance(msgs, list):
        return body
    def image_slots(ms):  # (danh sách chứa, vị trí) của từng block ảnh, theo thứ tự cũ -> mới
        out = []
        for m in ms:
            content = m.get("content") if isinstance(m, dict) and m.get("role") == "user" else None
            if not isinstance(content, list):
                continue
            for j, b in enumerate(content):
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "image":
                    out.append((content, j))
                elif b.get("type") == "tool_result" and isinstance(b.get("content"), list):
                    out += [(b["content"], i) for i, x in enumerate(b["content"])
                            if isinstance(x, dict) and x.get("type") == "image"]
        return out
    old, last = image_slots(msgs[:-1]), image_slots(msgs[-1:])[:-1]
    if not old and not last:
        return body
    size = _size(data)
    for slots, text in ((old, IMG_GONE), (last, IMG_TOO_BIG)):
        gone = {"type": "text", "text": text}
        for lst, i in slots:
            if size <= limit:
                break
            size -= _size(lst[i]) - _size(gone)
            lst[i] = dict(gone)
    return json.dumps(data, ensure_ascii=False).encode()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # không ghi log (tránh lộ header)
        pass

    def _fail(self, code: int, msg: str, etype: str = "api_error") -> None:
        body = json.dumps({"type": "error", "error": {"type": etype, "message": msg}}, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _send_raw(self, r, body: bytes) -> None:
        """Trả nguyên mã lỗi + thân (đã đọc hết) của proxy."""
        try:
            self.send_response(r.status, r.reason)
            for k, v in r.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass
        self.close_connection = True

    def _forward(self) -> None:
        m = PATH_RE.match(self.path)
        kind = m.group(1) if m else ""
        if not m or not (MODEL_RE if kind == "m" else KEY_RE).fullmatch(m.group(2)):
            return self._fail(404, "Đường dẫn chuyển tiếp không hợp lệ")
        name, path, query = m.group(2), m.group(3), m.group(4) or ""
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._fail(413, "Body quá lớn")
        body = self.rfile.read(n) if n else b""
        watch = kind == "k" and self.command == "POST" and path.startswith("/v1/messages")
        if watch and (why := dead_reason(name)):
            return self._fail(400, f"Ngừng dùng Kiro cho lần chạy này: {why}", "invalid_request_error")
        if body and kind == "m":
            body = rewrite(body, name)
        if body and watch:
            body = trim_images(body)
        up = urllib.parse.urlsplit(PROXY_URL)
        conn_cls = http.client.HTTPSConnection if up.scheme == "https" else http.client.HTTPConnection
        conn = conn_cls(up.hostname, up.port, timeout=TIMEOUT)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        headers["Content-Length"] = str(len(body))
        try:
            conn.request(self.command, up.path.rstrip("/") + path + query, body=body or None, headers=headers)
            r = conn.getresponse()
        except OSError as e:
            conn.close()
            return self._fail(502, f"Không gọi được proxy: {e.__class__.__name__}")
        if watch and not 200 <= r.status < 300:
            err = r.read(MAX_ERR_BODY)
            conn.close()
            if why := note_result(name, r.status, err):
                return self._fail(400, f"Ngừng dùng Kiro cho lần chạy này: {why}", "invalid_request_error")
            return self._send_raw(r, err)
        if watch:
            note_result(name, r.status)
        try:
            self.send_response(r.status, r.reason)
            for k, v in r.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            length = r.getheader("Content-Length")
            if length is not None:
                self.send_header("Content-Length", length)
            self.send_header("Connection", "close")  # không có Content-Length thì thân kết thúc khi đóng kết nối
            self.end_headers()
            while chunk := r.read1(65536):
                self.wfile.write(chunk)
                self.wfile.flush()
        except OSError:
            pass  # client đã đóng
        finally:
            conn.close()
            self.close_connection = True

    do_GET = do_POST = do_PUT = do_DELETE = _forward


_SERVER: ThreadingHTTPServer | None = None


def start(port: int = FWD_PORT) -> ThreadingHTTPServer | None:
    """Bật bộ chuyển tiếp trong thread nền; cổng bận thì bỏ qua (trả None)."""
    global _SERVER
    if _SERVER:
        return _SERVER
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        return None
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, name="modelfwd", daemon=True).start()
    _SERVER = srv
    return srv


if __name__ == "__main__":
    s = start()
    print("modelfwd", "on" if s else "port busy", FWD_PORT, flush=True)
    if s:
        threading.Event().wait()
