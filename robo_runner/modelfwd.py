"""Bộ chuyển tiếp đổi tên model cho agent dự phòng (chỉ nghe trên 127.0.0.1).

Claude CLI chỉ nhận tên model Claude, nên khi Kiro lỗi run_agent.sh trỏ ANTHROPIC_BASE_URL tới
    http://127.0.0.1:<FWD_PORT>/m/<model>
Mọi request tới /m/<model>/<đường dẫn> được chuyển nguyên sang CLIProxyAPI (<CLIPROXY_URL>/<đường dẫn>), riêng
trường "model" trong body JSON đổi thành <model>. Header (cả key do agent gửi) đi thẳng sang proxy, không lưu, không in.
Không có thao tác nào khác: chỉ chuyển tiếp HTTP tới đúng một proxy cố định.
"""

import http.client
import json
import os
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROXY_URL = os.getenv("CLIPROXY_URL", "http://127.0.0.1:8317").rstrip("/")
FWD_PORT = int(os.getenv("AGENT_FWD_PORT", "8319"))
MODEL_RE = re.compile(r"[a-z0-9][a-z0-9.\-]{0,63}", re.ASCII)
PATH_RE = re.compile(r"^/m/([^/]+)(/[^?#]*)(\?[^#]*)?$")
HOP = {"host", "content-length", "connection", "keep-alive", "transfer-encoding", "proxy-connection", "upgrade", "te"}
MAX_BODY = 64 * 1024 * 1024
TIMEOUT = 900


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


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # không ghi log (tránh lộ header)
        pass

    def _fail(self, code: int, msg: str) -> None:
        body = json.dumps({"type": "error", "error": {"type": "api_error", "message": msg}}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _forward(self) -> None:
        m = PATH_RE.match(self.path)
        if not m or not MODEL_RE.fullmatch(m.group(1)):
            return self._fail(404, "Đường dẫn chuyển tiếp không hợp lệ")
        model, path, query = m.group(1), m.group(2), m.group(3) or ""
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._fail(413, "Body quá lớn")
        body = self.rfile.read(n) if n else b""
        if body:
            body = rewrite(body, model)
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
