from __future__ import annotations

import threading

import webview

from .app import create_server


def main() -> int:
    server, service = create_server(0)
    port = server.server_address[1]
    server_thread = threading.Thread(
        target=server.serve_forever,
        name="focus-http",
        daemon=True,
    )
    server_thread.start()

    webview.create_window(
        "AI Focus Assistant",
        f"http://127.0.0.1:{port}",
        width=1080,
        height=700,
        min_size=(760, 540),
        background_color="#111315",
        text_select=False,
    )
    try:
        webview.start(
            gui="edgechromium",
            debug=False,
            private_mode=False,
            storage_path=str(service.store.root / "webview"),
        )
    finally:
        server.shutdown()
        service.shutdown()
        server.server_close()
        server_thread.join(timeout=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
