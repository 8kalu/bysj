# -*- coding: utf-8 -*-
"""用 Python 标准库把 dist 跑起来，并把 /prod-api 反代到后端。

用途：替代 Vite dev server 做「实测」——dev 模式首屏要拉 100+ 个模块、24MB JS，
生产包只有 400 多 KB(gzip)，差几十倍。

用法：
    python scripts/serve_dist.py            # http://127.0.0.1:8081
"""
from __future__ import annotations

import gzip
import http.client
import pathlib
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

DIST = pathlib.Path(
    r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\vendor\plus-ui\dist"
)
BACKEND = ("127.0.0.1", 8080)
PORT = 8081
PREFIX = "/prod-api"

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    # 静音默认日志，只打印代理错误
    def log_message(self, fmt, *args):
        pass

    # ---------------- 静态 ----------------
    def do_GET(self):
        if self.path.startswith(PREFIX):
            self.proxy("GET")
        else:
            self.serve_static()

    def do_HEAD(self):
        self.serve_static(head_only=True)

    def do_POST(self):
        self.proxy("POST")

    def do_PUT(self):
        self.proxy("PUT")

    def do_DELETE(self):
        self.proxy("DELETE")

    def do_OPTIONS(self):
        self.proxy("OPTIONS")

    def serve_static(self, head_only: bool = False):
        parsed = urlparse(self.path)
        rel = parsed.path.lstrip("/") or "index.html"
        target = (DIST / rel).resolve()

        inside = str(target).startswith(str(DIST.resolve()))
        exists = inside and target.is_file()

        if not exists:
            # 只有「页面导航」才回退到 index.html。
            # 带扩展名的资源缺失必须返回 404——否则浏览器会把 HTML 当成 JS 解析，
            # 表现为白屏且控制台只报一句模糊的 MIME 错误，极难排查。
            looks_like_asset = "." in pathlib.PurePosixPath(rel).name
            if looks_like_asset:
                msg = b"404 Not Found"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(msg)))
                self.end_headers()
                if not head_only:
                    self.wfile.write(msg)
                return
            target = DIST / "index.html"

        data = target.read_bytes()
        ctype = MIME.get(target.suffix.lower(), "application/octet-stream")

        # dist 里有预压缩的 .gz，浏览器支持就直接发
        gz = pathlib.Path(str(target) + ".gz")
        use_gzip = gz.is_file() and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if use_gzip:
            data = gz.read_bytes()

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
        if target.suffix == ".html":
            self.send_header("Cache-Control", "no-cache")
        else:
            self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    # ---------------- 反代 ----------------
    # 只丢弃逐跳(hop-by-hop)头，其余原样透传。
    # 特别注意 User-Agent：RuoYi 登录时会用 hutool 解析 UA，
    # 缺 UA 会抛 NullPointerException，表现成「登录 500，发生未知异常」。
    HOP_BY_HOP = {
        "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
        "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
    }

    def proxy(self, method: str):
        path = self.path[len(PREFIX):] or "/"
        body = None
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            body = self.rfile.read(length)

        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower() not in self.HOP_BY_HOP
        }
        headers.setdefault("User-Agent", "erp-dist-proxy/1.0")
        headers["Host"] = f"{BACKEND[0]}:{BACKEND[1]}"

        try:
            conn = http.client.HTTPConnection(*BACKEND, timeout=60)
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()

            # 后端没开 gzip，别原样透传 Content-Encoding
            if "gzip" in (resp.getheader("Content-Encoding") or ""):
                try:
                    data = gzip.decompress(data)
                except OSError:
                    pass

            self.send_response(resp.status)
            ctype = resp.getheader("Content-Type") or "application/json; charset=utf-8"
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(data)
            conn.close()
        except Exception as exc:  # noqa: BLE001
            msg = f'{{"code":502,"msg":"代理失败: {exc}"}}'.encode()
            self.send_response(502)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)


def main() -> None:
    if not DIST.is_dir():
        print(f"dist 不存在：{DIST}\n先执行 pnpm build:prod", file=sys.stderr)
        sys.exit(1)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"dist 服务已启动: http://127.0.0.1:{PORT}   （{PREFIX} → {BACKEND[0]}:{BACKEND[1]}）")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
