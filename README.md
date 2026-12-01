# Incident Report Scraper

A Windows desktop tool that scrapes every incident report from a web support portal into a living, change-tracked data store, then turns it into a shareable Excel workbook and a self-contained offline HTML dashboard.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-async-2EAD33?logo=playwright&logoColor=white)
![PySide6](https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white)
![openpyxl](https://img.shields.io/badge/openpyxl-Excel-217346)
![VADER](https://img.shields.io/badge/sentiment-VADER%20(offline)-8A2BE2)
![Tests](https://img.shields.io/badge/tests-204%20passing-brightgreen)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-D97757?logo=anthropic&logoColor=white)

<!-- showcase:banner:start -->
> 🧭 Part of **Abdul Raqeeb Khatri's portfolio**: [📂 Hub](https://github.com/Ark310/portfolio) · [🌐 Site](https://portfolio.khatris.ca) · [💼 Experience](https://github.com/Ark310/experience)
<!-- showcase:banner:end -->

> 🧩 Now also part of [reporting-tools-suite](https://github.com/Ark310/reporting-tools-suite), the unified desktop app.

## Overview

The support team logs quality incidents (policy breaches, QA issues, missed follow-ups) in an internal
Angular support portal. The portal can list them, but it cannot answer the questions a team lead
actually asks: *Which categories keep coming back? Who opens most incidents? Who gets marked at fault,
and who consistently resolves things well? How big is the open backlog and how old is it?*

Incident Report Scraper answers those questions in one click. It logs into the portal, discovers
every incident (about 340 at the time of writing), scrapes each detail page concurrently, and keeps
an incremental store that detects genuine field changes between runs. From that store it builds:

1. **`incidents.xlsx`** — the living data document: raw incidents, normalized fault details, narrative
   fields, trends, weekly/monthly/yearly breakdowns, backlog, sentiment, change log and a methodology sheet.
2. **`report.html`** — a single self-contained, offline, brand-styled dashboard (KPI tiles, inline SVG
   charts, leaderboards, backlog, per-incident drill-down) that can be emailed or dropped on a share.

All analysis runs **fully offline**: no incident text ever leaves the machine.

<!-- showcase:why-impact:start -->
## 💡 Why I Built It

The portal listed quality incidents but couldn't answer what a team lead actually asks: which categories keep coming back, who is marked at fault, and how big and old the open backlog is.

## 📈 Impact

- One click turns about 340 incidents into trends, leaderboards, backlog age and sentiment.
- An incremental store detects genuine field changes between runs, giving the team a living record instead of snapshots.
- All analysis runs fully offline, so no incident text leaves the machine, and a self-contained HTML report can be emailed as-is.

`~340 incidents` · `204 tests` · `12 days to v1.1`
<!-- showcase:why-impact:end -->

## Features

- **Full discovery** — switches the list to the *All* tab, sets page size to 100 and pages through, deduping rows
- **SPA-aware parsing** — field values in the Angular app live in DOM *properties*, not text nodes, so details are extracted with Playwright `page.evaluate()` rather than HTML parsing
- **Concurrent scraping** — N worker tabs share one authenticated browser context; a viability check stops a half-rendered page from overwriting a good record
- **Change-detecting store** — content-hashed per-incident JSON, crash-safe journaled state, and an append-only change log of field-level diffs
- **Offline sentiment** — VADER lexicon scoring of description, initial review and resolution text, with editable weights
- **Leaderboards & effort score** — creators, most-marked-at-fault, resolvers and discoverers, plus a transparent composite effort score (quality / volume / low recurrence)
- **Backlog & age** — open-incident age and backlog split by category, severity, assignee and client
- **Date filter chips** — year / month / day chips in the dashboard over ~280 slices pre-computed in Python (the JavaScript only switches views, it does no arithmetic)
- **Build scope** — narrow both the Excel and the HTML to a chosen period from the GUI
- **Pseudonymize toggle** — replaces every client name with a stable `Client-###` code across structured fields, free text *and* the change log
- **Live run log** — one timestamped, colour-coded line per incident with running counters, persisted to `output/logs/run-*.log`
- **Last-report bar** — shows when the last report was built (date and time) with Open buttons, so nobody rebuilds just to view it
- **Secure credentials** — the password lives only in Windows Credential Manager via `keyring`; nothing secret is written to disk, logs or reports
- **Atomic outputs** — artifacts are written to temp files and swapped in on success, so a failed build never destroys the previous report
- **Standalone executable** — PyInstaller one-folder build with Playwright, Qt and the VADER lexicon bundled

## Tech Stack

| Area | Technology |
|---|---|
| Language | Python 3.12 |
| Browser automation | Playwright (async, Chromium) |
| GUI | PySide6 (Qt 6), two-pane layout, QThread worker |
| Analysis | VADER sentiment, pure-Python aggregation and scoring |
| Reporting | openpyxl (Excel), hand-rolled self-contained HTML + inline SVG |
| Credentials | `keyring` (Windows Credential Manager) |
| Packaging | PyInstaller |
| Testing | pytest + pytest-asyncio (204 offline tests, 4 opt-in live tests) |

## Architecture

```mermaid
flowchart LR
    GUI[PySide6 app<br/>MainWindow + Settings] -->|QThread| W[ReportWorker]
    CLI[CLI: incident_scraper.run] --> RUN
    W --> RUN[run.py<br/>orchestrator]
    RUN --> LOGIN[portal/<br/>login + async browser]
    RUN --> DISC[discovery.py<br/>list pages]
    RUN --> PARSE[parser.py<br/>DOM evaluate]
    PARSE --> MODEL[models + normalize]
    MODEL --> STORE[(state.py<br/>JSON store + journal<br/>+ change log)]
    STORE --> RB[report_build.py]
    RB --> AN[analysis/<br/>slices, sentiment,<br/>aggregate, scoring, backlog]
    AN --> CTX[report/context.py]
    CTX --> XL[excel_writer<br/>incidents.xlsx]
    CTX --> HTML[html_dashboard<br/>report.html]
    RB -. optional .-> PS[pseudonymize]
```

```
incident_scraper/
├── app.py / run_app.py      # GUI entry (run_app.py is the frozen-exe entry point)
├── run.py                   # CLI: discover → scrape concurrently → upsert with change detection
├── report_build.py          # CLI: store → incidents.xlsx + report.html
├── creds.py / appconfig.py  # keyring password + non-secret JSON settings
├── portal/                  # Playwright browser + portal login
├── discovery.py parser.py   # list-page discovery, detail-page extraction
├── models.py normalize.py   # record building, placeholder blanking, date parsing
├── state.py runlog.py       # journaled incident store + change log, per-run log
├── analysis/                # slices, sentiment, aggregate, scoring, backlog, store_reader
├── report/                  # context, excel_writer, html_dashboard, faults, jsonsafe, pseudonymize, brand
└── gui/                     # main_window, settings_dialog, worker, lastreport
tests/                       # pytest suite with synthetic HTML/JSON fixtures
docs/superpowers/            # design specs and TDD implementation plans for every version
```

## Getting Started

```bash
git clone https://github.com/Ark310/incident-report-scraper.git
cd incident-report-scraper
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

Run it:

```bash
# GUI
python run_app.py

# or headless CLI: scrape, then build the reports
python -m incident_scraper.run --output output --workers 4
python -m incident_scraper.report_build --output output [--pseudonymize]
```

Test it:

```bash
python -m pytest -q            # offline suite (live tests are skipped)
set RUN_LIVE=1 && python -m pytest -q -m live   # hits the real portal
```

Build the executable:

```bash
build_incident_exe_v110.bat    # -> dist\ContosoIncidentReportScraper-v1.1.0\
```

## Configuration

Open **Settings** (⚙) in the app, or edit `~/.contoso/incident_settings.json` (no secrets in it):

```json
{
  "portal_url": "https://portal.contoso.example",
  "username": "YOUR_PORTAL_USERNAME_HERE",
  "output_dir": "output",
  "workers": 4,
  "pseudonymize": false
}
```

The password is entered in Settings and stored only in Windows Credential Manager. Effort, sentiment and
fault-reason weights are also editable there; each has a **?** button explaining what it does, and the
values used are printed in the report's Methodology section. Outputs are stamped *Internal Only*.

> Brand logo artwork from the original deployment is not included; the app runs without it and shows the
> text title instead.

## Project Journey

Built in 12 days (2026-07-17 → 2026-07-28), 56 commits, every version specified and planned before a line of code.

| Version | Date | What happened |
|---|---|---|
| Design | 2026-07-17 | Authenticated read-only recon of the live portal drove the spec. Key finding: the Angular app keeps values in DOM properties, so the BeautifulSoup approach used in an earlier ticket scraper would not work; extraction moved to Playwright DOM evaluation and BS4/lxml were dropped from the spec. |
| v1.0.0 | 2026-07-20 | Three plans executed back to back: **scraper core** (login, discovery, SPA parser, change-detecting store, CLI), **analysis & reporting** (VADER sentiment, leaderboards, Excel + HTML dashboard, pseudonymize), and **GUI & packaging** (PySide6 app + exe). A final review caught client names leaking through the change log when pseudonymize was on; fixed before merge. |
| v1.0.0 hotfix | 2026-07-20 | The packaged exe crashed at startup: PyInstaller ran `app.py` as `__main__`, breaking relative imports. Fixed with a top-level `run_app.py` entry and a headless `--selftest` mode. |
| v1.0.1 | 2026-07-21 | **Pivot:** the portal exposes no close or resolved date anywhere, so turnaround metrics were removed entirely. Replaced with backlog and open-incident age, configurable analysis weights, a modular HTML layout with a Methodology section, and per-weight info popups. |
| v1.1.0 | 2026-07-27 → 28 | Measured the real store (344 incidents, 295 with only blank fault rows, narrative fields missing from Excel) and designed around it: date filter chips over pre-computed slices, narrative fields and a Narrative Details sheet, explicit "no incident details recorded", per-incident live log, persisted run log, last-report bar, two-pane GUI. 13 TDD tasks; the plan itself was corrected 7 times mid-run. Suite grew from 88 to 204 tests. |

Things that went wrong and shaped the code:

- An em dash in a console message crashed the CLI on a cp1252 Windows console, so console-bound strings are now ASCII-only by rule.
- Writing reports as unlink-then-write could destroy both artifacts on failure; outputs now go to temp files and are swapped in.
- A PyInstaller build killed mid-COLLECT leaves a partial `dist` whose exe fails at startup; the release checklist now counts `_internal` entries.
- A blanket "no URLs in the HTML" self-containment test was too blunt; it became a regex for resource-*loading* attributes only.

## 🤖 Built with AI

This project was built with **Claude Code** using a spec → plan → subagent-driven TDD workflow
(the *superpowers* brainstorming, writing-plans and subagent-driven-development skills):

- **56 commits**, **54 co-authored by Claude** (every non-merge commit), across 16 `feat`, 14 `fix`, 22 `docs`, 1 `test`, 1 `chore`
- **3 design specs + 5 implementation plans** in [`docs/superpowers/`](docs/superpowers/), written with Claude and reviewed by the owner before any code
- **Plans were treated as code**: 7 `docs: fix Task N plan` commits correct the plan when a reviewer subagent found a flaw (e.g. a hollow degradation test, a non-atomic write), *before* the task was implemented
- Each task went through an implementer subagent plus spec and code-quality review subagents, with a whole-branch review per plan
- **204 offline tests** (~2,600 lines of test code for ~3,200 lines of application code), run on every task
- Claude Code project memory for the folder (4 memory files) carried decisions, gotchas and status across sessions; the session transcripts themselves were not retained

The owner made the product calls (which leaderboards, offline-only analysis, client names kept but pseudonymizable, two-pane GUI, auto-open off) and did the manual acceptance pass on the packaged exe.

## License

[MIT](LICENSE) © 2026 Abdul Raqeeb Khatri

<!-- showcase:footer:start -->
---

<p align="center"><a href="https://github.com/Ark310/portfolio">← Back to the portfolio hub</a> · <a href="https://portfolio.khatris.ca">Interactive site</a> · <a href="https://github.com/Ark310/experience">Experience</a></p>

**Related projects:** [Report Downloader](https://github.com/Ark310/report-downloader) · [Portal Account De-Activator](https://github.com/Ark310/portal-account-deactivator) · [Mailing List Builder](https://github.com/Ark310/mailing-list-builder)
<!-- showcase:footer:end -->

## Author

**Abdul Raqeeb Khatri** — [GitHub @Ark310](https://github.com/Ark310)
