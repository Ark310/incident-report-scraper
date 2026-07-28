"""Main window: one-click scrape -> report over the Plan 1/2 pipeline."""
from __future__ import annotations
import os
from PySide6.QtCore import Qt, QThread
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QProgressBar, QPlainTextEdit, QMessageBox)

import incident_scraper
from .. import appconfig, theme
from ..creds import load_credentials
from .settings_dialog import SettingsDialog
from .worker import ReportWorker

def _load_credentials_safe():
    try:
        return load_credentials(str(appconfig.config_path()))
    except Exception:
        return None

def _open_path(p: str):
    try:
        os.startfile(p)  # Windows
    except Exception:
        pass

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Contoso Incident Report Scraper")
        ico = theme.asset_path("incident_icon.ico")
        if ico:
            self.setWindowIcon(QIcon(str(ico)))
        self.cfg = appconfig.load()
        self._thread = None
        self._worker = None
        self._last = {}

        central = QWidget(); self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # header
        header = QHBoxLayout()
        logo = theme.asset_path("contoso_logo.png")
        if logo:
            lbl = QLabel(); lbl.setPixmap(QPixmap(str(logo)).scaledToHeight(26, Qt.SmoothTransformation))
            header.addWidget(lbl)
        title = QLabel("Contoso Incident Report Scraper"); title.setStyleSheet("font-size:16px;font-weight:bold;")
        header.addWidget(title)
        self.version_pill = QLabel(f"v{incident_scraper.APP_VERSION}"); self.version_pill.setObjectName("Pill")
        header.addWidget(self.version_pill)
        header.addStretch(1)
        gear = QPushButton("⚙ Settings"); gear.clicked.connect(self.open_settings)
        header.addWidget(gear)
        root.addLayout(header)

        self.creds_label = QLabel(); root.addWidget(self.creds_label)

        controls = QHBoxLayout()
        self.run_btn = QPushButton("Run scrape + report"); self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.clicked.connect(lambda: self.start(do_report=True))
        controls.addWidget(self.run_btn)
        self.report_btn = QPushButton("Build report only")
        self.report_btn.clicked.connect(lambda: self.start(do_report=True, do_scrape=False))
        controls.addWidget(self.report_btn)
        controls.addStretch(1)
        root.addLayout(controls)

        self.progress = QProgressBar(); self.progress.setRange(0, 100); self.progress.setValue(0)
        root.addWidget(self.progress)

        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumBlockCount(2000)
        root.addWidget(self.log, 1)

        opens = QHBoxLayout()
        self.open_xlsx_btn = QPushButton("Open Excel"); self.open_xlsx_btn.setEnabled(False)
        self.open_xlsx_btn.clicked.connect(lambda: _open_path(self._last.get("xlsx", "")))
        self.open_html_btn = QPushButton("Open HTML report"); self.open_html_btn.setEnabled(False)
        self.open_html_btn.clicked.connect(lambda: _open_path(self._last.get("html", "")))
        opens.addWidget(self.open_xlsx_btn); opens.addWidget(self.open_html_btn); opens.addStretch(1)
        root.addLayout(opens)

        self.resize(760, 560)
        self.refresh_creds_status()

    def refresh_creds_status(self):
        ok = _load_credentials_safe() is not None
        if ok:
            self.creds_label.setText("✓ Using saved portal credentials.")
            self.run_btn.setEnabled(True)
        else:
            self.creds_label.setText("⚠ No portal credentials found — open ⚙ Settings to enter them.")
            self.run_btn.setEnabled(False)

    def open_settings(self):
        dlg = SettingsDialog(appconfig.load(), self)
        if dlg.exec():
            self.cfg = appconfig.load()
            self.refresh_creds_status()

    def _append(self, msg: str):
        self.log.appendPlainText(msg)

    def start(self, do_report=True, do_scrape=True):
        if self._thread:
            return
        self.cfg = appconfig.load()
        self.progress.setValue(0)
        self.open_xlsx_btn.setEnabled(False); self.open_html_btn.setEnabled(False)
        self.run_btn.setEnabled(False); self.report_btn.setEnabled(False)
        self._thread = QThread()
        self._worker = ReportWorker(
            output_dir=self.cfg.get("output_dir", "output"),
            workers=int(self.cfg.get("workers", 4)),
            do_report=do_report, do_scrape=do_scrape,
            pseudonymize=bool(self.cfg.get("pseudonymize")),
            version=incident_scraper.APP_VERSION,
            weights=self.cfg.get("effort_weights"),
            reason_weights=self.cfg.get("reason_weights"),
            sentiment_weights=self.cfg.get("sentiment_weights"))
        # "Build report only" (do_scrape=False) rebuilds the report from the existing
        # store without re-scraping the portal; "Run scrape + report" does both.
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.message.connect(self._append)
        self._worker.finished.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._thread.start()

    def _on_progress(self, done, total, stats=None):
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)

    def _on_finished(self, result):
        summ = result.get("summary")
        if summ:
            self._append(f"Discovered {summ.get('discovered', 0)} | new {summ.get('new', 0)} | "
                         f"updated {summ.get('updated', 0)} | failed {summ.get('failed', 0)}")
        rep = result.get("report") or {}
        self._last = rep
        self.open_xlsx_btn.setEnabled(bool(rep.get("xlsx")))
        self.open_html_btn.setEnabled(bool(rep.get("html")))
        self._teardown()

    def _on_failed(self, msg):
        self._append(f"ERROR: {msg}")
        QMessageBox.warning(self, "Run failed", msg)
        self._teardown()

    def _teardown(self):
        if self._thread:
            self._thread.quit(); self._thread.wait()
        self._thread = None; self._worker = None
        self.run_btn.setEnabled(True); self.report_btn.setEnabled(True)
        self.refresh_creds_status()

    def closeEvent(self, event):
        # Don't let the window close mid-run: the worker QThread is executing a
        # blocking asyncio.run(scrape) and tearing down now would abort the process
        # ("QThread destroyed while running") and orphan the headless Chromium.
        if self._thread is not None:
            QMessageBox.information(
                self, "Run in progress",
                "A scrape/report run is still in progress. Please wait for it to "
                "finish before closing.")
            event.ignore()
            return
        event.accept()
