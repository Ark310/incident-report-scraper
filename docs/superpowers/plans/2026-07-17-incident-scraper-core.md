# Incident Scraper Core — Implementation Plan (Plan 1 of 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a headless, tested scraper that logs into the TradeDesk portal, discovers all incidents via the "All" filter, parses each Angular-SPA detail page, and maintains a change-detecting JSON store — runnable from a CLI.

**Architecture:** Standalone Python package `incident_scraper/` inside the project folder. Playwright drives one logged-in Chrome context with N worker tabs. Detail fields are read via `page.evaluate()` (values are DOM properties, not text). A hash-based state store detects new/updated/unchanged incidents and writes a change log. Login + browser wrapper are vendor-copied from the existing KB scraper (verified working against the same portal).

**Tech Stack:** Python 3.12, Playwright (async, system Chrome channel), keyring (Windows Credential Manager), pytest, asyncio.

**Companion spec:** `docs/superpowers/specs/2026-07-17-incident-report-scraper-design.md` (read §3 recon findings, §5 data model, §6 pipeline, §7 date handling).

## Global Constraints

- **Package root:** `incident_scraper/` (no spaces) inside `Incident Report Scraper/`. Never put source in a path with spaces.
- **Python:** 3.12. Playwright uses **system Chrome** via `channel="chrome"` — do not require `playwright install chromium`.
- **Browser context:** always `ignore_https_errors=True` (corporate TLS chain).
- **Secrets:** password is read from keyring service `ContosoKBScraper-TicketPortal` (keyed by username) at run time only; **never** write it to any file, log, print, commit, or test fixture.
- **Base URL:** `https://portal.contoso.example`. Incident detail URL: `{base}/timeledger/incidents/{id}`. List URL: `{base}/timeledger/incidents`.
- **Extraction:** detail fields via `page.evaluate()` reading DOM properties (`input.value`, `.floating-dropdown-value` text, `textarea.value`) — **not** BeautifulSoup.
- **Placeholder values** `Select individual` / `Select fault` / `Select assigned to` / empty → normalize to `None`.
- **Dates:** portal format `MM/DD/YYYY` → store ISO `YYYY-MM-DD`.
- **Live-gated tests:** tests that hit the real portal are marked `@pytest.mark.live` and skipped unless env `RUN_LIVE=1`. All other tests run fully offline.
- **Commits:** conventional messages; end every commit body with:
  `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

---

### Task 1: Project scaffold, venv, requirements, pytest

**Files:**
- Create: `incident_scraper/__init__.py`
- Create: `incident_scraper/portal/__init__.py`
- Create: `requirements.txt`
- Create: `pytest.ini`
- Create: `tests/__init__.py`
- Create: `tests/test_smoke.py`
- Create: `conftest.py`

**Interfaces:**
- Produces: importable package `incident_scraper`; `pytest` runs green; `live` marker registered.

- [ ] **Step 1: Create the package files and requirements**

`incident_scraper/__init__.py`:
```python
"""Contoso Incident Report Scraper."""
APP_VERSION = "1.0.0"
```

`incident_scraper/portal/__init__.py`:
```python
```
(empty file)

`requirements.txt`:
```
playwright>=1.40.0
keyring>=24.0.0
psutil>=5.9.0
pytest>=7.4.0
pytest-asyncio>=0.23.0
# Reporting deps (openpyxl, vaderSentiment) added in Plan 2; GUI (PySide6) in Plan 3.
```

`pytest.ini`:
```ini
[pytest]
markers =
    live: hits the real portal; skipped unless RUN_LIVE=1
asyncio_mode = auto
testpaths = tests
```

`tests/__init__.py`:
```python
```
(empty file)

`conftest.py`:
```python
import os
import pytest

def pytest_collection_modifyitems(config, items):
    if os.environ.get("RUN_LIVE") == "1":
        return
    skip_live = pytest.mark.skip(reason="live test; set RUN_LIVE=1 to run")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)
```

`tests/test_smoke.py`:
```python
import incident_scraper

def test_version():
    assert incident_scraper.APP_VERSION == "1.0.0"
```

- [ ] **Step 2: Create the venv and install**

Run (PowerShell, from project root):
```powershell
py -3.12 -m venv venv
venv\Scripts\python.exe -m pip install -U pip
venv\Scripts\python.exe -m pip install -r requirements.txt
```
Expected: installs complete without error.

- [ ] **Step 3: Run the smoke test**

Run: `venv\Scripts\python.exe -m pytest -q`
Expected: `1 passed`.

- [ ] **Step 4: Commit**

```bash
git add incident_scraper requirements.txt pytest.ini conftest.py tests
git commit -m "feat: scaffold incident_scraper package, venv, pytest"
```

---

### Task 2: `normalize.py` — date parsing, text cleaning, content hashing

**Files:**
- Create: `incident_scraper/normalize.py`
- Test: `tests/test_normalize.py`

**Interfaces:**
- Produces:
  - `parse_date(raw: str | None) -> str | None` — `"06/24/2026"` → `"2026-06-24"`; junk/empty → `None`.
  - `clean(raw: str | None) -> str` — collapse whitespace, strip; `None` → `""`.
  - `blank_if_placeholder(raw: str | None) -> str | None` — `""`/`"Select …"` → `None`, else cleaned.
  - `content_hash(record: dict) -> str` — stable `"sha256:<hex>"` over the record's meaningful fields, ignoring volatile keys (`scraped_at`, `first_seen`, `last_seen`, `last_changed`, `observed_closed_at`, `content_hash`, `sentiment`) **and any `_`-prefixed internal keys** (e.g. `_run_date`).

- [ ] **Step 1: Write the failing test**

`tests/test_normalize.py`:
```python
from incident_scraper.normalize import parse_date, clean, blank_if_placeholder, content_hash

def test_parse_date_valid():
    assert parse_date("06/24/2026") == "2026-06-24"

def test_parse_date_bad_and_empty():
    assert parse_date("") is None
    assert parse_date(None) is None
    assert parse_date("not a date") is None

def test_clean_collapses_ws():
    assert clean("  Policy   Breach \n") == "Policy Breach"
    assert clean(None) == ""

def test_blank_if_placeholder():
    assert blank_if_placeholder("Select individual") is None
    assert blank_if_placeholder("  ") is None
    assert blank_if_placeholder("CSQA") == "CSQA"

def test_content_hash_ignores_volatile_and_is_stable():
    a = {"incident_id": "837", "status": "Closed",
         "scraped_at": "2026-07-17T10:00:00", "_run_date": "2026-07-17"}
    b = {"incident_id": "837", "status": "Closed",
         "scraped_at": "2026-07-18T23:00:00", "_run_date": "2026-07-18"}
    clean = {"incident_id": "837", "status": "Closed"}
    assert content_hash(a) == content_hash(b) == content_hash(clean)

def test_content_hash_changes_on_meaningful_field():
    a = {"incident_id": "837", "status": "Closed"}
    b = {"incident_id": "837", "status": "Review"}
    assert content_hash(a) != content_hash(b)
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_normalize.py -q`
Expected: FAIL (`ModuleNotFoundError: incident_scraper.normalize`).

- [ ] **Step 3: Implement**

`incident_scraper/normalize.py`:
```python
"""Pure helpers: date normalization, text cleaning, content hashing."""
from __future__ import annotations
import hashlib
import json
import re
from datetime import datetime

_VOLATILE = {
    "scraped_at", "first_seen", "last_seen", "last_changed",
    "observed_closed_at", "content_hash", "sentiment",
}

def clean(raw: str | None) -> str:
    if not raw:
        return ""
    return re.sub(r"\s+", " ", str(raw)).strip()

def blank_if_placeholder(raw: str | None) -> str | None:
    val = clean(raw)
    if not val or val.lower().startswith("select "):
        return None
    return val

def parse_date(raw: str | None) -> str | None:
    val = clean(raw)
    if not val:
        return None
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y"):
        try:
            return datetime.strptime(val, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None

def content_hash(record: dict) -> str:
    meaningful = {k: v for k, v in record.items()
                  if k not in _VOLATILE and not k.startswith("_")}
    blob = json.dumps(meaningful, sort_keys=True, ensure_ascii=False, default=str)
    digest = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_normalize.py -q`
Expected: `6 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/normalize.py tests/test_normalize.py
git commit -m "feat: normalize helpers (date/clean/placeholder/hash)"
```

---

### Task 3: `models.py` — incident record builder

**Files:**
- Create: `incident_scraper/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Consumes: `normalize.parse_date`, `normalize.blank_if_placeholder`, `normalize.clean`.
- Produces:
  - `build_incident(raw: dict, list_row: dict | None = None) -> dict` — merges the detail-page `raw` dict (shape from Task 6: `{"fields": {...}, "dropdowns": {...}, "textareas": {...}, "faults": [...], "title": str}`) plus optional list-row data into a normalized incident record matching spec §5.1 (no sentiment/hash/timestamps — those are added by state/analysis layers). Missing pieces degrade to `None`/`[]`.

- [ ] **Step 1: Write the failing test**

`tests/test_models.py`:
```python
from incident_scraper.models import build_incident

RAW_837 = {
    "title": "Incident Detail - Support Portal",
    "fields": {"Portal ID": "10002", "Created Date": "06/24/2026",
               "Created By": "Abdul Khatri", "Updated By": "Sam Rivera"},
    "dropdowns": {"Incident Status": "Closed", "Severity": "Minor",
                  "Category": "Policy Breach", "Discovered By": "CSQA",
                  "Client Name": "Northwind", "Assigned To": "Select assigned to"},
    "textareas": {"Description": "No reply after 3 follow-ups",
                  "Initial Review Results": "SOP Breach By DEV Team Lead.",
                  "Resolution / Immediate Actions": "Added dashboard widgets."},
    "faults": [{"individual": "Select individual", "marked_by": "Jordan Lee",
                "fault": "Select fault", "reason": "Negligence", "comment": ""}],
}

def test_build_maps_core_fields():
    rec = build_incident(RAW_837, {"incident_id": "837",
                                   "title": "TKT 3531 - Fabrikam Inc."})
    assert rec["incident_id"] == "837"
    assert rec["portal_id"] == "10002"
    assert rec["status"] == "Closed"
    assert rec["severity"] == "Minor"
    assert rec["category"] == "Policy Breach"
    assert rec["discovered_by"] == "CSQA"
    assert rec["client_name"] == "Northwind"
    assert rec["created_date"] == "2026-06-24"
    assert rec["created_by"] == "Abdul Khatri"
    assert rec["updated_by"] == "Sam Rivera"
    assert rec["title"].startswith("TKT 3531")

def test_placeholders_become_none():
    rec = build_incident(RAW_837, {"incident_id": "837"})
    assert rec["assigned_to"] is None
    assert rec["fault_details"][0]["individual"] is None
    assert rec["fault_details"][0]["fault"] is None
    assert rec["fault_details"][0]["marked_by"] == "Jordan Lee"
    assert rec["fault_details"][0]["reason"] == "Negligence"

def test_free_text_captured():
    rec = build_incident(RAW_837, {"incident_id": "837"})
    assert rec["initial_review_results"] == "SOP Breach By DEV Team Lead."
    assert rec["resolution_immediate_actions"] == "Added dashboard widgets."

def test_missing_detail_degrades():
    rec = build_incident({"fields": {}, "dropdowns": {}, "textareas": {},
                          "faults": [], "title": ""},
                         {"incident_id": "99", "created_on": "07/10/2026",
                          "severity": "Major", "client": "Tailspin Toys"})
    assert rec["incident_id"] == "99"
    assert rec["created_date"] == "2026-07-10"   # fell back to list row
    assert rec["severity"] == "Major"
    assert rec["client_name"] == "Tailspin Toys"
    assert rec["fault_details"] == []
    assert rec["status"] is None
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_models.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/models.py`:
```python
"""Normalized incident record assembly from raw detail + list-row data."""
from __future__ import annotations
from .normalize import parse_date, blank_if_placeholder, clean

def _first(*vals):
    for v in vals:
        if v not in (None, ""):
            return v
    return None

def build_incident(raw: dict, list_row: dict | None = None) -> dict:
    row = list_row or {}
    d = raw.get("dropdowns", {})
    f = raw.get("fields", {})
    t = raw.get("textareas", {})

    faults = []
    for fr in raw.get("faults", []):
        faults.append({
            "individual": blank_if_placeholder(fr.get("individual")),
            "marked_by": blank_if_placeholder(fr.get("marked_by")),
            "fault": blank_if_placeholder(fr.get("fault")),
            "reason": blank_if_placeholder(fr.get("reason")),
            "comment": clean(fr.get("comment")),
        })

    return {
        "incident_id": clean(row.get("incident_id")) or None,
        "portal_id": _first(blank_if_placeholder(f.get("Portal ID")),
                            blank_if_placeholder(row.get("portal_id"))),
        "title": _first(blank_if_placeholder(row.get("title")),
                        blank_if_placeholder(raw.get("title"))),
        "client_name": _first(blank_if_placeholder(d.get("Client Name")),
                              blank_if_placeholder(row.get("client"))),
        "status": blank_if_placeholder(d.get("Incident Status")),
        "assigned_to": _first(blank_if_placeholder(d.get("Assigned To")),
                              blank_if_placeholder(row.get("assigned_to"))),
        "severity": _first(blank_if_placeholder(d.get("Severity")),
                           blank_if_placeholder(row.get("severity"))),
        "category": _first(blank_if_placeholder(d.get("Category")),
                           blank_if_placeholder(row.get("category"))),
        "discovered_by": blank_if_placeholder(d.get("Discovered By")),
        "created_date": _first(parse_date(f.get("Created Date")),
                               parse_date(row.get("created_on"))),
        "created_by": _first(blank_if_placeholder(f.get("Created By")),
                             blank_if_placeholder(row.get("created_by"))),
        "updated_by": blank_if_placeholder(f.get("Updated By")),
        "description": _first(clean(t.get("Description")),
                              clean(row.get("description"))) or "",
        "initial_review_results": clean(t.get("Initial Review Results")),
        "resolution_immediate_actions": clean(t.get("Resolution / Immediate Actions")),
        "fault_details": faults,
    }
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_models.py -q`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/models.py tests/test_models.py
git commit -m "feat: build_incident record assembly with graceful fallbacks"
```

---

### Task 4: Vendor-copy browser + login; add credentials loader

**Files:**
- Create: `incident_scraper/portal/async_browser.py` (adapted copy)
- Create: `incident_scraper/portal/tradedesk_login.py` (adapted copy)
- Create: `incident_scraper/creds.py`
- Test: `tests/test_creds.py`
- Test: `tests/test_login_live.py`

**Source to copy from:**
- `…/Knowledge Base/scraper/portal/async_browser.py`
- `…/Knowledge Base/scraper/portal/tradedesk_portal_async.py` (only `tradedesk_login_once`)
- `…/Knowledge Base/scraper/portal/base_portal.py` (only `looks_like_login`)

**Interfaces:**
- Produces:
  - `AsyncBrowser(headless=True, timeout_ms=30000, base="")` with `.base`, `async open()`, `async new_page()`, `async close()`.
  - `looks_like_login(html: str) -> bool`
  - `async tradedesk_login_once(browser, username, password) -> bool`
  - `load_credentials(settings_path: str | None = None) -> tuple[str, str, str]` returning `(base_url, username, password)`; raises `RuntimeError` if no username or no keyring password.

- [ ] **Step 1: Create the adapted browser wrapper**

`incident_scraper/portal/async_browser.py`:
```python
"""Async Chrome wrapper (system Chrome). One browser + one shared context; each
worker opens its own page (tab), so login is shared.
Adapted from Knowledge Base/scraper/portal/async_browser.py (adds .base)."""
from __future__ import annotations
from playwright.async_api import async_playwright

class AsyncBrowser:
    def __init__(self, headless: bool = True, timeout_ms: int = 30_000, base: str = ""):
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.base = base.rstrip("/")
        self._pw = None
        self._browser = None
        self.context = None

    async def open(self) -> "AsyncBrowser":
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(
            headless=self.headless, channel="chrome")
        self.context = await self._browser.new_context(
            accept_downloads=False, ignore_https_errors=True)
        self.context.set_default_timeout(self.timeout_ms)
        return self

    async def new_page(self):
        page = await self.context.new_page()
        page.set_default_timeout(self.timeout_ms)
        return page

    async def close(self):
        for closer in (
            lambda: self._browser.close() if self._browser else None,
            lambda: self._pw.stop() if self._pw else None,
        ):
            try:
                res = closer()
                if res is not None:
                    await res
            except Exception:
                pass
```

- [ ] **Step 2: Create the adapted login module**

`incident_scraper/portal/tradedesk_login.py`:
```python
"""Login for portal.contoso.example (Angular SPA). Adapted from
Knowledge Base/scraper/portal/{tradedesk_portal_async,base_portal}.py — verified
working against the same portal during recon (2026-07-17)."""
from __future__ import annotations
import re

def looks_like_login(html: str) -> bool:
    h = (html or "").lower()
    return ("sign in" in h or "/login" in h) and "floating-dropdown" not in h

async def tradedesk_login_once(browser, username: str, password: str) -> bool:
    """Log in once on the shared context; cookie is shared by all tabs."""
    base = browser.base
    page = await browser.new_page()
    try:
        await page.goto(f"{base}/login", wait_until="domcontentloaded")
        await page.get_by_role("textbox", name=re.compile("user", re.I)).fill(username)
        await page.get_by_role("textbox", name=re.compile("pass", re.I)).fill(password)
        await page.get_by_role("button", name=re.compile(r"^\s*sign in\s*$", re.I)).click()
        await page.wait_for_load_state("domcontentloaded")
        await page.wait_for_timeout(2_000)
        return not looks_like_login(await page.content())
    finally:
        await page.close()
```

- [ ] **Step 3: Write the failing creds test**

`tests/test_creds.py`:
```python
import json
import incident_scraper.creds as creds

def test_load_credentials_prefers_local_and_reads_keyring(tmp_path, monkeypatch):
    local = tmp_path / "incident_settings.json"
    local.write_text(json.dumps({"portal_url": "https://portal.contoso.example",
                                 "username": "abc"}), encoding="utf-8")
    monkeypatch.setattr(creds.keyring, "get_password", lambda svc, user: "secret14chars!")
    base, user, pw = creds.load_credentials(str(local))
    assert base == "https://portal.contoso.example"
    assert user == "abc"
    assert pw == "secret14chars!"

def test_load_credentials_raises_without_password(tmp_path, monkeypatch):
    local = tmp_path / "incident_settings.json"
    local.write_text(json.dumps({"username": "abc"}), encoding="utf-8")
    monkeypatch.setattr(creds.keyring, "get_password", lambda svc, user: None)
    try:
        creds.load_credentials(str(local))
        assert False, "expected RuntimeError"
    except RuntimeError:
        pass
```

- [ ] **Step 4: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_creds.py -q`
Expected: FAIL (`ModuleNotFoundError: incident_scraper.creds`).

- [ ] **Step 5: Implement creds loader**

`incident_scraper/creds.py`:
```python
"""Load portal credentials. Password comes from the SAME keyring entry the KB
scraper uses (service ContosoKBScraper-TicketPortal, keyed by username) so the
user never re-enters it. Non-secret settings come from a local JSON file, falling
back to the KB scraper's ticket_settings.json on first run. Password is never
written anywhere."""
from __future__ import annotations
import json
import os
from pathlib import Path
import keyring

KEYRING_SERVICE = "ContosoKBScraper-TicketPortal"
DEFAULT_BASE = "https://portal.contoso.example"
KB_SETTINGS = Path(os.environ.get(
    "KB_TICKET_SETTINGS",
    r"C:\Users\USER\OneDrive"
    r"\Documents\Knowledge Base\scraper\state\ticket_settings.json"))

def _read_settings(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}

def load_credentials(settings_path: str | None = None) -> tuple[str, str, str]:
    data = {}
    if settings_path and Path(settings_path).exists():
        data = _read_settings(Path(settings_path))
    if not data.get("username") and KB_SETTINGS.exists():
        data = _read_settings(KB_SETTINGS)
    base = (data.get("portal_url") or DEFAULT_BASE).rstrip("/")
    username = data.get("username")
    if not username:
        raise RuntimeError("No portal username found; configure credentials first.")
    password = keyring.get_password(KEYRING_SERVICE, username)
    if not password:
        raise RuntimeError("No portal password in keyring for this username.")
    return base, username, password
```

- [ ] **Step 6: Run creds test to verify pass**

Run: `venv\Scripts\python.exe -m pytest tests/test_creds.py -q`
Expected: `2 passed`.

- [ ] **Step 7: Write the live login smoke test**

`tests/test_login_live.py`:
```python
import pytest
from incident_scraper.portal.async_browser import AsyncBrowser
from incident_scraper.portal.tradedesk_login import tradedesk_login_once
from incident_scraper.creds import load_credentials

@pytest.mark.live
async def test_login_succeeds():
    base, user, pw = load_credentials()
    br = await AsyncBrowser(headless=True, base=base).open()
    try:
        assert await tradedesk_login_once(br, user, pw) is True
    finally:
        await br.close()
```

- [ ] **Step 8: Run the live login test**

Run: `set RUN_LIVE=1 && venv\Scripts\python.exe -m pytest tests/test_login_live.py -q`
(PowerShell: `$env:RUN_LIVE=1; venv\Scripts\python.exe -m pytest tests/test_login_live.py -q`)
Expected: `1 passed`. If it fails, credentials/keyring are the cause — do not hardcode secrets; fix the stored credential.

- [ ] **Step 9: Commit**

```bash
git add incident_scraper/portal/async_browser.py incident_scraper/portal/tradedesk_login.py incident_scraper/creds.py tests/test_creds.py tests/test_login_live.py
git commit -m "feat: vendor browser+login, add keyring credentials loader"
```

---

### Task 5: `parser.py` — SPA detail extraction

**Files:**
- Create: `incident_scraper/parser.py`
- Create: `tests/fixtures/incident_detail_fixture.html`
- Test: `tests/test_parser.py`
- Test: `tests/test_parser_live.py`

**Interfaces:**
- Consumes: a Playwright `page` already on an incident detail page.
- Produces:
  - `async def extract_incident_fields(page) -> dict` returning `{"title": str, "fields": {label: value}, "dropdowns": {label: value}, "textareas": {label: value}, "faults": [{individual, marked_by, fault, reason, comment}]}`. Reads DOM **properties** via `page.evaluate`.
  - `_EXTRACT_JS` (module constant) — the evaluate script (exposed for reuse/testing).

- [ ] **Step 1: Create a structurally-faithful fixture**

`tests/fixtures/incident_detail_fixture.html` (mirrors the real Angular DOM: label spans + value-bearing inputs, `app-searchable-dropdown` with `label` attr + `.floating-dropdown-value`, textareas, and the Incident Details table):
```html
<!doctype html><html><head><title>Incident Detail - Support Portal</title></head>
<body>
  <div class="field-group">
    <div class="text-gray-700"><span class="floating-input-label">Portal ID</span></div>
    <div class="floating-input has-value"><input class="floating-input-field" type="text" disabled value="10002"></div>
  </div>
  <app-searchable-dropdown label="Client Name"><div class="floating-dropdown">
    <span class="floating-dropdown-label">Client Name</span>
    <span class="floating-dropdown-value"> Northwind </span></div></app-searchable-dropdown>
  <app-searchable-dropdown label="Incident Status"><div class="floating-dropdown">
    <span class="floating-dropdown-label">Incident Status</span>
    <span class="floating-dropdown-value"> Closed </span></div></app-searchable-dropdown>
  <app-searchable-dropdown label="Assigned To"><div class="floating-dropdown">
    <span class="floating-dropdown-label">Assigned To</span>
    <span class="floating-dropdown-value"> Select assigned to </span></div></app-searchable-dropdown>
  <app-searchable-dropdown label="Severity"><div class="floating-dropdown">
    <span class="floating-dropdown-label">Severity</span>
    <span class="floating-dropdown-value"> Minor </span></div></app-searchable-dropdown>
  <app-searchable-dropdown label="Category"><div class="floating-dropdown">
    <span class="floating-dropdown-label">Category</span>
    <span class="floating-dropdown-value"> Policy Breach </span></div></app-searchable-dropdown>
  <app-searchable-dropdown label="Discovered By"><div class="floating-dropdown">
    <span class="floating-dropdown-label">Discovered By</span>
    <span class="floating-dropdown-value"> CSQA </span></div></app-searchable-dropdown>
  <div class="field-group">
    <div class="text-gray-700"><span class="floating-input-label">Created Date</span></div>
    <div class="floating-input has-value"><input class="floating-input-field" type="text" disabled value="06/24/2026"></div>
  </div>
  <div class="field-group">
    <div class="text-gray-700"><span class="floating-input-label">Created By</span></div>
    <div class="floating-input has-value"><input class="floating-input-field" type="text" disabled value="Abdul Khatri"></div>
  </div>
  <div class="field-group">
    <div class="text-gray-700"><span class="floating-input-label">Updated By</span></div>
    <div class="floating-input has-value"><input class="floating-input-field" type="text" disabled value="Sam Rivera"></div>
  </div>
  <div><label>Description</label>
    <textarea disabled>No reply on this ticket after 3 follow-ups</textarea></div>
  <div><label>Initial Review Results</label>
    <textarea>SOP Breach By DEV Team Lead.</textarea></div>
  <div><label>Resolution / Immediate Actions</label>
    <textarea>We have added some new dashboard widgets.</textarea></div>
  <table>
    <thead><tr><th>Individual</th><th>Marked By</th><th>Fault</th><th>Reason</th><th>Comment</th><th>Actions</th></tr></thead>
    <tbody><tr>
      <td><app-searchable-dropdown label="Individual"><span class="floating-dropdown-value">Select individual</span></app-searchable-dropdown></td>
      <td><app-searchable-dropdown label="Marked By"><span class="floating-dropdown-value">Jordan Lee</span></app-searchable-dropdown></td>
      <td><app-searchable-dropdown label="Fault"><span class="floating-dropdown-value">Select fault</span></app-searchable-dropdown></td>
      <td><app-searchable-dropdown label="Reason"><span class="floating-dropdown-value">Negligence</span></app-searchable-dropdown></td>
      <td><input type="text" value=""></td>
      <td><button>x</button></td>
    </tr></tbody>
  </table>
</body></html>
```

- [ ] **Step 2: Write the failing test (offline, via set_content)**

`tests/test_parser.py`:
```python
from pathlib import Path
import pytest
from playwright.async_api import async_playwright
from incident_scraper.parser import extract_incident_fields

FIXTURE = Path(__file__).parent / "fixtures" / "incident_detail_fixture.html"

@pytest.fixture
async def page():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, channel="chrome")
        pg = await browser.new_page()
        await pg.set_content(FIXTURE.read_text(encoding="utf-8"))
        yield pg
        await browser.close()

async def test_extract_dropdowns_and_inputs(page):
    raw = await extract_incident_fields(page)
    assert raw["dropdowns"]["Incident Status"] == "Closed"
    assert raw["dropdowns"]["Severity"] == "Minor"
    assert raw["dropdowns"]["Client Name"] == "Northwind"
    assert raw["fields"]["Portal ID"] == "10002"
    assert raw["fields"]["Created Date"] == "06/24/2026"
    assert raw["fields"]["Created By"] == "Abdul Khatri"

async def test_extract_textareas(page):
    raw = await extract_incident_fields(page)
    assert raw["textareas"]["Initial Review Results"] == "SOP Breach By DEV Team Lead."
    assert "dashboard widgets" in raw["textareas"]["Resolution / Immediate Actions"]

async def test_extract_faults(page):
    raw = await extract_incident_fields(page)
    assert len(raw["faults"]) == 1
    f = raw["faults"][0]
    assert f["marked_by"] == "Jordan Lee"
    assert f["reason"] == "Negligence"
```

- [ ] **Step 3: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_parser.py -q`
Expected: FAIL (`ModuleNotFoundError: incident_scraper.parser`).

- [ ] **Step 4: Implement**

`incident_scraper/parser.py`:
```python
"""Incident detail extraction for the TradeDesk Angular SPA. Values live in DOM
properties (input.value, textarea.value) and custom-element spans
(.floating-dropdown-value), so extraction runs in the page via evaluate()."""
from __future__ import annotations

_EXTRACT_JS = r"""
() => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const out = { title: '', fields: {}, dropdowns: {}, textareas: {}, faults: [] };
  out.title = norm(document.title);

  // custom searchable-dropdowns: label attr (or label span) -> value span
  document.querySelectorAll('app-searchable-dropdown').forEach(dd => {
    const label = norm(dd.getAttribute('label') ||
      (dd.querySelector('.floating-dropdown-label') || {}).textContent || '');
    const val = norm((dd.querySelector('.floating-dropdown-value') || {}).textContent || '');
    if (label && !(label in out.dropdowns)) out.dropdowns[label] = val;
  });

  // plain text inputs: floating-input-label span -> nearest floating-input-field
  document.querySelectorAll('span.floating-input-label').forEach(lbl => {
    const label = norm(lbl.textContent);
    if (!label) return;
    let node = lbl, inp = null;
    for (let i = 0; i < 4 && node; i++) {
      node = node.parentElement;
      if (node) { inp = node.querySelector('input.floating-input-field'); if (inp) break; }
    }
    if (!(label in out.fields)) out.fields[label] = inp ? norm(inp.value) : '';
  });

  // textareas: nearest ancestor's <label>
  document.querySelectorAll('textarea').forEach(ta => {
    let label = '', node = ta;
    for (let i = 0; i < 4 && node && !label; i++) {
      node = node.parentElement;
      const l = node && node.querySelector('label');
      if (l) label = norm(l.textContent);
    }
    if (label && !(label in out.textareas)) out.textareas[label] = norm(ta.value);
  });

  // Incident Details fault table
  const cellVal = td => {
    const dd = td.querySelector('.floating-dropdown-value');
    if (dd) return norm(dd.textContent);
    const inp = td.querySelector('input, textarea');
    if (inp) return norm(inp.value);
    return norm(td.textContent);
  };
  document.querySelectorAll('table').forEach(t => {
    const head = norm(t.textContent).toLowerCase();
    if (head.includes('individual') && head.includes('marked by') && head.includes('fault')) {
      t.querySelectorAll('tbody tr').forEach(tr => {
        const cells = Array.from(tr.querySelectorAll('td'));
        if (!cells.length) return;
        const v = cells.map(cellVal);
        out.faults.push({ individual: v[0] || '', marked_by: v[1] || '',
                          fault: v[2] || '', reason: v[3] || '', comment: v[4] || '' });
      });
    }
  });
  return out;
}
"""

async def extract_incident_fields(page) -> dict:
    return await page.evaluate(_EXTRACT_JS)
```

- [ ] **Step 5: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_parser.py -q`
Expected: `3 passed`.

- [ ] **Step 6: Add a live parser test against real incident 837**

`tests/test_parser_live.py`:
```python
import pytest
from incident_scraper.portal.async_browser import AsyncBrowser
from incident_scraper.portal.tradedesk_login import tradedesk_login_once
from incident_scraper.creds import load_credentials
from incident_scraper.parser import extract_incident_fields
from incident_scraper.models import build_incident

@pytest.mark.live
async def test_incident_837_real_fields():
    base, user, pw = load_credentials()
    br = await AsyncBrowser(headless=True, base=base).open()
    try:
        assert await tradedesk_login_once(br, user, pw)
        pg = await br.new_page()
        await pg.goto(f"{base}/timeledger/incidents/837", wait_until="domcontentloaded")
        await pg.wait_for_timeout(3500)
        raw = await extract_incident_fields(pg)
        rec = build_incident(raw, {"incident_id": "837"})
        assert rec["portal_id"] == "10002"
        assert rec["status"] == "Closed"
        assert rec["category"] == "Policy Breach"
        assert rec["created_date"] == "2026-06-24"
        assert rec["created_by"] == "Abdul Khatri"
    finally:
        await br.close()
```

- [ ] **Step 7: Run the live parser test**

Run: `$env:RUN_LIVE=1; venv\Scripts\python.exe -m pytest tests/test_parser_live.py -q`
Expected: `1 passed`. If a field is empty, the live DOM nesting differs from the fixture — inspect the live page and adjust `_EXTRACT_JS`'s ancestor walk, then re-run until green (do not weaken the assertions).

- [ ] **Step 8: Commit**

```bash
git add incident_scraper/parser.py tests/fixtures/incident_detail_fixture.html tests/test_parser.py tests/test_parser_live.py
git commit -m "feat: SPA detail extraction via page.evaluate (offline + live tested)"
```

---

### Task 6: `discovery.py` — list traversal (All filter, page size, pagination)

**Files:**
- Create: `incident_scraper/discovery.py`
- Create: `tests/fixtures/incidents_list_fixture.html`
- Test: `tests/test_discovery.py`
- Test: `tests/test_discovery_live.py`

**Interfaces:**
- Produces:
  - `async def extract_list_rows(page) -> list[dict]` — rows from the current table page: `{incident_id, description, portal_id, client, created_by, created_on, severity, category, assigned_to}` (description from the `title` attr). Filters to numeric ids.
  - `async def discover_all(page, base) -> list[dict]` — navigate to the list, click **All**, set size 100, page through, return the deduped ordered list of all rows.
  - `_ROWS_JS` (module constant).

- [ ] **Step 1: Create the list fixture**

`tests/fixtures/incidents_list_fixture.html`:
```html
<!doctype html><html><head><title>Incident Report - Support Portal</title></head>
<body>
<table><thead><tr><th>ID</th><th>Description</th><th>Portal ID</th><th>Client</th>
<th>Created By</th><th>Created On</th><th>Severity</th><th>Category</th><th>Assigned To</th><th>Actions</th></tr></thead>
<tbody>
<tr><td><button class="text-blue-600">843</button></td>
<td class="truncate" title="Sample pending item; multiple reminders sent.">This ticket is pending...</td>
<td>20001</td><td>Woodgrove Bank</td><td>Priya Patel</td><td>07/13/2026</td><td>Moderate</td><td>Policy Breach</td><td></td><td></td></tr>
<tr><td><button class="text-blue-600">841</button></td>
<td class="truncate" title="Sample QA issue affecting the sample screen.">Did the changes...</td>
<td>0</td><td></td><td>Sam Rivera</td><td>07/10/2026</td><td>Major</td><td>QA Issue</td><td></td><td></td></tr>
<tr><td>header-row-no-button</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
</tbody></table>
</body></html>
```

- [ ] **Step 2: Write the failing test**

`tests/test_discovery.py`:
```python
from pathlib import Path
import pytest
from playwright.async_api import async_playwright
from incident_scraper.discovery import extract_list_rows

FIXTURE = Path(__file__).parent / "fixtures" / "incidents_list_fixture.html"

@pytest.fixture
async def page():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, channel="chrome")
        pg = await browser.new_page()
        await pg.set_content(FIXTURE.read_text(encoding="utf-8"))
        yield pg
        await browser.close()

async def test_rows_extracted_and_filtered(page):
    rows = await extract_list_rows(page)
    ids = [r["incident_id"] for r in rows]
    assert ids == ["843", "841"]  # non-numeric header row dropped

async def test_full_description_from_title_attr(page):
    rows = await extract_list_rows(page)
    assert rows[0]["description"].endswith("multiple reminders sent.")
    assert rows[0]["portal_id"] == "20001"
    assert rows[0]["created_on"] == "07/13/2026"
    assert rows[1]["created_by"] == "Sam Rivera"
    assert rows[1]["category"] == "QA Issue"
```

- [ ] **Step 3: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_discovery.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 4: Implement**

`incident_scraper/discovery.py`:
```python
"""Incident list discovery: click the All filter, maximize page size, paginate,
and collect list-level fields (incl. full description from each row's title attr)."""
from __future__ import annotations
import re

_ROWS_JS = r"""
() => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const rows = [];
  document.querySelectorAll('table tbody tr').forEach(tr => {
    const cells = Array.from(tr.querySelectorAll('td'));
    if (!cells.length) return;
    const btn = cells[0].querySelector('button');
    const id = norm(btn ? btn.textContent : cells[0].textContent);
    const cell = i => cells[i] ? norm(cells[i].getAttribute('title') || cells[i].textContent) : '';
    rows.push({
      incident_id: id,
      description: cells[1] ? norm(cells[1].getAttribute('title') || cells[1].textContent) : '',
      portal_id: cell(2), client: cell(3), created_by: cell(4),
      created_on: cell(5), severity: cell(6), category: cell(7), assigned_to: cell(8),
    });
  });
  return rows.filter(r => /^\d+$/.test(r.incident_id));
}
"""

async def extract_list_rows(page) -> list[dict]:
    return await page.evaluate(_ROWS_JS)

async def _click_all_tab(page) -> None:
    for loc in (
        page.get_by_role("button", name=re.compile(r"^\s*All\b", re.I)),
        page.locator("xpath=//*[self::button or self::a or self::li]"
                     "[starts-with(normalize-space(.), 'All')]"),
    ):
        try:
            if await loc.count():
                await loc.first.click()
                await page.wait_for_timeout(1200)
                return
        except Exception:
            continue

async def _set_page_size_100(page) -> None:
    try:
        sel = page.locator("select").first
        if await sel.count():
            await sel.select_option("100")
            await page.wait_for_timeout(1200)
    except Exception:
        pass

async def _showing(page) -> tuple[int, int]:
    """Return (last_shown, total) from 'Showing X to Y of N results'."""
    try:
        txt = await page.evaluate("() => document.body.innerText")
    except Exception:
        return (0, 0)
    m = re.search(r"showing\s+\d+\s+to\s+(\d+)\s+of\s+(\d+)", txt, re.I)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)

async def _next_page(page) -> bool:
    for loc in (
        page.get_by_role("button", name=re.compile(r"next", re.I)),
        page.locator("[aria-label='Next']"),
        page.locator("li.next a, a[rel='next']"),
    ):
        try:
            if await loc.count():
                el = loc.first
                if await el.is_enabled():
                    await el.click()
                    return True
        except Exception:
            continue
    return False

async def discover_all(page, base: str) -> list[dict]:
    await page.goto(f"{base.rstrip('/')}/timeledger/incidents",
                    wait_until="domcontentloaded")
    await page.wait_for_timeout(1500)
    await _click_all_tab(page)
    await _set_page_size_100(page)
    seen: dict[str, dict] = {}
    last_shown = -1
    for _ in range(50):  # hard safety cap on page count
        for r in await extract_list_rows(page):
            seen[r["incident_id"]] = r
        shown, total = await _showing(page)
        if total and shown >= total:
            break
        if shown == last_shown:  # no progress
            break
        last_shown = shown
        if not await _next_page(page):
            break
        await page.wait_for_timeout(1000)
    return [seen[k] for k in sorted(seen, key=int)]
```

- [ ] **Step 5: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_discovery.py -q`
Expected: `2 passed`.

- [ ] **Step 6: Add live discovery test (asserts count matches the All tab)**

`tests/test_discovery_live.py`:
```python
import pytest
from incident_scraper.portal.async_browser import AsyncBrowser
from incident_scraper.portal.tradedesk_login import tradedesk_login_once
from incident_scraper.creds import load_credentials
from incident_scraper.discovery import discover_all

@pytest.mark.live
async def test_discover_all_reaches_full_count():
    base, user, pw = load_credentials()
    br = await AsyncBrowser(headless=True, base=base).open()
    try:
        assert await tradedesk_login_once(br, user, pw)
        pg = await br.new_page()
        rows = await discover_all(pg, base)
        # recon on 2026-07-17 showed ~338 total; allow growth, require a real crawl
        assert len(rows) >= 300
        assert all(r["incident_id"].isdigit() for r in rows)
    finally:
        await br.close()
```

- [ ] **Step 7: Run the live discovery test**

Run: `$env:RUN_LIVE=1; venv\Scripts\python.exe -m pytest tests/test_discovery_live.py -q`
Expected: `1 passed`. If the count is short, inspect the live "All" tab / Next-page selectors and adjust `_click_all_tab` / `_next_page`, then re-run until the crawl reaches the full total.

- [ ] **Step 8: Commit**

```bash
git add incident_scraper/discovery.py tests/fixtures/incidents_list_fixture.html tests/test_discovery.py tests/test_discovery_live.py
git commit -m "feat: incident list discovery (All filter, size 100, pagination)"
```

---

### Task 7: `state.py` — change-detecting store + change log

**Files:**
- Create: `incident_scraper/state.py`
- Test: `tests/test_state.py`

**Interfaces:**
- Consumes: `normalize.content_hash`.
- Produces:
  - `IncidentStore(data_dir: Path)` with:
    - `load() -> None`
    - `classify(record: dict) -> str` — returns `"new" | "updated" | "unchanged"` (does not write).
    - `upsert(record: dict, run_date: str) -> str` — writes `data/incident_{id}.json`, updates state (`hash, portal_id, status, created_on, observed_closed_at, first_seen, last_seen, last_changed`), appends change-log rows on update, sets `observed_closed_at=run_date` on transition to `Closed`. Returns the classification.
    - `flush() -> None`
  - State file `state/scraped_incidents.json` (+ `.journal`); change log `state/change_log.jsonl`.

- [ ] **Step 1: Write the failing test**

`tests/test_state.py`:
```python
import json
from pathlib import Path
from incident_scraper.state import IncidentStore

def rec(**kw):
    base = {"incident_id": "837", "status": "Review", "created_date": "2026-06-24",
            "portal_id": "10002", "category": "Policy Breach", "severity": "Minor"}
    base.update(kw)
    return base

def test_new_then_unchanged(tmp_path):
    s = IncidentStore(tmp_path); s.load()
    assert s.classify(rec()) == "new"
    assert s.upsert(rec(), "2026-07-17") == "new"
    s2 = IncidentStore(tmp_path); s2.load()
    assert s2.classify(rec()) == "unchanged"
    assert s2.upsert(rec(), "2026-07-18") == "unchanged"

def test_update_writes_changelog(tmp_path):
    s = IncidentStore(tmp_path); s.load()
    s.upsert(rec(status="Review"), "2026-07-17")
    assert s.upsert(rec(status="Closed"), "2026-07-18") == "updated"
    log = (tmp_path / "state" / "change_log.jsonl").read_text(encoding="utf-8").strip().splitlines()
    entry = json.loads(log[-1])
    assert entry["incident_id"] == "837"
    assert entry["field"] == "status"
    assert entry["old"] == "Review" and entry["new"] == "Closed"

def test_observed_closed_at_set_on_close(tmp_path):
    s = IncidentStore(tmp_path); s.load()
    s.upsert(rec(status="Review"), "2026-07-17")
    s.upsert(rec(status="Closed"), "2026-07-20")
    s.flush()
    state = json.loads((tmp_path / "state" / "scraped_incidents.json").read_text(encoding="utf-8"))
    assert state["837"]["observed_closed_at"] == "2026-07-20"

def test_record_file_written(tmp_path):
    s = IncidentStore(tmp_path); s.load()
    s.upsert(rec(), "2026-07-17")
    saved = json.loads((tmp_path / "data" / "incident_837.json").read_text(encoding="utf-8"))
    assert saved["incident_id"] == "837"
    assert "content_hash" in saved
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_state.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/state.py`:
```python
"""Change-detecting incident store. Per-incident JSON records under data/, a
compact hash-indexed state file under state/ (journaled for crash safety), and an
append-only change log capturing field-level diffs across runs."""
from __future__ import annotations
import json
from pathlib import Path
from .normalize import content_hash

_TRACKED = ("hash", "portal_id", "status", "created_on", "observed_closed_at",
            "first_seen", "last_seen", "last_changed")

class IncidentStore:
    def __init__(self, data_dir: Path):
        self.root = Path(data_dir)
        self.data_dir = self.root / "data"
        self.state_dir = self.root / "state"
        self.state_file = self.state_dir / "scraped_incidents.json"
        self.journal = self.state_file.with_name(self.state_file.name + ".journal")
        self.change_log = self.state_dir / "change_log.jsonl"
        self.state: dict[str, dict] = {}

    def load(self) -> None:
        try:
            if self.state_file.exists():
                self.state = json.loads(self.state_file.read_text(encoding="utf-8"))
        except Exception:
            self.state = {}
        try:
            if self.journal.exists():
                for ln in self.journal.read_text(encoding="utf-8").splitlines():
                    if ln.strip():
                        row = json.loads(ln)
                        self.state[row["incident_id"]] = row["meta"]
        except Exception:
            pass

    def classify(self, record: dict) -> str:
        iid = str(record["incident_id"])
        h = content_hash(record)
        prev = self.state.get(iid)
        if prev is None:
            return "new"
        return "unchanged" if prev.get("hash") == h else "updated"

    def _diff_fields(self, iid: str, record: dict) -> None:
        old_path = self.data_dir / f"incident_{iid}.json"
        try:
            old = json.loads(old_path.read_text(encoding="utf-8"))
        except Exception:
            return
        skip = {"scraped_at", "content_hash", "first_seen", "last_seen",
                "last_changed", "observed_closed_at", "sentiment"}
        run_date = record.get("_run_date", "")
        lines = []
        for k, new_v in record.items():
            if k in skip or k.startswith("_"):
                continue
            old_v = old.get(k)
            if old_v != new_v:
                lines.append(json.dumps({"incident_id": iid, "field": k,
                    "old": old_v, "new": new_v, "detected_at": run_date},
                    ensure_ascii=False))
        if lines:
            self.state_dir.mkdir(parents=True, exist_ok=True)
            with self.change_log.open("a", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")

    def upsert(self, record: dict, run_date: str) -> str:
        iid = str(record["incident_id"])
        classification = self.classify(record)
        record = dict(record)
        record["_run_date"] = run_date
        if classification == "updated":
            self._diff_fields(iid, record)

        prev = self.state.get(iid, {})
        observed_closed = prev.get("observed_closed_at")
        if (record.get("status") or "").lower() == "closed" and not observed_closed:
            observed_closed = run_date

        meta = {
            "hash": content_hash(record),
            "portal_id": record.get("portal_id"),
            "status": record.get("status"),
            "created_on": record.get("created_date"),
            "observed_closed_at": observed_closed,
            "first_seen": prev.get("first_seen", run_date),
            "last_seen": run_date,
            "last_changed": run_date if classification != "unchanged"
                            else prev.get("last_changed", run_date),
        }

        # persist the full record (with computed fields, minus internal keys)
        out = {k: v for k, v in record.items() if not k.startswith("_")}
        out["content_hash"] = meta["hash"]
        out["observed_closed_at"] = observed_closed
        out["first_seen"] = meta["first_seen"]
        out["last_seen"] = meta["last_seen"]
        out["scraped_at"] = run_date
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / f"incident_{iid}.json").write_text(
            json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

        self.state[iid] = meta
        self.state_dir.mkdir(parents=True, exist_ok=True)
        with self.journal.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"incident_id": iid, "meta": meta}) + "\n")
        return classification

    def flush(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(
            json.dumps(self.state, indent=2, ensure_ascii=False, sort_keys=True),
            encoding="utf-8")
        self.journal.write_text("", encoding="utf-8")
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_state.py -q`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/state.py tests/test_state.py
git commit -m "feat: change-detecting incident store with journaled state + change log"
```

---

### Task 8: `run.py` — CLI orchestration (full / incremental)

**Files:**
- Create: `incident_scraper/run.py`
- Test: `tests/test_run.py`
- Test: `tests/test_run_live.py`

**Interfaces:**
- Consumes: `creds.load_credentials`, `AsyncBrowser`, `tradedesk_login_once`, `discovery.discover_all`, `parser.extract_incident_fields`, `models.build_incident`, `state.IncidentStore`.
- Produces:
  - `async def scrape(output_dir, run_date, *, workers=4, browser_factory=None, portal_ops=None, creds_loader=None) -> dict` — returns summary `{"discovered": int, "new": int, "updated": int, "unchanged": int, "failed": int}`. `portal_ops`/`browser_factory`/`creds_loader` are injectable for offline unit testing.
  - `def main(argv=None) -> int` — CLI: `--output DIR`, `--workers N`, `--run-date YYYY-MM-DD`.

- [ ] **Step 1: Write the failing test (fully offline via injection)**

`tests/test_run.py`:
```python
import json
from pathlib import Path
import pytest
from incident_scraper.run import scrape

class FakeOps:
    """Stands in for the live browser+portal: yields list rows + per-id raw detail."""
    def __init__(self, rows, details):
        self.rows = rows; self.details = details
    async def discover(self):
        return self.rows
    async def detail(self, iid):
        return self.details[iid]

async def test_scrape_counts_new(tmp_path):
    rows = [{"incident_id": "1", "created_on": "07/01/2026", "severity": "Minor"},
            {"incident_id": "2", "created_on": "07/02/2026", "severity": "Major"}]
    details = {"1": {"fields": {}, "dropdowns": {"Incident Status": "Closed"},
                     "textareas": {}, "faults": [], "title": "t1"},
               "2": {"fields": {}, "dropdowns": {"Incident Status": "New"},
                     "textareas": {}, "faults": [], "title": "t2"}}
    ops = FakeOps(rows, details)
    summary = await scrape(tmp_path, "2026-07-17", portal_ops=ops)
    assert summary == {"discovered": 2, "new": 2, "updated": 0,
                       "unchanged": 0, "failed": 0}
    assert (tmp_path / "data" / "incident_1.json").exists()

async def test_scrape_detects_update_second_run(tmp_path):
    rows = [{"incident_id": "1", "created_on": "07/01/2026"}]
    d_new = {"1": {"fields": {}, "dropdowns": {"Incident Status": "Review"},
                   "textareas": {}, "faults": [], "title": "t"}}
    await scrape(tmp_path, "2026-07-17", portal_ops=FakeOps(rows, d_new))
    d_closed = {"1": {"fields": {}, "dropdowns": {"Incident Status": "Closed"},
                      "textareas": {}, "faults": [], "title": "t"}}
    summary = await scrape(tmp_path, "2026-07-18", portal_ops=FakeOps(rows, d_closed))
    assert summary["updated"] == 1
    state = json.loads((tmp_path / "state" / "scraped_incidents.json").read_text("utf-8"))
    assert state["1"]["observed_closed_at"] == "2026-07-18"
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_run.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/run.py`:
```python
"""CLI orchestration: discover all incidents, scrape each detail concurrently,
upsert with change detection. Live browser wiring is injectable (portal_ops) so
the orchestration is unit-testable offline."""
from __future__ import annotations
import argparse
import asyncio
from datetime import date
from pathlib import Path

from .creds import load_credentials
from .models import build_incident
from .state import IncidentStore


class _LiveOps:
    """Real browser-backed discovery + detail extraction."""
    def __init__(self, base, user, pw, workers):
        self.base, self.user, self.pw, self.workers = base, user, pw, workers
        self._br = None

    async def _ensure(self):
        if self._br is None:
            from .portal.async_browser import AsyncBrowser
            from .portal.tradedesk_login import tradedesk_login_once
            self._br = await AsyncBrowser(headless=True, base=self.base).open()
            if not await tradedesk_login_once(self._br, self.user, self.pw):
                raise RuntimeError("login failed")

    async def discover(self):
        from .discovery import discover_all
        await self._ensure()
        pg = await self._br.new_page()
        try:
            return await discover_all(pg, self.base)
        finally:
            await pg.close()

    async def detail(self, iid):
        from .parser import extract_incident_fields
        await self._ensure()
        pg = await self._br.new_page()
        try:
            await pg.goto(f"{self.base}/timeledger/incidents/{iid}",
                          wait_until="domcontentloaded")
            await pg.wait_for_timeout(3000)
            return await extract_incident_fields(pg)
        finally:
            await pg.close()

    async def close(self):
        if self._br:
            await self._br.close()


async def scrape(output_dir, run_date, *, workers=4, browser_factory=None,
                 portal_ops=None, creds_loader=None) -> dict:
    creds_loader = creds_loader or load_credentials
    ops = portal_ops
    own = False
    if ops is None:
        base, user, pw = creds_loader()
        ops = _LiveOps(base, user, pw, workers)
        own = True

    store = IncidentStore(Path(output_dir)); store.load()
    summary = {"discovered": 0, "new": 0, "updated": 0, "unchanged": 0, "failed": 0}
    try:
        rows = await ops.discover()
        summary["discovered"] = len(rows)
        row_by_id = {r["incident_id"]: r for r in rows}
        sem = asyncio.Semaphore(max(1, workers))
        results: list[tuple[str, dict | None]] = []

        async def work(iid):
            async with sem:
                try:
                    raw = await ops.detail(iid)
                    return iid, build_incident(raw, row_by_id.get(iid))
                except Exception:
                    return iid, None

        for coro in asyncio.as_completed([work(r["incident_id"]) for r in rows]):
            iid, rec = await coro
            if rec is None:
                summary["failed"] += 1
                continue
            summary[store.upsert(rec, run_date)] += 1
        store.flush()
    finally:
        if own:
            await ops.close()
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Contoso Incident Report Scraper (core)")
    ap.add_argument("--output", default="output", help="output directory")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--run-date", default=date.today().isoformat())
    args = ap.parse_args(argv)
    summary = asyncio.run(scrape(args.output, args.run_date, workers=args.workers))
    print(f"Discovered {summary['discovered']} | new {summary['new']} | "
          f"updated {summary['updated']} | unchanged {summary['unchanged']} | "
          f"failed {summary['failed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_run.py -q`
Expected: `2 passed`.

- [ ] **Step 5: Add a live end-to-end smoke test**

`tests/test_run_live.py`:
```python
import pytest
from incident_scraper.run import scrape

@pytest.mark.live
async def test_full_scrape_smoke(tmp_path):
    summary = await scrape(tmp_path, "2026-07-17", workers=4)
    assert summary["discovered"] >= 300
    assert summary["failed"] < summary["discovered"] * 0.1  # <10% failures
    assert (tmp_path / "state" / "scraped_incidents.json").exists()
```

- [ ] **Step 6: Run the live end-to-end smoke (first full scrape)**

Run: `$env:RUN_LIVE=1; venv\Scripts\python.exe -m pytest tests/test_run_live.py -q -s`
Expected: `1 passed` (this performs a real full scrape of all incidents; may take several minutes).

- [ ] **Step 7: Run the full offline suite**

Run: `venv\Scripts\python.exe -m pytest -q`
Expected: all offline tests pass; live tests skipped.

- [ ] **Step 8: Commit**

```bash
git add incident_scraper/run.py tests/test_run.py tests/test_run_live.py
git commit -m "feat: CLI orchestration with change detection (offline + live tested)"
```

---

## Self-Review (completed during planning)

**Spec coverage (Plan 1 scope):**
- Login reuse → Task 4. Credentials (keyring, no re-entry) → Task 4.
- Discovery (All filter, size 100, pagination, full description from title attr) → Task 6.
- SPA detail extraction via `page.evaluate` → Task 5.
- Data model / field inventory (§5.1) → Task 3 (`build_incident`), Task 5 (extraction).
- Change detection + change log + observed_closed_at (§6.4, §7) → Task 7.
- Concurrent engine (worker tabs, per-incident failure isolation) → Task 8 (`scrape` with semaphore + as_completed).
- Placeholder normalization, date ISO conversion, content hash → Task 2.
- Live verification of live-dependent selectors → Tasks 5/6/8 live tests.
- Out of scope for Plan 1 (deferred): sentiment, scoring, aggregation, Excel/HTML reports (Plan 2); GUI, settings dialog, icon, packaging (Plan 3). `_run_date` internal key is stripped before persistence (Task 7 `upsert`).

**Placeholder scan:** No TBD/TODO; every code step has complete code; live-selector uncertainty is handled by concrete defaults + asserting live tests, not vague instructions.

**Type consistency:** `extract_incident_fields`→`build_incident`→`IncidentStore.upsert`→`scrape` shapes match across Tasks 5/3/7/8. `discover_all` row shape matches `build_incident`'s `list_row` keys (`incident_id, created_on, severity, client, category, portal_id, assigned_to, created_by, description`).

---

## Next plans (written after Plan 1 is green)
- **Plan 2 — Analysis & Reporting:** `analysis/sentiment.py` (VADER), `analysis/scoring.py` (leaderboards + effort composite), `analysis/aggregate.py` (weekly/monthly/yearly, pre-tracking exclusion), `report/excel_writer.py` (openpyxl), `report/html_dashboard.py` (inline SVG), `report/pseudonymize.py`.
- **Plan 3 — GUI & Packaging:** `settings.py` + settings dialog, `theme.py` (copied) + assets + distinct incident icon, `gui.py`/`app.py` (PySide6), PyInstaller spec + build bat, versioning.
