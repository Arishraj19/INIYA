"""
INIYA — Single Unified Desktop Application.

Starts the local Python coworker HTTP backend in-process on a background
thread and opens the Claude Desktop-style React UI in its own standalone
native Windows desktop window (PyQt5 + PyQtWebEngine).
"""

import sys

from PyQt5.QtCore import QUrl
from PyQt5.QtWidgets import QApplication, QMainWindow
from PyQt5.QtWebEngineWidgets import QWebEngineView

from backend.server import FRONTEND_DIST_DIR, start_background_server


class IniyaWindow(QMainWindow):
    """Standalone native desktop window embedding the INIYA React UI."""

    def __init__(self, url: str, server) -> None:
        super().__init__()
        self._server = server
        self.setWindowTitle("INIYA — AI Engineering Coworker")
        self.resize(1320, 840)
        self.setMinimumSize(980, 640)

        self.webview = QWebEngineView(self)
        self.webview.setUrl(QUrl(url))
        self.setCentralWidget(self.webview)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        super().closeEvent(event)


def main() -> None:
    if not (FRONTEND_DIST_DIR / "index.html").is_file():
        print(
            "Warning: desktop/dist/index.html not found. "
            "Run 'cd desktop && npm.cmd run build' first."
        )

    # Bind port 0 if default port is already busy so the window never fails to launch.
    try:
        server, url = start_background_server()
    except OSError:
        server, url = start_background_server(port=0)

    qt_app = QApplication(sys.argv)
    window = IniyaWindow(url, server)
    window.show()
    sys.exit(qt_app.exec_())


if __name__ == "__main__":
    main()
