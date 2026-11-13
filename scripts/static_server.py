"""前端静态托管 + /api 反向代理服务器（长期常驻方案）。

背景：本机环境会周期性回收 node.exe 进程，vite dev server 反复被杀；
而后端 uvicorn（python）进程可长期存活。因此改用本脚本托管前端构建产物：
- 静态文件：直接从 dist/ 读取，非文件路径回退 index.html（SPA 路由）
- /api/*：反向代理到对应后端（支持 SSE 流式透传）
- 多线程处理并发请求

用法：
    python static_server.py <dist目录> <端口> <后端地址> [绑定地址]
示例：
    python static_server.py D:/zhihuiyunwei/frontend/dist 5174 http://127.0.0.1:8011
    python static_server.py D:/zhikuangyun/frontend/dist 5173 http://127.0.0.1:8010 0.0.0.0

注意：前端源码改动后需重新 npm run build 再由本脚本提供（无热更新）。
"""
from __future__ import annotations

import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx

DIST = Path(sys.argv[1]).resolve()
PORT = int(sys.argv[2])
TARGET = sys.argv[3].rstrip("/")
BIND = sys.argv[4] if len(sys.argv) > 4 else "0.0.0.0"

CLIENT = httpx.Client(timeout=httpx.Timeout(300.0, connect=10.0))

# 不透传的逐跳/编码头：host 由 httpx 重写，content-encoding 保持原始字节透传
HOP_HEADERS = {
    "connection", "keep-alive", "transfer-encoding", "te", "trailers", "upgrade",
    "proxy-authenticate", "proxy-authorization", "host", "content-length",
    "accept-encoding", "content-encoding",
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "StaticProxy/1.0"

    def do_GET(self):
        if self.path.startswith("/api/"):
            self._proxy()
        else:
            self._static()

    def do_HEAD(self):
        if self.path.startswith("/api/"):
            self._proxy()
        else:
            self._static(head=True)

    def do_POST(self):
        self._proxy()

    def do_PUT(self):
        self._proxy()

    def do_DELETE(self):
        self._proxy()

    def do_PATCH(self):
        self._proxy()

    def do_OPTIONS(self):
        self._proxy()

    # ---------------- 静态文件 ----------------
    def _static(self, head: bool = False):
        path = self.path.split("?", 1)[0] or "/"
        if path == "/":
            path = "index.html"
        f = (DIST / path.lstrip("/")).resolve()
        if not (str(f).startswith(str(DIST)) and f.is_file()):
            f = DIST / "index.html"  # SPA 路由回退：找不到的一律给入口页
        ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
        size = f.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if not head and size:
            self.wfile.write(f.read_bytes())

    # ---------------- API 反向代理 ----------------
    def _proxy(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length > 0 else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_HEADERS}
        req = CLIENT.build_request(self.command, TARGET + self.path, content=body, headers=headers)
        try:
            resp = CLIENT.send(req, stream=True)
        except Exception as exc:  # noqa: BLE001 - 后端不可达要如实回 502
            msg = f"proxy error: backend unreachable ({exc})".encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
            return
        try:
            is_sse = "text/event-stream" in (resp.headers.get("content-type") or "")
            self.send_response(resp.status_code)
            for k, v in resp.headers.items():
                if k.lower() not in HOP_HEADERS:
                    self.send_header(k, v)
            if is_sse:
                # SSE：不设 Content-Length，逐块透传并立即 flush，保持真实时
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("Connection", "close")
                self.end_headers()
                for chunk in resp.iter_raw():
                    if chunk:
                        self.wfile.write(chunk)
                        self.wfile.flush()
                self.close_connection = True
            else:
                data = resp.read()
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # 客户端提前断开（如中止生成），属正常
            pass
        finally:
            resp.close()

    def log_message(self, fmt, *args):  # 静默访问日志，避免刷盘
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer((BIND, PORT), Handler)
    print(f"serving {DIST} on http://{BIND}:{PORT} (api -> {TARGET})", flush=True)
    server.serve_forever()
