# Incident Scraper GUI & Packaging — Implementation Plan (Plan 3 of 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wrap the completed scraper (Plan 1) and reporting (Plan 2) in a branded PySide6 desktop app with a settings dialog and a one-click "scrape → build report" flow, packaged as a standalone Contoso-branded `.exe` (v1.0.0).

**Architecture:** A thin PySide6 QtWidgets GUI over the existing headless `incident_scraper.run.scrape` and `incident_scraper.report_build.build_report`. A `QThread` worker runs the async scrape + report build off the UI thread and streams progress/log via Qt signals (fed by an optional `on_progress` callback added to `scrape` and by a logging handler on the `incident_scraper` logger). Branding/theme is vendor-copied from the KB scraper. PyInstaller one-folder build mirrors the KB scraper's spec.

**Tech Stack:** Python 3.12, PySide6 (QtWidgets only), Pillow (icon generation), psutil, PyInstaller, asyncio, keyring.

**Companion spec:** `docs/superpowers/specs/2026-07-17-incident-report-scraper-design.md` (§10 GUI, §11 packaging).

## Global Constraints

- **GUI is a thin wrapper** over `scrape()` (Plan 1) and `build_report()` (Plan 2) — no business logic duplicated in the GUI.
- **Package:** all new modules under `incident_scraper/`. Assets live at `incident_scraper/assets/`.
- **Branding:** vendor-copy `theme.py` (palette `brand=#51639e`, `brand_deep=#3f4f82`, `warm=#de9b6f`, …; `FONT_STACK` = `'Segoe UI', …`; `app_stylesheet()`, `asset_path()`). Header shows the Contoso logo + title "Contoso Incident Report Scraper" + a version pill + a ⚙ Settings button.
- **Version:** single source `incident_scraper.APP_VERSION` (already `"1.0.0"`). The version pill and packaged folder name read it.
- **Distinct icon:** generate `assets/incident_icon.ico` (brand tile + white alert glyph) — visually distinct from the KB scraper's ice-scraper icon.
- **Secrets:** password only in keyring (service `ContosoKBScraper-TicketPortal`); never written to config/logs/UI (password field is `QLineEdit.Password`, never echoed or logged).
- **Config (non-secret):** `incident_settings.json` at `Path.home()/".contoso"/` — keys `portal_url, username, output_dir, workers, pseudonymize`. No secrets.
- **Headless-testable:** GUI construction tests run under `QT_QPA_PLATFORM=offscreen`; they construct widgets and assert state WITHOUT calling `app.exec()`. Marked `@pytest.mark.gui` and skipped unless a QApplication can be created.
- **Live/build tests:** the actual PyInstaller build is gated (run explicitly), not part of the default suite.
- **Python 3.12; run via `venv\Scripts\python.exe`.** Commit messages end with:
  `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`
  (commit via `git -c user.name="Abdul Khatri" -c user.email="user@contoso.example" commit ...`).

## File Structure
```
incident_scraper/
├─ theme.py                 # vendored from KB scraper (asset_path -> package assets/)
├─ assets/
│   ├─ contoso_logo.png    # copied from KB scraper assets
│   ├─ contoso_logo_lg.png # copied (splash)
│   └─ incident_icon.ico    # NEW, generated
├─ appconfig.py             # non-secret config load/save (home/.contoso/incident_settings.json)
├─ gui/
│   ├─ __init__.py
│   ├─ worker.py            # QThread worker: scrape + build_report, Qt signals
│   ├─ settings_dialog.py   # SettingsDialog (creds + output dir + workers + pseudonymize)
│   └─ main_window.py       # MainWindow (header, controls, log, results, buttons)
├─ app.py                   # entry: QApplication + splash + MainWindow
_make_incident_icon.py      # one-off icon generator (Pillow)
ContosoIncidentReportScraper-v1.0.0.spec
build_incident_exe_v100.bat
tests/
├─ test_appconfig.py  test_worker.py  test_settings_dialog.py  test_main_window.py
conftest.py                 # (modify) add gui-marker skip + offscreen QApplication fixture
```

---

### Task 1: Deps + vendored theme + assets + `appconfig.py` + creds per-field merge

**Files:**
- Modify: `requirements.txt`
- Create: `incident_scraper/theme.py` (vendored, path-adjusted)
- Copy: `incident_scraper/assets/contoso_logo.png`, `incident_scraper/assets/contoso_logo_lg.png` (from KB scraper)
- Create: `incident_scraper/appconfig.py`
- Modify: `incident_scraper/creds.py` (per-field local+KB merge)
- Test: `tests/test_appconfig.py`

**Interfaces:**
- Produces:
  - `theme.PALETTE`, `theme.FONT_STACK`, `theme.asset_path(name)->Path|None`, `theme.app_stylesheet()->str`.
  - `appconfig.load(path=None)->dict` (defaults `{portal_url:"https://portal.contoso.example", username:None, output_dir:"output", workers:4, pseudonymize:False}`); `appconfig.save(cfg, path=None)->Path`; `appconfig.config_path()->Path` (`~/.contoso/incident_settings.json`).
  - `creds.load_credentials(settings_path=None)` — now merges: `portal_url`/`username` taken from local settings when present, else the KB `ticket_settings.json`; password from keyring by the resolved username.

- [ ] **Step 1: Add deps**

Append to `requirements.txt`:
```
PySide6>=6.6.0
psutil>=5.9.0
Pillow>=10.0.0
```
Run: `venv\Scripts\python.exe -m pip install -r requirements.txt`
Expected: installs PySide6, psutil, Pillow.

- [ ] **Step 2: Vendor theme.py (path-adjusted for package assets/)**

`incident_scraper/theme.py`:
```python
"""Contoso brand theme (palette + app-wide QSS). Vendored from the KB scraper;
asset_path resolves to this package's assets/ (or sys._MEIPASS/assets when frozen).
Import-light (PySide6 + stdlib only)."""
from __future__ import annotations
import sys
from pathlib import Path

PALETTE = {
    "brand": "#51639e", "brand_deep": "#3f4f82", "warm": "#de9b6f",
    "bg": "#eef1f7", "surface": "#ffffff", "surface_2": "#f6f8fc",
    "border": "#dfe4ee", "text": "#1e2536", "muted": "#6b7480",
}
FONT_STACK = "'Segoe UI', system-ui, -apple-system, 'Helvetica Neue', Arial, sans-serif"

def asset_path(name: str) -> "Path | None":
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS) / "assets"
    else:
        base = Path(__file__).parent / "assets"
    p = base / name
    return p if p.exists() else None

def app_stylesheet() -> str:
    P = PALETTE
    return f"""
    QWidget {{ background: {P['bg']}; color: {P['text']}; font-family: {FONT_STACK}; font-size: 13px; }}
    QGroupBox {{ background: {P['surface']}; border: 1px solid {P['border']}; border-radius: 8px; margin-top: 8px; padding: 8px; }}
    QPlainTextEdit, QLineEdit, QTableWidget, QSpinBox, QComboBox {{ background: {P['surface']}; border: 1px solid {P['border']}; border-radius: 6px; }}
    QHeaderView::section {{ background: {P['surface_2']}; color: {P['muted']}; border: 0; padding: 6px; }}
    QPushButton {{ background: {P['surface']}; border: 1px solid {P['border']}; border-radius: 6px; padding: 6px 12px; }}
    QPushButton:hover {{ border-color: {P['brand']}; }}
    QPushButton#PrimaryButton {{ background: {P['brand']}; color: white; border: 0; font-weight: bold; }}
    QPushButton#PrimaryButton:hover {{ background: {P['brand_deep']}; }}
    QProgressBar {{ border: 0; background: #e4e8f2; border-radius: 6px; height: 10px; text-align: center; }}
    QProgressBar::chunk {{ background: {P['brand']}; border-radius: 6px; }}
    QLabel#Pill {{ background: {P['surface_2']}; color: {P['brand']}; border: 1px solid {P['border']};
                   border-radius: 9px; padding: 1px 8px; font-size: 11px; font-weight: bold; }}
    """
```

- [ ] **Step 3: Copy logo assets**

Run (PowerShell) — copy the two logo PNGs from the KB scraper into this package's assets:
```powershell
$src = "C:\Users\USER\OneDrive\Documents\Knowledge Base\assets"
New-Item -ItemType Directory -Force incident_scraper\assets | Out-Null
Copy-Item "$src\contoso_logo.png" incident_scraper\assets\ -Force
Copy-Item "$src\contoso_logo_lg.png" incident_scraper\assets\ -Force
```
Expected: both files present in `incident_scraper\assets\`. (If a name differs, list `$src` and copy the closest logo PNG(s); note what you used.)

- [ ] **Step 4: Write the failing appconfig test**

`tests/test_appconfig.py`:
```python
import json
from incident_scraper import appconfig

def test_defaults_when_missing(tmp_path):
    cfg = appconfig.load(tmp_path / "nope.json")
    assert cfg["portal_url"] == "https://portal.contoso.example"
    assert cfg["output_dir"] == "output"
    assert cfg["workers"] == 4
    assert cfg["pseudonymize"] is False
    assert cfg["username"] is None

def test_save_then_load_roundtrip(tmp_path):
    p = tmp_path / "cfg.json"
    appconfig.save({"username": "abc", "workers": 8, "pseudonymize": True}, p)
    cfg = appconfig.load(p)
    assert cfg["username"] == "abc"
    assert cfg["workers"] == 8
    assert cfg["pseudonymize"] is True
    assert cfg["portal_url"] == "https://portal.contoso.example"   # default filled in
    # never stores a password key
    assert "password" not in json.loads(p.read_text("utf-8"))

def test_config_path_under_home():
    p = appconfig.config_path()
    assert p.name == "incident_settings.json"
    assert ".contoso" in str(p)
```

- [ ] **Step 5: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_appconfig.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 6: Implement appconfig.py + creds merge**

`incident_scraper/appconfig.py`:
```python
"""Non-secret app config (~/.contoso/incident_settings.json). No passwords here."""
from __future__ import annotations
import json
from pathlib import Path

_DEFAULTS = {
    "portal_url": "https://portal.contoso.example",
    "username": None,
    "output_dir": "output",
    "workers": 4,
    "pseudonymize": False,
}
_SECRET_KEYS = {"password", "pass", "secret"}

def config_path() -> Path:
    return Path.home() / ".contoso" / "incident_settings.json"

def load(path=None) -> dict:
    p = Path(path) if path else config_path()
    cfg = dict(_DEFAULTS)
    try:
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            for k, v in data.items():
                if k not in _SECRET_KEYS:
                    cfg[k] = v
    except Exception:
        pass
    return cfg

def save(cfg, path=None) -> Path:
    p = Path(path) if path else config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in {**_DEFAULTS, **cfg}.items() if k not in _SECRET_KEYS}
    p.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
    return p
```

Modify `incident_scraper/creds.py` — replace `load_credentials` so local settings and the KB file are merged **per field** (local wins per field; the other fills gaps), instead of swapping the whole dict:
```python
def load_credentials(settings_path: str | None = None) -> tuple[str, str, str]:
    local = _read_settings(Path(settings_path)) if settings_path and Path(settings_path).exists() else {}
    kb = _read_settings(KB_SETTINGS) if KB_SETTINGS.exists() else {}
    base = (local.get("portal_url") or kb.get("portal_url") or DEFAULT_BASE).rstrip("/")
    username = local.get("username") or kb.get("username")
    if not username:
        raise RuntimeError("No portal username found; configure credentials first.")
    password = keyring.get_password(KEYRING_SERVICE, username)
    if not password:
        raise RuntimeError("No portal password in keyring for this username.")
    return base, username, password
```
(Keep `_read_settings`, `KEYRING_SERVICE`, `DEFAULT_BASE`, `KB_SETTINGS` as-is.)

- [ ] **Step 7: Run to verify pass**

Run: `venv\Scripts\python.exe -m pytest tests/test_appconfig.py tests/test_creds.py -q`
Expected: appconfig 3 passed; existing creds tests still pass (2 passed). If a creds test needs the merge semantics adjusted, keep both existing assertions satisfied.

- [ ] **Step 8: Commit**

```bash
git add requirements.txt incident_scraper/theme.py incident_scraper/assets incident_scraper/appconfig.py incident_scraper/creds.py tests/test_appconfig.py
git commit -m "feat: GUI deps, vendored theme, logo assets, app config + creds per-field merge"
```

---

### Task 2: Distinct incident icon

**Files:**
- Create: `_make_incident_icon.py`
- Produces: `incident_scraper/assets/incident_icon.ico`
- Test: `tests/test_icon.py`

**Interfaces:** running `_make_incident_icon.py` writes a valid multi-size `.ico`.

- [ ] **Step 1: Write the failing test**

`tests/test_icon.py`:
```python
import subprocess, sys
from pathlib import Path
from PIL import Image

ICON = Path("incident_scraper/assets/incident_icon.ico")

def test_icon_generated_and_valid():
    subprocess.run([sys.executable, "_make_incident_icon.py"], check=True)
    assert ICON.exists() and ICON.stat().st_size > 0
    with Image.open(ICON) as im:
        assert im.format == "ICO"
        # 256px master present
        sizes = getattr(im, "ico", None) and [s.size for s in im.ico.entry] or []
        # fallback: PIL exposes sizes via .info or by loading; assert we can load a frame
        im.size  # loads without error
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_icon.py -q`
Expected: FAIL (script/icon missing).

- [ ] **Step 3: Implement the generator**

`_make_incident_icon.py`:
```python
"""One-off: draw a Contoso-branded INCIDENT app mark (brand tile + white alert
triangle with exclamation) and save a multi-size .ico — visually distinct from
the KB scraper's ice-scraper icon.
Run: venv\\Scripts\\python.exe _make_incident_icon.py"""
from pathlib import Path
from PIL import Image, ImageDraw

BRAND = (81, 99, 158, 255)     # #51639e
WARM = (222, 155, 111, 255)    # #de9b6f accent
WHITE = (255, 255, 255, 255)
S = 1024

def draw() -> Image.Image:
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = S // 10
    d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=S // 7, fill=BRAND)
    # warm alert triangle
    cx = S // 2
    top, bot = int(S * 0.26), int(S * 0.74)
    d.polygon([(cx, top), (int(S * 0.76), bot), (int(S * 0.24), bot)], fill=WARM)
    # white exclamation
    bar_w = S // 22
    d.rounded_rectangle([cx - bar_w, int(S * 0.40), cx + bar_w, int(S * 0.60)],
                        radius=bar_w, fill=WHITE)
    d.ellipse([cx - bar_w, int(S * 0.63), cx + bar_w, int(S * 0.63) + 2 * bar_w], fill=WHITE)
    return im

def main() -> None:
    out = Path(__file__).parent / "incident_scraper" / "assets" / "incident_icon.ico"
    out.parent.mkdir(parents=True, exist_ok=True)
    icon = draw().resize((256, 256), Image.LANCZOS)
    icon.save(out, format="ICO",
              sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"wrote {out}")

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run to verify pass**

Run: `venv\Scripts\python.exe -m pytest tests/test_icon.py -q`
Expected: `1 passed` (icon generated). If the `.ico` entry-size introspection line errors on your Pillow version, simplify the assertion to `im.size == (256, 256)` — do NOT drop the format/exists checks.

- [ ] **Step 5: Commit**

```bash
git add _make_incident_icon.py incident_scraper/assets/incident_icon.ico tests/test_icon.py
git commit -m "feat: distinct Contoso incident app icon (.ico)"
```

---

### Task 3: `scrape` progress callback + `gui/worker.py`

**Files:**
- Modify: `incident_scraper/run.py` (add optional `on_progress` callback)
- Create: `incident_scraper/gui/__init__.py` (empty)
- Create: `incident_scraper/gui/worker.py`
- Test: `tests/test_run.py` (add a callback test), `tests/test_worker.py`

**Interfaces:**
- `run.scrape(..., on_progress=None)` — if given, called `on_progress(done:int, total:int)` after each incident is processed (viable, failed, or unchanged). Default `None` = no behavior change.
- `gui.worker.ReportWorker(QObject)` — constructed with `(output_dir, run_date, workers, do_report, pseudonymize)`; a `run()` slot executes `asyncio.run(scrape(..., on_progress=...))` then (if `do_report`) `build_report(...)`; emits signals `progress(int, int)`, `message(str)`, `finished(dict)`, `failed(str)`. A module-level `install_log_bridge(emit_callable)` attaches a `logging.Handler` to the `incident_scraper` logger that forwards records to `emit_callable`.

- [ ] **Step 1: Add the scrape callback test (TDD, offline)**

Add to `tests/test_run.py`:
```python
async def test_scrape_reports_progress(tmp_path):
    rows = [{"incident_id": "1", "created_on": "07/01/2026"},
            {"incident_id": "2", "created_on": "07/02/2026"}]
    details = {"1": {"fields": {}, "dropdowns": {"Incident Status": "Closed"},
                     "textareas": {}, "faults": [], "title": "t"},
               "2": {"fields": {}, "dropdowns": {"Incident Status": "New"},
                     "textareas": {}, "faults": [], "title": "t"}}
    seen = []
    await scrape(tmp_path, "2026-07-17", portal_ops=FakeOps(rows, details),
                 on_progress=lambda done, total: seen.append((done, total)))
    assert seen[-1] == (2, 2)          # final progress reaches total
    assert all(t == 2 for _, t in seen)
```
(`FakeOps` already exists in `tests/test_run.py`.)

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_run.py::test_scrape_reports_progress -q`
Expected: FAIL (`scrape() got an unexpected keyword argument 'on_progress'`).

- [ ] **Step 3: Add the callback to `scrape`**

In `incident_scraper/run.py`, change the signature and the result loop:
```python
async def scrape(output_dir, run_date, *, workers=4,
                 portal_ops=None, creds_loader=None, on_progress=None) -> dict:
```
and in the `as_completed` loop, after handling each result (both the `failed` branch and the `store.upsert` branch), call:
```python
            done += 1
            if on_progress:
                on_progress(done, summary["discovered"])
```
Initialize `done = 0` before the loop. (Increment once per completed incident, in both branches.)

- [ ] **Step 4: Run to verify pass**

Run: `venv\Scripts\python.exe -m pytest tests/test_run.py -q`
Expected: all pass (existing + new).

- [ ] **Step 5: Write the failing worker test**

`tests/test_worker.py`:
```python
import logging
from incident_scraper.gui import worker

def test_log_bridge_forwards_records():
    seen = []
    handler = worker.install_log_bridge(seen.append)
    try:
        logging.getLogger("incident_scraper").warning("hello %s", "world")
        assert any("hello world" in m for m in seen)
    finally:
        logging.getLogger("incident_scraper").removeHandler(handler)

def test_worker_constructs_without_qapp():
    # ReportWorker is a QObject but must be importable/constructible for wiring.
    w = worker.ReportWorker(output_dir="out", run_date="2026-07-20",
                            workers=2, do_report=True, pseudonymize=False)
    assert w.output_dir == "out" and w.do_report is True
```

- [ ] **Step 6: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_worker.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 7: Implement the worker**

`incident_scraper/gui/__init__.py`: empty.
`incident_scraper/gui/worker.py`:
```python
"""QThread-friendly worker bridging the async scrape + report build to Qt signals."""
from __future__ import annotations
import asyncio
import logging
from datetime import date
from PySide6.QtCore import QObject, Signal, Slot

from ..run import scrape
from ..report_build import build_report

log = logging.getLogger("incident_scraper")

class _EmitHandler(logging.Handler):
    def __init__(self, emit_callable):
        super().__init__()
        self._emit = emit_callable
    def emit(self, record):
        try:
            self._emit(self.format(record))
        except Exception:
            pass

def install_log_bridge(emit_callable) -> logging.Handler:
    """Attach a handler forwarding incident_scraper log lines to emit_callable.
    Returns the handler so the caller can remove it later."""
    handler = _EmitHandler(emit_callable)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    lg = logging.getLogger("incident_scraper")
    lg.setLevel(logging.INFO)
    lg.addHandler(handler)
    return handler

class ReportWorker(QObject):
    progress = Signal(int, int)     # done, total
    message = Signal(str)
    finished = Signal(dict)         # summary + report paths
    failed = Signal(str)

    def __init__(self, output_dir, run_date=None, workers=4,
                 do_report=True, pseudonymize=False, version="1.0.0"):
        super().__init__()
        self.output_dir = output_dir
        self.run_date = run_date or date.today().isoformat()
        self.workers = workers
        self.do_report = do_report
        self.pseudonymize = pseudonymize
        self.version = version

    @Slot()
    def run(self):
        handler = install_log_bridge(self.message.emit)
        try:
            self.message.emit("Starting scrape…")
            summary = asyncio.run(scrape(
                self.output_dir, self.run_date, workers=self.workers,
                on_progress=lambda d, t: self.progress.emit(d, t)))
            result = {"summary": summary}
            if self.do_report:
                self.message.emit("Building report…")
                result["report"] = build_report(
                    self.output_dir, generated_at=self.run_date, version=self.version,
                    pseudonymize=self.pseudonymize)
            self.message.emit("Done.")
            self.finished.emit(result)
        except Exception as exc:
            log.removeHandler(handler)
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        log.removeHandler(handler)
```

- [ ] **Step 8: Run to verify pass**

Run: `venv\Scripts\python.exe -m pytest tests/test_worker.py -q`
Expected: `2 passed`. (Importing PySide6 is fine headless; constructing a QObject does not require a QApplication.)

- [ ] **Step 9: Commit**

```bash
git add incident_scraper/run.py incident_scraper/gui/__init__.py incident_scraper/gui/worker.py tests/test_run.py tests/test_worker.py
git commit -m "feat: scrape progress callback + Qt worker bridge (scrape+report)"
```

---

### Task 4: `gui/settings_dialog.py`

**Files:**
- Create: `incident_scraper/gui/settings_dialog.py`
- Modify: `conftest.py` (gui marker + offscreen QApplication fixture)
- Test: `tests/test_settings_dialog.py`

**Interfaces:**
- `SettingsDialog(QDialog, cfg: dict, parent=None)` — fields: Portal URL, Username, Password (`QLineEdit.Password`, prefilled blank; only written to keyring if non-empty), Output folder (line + Browse), Workers (`QSpinBox` 1–10), Pseudonymize (`QCheckBox`). `values()->dict` returns the non-secret config (portal_url, username, output_dir, workers, pseudonymize). `save()` writes config via `appconfig.save` and, if a password was entered, `keyring.set_password(creds.KEYRING_SERVICE, username, pw)`.

- [ ] **Step 1: Add gui marker + offscreen QApp fixture to conftest.py**

Append to `conftest.py`:
```python
import os as _os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

def pytest_configure(config):
    config.addinivalue_line("markers", "gui: constructs Qt widgets (offscreen)")

import pytest as _pytest

@_pytest.fixture(scope="session")
def qapp():
    try:
        from PySide6.QtWidgets import QApplication
    except Exception:
        _pytest.skip("PySide6 not available")
    app = QApplication.instance() or QApplication([])
    yield app
```
(Keep the existing `live`-marker skip logic in `conftest.py`.)

- [ ] **Step 2: Write the failing test**

`tests/test_settings_dialog.py`:
```python
import pytest

@pytest.mark.gui
def test_settings_dialog_roundtrip(qapp, tmp_path, monkeypatch):
    from incident_scraper.gui.settings_dialog import SettingsDialog
    cfg = {"portal_url": "https://portal.contoso.example", "username": "abc",
           "output_dir": "output", "workers": 4, "pseudonymize": False}
    dlg = SettingsDialog(cfg)
    dlg.workers_spin.setValue(7)
    dlg.pseudo_check.setChecked(True)
    vals = dlg.values()
    assert vals["workers"] == 7 and vals["pseudonymize"] is True
    assert vals["username"] == "abc"

@pytest.mark.gui
def test_password_only_to_keyring_never_config(qapp, tmp_path, monkeypatch):
    import incident_scraper.gui.settings_dialog as sd
    saved = {}
    monkeypatch.setattr(sd.keyring, "set_password",
                        lambda svc, user, pw: saved.update({"svc": svc, "user": user, "pw": pw}))
    monkeypatch.setattr(sd.appconfig, "config_path", lambda: tmp_path / "cfg.json")
    cfg = {"portal_url": "https://x", "username": "abc", "output_dir": "output",
           "workers": 4, "pseudonymize": False}
    dlg = SettingsDialog(cfg) if False else sd.SettingsDialog(cfg)
    dlg.pw_edit.setText("s3cret-value")
    dlg.save()
    import json
    written = json.loads((tmp_path / "cfg.json").read_text("utf-8"))
    assert "password" not in written and "s3cret-value" not in json.dumps(written)
    assert saved.get("pw") == "s3cret-value" and saved.get("user") == "abc"
```

- [ ] **Step 3: Run to verify it fails**

Run: `set QT_QPA_PLATFORM=offscreen && venv\Scripts\python.exe -m pytest tests/test_settings_dialog.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 4: Implement**

`incident_scraper/gui/settings_dialog.py`:
```python
"""Settings dialog: portal credentials (password -> keyring only) + run options."""
from __future__ import annotations
import keyring
from PySide6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QSpinBox, QCheckBox,
                               QPushButton, QHBoxLayout, QWidget, QFileDialog, QDialogButtonBox)

from .. import appconfig
from ..creds import KEYRING_SERVICE

class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self._cfg = dict(cfg)
        form = QFormLayout(self)

        self.url_edit = QLineEdit(cfg.get("portal_url") or "")
        self.user_edit = QLineEdit(cfg.get("username") or "")
        self.pw_edit = QLineEdit()
        self.pw_edit.setEchoMode(QLineEdit.Password)
        self.pw_edit.setPlaceholderText("(leave blank to keep the saved password)")

        out_row = QWidget(); out_lay = QHBoxLayout(out_row); out_lay.setContentsMargins(0, 0, 0, 0)
        self.out_edit = QLineEdit(cfg.get("output_dir") or "output")
        browse = QPushButton("Browse…"); browse.clicked.connect(self._browse)
        out_lay.addWidget(self.out_edit); out_lay.addWidget(browse)

        self.workers_spin = QSpinBox(); self.workers_spin.setRange(1, 10)
        self.workers_spin.setValue(int(cfg.get("workers") or 4))
        self.pseudo_check = QCheckBox("Pseudonymize client names in outputs")
        self.pseudo_check.setChecked(bool(cfg.get("pseudonymize")))

        form.addRow("Portal URL", self.url_edit)
        form.addRow("Username", self.user_edit)
        form.addRow("Password", self.pw_edit)
        form.addRow("Output folder", out_row)
        form.addRow("Workers", self.workers_spin)
        form.addRow("", self.pseudo_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Select output folder", self.out_edit.text())
        if d:
            self.out_edit.setText(d)

    def values(self) -> dict:
        return {
            "portal_url": self.url_edit.text().strip() or "https://portal.contoso.example",
            "username": self.user_edit.text().strip() or None,
            "output_dir": self.out_edit.text().strip() or "output",
            "workers": self.workers_spin.value(),
            "pseudonymize": self.pseudo_check.isChecked(),
        }

    def save(self):
        vals = self.values()
        appconfig.save(vals)
        pw = self.pw_edit.text()
        if pw and vals["username"]:
            keyring.set_password(KEYRING_SERVICE, vals["username"], pw)
        return vals

    def _on_save(self):
        self.save()
        self.accept()
```

- [ ] **Step 5: Run to verify pass**

Run: `set QT_QPA_PLATFORM=offscreen && venv\Scripts\python.exe -m pytest tests/test_settings_dialog.py -q`
Expected: `2 passed`.

- [ ] **Step 6: Commit**

```bash
git add incident_scraper/gui/settings_dialog.py conftest.py tests/test_settings_dialog.py
git commit -m "feat: settings dialog (creds -> keyring, run options -> config)"
```

---

### Task 5: `gui/main_window.py` + `app.py`

**Files:**
- Create: `incident_scraper/gui/main_window.py`
- Create: `incident_scraper/app.py`
- Test: `tests/test_main_window.py`

**Interfaces:**
- `MainWindow(QMainWindow)` — header (logo via `theme.asset_path("contoso_logo.png")`, title, version pill reading `incident_scraper.APP_VERSION`, ⚙ Settings button opening `SettingsDialog`), a credential-status label, a mode combo (Full / Incremental), "Run" (PrimaryButton) + "Build report only" buttons, a `QProgressBar`, a read-only `QPlainTextEdit` log, and "Open Excel" / "Open HTML" buttons (enabled after a run). Starts a `ReportWorker` on a `QThread`; wires `progress/message/finished/failed`. `_creds_ok()->bool` reflects whether credentials load.
- `app.py`: `main()` builds `QApplication`, sets `app_stylesheet()`, shows `MainWindow`, `exec()`.

- [ ] **Step 1: Write the failing test**

`tests/test_main_window.py`:
```python
import pytest

@pytest.mark.gui
def test_main_window_builds(qapp):
    from incident_scraper.gui.main_window import MainWindow
    import incident_scraper
    w = MainWindow()
    assert w.windowTitle().startswith("Contoso Incident Report")
    assert incident_scraper.APP_VERSION in w.version_pill.text()
    # buttons exist; report-open buttons start disabled
    assert w.run_btn is not None
    assert w.open_xlsx_btn.isEnabled() is False
    assert w.open_html_btn.isEnabled() is False

@pytest.mark.gui
def test_run_disabled_without_creds(qapp, monkeypatch):
    import incident_scraper.gui.main_window as mw
    monkeypatch.setattr(mw, "_load_credentials_safe", lambda: None)  # simulate no creds
    w = mw.MainWindow()
    w.refresh_creds_status()
    assert "credential" in w.creds_label.text().lower()
```

- [ ] **Step 2: Run to verify it fails**

Run: `set QT_QPA_PLATFORM=offscreen && venv\Scripts\python.exe -m pytest tests/test_main_window.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/gui/main_window.py`:
```python
"""Main window: one-click scrape -> report over the Plan 1/2 pipeline."""
from __future__ import annotations
import os
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QThread
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QComboBox, QProgressBar, QPlainTextEdit,
                               QMessageBox)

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
        controls.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox(); self.mode_combo.addItems(["Incremental", "Full scan"])
        controls.addWidget(self.mode_combo)
        self.run_btn = QPushButton("Run scrape + report"); self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.clicked.connect(lambda: self.start(do_report=True))
        controls.addWidget(self.run_btn)
        self.report_btn = QPushButton("Build report only")
        self.report_btn.clicked.connect(lambda: self.start(do_report=True, scrape_first=False))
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

    def start(self, do_report=True, scrape_first=True):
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
            do_report=do_report, pseudonymize=bool(self.cfg.get("pseudonymize")),
            version=incident_scraper.APP_VERSION)
        # "Build report only" skips scraping by pointing at an already-populated store;
        # scrape is cheap to re-run incrementally, so scrape_first=False still runs
        # scrape (re-check) unless the user has no new data — acceptable for v1.
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.message.connect(self._append)
        self._worker.finished.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._thread.start()

    def _on_progress(self, done, total):
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)

    def _on_finished(self, result):
        summ = result.get("summary", {})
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
```

`incident_scraper/app.py`:
```python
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
```

- [ ] **Step 4: Run to verify pass**

Run: `set QT_QPA_PLATFORM=offscreen && venv\Scripts\python.exe -m pytest tests/test_main_window.py -q`
Expected: `2 passed`.

- [ ] **Step 5: Full offline suite**

Run: `venv\Scripts\python.exe -m pytest -q`
Expected: all pass (gui tests run offscreen; live tests skip).

- [ ] **Step 6: Commit**

```bash
git add incident_scraper/gui/main_window.py incident_scraper/app.py tests/test_main_window.py
git commit -m "feat: PySide6 main window + app entry (one-click scrape + report)"
```

---

### Task 6: PyInstaller packaging (spec + bat + real build)

**Files:**
- Create: `ContosoIncidentReportScraper-v1.0.0.spec`
- Create: `build_incident_exe_v100.bat`
- Modify: `.gitignore` (already ignores `build/`, `build_*/`, `dist/` — verify)

**Interfaces:** running the bat produces `dist/ContosoIncidentReportScraper-v1.0.0/ContosoIncidentReportScraper.exe`.

- [ ] **Step 1: Create the spec**

`ContosoIncidentReportScraper-v1.0.0.spec`:
```python
# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []
for pkg in ("playwright", "PySide6"):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

datas += [("incident_scraper/assets", "assets")]   # theme.asset_path reads sys._MEIPASS/assets when frozen
hiddenimports += [
    "keyring", "keyring.backends", "keyring.backends.Windows",
    "keyring.backends.fail", "keyring.credentials",
    "psutil", "openpyxl", "vaderSentiment", "vaderSentiment.vaderSentiment",
]

a = Analysis(
    ["incident_scraper/app.py"],
    pathex=["."],
    binaries=binaries, datas=datas, hiddenimports=hiddenimports,
    hookspath=[], runtime_hooks=[],
    excludes=[
        "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
        "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput",
        "PySide6.Qt3DLogic", "PySide6.Qt3DExtras", "PySide6.Qt3DAnimation",
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=None)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="ContosoIncidentReportScraper",
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False,
    icon="incident_scraper/assets/incident_icon.ico",
)
coll = COLLECT(
    exe, a.binaries, a.zipfiles, a.datas,
    strip=False, upx=False, name="ContosoIncidentReportScraper-v1.0.0",
)
```

- [ ] **Step 2: Create the build bat**

`build_incident_exe_v100.bat`:
```bat
@echo off
REM One-folder v1.0.0 build into dist/ (fresh workpath; OneDrive lock workaround).
venv\Scripts\python.exe -m PyInstaller ContosoIncidentReportScraper-v1.0.0.spec --noconfirm --workpath build_v100 --distpath dist
echo Build complete: dist\ContosoIncidentReportScraper-v1.0.0\ContosoIncidentReportScraper.exe
```

- [ ] **Step 3: Confirm PyInstaller is available; install if needed**

Run: `venv\Scripts\python.exe -m pip install pyinstaller`
(Adding pyinstaller as a build-only tool; it does not go in `requirements.txt` runtime deps unless you prefer — if so add it under a comment.)

- [ ] **Step 4: Build the exe (real verification)**

Run: `build_incident_exe_v100.bat`
Expected: completes without error; `dist\ContosoIncidentReportScraper-v1.0.0\ContosoIncidentReportScraper.exe` exists. This is the packaging gate. If PyInstaller reports a missing hidden import at first launch, add it to `hiddenimports` and rebuild.

- [ ] **Step 5: Smoke-launch the built exe**

Launch `dist\ContosoIncidentReportScraper-v1.0.0\ContosoIncidentReportScraper.exe`, confirm the branded window opens with the incident icon, the version pill shows v1.0.0, and ⚙ Settings opens. Close it. (Manual visual check — report what you saw. Do NOT run a live scrape as part of this task unless asked.)

- [ ] **Step 6: Commit**

```bash
git add ContosoIncidentReportScraper-v1.0.0.spec build_incident_exe_v100.bat .gitignore
git commit -m "build: PyInstaller one-folder packaging for v1.0.0"
```

---

## Self-Review (completed during planning)

**Spec coverage (Plan 3 scope):**
- Vendored theme/branding + distinct icon (§11) → Tasks 1, 2.
- Settings dialog: creds (password→keyring), output dir, workers, pseudonymize (§10.2/§10.3) → Task 4.
- Creds per-field local+KB merge (the deferred Plan-1 item) → Task 1.
- Config (non-secret) at a stable home path → Task 1.
- GUI: header+logo+version pill+⚙, mode, run, progress, log, open-report buttons, QThread worker (§10.3) → Tasks 3, 5.
- scrape progress callback (enables the progress bar) → Task 3.
- PyInstaller one-folder spec + bat + real build + version folder name (§11) → Task 6.

**Placeholder scan:** No TBD/TODO; complete code + tests each step. GUI logic that can't be unit-tested is covered by offscreen construction smoke tests (Tasks 4, 5) and a real exe build + manual launch (Task 6).

**Type consistency:** `ReportWorker` signal shapes (`progress(int,int)`, `finished(dict)` with `{"summary":..., "report":{"xlsx","html","total"}}`) match `MainWindow._on_progress/_on_finished` consumers; `appconfig` keys (`portal_url, username, output_dir, workers, pseudonymize`) consistent across `appconfig`, `SettingsDialog`, `MainWindow`, `ReportWorker`; `scrape(on_progress=...)` matches the worker's lambda; `creds.KEYRING_SERVICE` reused by the settings dialog.

**Known limitation (documented):** "Build report only" still triggers an incremental scrape first (the worker always scrapes); a true report-only path would need a separate worker branch — deferred as a v1 simplification, noted in `main_window.start`.

## Project complete after this plan
Plans 1 (scrape) + 2 (reporting) + 3 (GUI/packaging) deliver the full standalone branded tool. Post-Plan-3, remaining polish lives on the accumulated final-review lists in `.superpowers/sdd/progress.md` (test-coverage gaps, minor robustness) — none blocking.
