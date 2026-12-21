"""本地演示服务。托管 Vue 生产包，同时将 ERP 和助理请求代理到同源路径。"""
from __future__ import annotations

import argparse
import http.client
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

DIST = Path(__file__).resolve().parents[1] / "vendor/plus-ui/dist"
BACKEND = ("127.0.0.1", 8080)
ASSISTANT = ("127.0.0.1", 8000)
PREFIX = "/prod-api"
ASSISTANT_PREFIX = "/erp-assistant"

HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length", "accept-encoding",
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        self.route()

    do_HEAD = do_GET
    do_POST = do_GET
    do_PUT = do_GET
    do_DELETE = do_GET
    do_PATCH = do_GET
    do_OPTIONS = do_GET

    def route(self):
        url = urlsplit(self.path)
        for prefix, target in ((PREFIX, BACKEND), (ASSISTANT_PREFIX, ASSISTANT)):
            if url.path == prefix or url.path.startswith(prefix + "/"):
                path = url.path[len(prefix):] or "/"
                self.proxy(target, path + ("?" + url.query if url.query else ""))
                return
        if self.command in ("GET", "HEAD"):
            self.serve_static(url.path)
        else:
            self.send_error(404)

    def serve_static(self, path):
        base = DIST.resolve()
        target = (base / (path.lstrip("/") or "index.html")).resolve()
        if not target.is_relative_to(base):
            self.send_error(404)
            return
        if not target.is_file():
            if target.suffix:
                self.send_error(404)
                return
            target = base / "index.html"

        gz = target.with_name(target.name + ".gz")
        use_gzip = gz.is_file() and "gzip" in self.headers.get("Accept-Encoding", "")
        file = gz if use_gzip else target
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(file.stat().st_size))
        self.send_header("Cache-Control", "no-cache" if target.suffix == ".html" else "public, max-age=3600")
        if gz.is_file():
            self.send_header("Vary", "Accept-Encoding")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(file.read_bytes())

    def proxy(self, target, path):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {key: value for key, value in self.headers.items() if key.lower() not in HOP_BY_HOP}
        headers.setdefault("User-Agent", "erp-dist-proxy/1.0")
        headers["Accept-Encoding"] = "identity"
        conn = http.client.HTTPConnection(*target, timeout=120)
        try:
            conn.request(self.command, path, body=body, headers=headers)
            response = conn.getresponse()
            content_type = response.getheader("Content-Type", "application/octet-stream")
            stream = content_type.startswith("text/event-stream") and self.command != "HEAD"
            data = None if stream else response.read()
            self.send_response(response.status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            for header in ("Content-Disposition", "Content-Encoding"):
                value = response.getheader(header)
                if value:
                    self.send_header(header, value)
            if stream:
                self.close_connection = True
                self.send_header("Connection", "close")
            else:
                length = response.getheader("Content-Length", "0") if self.command == "HEAD" else len(data)
                self.send_header("Content-Length", str(length))
            self.end_headers()
        except (OSError, http.client.HTTPException):
            conn.close()
            self.send_error(502, "Upstream service unavailable")
            return

        try:
            if stream:
                while chunk := response.read1(64 * 1024):
                    self.wfile.write(chunk)
                    self.wfile.flush()
            elif self.command != "HEAD":
                self.wfile.write(data)
        except (OSError, http.client.HTTPException):
            self.close_connection = True
        finally:
            conn.close()


def main() -> None:
    global BACKEND, ASSISTANT, PREFIX
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--backend-port", type=int, default=BACKEND[1])
    parser.add_argument("--assistant-port", type=int, default=ASSISTANT[1])
    parser.add_argument("--api-prefix", default=PREFIX)
    args = parser.parse_args()
    if not (DIST / "index.html").is_file():
        parser.error(f"找不到 {DIST / 'index.html'}，请先执行 pnpm build:prod")
    if not args.api_prefix.startswith("/") or args.api_prefix.rstrip("/") in ("", ASSISTANT_PREFIX):
        parser.error("ERP 接口前缀须为以 / 开头的独立路径")
    BACKEND = (BACKEND[0], args.backend_port)
    ASSISTANT = (ASSISTANT[0], args.assistant_port)
    PREFIX = args.api_prefix.rstrip("/")
    with ThreadingHTTPServer((args.host, args.port), Handler) as server:
        print(f"http://{args.host}:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
