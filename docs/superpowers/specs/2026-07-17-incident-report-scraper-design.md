# Contoso Incident Report Scraper — Design Spec

- **Date:** 2026-07-17
- **Status:** Approved for planning (pending user review of this doc)
- **Owner:** Abdul Khatri
- **Version target:** v1.0.0 (new product line)

---

## 1. Overview & Goals

A standalone, Contoso-branded desktop tool that logs into the TradeDesk support
portal, scrapes **all incident reports** from `/timeledger/incidents`, maintains a
**living data store** (incremental, change-detecting), and produces two shareable
deliverables:

1. **`incidents.xlsx`** — the living data doc: raw incidents + normalized fault
   details + trends + Weekly/Monthly/Yearly breakdowns + sentiment + change log.
2. **`report.html`** — a self-contained, offline, brand-styled dashboard for easy
   sharing (KPI tiles, charts, leaderboards, period toggle).

The report surfaces: **trends & patterns**, **who opens incidents**, **most common
categories/severities**, **most-common people** (creators and those marked at
fault), **offline sentiment analysis**, and **leaderboards** identifying both
"troublemakers" (frequently at fault) and **positive contributors** (genuine
effort). First run scrapes everything; subsequent runs are incremental and append
new records/updates to the living store and trends.

### Success criteria
- One click → up-to-date `incidents.xlsx` + `report.html` reflecting the portal.
- Re-running never loses history; genuine field changes on existing incidents are
  detected and logged; unchanged incidents are skipped from writes.
- No credentials/secrets ever written to any output, log, or spec.
- All analysis runs fully offline (no incident text leaves the machine).

---

## 2. Key Decisions (from guided Q&A)

| Decision | Choice |
|---|---|
| Deliverable | Excel living doc **+** HTML dashboard |
| Analysis engine | **Offline** rule-based / VADER lexicon (no LLM, no network) |
| Client (customer) names | **Included as-is**, outputs stamped *Internal Only*; pseudonymize toggle available (default off) |
| Deployment | **Standalone** branded tool in `Incident Report Scraper/` (own exe) |
| Time basis | **Created + resolution** dates (resolution = forward-looking, see §7) |
| Leaderboards | All four: creators, troublemakers, resolvers, discoverers/categories |
| Effort signals | All four: resolution quality+sentiment, turnaround, volume resolved, low recurrence |
| Incremental scope | **Re-check everything** each run (max accuracy) |
| Close date | Forward-looking `observed_closed_at`; pre-tracking closed incidents excluded from turnaround |
| App icon | **Distinct** incident-themed Contoso icon |
| Output location | Default = tool folder `output/`; **configurable in Settings** (folder picker) |

---

## 3. Recon Findings (live portal facts — verified 2026-07-17)

Authenticated read-only recon confirmed:

- **Auth:** `POST`-less rendered login at `{base}/login`; username + password
  textboxes + "Sign in" button; no 2FA/SSO. Existing `tradedesk_login_once` flow
  works verbatim. Base URL `https://portal.contoso.example`. Post-login lands on
  `/dashboard/dynamic`.
- **Stack:** Angular SPA (`app-searchable-dropdown`, `_ngcontent-*`). **Field
  values live in DOM properties, not text nodes** — plain fields are `disabled`
  `<input>` (value = property), dropdowns expose value in
  `span.floating-dropdown-value`, free-text in `<textarea>`. → **Detail extraction
  must use Playwright DOM evaluation, not BeautifulSoup on `page.content()`**
  (this is the key divergence from the ticket parser).
- **List page** `/timeledger/incidents`: default view is a **filtered subset**
  ("Showing 1 to 9 of 9"). Status tabs: **`All 338`**, `New 9`, `In Progress 0`,
  `Investigating 0`, `Closed 320`, `Review 9`. Must click **All** to get everything.
- **List table** columns: `ID, Description, Portal ID, Client, Created By,
  Created On, Severity, Category, Assigned To, Actions`.
  - ID cell = `<button class="text-blue-600…">843</button>` (JS nav; no href).
    Direct URL `{base}/timeledger/incidents/{id}` works for navigation.
  - **Full description is in each row's `<td title="…">` attribute** (displayed
    truncated) → complete descriptions obtainable at list level.
  - Page-size `<select>`: 5/10/20/50/100. Simple pagination (max ~9 pages).
- **No close/resolved/updated DATE anywhere** — list and detail expose only
  **Created On/Date**. "Updated By" is a person, with no date. (See §7.)
- **Detail fields** (incident 837): Portal ID, Client Name, Incident Status,
  Assigned To, Severity, Category, Discovered By, Created Date, Created By,
  Updated By, Description, Initial Review Results, Resolution / Immediate Actions,
  and an **Incident Details** table (0-N rows): Individual, Marked By, Fault,
  Reason, Comment.

Recon fixtures saved (`incident_837.html`, `incidents_list.html`) will be copied
into `tests/fixtures/` as parser test fixtures.

---

## 4. Architecture & Module Layout

Standalone PySide6 app. Vendor-copy proven modules from the KB scraper
(`…/Knowledge Base/scraper/`) so the tool is self-contained and independently
packageable.

```
Incident Report Scraper/
├─ app.py                     # entry + branded splash → MainWindow
├─ gui.py                     # main window: header (logo+version pill+⚙), controls, log, results
├─ theme.py                   # COPIED: palette #51639e etc., QSS, asset_path()
├─ assets/                    # COPIED logo PNGs + NEW distinct incident icon (.ico)
├─ portal/
│   ├─ async_browser.py       # COPIED: Chromium(channel=chrome), shared ctx, ignore_https_errors
│   ├─ tradedesk_login.py      # COPIED: tradedesk_login_once() (verified working)
│   └─ incident_portal.py     # NEW: open_incident(id), list navigation helpers, is_login/is_not_found
├─ discovery.py               # NEW: click All → size 100 → paginate → collect list rows
├─ parser.py                  # NEW: detail extraction via page.evaluate() label→value map
├─ engine.py                  # NEW: asyncio queue + N worker tabs + supervisor + throttle (adapted)
├─ state.py                   # NEW: hash-based dedup, journaled, change log
├─ settings.py                # NEW: creds bootstrap (keyring), config (output dir, weights, flags)
├─ analysis/
│   ├─ sentiment.py           # VADER wrapper (offline)
│   ├─ scoring.py             # leaderboards, effort score, troublemaker score
│   └─ aggregate.py           # weekly / monthly / yearly rollups
├─ report/
│   ├─ excel_writer.py        # openpyxl workbook
│   ├─ html_dashboard.py      # self-contained HTML + inline SVG charts
│   └─ pseudonymize.py        # client-name redaction (toggle)
├─ requirements.txt
├─ ContosoIncidentReportScraper-v1.0.0.spec + build_incident_exe_v100.bat
├─ tests/                     # pytest + fixtures
└─ output/                    # (default) incidents.xlsx, report.html, data/, state/
```

**Reuse strategy:** copy (vendor) rather than import — keeps a clean packageable
exe with no cross-repo path coupling. Copied files carry a header noting origin.

---

## 5. Data Model

### 5.1 Incident record (per-incident JSON in `output/data/incident_{id}.json`)
```jsonc
{
  "incident_id": "837",
  "portal_id": "10002",
  "title": "TKT 3531 - Fabrikam Inc. - Date inconsistency…",
  "client_name": "Northwind",
  "status": "Closed",
  "assigned_to": null,
  "severity": "Minor",
  "category": "Policy Breach",
  "discovered_by": "CSQA",
  "created_date": "2026-06-24",
  "created_by": "Abdul Khatri",
  "updated_by": "Sam Rivera",
  "description": "…",
  "initial_review_results": "…",
  "resolution_immediate_actions": "…",
  "fault_details": [
    {"individual": null, "marked_by": "Jordan Lee",
     "fault": null, "reason": "Negligence", "comment": ""}
  ],
  "sentiment": {"description": 0.0, "initial_review": 0.0,
                "resolution": 0.34, "overall": 0.12, "label": "neutral"},
  "content_hash": "sha256:…",
  "first_seen": "2026-07-17", "last_seen": "2026-07-17",
  "observed_closed_at": null, "scraped_at": "2026-07-17T12:00:00"
}
```
Every field degrades gracefully to `null`/`""` when absent (many incidents are
partially filled — capture whatever exists).

### 5.2 State file `output/state/scraped_incidents.json` (+ `.journal`)
```jsonc
{ "837": { "hash": "sha256:…", "portal_id": "10002", "status": "Closed",
           "created_on": "2026-06-24", "observed_closed_at": "2026-07-15",
           "first_seen": "2026-07-17", "last_seen": "2026-07-18",
           "last_changed": "2026-07-18" } }
```
Crash-safe: append-to-journal + periodic compaction (pattern reused from
`scrape_state.py`), extended from ID-set to `{id: metadata}` for change detection.

### 5.3 Change log `output/state/change_log.jsonl` (append-only)
```jsonc
{"incident_id":"837","field":"resolution_immediate_actions",
 "old":"…","new":"…","detected_at":"2026-07-18T09:00:00"}
```
Surfaced in the Excel "Change Log" sheet and HTML "Recent changes" panel.

---

## 6. Scraping Pipeline

### 6.1 Discovery (`discovery.py`)
1. Navigate to `{base}/timeledger/incidents`.
2. Click the **All** status tab (locator by visible text "All"); capture the count.
3. Set page-size `<select>` to **100**.
4. Loop pages: read every `<tbody> <tr>` → `{id (button text), description (td
   title attr), portal_id, client, created_by, created_on, severity, category,
   assigned_to}`; click **Next** until "Showing X to N of N".
5. Also record per-status membership by visiting each status tab (cheap
   cross-check for the status field / distribution).
Output: ordered master list of incident IDs + list-level fields.

### 6.2 Detail extraction (`parser.py`)
For each ID (concurrent worker tabs), `open_incident(id)` → wait for SPA render
(wait for a known stable selector) → single `page.evaluate()` that walks the form
and builds a **label→value map**:
- `input.floating-input-field` → read `.value` property, keyed by its
  `.floating-input-label` text (Portal ID, Created Date, Created By…).
- `app-searchable-dropdown` → `.floating-dropdown-value` text, keyed by
  `.floating-dropdown-label` (Incident Status, Severity, Category, Discovered By,
  Client Name, Assigned To).
- `<textarea>` → `.value`, keyed by preceding `<label>` (Description, Initial
  Review Results, Resolution / Immediate Actions).
- Title from page `<title>`/heading.
- **Incident Details table**: iterate rows; per row read the dropdown-value spans
  (Individual, Marked By, Fault, Reason) + comment input value.
Dates normalized `MM/DD/YYYY` → ISO `YYYY-MM-DD`. Handle `is_login_page`
(re-login) and `is_not_found` (skip, log).

### 6.3 Engine (`engine.py`)
Adapted from `ticket_engine_async`: asyncio queue of IDs, 1–N worker tabs on one
shared logged-in context, `BrowserSupervisor` (single login), `AdaptiveGate`
circuit-breaker, auto-recovery, batched state writes, pause/stop control.

### 6.4 Change detection
Content hash = SHA-256 over the normalized, ordered field set (excluding volatile
metadata like `scraped_at`). Per run (re-check-everything mode):
- ID not in state → **new**: scrape, write record, add state.
- ID in state, hash differs → **updated**: overwrite record, diff fields → append
  Change Log entries, bump `last_changed`.
- Hash same → **unchanged**: skip write, bump `last_seen`.
- On status→Closed transition, set `observed_closed_at = today` (once).

---

## 7. Time Handling & the Close-Date Constraint

The portal exposes **only Created On**. Therefore:
- **Opened over time** (Weekly/Monthly/Yearly counts, trend spikes) — accurate,
  from Created On.
- **Closed over time & turnaround** — no historical close date exists. We record
  a **forward-looking `observed_closed_at`** (the run-date an incident is first
  seen Closed). Turnaround `= observed_closed_at − created_date` is computed only
  for incidents that close **after** tracking begins. Incidents already Closed at
  first run are labeled **"pre-tracking (close date unknown)"** and **excluded
  from turnaround averages** (never faked). Coverage improves every run.
- *Optional build-time check:* probe the detail page's "Show TL Summary"/Actions
  for any hidden timestamp history; if real close dates are found, prefer them.
  (Non-blocking; forward-looking is the committed default.)

Aggregation buckets: ISO week (Mon-Sun), calendar month, calendar year, each with
opened count, closed count (where known), top categories/severities, avg
sentiment, and avg turnaround (tracked subset only, labeled).

---

## 8. Analysis & Scoring (`analysis/`)

### 8.1 Sentiment (`sentiment.py`)
VADER (`vaderSentiment`, pure-python, offline, deterministic). Compound score
per text field (Description, Initial Review, Resolution, each Comment); per-incident
`overall` = weighted mean (Resolution weighted highest as the action signal);
label pos ≥ 0.05 / neg ≤ −0.05 / else neutral.

### 8.2 Leaderboards (`scoring.py`)
- **Creators** — count by `created_by`.
- **Troublemakers** — count by fault `individual`, weighted by `reason`
  (Negligence > others; weights configurable), with fault/reason breakdown.
- **Resolvers** — count by `assigned_to` / `updated_by` on Closed incidents.
- **Discoverers & categories** — `discovered_by` mix; Category & Severity mix.

### 8.3 Effort score (positive contributors) — transparent weighted composite
Per person (as resolver), normalized 0-100, **each component shown**:
- **Resolution quality** — normalized(length) × VADER-positivity of their
  resolution texts (dismissive/empty → low).
- **Turnaround** — inverse of avg tracked turnaround (only where known).
- **Volume resolved** — count of incidents closed/handled.
- **Low recurrence** — downward trend in their fault-marks over time.
Default weights `{quality:0.35, turnaround:0.2, volume:0.2, recurrence:0.25}`,
editable in Settings. Components with no data are dropped and weights renormalized.

---

## 9. Outputs (`report/`)

### 9.1 `incidents.xlsx` (openpyxl) — sheets
1. **Cover** — title, logo, run timestamp, version, KPI tiles (total, by status,
   new/updated this run), *Internal Only* banner.
2. **Raw Incidents** — one row per incident, all scalar fields, autofilter, frozen
   header, brand styling, conditional formatting on Severity/Status/sentiment.
3. **Fault Details** — normalized, one row per fault mark (incident_id + the 5 cols).
4. **People** — creators / troublemakers / resolvers tables + effort score with
   component columns; bar charts.
5. **Trends** — Category, Severity, Status, Discovered-By distributions + charts.
6. **Weekly / Monthly / Yearly** — one sheet each: opened, closed(known), avg
   turnaround(labeled), top categories, avg sentiment; line/bar charts.
7. **Sentiment** — per-incident scores + per-person aggregates.
8. **Change Log** — detected field changes across runs.

### 9.2 `report.html` — self-contained dashboard
Single file, inline CSS + **inline SVG charts generated in Python** (no CDN, no
external JS/fonts — fully offline, opens anywhere). Brand palette. Sections: KPI
tiles → opened/closed trend → category & severity breakdown → leaderboards
(troublemakers / positive contributors) → sentiment overview → Weekly/Monthly/
Yearly toggle → recent changes. Print-friendly (→ PDF via browser). *Internal
Only* footer.

### 9.3 Privacy (`pseudonymize.py`)
Toggle (default off). When on, replaces `client_name` with stable codes
(`Client-###`) in generated outputs and writes a **local-only** lookup key
(`output/state/client_key.json`, git-ignored) so real names are recoverable
locally but a shared copy is clean. Employee names (internal staff) are retained
as the report's purpose requires accountability.

---

## 10. Credentials, Config, GUI

### 10.1 Credentials
Reuse the existing keyring entry: service `ContosoKBScraper-TicketPortal`, keyed
by username. On first run, bootstrap `portal_url` + `username` from the KB
scraper's `ticket_settings.json`; load password from keyring at run time only,
drop from memory after. Settings dialog (adapted from `settings_dialog.py`) allows
re-entry / override. **Password never written to disk or logs.**

### 10.2 Config `output/state/incident_settings.json`
`{ portal_url, username, output_dir, workers, pseudonymize, effort_weights,
reason_weights }`. (No secrets.)

### 10.3 GUI (PySide6, reuse `theme.py`)
Header: logo + "Contoso Incident Report Scraper" + **version pill** + ⚙ Settings.
Body: credential status row ("Using saved portal credentials ✓"); **mode** (Full
scan / Incremental — default Incremental once state exists); worker count;
pseudonymize toggle; Start / Pause / Stop; progress bar; live resource monitor;
results table (id · status · new/updated/unchanged); buffered log. On completion:
**Open Excel** / **Open HTML** buttons. Engine runs in a `QThread` bridging
callbacks → Qt signals (pattern reused from `async_runner.py`).

---

## 11. Branding, Versioning, Packaging

- Reuse Contoso palette/logo; generate a **distinct incident icon** (same brand,
  alert/clipboard motif) via a `_make_incident_icon.py` (mirrors
  `_make_scraper_icon.py`).
- Version single source of truth: `APP_VERSION = "1.0.0"` with changelog docstring.
- PyInstaller one-folder: `ContosoIncidentReportScraper-v1.0.0.spec` +
  `build_incident_exe_v100.bat` → `dist/ContosoIncidentReportScraper-v1.0.0/`.
  `collect_all` playwright+PySide6; `datas += [("assets","assets")]`; hidden
  imports `keyring.backends.Windows,psutil,openpyxl,vaderSentiment`;
  `console=False`; distinct icon. Uses system Chrome (`channel="chrome"`).
- New git repo initialized in the tool folder; this spec committed.

---

## 12. Error Handling & Resilience
- Per-field extraction wrapped — missing fields are normal, never fatal.
- Per-incident failures logged and skipped; run continues; failure count in report.
- Session expiry → supervisor re-login in place.
- Circuit-breaker/throttle backs off on repeated errors.
- Journaled state → safe resume after crash/stop.
- Discovery guards: verify "All" count matches rows collected; warn on mismatch.

## 13. Testing
- **Parser** against saved `incident_837.html` fixture (+ a sparse-fields fixture).
- **State/dedup + change detection** (new/updated/unchanged, journal replay).
- **Scoring** math (leaderboards, effort composite, weight renormalization).
- **Sentiment** determinism (fixed input → fixed score).
- **Aggregation** (week/month/year bucketing, pre-tracking exclusion).
- **Report** smoke tests (xlsx opens, HTML self-contained/no external refs).
- Discovery tested against a saved multi-page list fixture (mock pagination).

## 14. Security / PII Compliance
- Fully offline analysis; no incident text leaves the machine (VADER local).
- Org policy (no customer PII externally): outputs stamped *Internal Only*;
  pseudonymization available for any shared copy; client-key file git-ignored.
- Secrets (password) only in OS keyring; never in outputs, logs, config, or spec.
- `.gitignore` excludes `output/`, `state/`, `client_key.json`, venv, caches.

## 15. Dependencies (`requirements.txt`)
`playwright>=1.40`, `PySide6>=6.6`, `keyring>=24`, `psutil>=5.9`,
`openpyxl>=3.1`, `vaderSentiment>=3.3`, `pytest>=7.4`. Requires system Chrome
(existing) or `playwright install chromium`. (Extraction is Playwright DOM
evaluation — no BeautifulSoup/lxml needed.)

## 16. Risks / Open Items
- Turnaround coverage is thin until forward-tracking accumulates (accepted).
- SPA DOM/class names (`_ngcontent-*`) can change on portal upgrades → extraction
  keyed by stable labels/roles, not generated hashes, to stay resilient.
- "Assigned To" was blank on the sample; resolver leaderboard leans on
  Updated By where Assigned To is empty.

## 17. Future Enhancements (not in v1.0.0 — YAGNI)
- LLM-based narrative summaries (via on-prem gateway) as an optional engine.
- Scheduled/headless mode (Task Scheduler) and email delivery.
- Historical close dates if a timestamp history source is found.
