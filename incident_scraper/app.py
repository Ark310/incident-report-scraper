"""Entry point: QApplication + branded main window."""
from __future__ import annotations
import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

import incident_scraper
from . import theme
from .gui.main_window import MainWindow

def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Contoso Incident Report Scraper")
    app.setStyleSheet(theme.app_stylesheet())
    ico = theme.asset_path("incident_icon.ico")
    if ico:
        app.setWindowIcon(QIcon(str(ico)))
    win = MainWindow()
    win.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
