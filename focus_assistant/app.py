from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .service import FocusService


def resource_root() -> Path:
    bundled = getattr(sys, "_MEIPASS", None)
    return Path(bundled) if bundled else Path(__file__).resolve().parent.parent


def create_server(
    port: int = 8765,
    *,
    service: FocusService | None = None,
    static_root: Path | None = None,
) -> tuple[ThreadingHTTPServer, FocusService]:
    active_service = service or FocusService()
    handler = type(
        "ConfiguredHandler",
        (AppHandler,),
        {
            "service": active_service,
            "static_root": static_root or resource_root() / "frontend" / "dist",
        },
    )
    return ThreadingHTTPServer(("127.0.0.1", port), handler), active_service


class AppHandler(SimpleHTTPRequestHandler):
    service: FocusService
    static_root: Path

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self._json({"ok": True})
        elif path == "/api/state":
            self._json(self.service.state())
        elif path == "/api/settings":
            self._json(self.service.settings())
        else:
            self._static(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            data = self._body()
            if path == "/api/session/start":
                result = self.service.start_session(data)
            elif path == "/api/session/stop":
                result = self.service.stop_session()
            elif path == "/api/settings/api-key":
                result = self.service.save_and_check_api_key(str(data.get("api_key", "")))
            elif path == "/api/settings/check":
                result = self.service.check_saved_api_key()
            elif path == "/api/settings/vision":
                result = self.service.set_vision_enabled(bool(data.get("enabled", False)))
            elif path == "/api/settings/theme":
                result = self.service.set_theme_mode(str(data.get("mode", "")))
            elif path == "/api/vision/status":
                result = self.service.update_vision(str(data.get("status", "")))
            else:
                self._json({"error": "接口不存在"}, HTTPStatus.NOT_FOUND)
                return
            self._json(result)
        except (ValueError, RuntimeError, OSError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception:
            self._json({"error": "服务暂时不可用"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _body(self) -> dict:
        size = min(int(self.headers.get("Content-Length", "0")), 65536)
        if not size:
            return {}
        value = json.loads(self.rfile.read(size).decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("请求内容必须是对象")
        return value

    def _json(self, value: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _static(self, path: str) -> None:
        relative = path.lstrip("/") or "index.html"
        candidate = (self.static_root / relative).resolve()
        if self.static_root.resolve() not in candidate.parents and candidate != self.static_root.resolve():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not candidate.is_file():
            candidate = self.static_root / "index.html"
        if not candidate.is_file():
            self._json({"error": "前端尚未构建，请先运行 npm run build"}, HTTPStatus.SERVICE_UNAVAILABLE)
            return
        payload = candidate.read_bytes()
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="AI Focus Assistant")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    server, service = create_server(args.port)
    url = f"http://127.0.0.1:{args.port}"
    print(f"AI Focus Assistant: {url}")
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
