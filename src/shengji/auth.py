"""OAuth native loopback authorization. The verifier stays in the local process."""

import base64
import hashlib
import hmac
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .config import Failure

CLIENT = "shengji-cli"


def authorize(site, manual, scope="interview transcript draft history"):
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    state = secrets.token_urlsafe(32)
    callback = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            parts = urlsplit(self.path)
            params = parse_qs(parts.query)
            if (
                parts.path != "/callback"
                or self.headers.get("Host") != address
                or not hmac.compare_digest(params.get("state", [""])[0].encode(), state.encode())
                or params.get("iss") != [site]
                or not ("error" in params or "code" in params)
            ):
                self.send_error(400)
                return
            message = (
                "已取消连接。" if "error" in params else "已收到授权，请返回智能体查看连接结果。"
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(message.encode())
            callback.update(params)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 0.2
        address = f"127.0.0.1:{server.server_port}"
        redirect = f"http://{address}/callback"
        url = (
            site
            + "/oauth/authorize?"
            + urlencode(
                dict(
                    client_id=CLIENT,
                    response_type="code",
                    scope=scope,
                    redirect_uri=redirect,
                    code_challenge=challenge,
                    code_challenge_method="S256",
                    state=state,
                )
            )
        )
        print(
            "请在浏览器核对配对标记 " + state[:6] + " 并授权（5 分钟内）。",
            file=sys.stderr,
            flush=True,
        )
        if manual or not webbrowser.open(url):
            print(url, file=sys.stderr, flush=True)
        deadline = time.monotonic() + 300
        while not callback and time.monotonic() < deadline:
            server.handle_request()
    if not callback:
        raise Failure("浏览器授权超时，请重试。")
    if "error" in callback:
        raise Failure("已取消授权。")
    return dict(
        grant_type="authorization_code",
        code=callback["code"][0],
        redirect_uri=redirect,
        code_verifier=verifier,
    )
