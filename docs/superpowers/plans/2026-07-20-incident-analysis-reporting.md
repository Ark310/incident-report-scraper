# Incident Analysis & Reporting — Implementation Plan (Plan 2 of 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the scraped incident JSON store (Plan 1) into two branded deliverables — a living `incidents.xlsx` workbook and a self-contained `report.html` dashboard — with offline sentiment, leaderboards, an effort score, and Weekly/Monthly/Yearly breakdowns.

**Architecture:** Pure-Python analysis layer (`analysis/`) reads the Plan 1 store, computes sentiment (VADER, offline) + aggregations + scores, then two writers (`report/`) render Excel (openpyxl) and a self-contained HTML dashboard (inline CSS + inline-SVG charts, no network). A `report_build` CLI ties it together. Everything is deterministic and offline.

**Tech Stack:** Python 3.12, vaderSentiment, openpyxl, stdlib (datetime, html, statistics). No network, no external JS/CSS/fonts.

**Companion spec:** `docs/superpowers/specs/2026-07-17-incident-report-scraper-design.md` (§8 analysis, §9 outputs).

## Global Constraints

- **Reads the Plan 1 store** under an output dir: per-incident `data/incident_{id}.json`, `state/change_log.jsonl`, `state/scraped_incidents.json`.
- **Incident record schema (exact keys, produced by Plan 1):**
  `incident_id, portal_id, title, client_name, status, assigned_to, severity, category, discovered_by, created_date (ISO YYYY-MM-DD|null), created_by, updated_by, description, initial_review_results, resolution_immediate_actions, fault_details:[{individual,marked_by,fault,reason,comment}], content_hash, observed_closed_at (ISO|null), first_seen, last_seen, scraped_at`. Any field may be `null`/`""`; code must never assume presence.
- **Offline & deterministic:** VADER (`vaderSentiment`) only; no LLM, no network, no `Date.now()`/random. Pass timestamps in.
- **PII / test data:** ALL fixtures and test data are SYNTHETIC — never real customer/employee names, real portal ids, or real incident text. Outputs are stamped **"INTERNAL ONLY"**. A pseudonymize toggle replaces `client_name` with stable `Client-###` codes and writes a local-only key file (already git-ignored via `state/`).
- **Branding:** palette `brand=#51639e`, `brand_deep=#3f4f82`, `warm=#de9b6f`, `bg=#eef1f7`, `surface=#ffffff`, `text=#1e2536`, `muted=#6b7480`; font stack `'Segoe UI', system-ui, sans-serif`. Define once in `report/brand.py` and import.
- **HTML dashboard is fully self-contained:** inline `<style>`, inline `<svg>` charts, no `<script src>`, no external fonts/images, no `fetch`. Must open offline with zero network requests.
- **Status set:** `New, In Progress, Investigating, Review, Closed`.
- **Effort weights** default `{"quality":0.35,"turnaround":0.20,"volume":0.20,"recurrence":0.25}`; **reason weights** default `{"Negligence":3.0}` with a `1.0` default for any other reason. Both overridable.
- **Turnaround** uses `observed_closed_at - created_date` in days, ONLY when both present (pre-tracking closed incidents excluded from averages, never faked).
- **Python:** 3.12; run via `venv\Scripts\python.exe`. Commit messages end with:
  `Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`
  (commit via `git -c user.name="Abdul Khatri" -c user.email="user@contoso.example" commit ...`).

## File Structure

```
incident_scraper/
├─ analysis/
│   ├─ __init__.py
│   ├─ store_reader.py     # load records + change log from the store
│   ├─ sentiment.py        # VADER scoring
│   ├─ aggregate.py        # week/month/year rollups, turnaround
│   └─ scoring.py          # leaderboards + effort composite
├─ report/
│   ├─ __init__.py
│   ├─ brand.py            # palette + font (single source)
│   ├─ pseudonymize.py     # client-name redaction
│   ├─ context.py          # assemble the ReportContext dict from records
│   ├─ html_dashboard.py   # self-contained HTML + inline-SVG charts
│   └─ excel_writer.py     # openpyxl workbook
└─ report_build.py         # CLI: store -> context -> xlsx + html
tests/
├─ fixtures/mini_store/    # synthetic store (data/ + state/) for integration tests
├─ test_store_reader.py  test_sentiment.py  test_aggregate.py  test_scoring.py
├─ test_pseudonymize.py  test_context.py  test_html_dashboard.py
├─ test_excel_writer.py  test_report_build.py
```

---

### Task 1: Dependencies + `analysis/store_reader.py`

**Files:**
- Modify: `requirements.txt`
- Create: `incident_scraper/analysis/__init__.py` (empty)
- Create: `incident_scraper/analysis/store_reader.py`
- Test: `tests/test_store_reader.py`
- Create: `tests/fixtures/mini_store/` (synthetic — see below)

**Interfaces:**
- Produces:
  - `load_records(output_dir) -> list[dict]` — every `data/incident_*.json`, sorted by int `incident_id`.
  - `load_change_log(output_dir) -> list[dict]` — parsed lines of `state/change_log.jsonl` (missing → `[]`).

- [ ] **Step 1: Add deps and install**

Append to `requirements.txt`:
```
vaderSentiment>=3.3.2
openpyxl>=3.1.0
```
Run: `venv\Scripts\python.exe -m pip install -r requirements.txt`
Expected: installs `vaderSentiment` and `openpyxl`.

- [ ] **Step 2: Create the synthetic mini-store fixture**

Create these files (all synthetic). `tests/fixtures/mini_store/data/incident_101.json`:
```json
{
  "incident_id": "101", "portal_id": "10001", "title": "SAMPLE-1 - Sample Client A - late response",
  "client_name": "Sample Client A", "status": "Closed", "assigned_to": "Resolver One",
  "severity": "Minor", "category": "Policy Breach", "discovered_by": "CSQA",
  "created_date": "2026-01-05", "created_by": "Creator One", "updated_by": "Resolver One",
  "description": "No reply after several follow-ups.",
  "initial_review_results": "Process gap identified.",
  "resolution_immediate_actions": "We added dashboard widgets and assigned a PM to follow up regularly. Great improvement.",
  "fault_details": [{"individual": "Person X", "marked_by": "Reviewer A", "fault": null, "reason": "Negligence", "comment": ""}],
  "content_hash": "sha256:aaa", "observed_closed_at": "2026-01-15",
  "first_seen": "2026-01-05", "last_seen": "2026-01-15", "scraped_at": "2026-01-15"
}
```
`tests/fixtures/mini_store/data/incident_102.json`:
```json
{
  "incident_id": "102", "portal_id": "10002", "title": "SAMPLE-2 - Sample Client B - config issue",
  "client_name": "Sample Client B", "status": "Review", "assigned_to": null,
  "severity": "Major", "category": "QA Issue", "discovered_by": "Client",
  "created_date": "2026-02-10", "created_by": "Creator Two", "updated_by": "Resolver Two",
  "description": "Terrible outcome, everything is broken and delayed.",
  "initial_review_results": "", "resolution_immediate_actions": "",
  "fault_details": [{"individual": "Person X", "marked_by": "Reviewer B", "fault": null, "reason": "Oversight", "comment": ""}],
  "content_hash": "sha256:bbb", "observed_closed_at": null,
  "first_seen": "2026-02-10", "last_seen": "2026-02-10", "scraped_at": "2026-02-10"
}
```
`tests/fixtures/mini_store/state/change_log.jsonl`:
```
{"incident_id": "101", "field": "status", "old": "Review", "new": "Closed", "detected_at": "2026-01-15"}
```

- [ ] **Step 3: Write the failing test**

`tests/test_store_reader.py`:
```python
from pathlib import Path
from incident_scraper.analysis.store_reader import load_records, load_change_log

STORE = Path(__file__).parent / "fixtures" / "mini_store"

def test_load_records_sorted():
    recs = load_records(STORE)
    assert [r["incident_id"] for r in recs] == ["101", "102"]
    assert recs[0]["client_name"] == "Sample Client A"

def test_load_change_log():
    log = load_change_log(STORE)
    assert len(log) == 1
    assert log[0]["field"] == "status"

def test_missing_change_log_is_empty(tmp_path):
    assert load_change_log(tmp_path) == []
```

- [ ] **Step 4: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_store_reader.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 5: Implement**

`incident_scraper/analysis/__init__.py`: empty file.
`incident_scraper/analysis/store_reader.py`:
```python
"""Load the Plan 1 scrape store (per-incident JSON + change log)."""
from __future__ import annotations
import json
from pathlib import Path

def load_records(output_dir) -> list[dict]:
    data_dir = Path(output_dir) / "data"
    recs = []
    if data_dir.exists():
        for p in data_dir.glob("incident_*.json"):
            try:
                recs.append(json.loads(p.read_text(encoding="utf-8")))
            except Exception:
                continue
    recs.sort(key=lambda r: int(r.get("incident_id", 0)))
    return recs

def load_change_log(output_dir) -> list[dict]:
    path = Path(output_dir) / "state" / "change_log.jsonl"
    out = []
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln:
                try:
                    out.append(json.loads(ln))
                except Exception:
                    continue
    return out
```

- [ ] **Step 6: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_store_reader.py -q`
Expected: `3 passed`.

- [ ] **Step 7: Commit**

```bash
git add requirements.txt incident_scraper/analysis tests/test_store_reader.py tests/fixtures/mini_store
git commit -m "feat: analysis deps + store reader (records + change log)"
```

---

### Task 2: `analysis/sentiment.py`

**Files:**
- Create: `incident_scraper/analysis/sentiment.py`
- Test: `tests/test_sentiment.py`

**Interfaces:**
- Produces:
  - `score_text(text: str | None) -> float` — VADER compound in [-1,1]; empty/None → `0.0`.
  - `label(score: float) -> str` — `"positive"` (≥0.05) / `"negative"` (≤-0.05) / `"neutral"`.
  - `score_incident(rec: dict) -> dict` — `{"description":f,"initial_review":f,"resolution":f,"comments":f,"overall":f,"label":s}`; `overall` = weighted mean with weights description 0.25, initial_review 0.2, resolution 0.45, comments 0.1 over the fields that have text (renormalized); no text → 0.0/neutral.
  - `enrich(records: list[dict]) -> None` — set `rec["sentiment"] = score_incident(rec)` in place.

- [ ] **Step 1: Write the failing test**

`tests/test_sentiment.py`:
```python
from incident_scraper.analysis.sentiment import score_text, label, score_incident, enrich

def test_empty_is_zero():
    assert score_text("") == 0.0
    assert score_text(None) == 0.0

def test_polarity_direction():
    assert score_text("Great improvement, resolved quickly and thoroughly.") > 0.2
    assert score_text("Terrible outcome, everything is broken and delayed.") < -0.2

def test_label_bands():
    assert label(0.5) == "positive"
    assert label(-0.5) == "negative"
    assert label(0.0) == "neutral"

def test_deterministic():
    assert score_text("Great job") == score_text("Great job")

def test_score_incident_overall_and_enrich():
    rec = {"description": "bad and broken", "initial_review_results": "",
           "resolution_immediate_actions": "great fix, thorough and quick",
           "fault_details": [{"comment": ""}]}
    s = score_incident(rec)
    assert set(s) == {"description", "initial_review", "resolution", "comments", "overall", "label"}
    # resolution weighted heaviest -> overall leans positive
    assert s["resolution"] > 0 and s["overall"] > s["description"]
    enrich([rec])
    assert rec["sentiment"]["label"] in {"positive", "negative", "neutral"}

def test_no_text_is_neutral():
    s = score_incident({"description": "", "initial_review_results": "",
                        "resolution_immediate_actions": "", "fault_details": []})
    assert s["overall"] == 0.0 and s["label"] == "neutral"
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_sentiment.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/analysis/sentiment.py`:
```python
"""Offline sentiment scoring via VADER (deterministic, no network)."""
from __future__ import annotations
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_ANALYZER = SentimentIntensityAnalyzer()
_WEIGHTS = {"description": 0.25, "initial_review": 0.20, "resolution": 0.45, "comments": 0.10}

def score_text(text: str | None) -> float:
    if not text or not str(text).strip():
        return 0.0
    return round(_ANALYZER.polarity_scores(str(text))["compound"], 4)

def label(score: float) -> str:
    if score >= 0.05:
        return "positive"
    if score <= -0.05:
        return "negative"
    return "neutral"

def score_incident(rec: dict) -> dict:
    comments = " ".join(
        (fd.get("comment") or "") for fd in (rec.get("fault_details") or []))
    parts = {
        "description": score_text(rec.get("description")),
        "initial_review": score_text(rec.get("initial_review_results")),
        "resolution": score_text(rec.get("resolution_immediate_actions")),
        "comments": score_text(comments),
    }
    present = {k: v for k, v in parts.items()
               if (k == "description" and rec.get("description"))
               or (k == "initial_review" and rec.get("initial_review_results"))
               or (k == "resolution" and rec.get("resolution_immediate_actions"))
               or (k == "comments" and comments.strip())}
    if present:
        wsum = sum(_WEIGHTS[k] for k in present)
        overall = round(sum(parts[k] * _WEIGHTS[k] for k in present) / wsum, 4)
    else:
        overall = 0.0
    return {**parts, "overall": overall, "label": label(overall)}

def enrich(records: list[dict]) -> None:
    for rec in records:
        rec["sentiment"] = score_incident(rec)
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_sentiment.py -q`
Expected: `6 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/analysis/sentiment.py tests/test_sentiment.py
git commit -m "feat: offline VADER sentiment scoring"
```

---

### Task 3: `analysis/aggregate.py`

**Files:**
- Create: `incident_scraper/analysis/aggregate.py`
- Test: `tests/test_aggregate.py`

**Interfaces:**
- Produces:
  - `turnaround_days(rec) -> int | None` — `observed_closed_at - created_date` in days if both parse, else `None`.
  - `period_key(date_str, period) -> str | None` — `period` ∈ {"week","month","year"}: week→`"YYYY-Www"` (ISO), month→`"YYYY-MM"`, year→`"YYYY"`; unparseable → `None`.
  - `period_summary(records, period) -> list[dict]` — one row per bucket (sorted): `{"period":k,"opened":n,"closed":n,"avg_turnaround":float|None,"avg_sentiment":float,"top_category":str|None}`. `opened` counted by `created_date`; `closed` by `observed_closed_at`; `avg_turnaround` over incidents whose close is known and bucketed by their close period; `avg_sentiment` over incidents opened in the bucket (uses `rec["sentiment"]["overall"]`, default 0.0).

- [ ] **Step 1: Write the failing test**

`tests/test_aggregate.py`:
```python
from incident_scraper.analysis.aggregate import turnaround_days, period_key, period_summary

def _rec(iid, created, closed=None, cat="Policy Breach", sent=0.0):
    return {"incident_id": iid, "created_date": created, "observed_closed_at": closed,
            "category": cat, "sentiment": {"overall": sent}}

def test_turnaround():
    assert turnaround_days(_rec("1", "2026-01-05", "2026-01-15")) == 10
    assert turnaround_days(_rec("2", "2026-01-05", None)) is None
    assert turnaround_days(_rec("3", None, "2026-01-15")) is None

def test_period_key():
    assert period_key("2026-02-10", "month") == "2026-02"
    assert period_key("2026-02-10", "year") == "2026"
    assert period_key("2026-01-01", "week").startswith("2026-W")
    assert period_key("junk", "month") is None

def test_period_summary_month():
    recs = [_rec("1", "2026-01-05", "2026-01-15", sent=0.4),
            _rec("2", "2026-01-20", None, cat="QA Issue", sent=-0.2),
            _rec("3", "2026-02-01", "2026-02-11", sent=0.1)]
    rows = period_summary(recs, "month")
    jan = next(r for r in rows if r["period"] == "2026-01")
    assert jan["opened"] == 2
    assert jan["closed"] == 1          # incident 1 closed in Jan
    assert jan["avg_turnaround"] == 10.0
    assert round(jan["avg_sentiment"], 2) == round((0.4 + -0.2) / 2, 2)
    assert jan["top_category"] in {"Policy Breach", "QA Issue"}
    feb = next(r for r in rows if r["period"] == "2026-02")
    assert feb["opened"] == 1 and feb["closed"] == 1 and feb["avg_turnaround"] == 10.0
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_aggregate.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/analysis/aggregate.py`:
```python
"""Time-based rollups (week/month/year) and turnaround, from ISO date fields."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date

def _parse(d: str | None) -> date | None:
    if not d:
        return None
    try:
        y, m, dd = (int(x) for x in str(d).split("-")[:3])
        return date(y, m, dd)
    except Exception:
        return None

def turnaround_days(rec: dict) -> int | None:
    a, b = _parse(rec.get("created_date")), _parse(rec.get("observed_closed_at"))
    if a and b:
        return (b - a).days
    return None

def period_key(date_str: str | None, period: str) -> str | None:
    d = _parse(date_str)
    if not d:
        return None
    if period == "year":
        return f"{d.year:04d}"
    if period == "month":
        return f"{d.year:04d}-{d.month:02d}"
    if period == "week":
        iso = d.isocalendar()
        return f"{iso[0]:04d}-W{iso[1]:02d}"
    raise ValueError(f"bad period: {period}")

def period_summary(records: list[dict], period: str) -> list[dict]:
    opened = defaultdict(int)
    closed = defaultdict(int)
    cats = defaultdict(Counter)
    sent = defaultdict(list)
    ta = defaultdict(list)
    for r in records:
        ok = period_key(r.get("created_date"), period)
        if ok:
            opened[ok] += 1
            if r.get("category"):
                cats[ok][r["category"]] += 1
            sent[ok].append((r.get("sentiment") or {}).get("overall", 0.0))
        ck = period_key(r.get("observed_closed_at"), period)
        if ck:
            closed[ck] += 1
            t = turnaround_days(r)
            if t is not None:
                ta[ck].append(t)
    keys = sorted(set(opened) | set(closed))
    rows = []
    for k in keys:
        s = sent.get(k) or []
        t = ta.get(k) or []
        rows.append({
            "period": k,
            "opened": opened.get(k, 0),
            "closed": closed.get(k, 0),
            "avg_turnaround": round(sum(t) / len(t), 1) if t else None,
            "avg_sentiment": round(sum(s) / len(s), 4) if s else 0.0,
            "top_category": cats[k].most_common(1)[0][0] if cats.get(k) else None,
        })
    return rows
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_aggregate.py -q`
Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/analysis/aggregate.py tests/test_aggregate.py
git commit -m "feat: week/month/year aggregation + turnaround"
```

---

### Task 4: `analysis/scoring.py`

**Files:**
- Create: `incident_scraper/analysis/scoring.py`
- Test: `tests/test_scoring.py`

**Interfaces:**
- Produces:
  - `count_by(records, key) -> list[tuple[str,int]]` — non-empty values of `key`, descending count.
  - `creators(records)`, `resolvers(records)`, `discoverers(records)`, `category_mix(records)`, `severity_mix(records)` — each `-> list[tuple[str,int]]`. `resolvers` counts `assigned_to` else `updated_by`, only on `status=="Closed"`.
  - `troublemakers(records, reason_weights=None) -> list[dict]` — per fault `individual`: `{"individual":str,"marks":int,"weighted":float,"reasons":{reason:count}}`, sorted by `weighted` desc.
  - `effort_scores(records, weights=None) -> list[dict]` — per resolver (assigned_to/updated_by on Closed): `{"person":str,"quality":f,"turnaround":f,"volume":f,"recurrence":f,"score":0..100}`, each component normalized 0..1 across people, combined by weights, ×100, sorted desc. Components with no data across everyone are dropped and weights renormalized.

- [ ] **Step 1: Write the failing test**

`tests/test_scoring.py`:
```python
from incident_scraper.analysis.scoring import (
    creators, resolvers, troublemakers, category_mix, effort_scores)

def _rec(iid, **kw):
    base = {"incident_id": iid, "created_by": None, "assigned_to": None,
            "updated_by": None, "status": "Closed", "category": "Policy Breach",
            "severity": "Minor", "discovered_by": "CSQA", "created_date": "2026-01-01",
            "observed_closed_at": "2026-01-06", "resolution_immediate_actions": "",
            "fault_details": [], "sentiment": {"resolution": 0.0}}
    base.update(kw); return base

def test_creators_and_category_mix():
    recs = [_rec("1", created_by="A"), _rec("2", created_by="A"), _rec("3", created_by="B")]
    assert creators(recs)[0] == ("A", 2)
    assert category_mix(recs)[0][0] == "Policy Breach"

def test_resolvers_closed_only():
    recs = [_rec("1", assigned_to="R1", status="Closed"),
            _rec("2", updated_by="R2", status="Closed"),
            _rec("3", assigned_to="R3", status="Review")]  # not closed -> excluded
    names = dict(resolvers(recs))
    assert names.get("R1") == 1 and names.get("R2") == 1 and "R3" not in names

def test_troublemakers_weighted_by_reason():
    recs = [_rec("1", fault_details=[{"individual": "X", "reason": "Negligence"}]),
            _rec("2", fault_details=[{"individual": "X", "reason": "Oversight"}]),
            _rec("3", fault_details=[{"individual": "Y", "reason": "Oversight"}])]
    tm = troublemakers(recs)
    assert tm[0]["individual"] == "X"
    assert tm[0]["marks"] == 2
    assert tm[0]["weighted"] == 3.0 + 1.0     # Negligence 3 + Oversight 1
    assert tm[0]["reasons"]["Negligence"] == 1

def test_effort_scores_shape_and_range():
    recs = [_rec("1", assigned_to="R1",
                 resolution_immediate_actions="Thorough fix, added monitoring and follow-up.",
                 sentiment={"resolution": 0.6}, created_date="2026-01-01", observed_closed_at="2026-01-03"),
            _rec("2", assigned_to="R2", resolution_immediate_actions="",
                 sentiment={"resolution": 0.0}, created_date="2026-01-01", observed_closed_at="2026-01-20")]
    es = {e["person"]: e for e in effort_scores(recs)}
    assert set(es) == {"R1", "R2"}
    assert 0 <= es["R1"]["score"] <= 100 and 0 <= es["R2"]["score"] <= 100
    assert es["R1"]["score"] > es["R2"]["score"]   # better resolution + faster
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_scoring.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/analysis/scoring.py`:
```python
"""Leaderboards + a transparent effort composite score."""
from __future__ import annotations
from collections import Counter, defaultdict
from .aggregate import turnaround_days

_DEFAULT_WEIGHTS = {"quality": 0.35, "turnaround": 0.20, "volume": 0.20, "recurrence": 0.25}
_DEFAULT_REASON_WEIGHTS = {"Negligence": 3.0}

def count_by(records, key) -> list[tuple[str, int]]:
    c = Counter()
    for r in records:
        v = r.get(key)
        if v:
            c[v] += 1
    return c.most_common()

def creators(records): return count_by(records, "created_by")
def discoverers(records): return count_by(records, "discovered_by")
def category_mix(records): return count_by(records, "category")
def severity_mix(records): return count_by(records, "severity")

def _resolver_name(r) -> str | None:
    return r.get("assigned_to") or r.get("updated_by")

def resolvers(records) -> list[tuple[str, int]]:
    c = Counter()
    for r in records:
        if (r.get("status") or "") == "Closed":
            n = _resolver_name(r)
            if n:
                c[n] += 1
    return c.most_common()

def troublemakers(records, reason_weights=None) -> list[dict]:
    rw = {**_DEFAULT_REASON_WEIGHTS, **(reason_weights or {})}
    marks = defaultdict(int)
    weighted = defaultdict(float)
    reasons = defaultdict(Counter)
    for r in records:
        for fd in (r.get("fault_details") or []):
            ind = fd.get("individual")
            if not ind:
                continue
            marks[ind] += 1
            reason = fd.get("reason") or "Unspecified"
            weighted[ind] += rw.get(reason, 1.0)
            reasons[ind][reason] += 1
    out = [{"individual": k, "marks": marks[k], "weighted": round(weighted[k], 2),
            "reasons": dict(reasons[k])} for k in marks]
    out.sort(key=lambda d: (-d["weighted"], -d["marks"], d["individual"]))
    return out

def _normalize(d: dict[str, float]) -> dict[str, float]:
    if not d:
        return {}
    lo, hi = min(d.values()), max(d.values())
    if hi == lo:
        return {k: 1.0 for k in d}
    return {k: (v - lo) / (hi - lo) for k, v in d.items()}

def effort_scores(records, weights=None) -> list[dict]:
    w = {**_DEFAULT_WEIGHTS, **(weights or {})}
    quality, speed, volume, recurrence = {}, {}, {}, {}
    fault_by_person = defaultdict(int)
    for r in records:
        for fd in (r.get("fault_details") or []):
            if fd.get("individual"):
                fault_by_person[fd["individual"]] += 1
    closed = [r for r in records if (r.get("status") or "") == "Closed" and _resolver_name(r)]
    for r in closed:
        p = _resolver_name(r)
        res = r.get("resolution_immediate_actions") or ""
        qual = min(len(res) / 300.0, 1.0) * (1 + max((r.get("sentiment") or {}).get("resolution", 0.0), 0))
        quality[p] = quality.get(p, 0.0) + qual
        volume[p] = volume.get(p, 0.0) + 1
        t = turnaround_days(r)
        if t is not None:
            speed.setdefault(p, []).append(t)
        recurrence[p] = -float(fault_by_person.get(p, 0))   # fewer faults -> higher
    if not volume:
        return []
    speed_avg = {p: -(sum(v) / len(v)) for p, v in speed.items()}  # faster (smaller days) -> higher
    comp = {"quality": _normalize(quality), "turnaround": _normalize(speed_avg),
            "volume": _normalize(volume), "recurrence": _normalize(recurrence)}
    active = {c: w[c] for c in comp if comp[c]}
    wsum = sum(active.values()) or 1.0
    out = []
    for p in volume:
        parts = {c: round(comp[c].get(p, 0.0), 4) for c in comp}
        score = sum(comp[c].get(p, 0.0) * active.get(c, 0.0) for c in active) / wsum * 100
        out.append({"person": p, **parts, "score": round(score, 1)})
    out.sort(key=lambda d: -d["score"])
    return out
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_scoring.py -q`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/analysis/scoring.py tests/test_scoring.py
git commit -m "feat: leaderboards + effort composite scoring"
```

---

### Task 5: `report/brand.py` + `report/pseudonymize.py`

**Files:**
- Create: `incident_scraper/report/__init__.py` (empty)
- Create: `incident_scraper/report/brand.py`
- Create: `incident_scraper/report/pseudonymize.py`
- Test: `tests/test_pseudonymize.py`

**Interfaces:**
- Produces:
  - `brand.PALETTE: dict`, `brand.FONT_STACK: str` (values per Global Constraints).
  - `pseudonymize.build_map(records) -> dict[str,str]` — each distinct non-empty `client_name` (sorted) → `"Client-001"`, `"Client-002"`, …
  - `pseudonymize.apply(records, mapping) -> list[dict]` — returns deep-ish copies with `client_name` replaced (records without a mapped name unchanged); does not mutate inputs.
  - `pseudonymize.write_key(output_dir, mapping) -> Path` — writes `state/client_key.json` (git-ignored), returns the path.

- [ ] **Step 1: Write the failing test**

`tests/test_pseudonymize.py`:
```python
import json
from incident_scraper.report import brand
from incident_scraper.report.pseudonymize import build_map, apply, write_key

def test_brand_palette():
    assert brand.PALETTE["brand"] == "#51639e"
    assert "Segoe UI" in brand.FONT_STACK

def test_build_map_stable_sorted():
    recs = [{"client_name": "Beta"}, {"client_name": "Alpha"}, {"client_name": "Beta"}]
    m = build_map(recs)
    assert m == {"Alpha": "Client-001", "Beta": "Client-002"}

def test_apply_does_not_mutate_and_replaces():
    recs = [{"client_name": "Alpha", "incident_id": "1"}, {"client_name": None, "incident_id": "2"}]
    m = build_map(recs)
    out = apply(recs, m)
    assert out[0]["client_name"] == "Client-001"
    assert out[1]["client_name"] is None
    assert recs[0]["client_name"] == "Alpha"     # original untouched

def test_write_key(tmp_path):
    p = write_key(tmp_path, {"Alpha": "Client-001"})
    assert p.exists()
    assert json.loads(p.read_text("utf-8"))["Alpha"] == "Client-001"
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_pseudonymize.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/report/__init__.py`: empty file.
`incident_scraper/report/brand.py`:
```python
"""Contoso brand tokens (single source for both writers)."""
PALETTE = {
    "brand": "#51639e", "brand_deep": "#3f4f82", "warm": "#de9b6f",
    "bg": "#eef1f7", "surface": "#ffffff", "surface_2": "#f6f8fc",
    "border": "#dfe4ee", "text": "#1e2536", "muted": "#6b7480",
    "pos": "#3f8f5b", "neg": "#c0504d", "neutral": "#9aa3b2",
}
FONT_STACK = "'Segoe UI', system-ui, -apple-system, Segoe, Roboto, Helvetica, Arial, sans-serif"
```
`incident_scraper/report/pseudonymize.py`:
```python
"""Client-name pseudonymization for shareable outputs (toggle)."""
from __future__ import annotations
import json
from pathlib import Path

def build_map(records) -> dict[str, str]:
    names = sorted({r.get("client_name") for r in records if r.get("client_name")})
    return {name: f"Client-{i:03d}" for i, name in enumerate(names, start=1)}

def apply(records, mapping) -> list[dict]:
    out = []
    for r in records:
        c = dict(r)
        if c.get("client_name") in mapping:
            c["client_name"] = mapping[c["client_name"]]
        out.append(c)
    return out

def write_key(output_dir, mapping) -> Path:
    d = Path(output_dir) / "state"
    d.mkdir(parents=True, exist_ok=True)
    p = d / "client_key.json"
    p.write_text(json.dumps(mapping, indent=2, ensure_ascii=False), encoding="utf-8")
    return p
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_pseudonymize.py -q`
Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/report/__init__.py incident_scraper/report/brand.py incident_scraper/report/pseudonymize.py tests/test_pseudonymize.py
git commit -m "feat: brand tokens + client pseudonymization"
```

---

### Task 6: `report/context.py`

**Files:**
- Create: `incident_scraper/report/context.py`
- Test: `tests/test_context.py`

**Interfaces:**
- Consumes: `analysis.sentiment.enrich`, `analysis.aggregate.period_summary`, `analysis.scoring.*`.
- Produces:
  - `build_context(records, change_log, *, generated_at, version, pseudonymized, weights=None, reason_weights=None) -> dict` with keys: `generated_at, version, pseudonymized, kpis, records, change_log, periods{week,month,year}, leaderboards{creators,resolvers,discoverers,category_mix,severity_mix,troublemakers}, effort`. Mutates `records` via `enrich` (adds `sentiment`). `kpis` = `{total, by_status:dict, new_this_run, updated_this_run, open_count, avg_sentiment, tracked_turnaround_avg}`. `new_this_run`/`updated_this_run` derived from records whose `first_seen`/`last_changed`… (see note). Since per-run deltas aren't in the record, define `new_this_run = count(first_seen == max(first_seen))` and `updated_this_run = len(change_log grouped by incident where detected_at == max detected_at)`; if empty, 0.

- [ ] **Step 1: Write the failing test**

`tests/test_context.py`:
```python
from incident_scraper.report.context import build_context

def _rec(iid, status="Closed", created="2026-01-05", closed="2026-01-15",
         client="Sample Client A", sent_text="great fix, thorough"):
    return {"incident_id": iid, "status": status, "created_date": created,
            "observed_closed_at": closed, "client_name": client, "category": "Policy Breach",
            "severity": "Minor", "created_by": "Creator One", "assigned_to": "Resolver One",
            "updated_by": "Resolver One", "discovered_by": "CSQA",
            "description": "", "initial_review_results": "",
            "resolution_immediate_actions": sent_text, "fault_details": [],
            "first_seen": "2026-01-05"}

def test_build_context_shapes():
    recs = [_rec("1"), _rec("2", status="Review", closed=None)]
    ctx = build_context(recs, [], generated_at="2026-07-20 10:00", version="1.0.0",
                        pseudonymized=False)
    assert ctx["kpis"]["total"] == 2
    assert ctx["kpis"]["by_status"]["Closed"] == 1
    assert ctx["kpis"]["open_count"] == 1        # non-Closed
    assert set(ctx["periods"]) == {"week", "month", "year"}
    assert "creators" in ctx["leaderboards"] and "troublemakers" in ctx["leaderboards"]
    # enrich ran
    assert "sentiment" in recs[0]
    assert isinstance(ctx["effort"], list)
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_context.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

`incident_scraper/report/context.py`:
```python
"""Assemble the single ReportContext consumed by both writers."""
from __future__ import annotations
from collections import Counter
from statistics import mean
from ..analysis import sentiment as _sent
from ..analysis import aggregate as _agg
from ..analysis import scoring as _score

_CLOSED = "Closed"

def build_context(records, change_log, *, generated_at, version, pseudonymized,
                  weights=None, reason_weights=None) -> dict:
    _sent.enrich(records)
    by_status = Counter((r.get("status") or "Unknown") for r in records)
    turnarounds = [t for t in (_agg.turnaround_days(r) for r in records) if t is not None]
    sentiments = [(r.get("sentiment") or {}).get("overall", 0.0) for r in records]

    first_seens = [r.get("first_seen") for r in records if r.get("first_seen")]
    latest_first = max(first_seens) if first_seens else None
    new_this_run = sum(1 for r in records if r.get("first_seen") == latest_first) if latest_first else 0
    detected = [e.get("detected_at") for e in change_log if e.get("detected_at")]
    latest_detected = max(detected) if detected else None
    updated_this_run = len({e["incident_id"] for e in change_log
                            if e.get("detected_at") == latest_detected}) if latest_detected else 0

    return {
        "generated_at": generated_at,
        "version": version,
        "pseudonymized": pseudonymized,
        "records": records,
        "change_log": change_log,
        "kpis": {
            "total": len(records),
            "by_status": dict(by_status),
            "open_count": sum(v for k, v in by_status.items() if k != _CLOSED),
            "new_this_run": new_this_run,
            "updated_this_run": updated_this_run,
            "avg_sentiment": round(mean(sentiments), 4) if sentiments else 0.0,
            "tracked_turnaround_avg": round(mean(turnarounds), 1) if turnarounds else None,
        },
        "periods": {p: _agg.period_summary(records, p) for p in ("week", "month", "year")},
        "leaderboards": {
            "creators": _score.creators(records),
            "resolvers": _score.resolvers(records),
            "discoverers": _score.discoverers(records),
            "category_mix": _score.category_mix(records),
            "severity_mix": _score.severity_mix(records),
            "troublemakers": _score.troublemakers(records, reason_weights),
        },
        "effort": _score.effort_scores(records, weights),
    }
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_context.py -q`
Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/report/context.py tests/test_context.py
git commit -m "feat: report context assembly"
```

---

### Task 7: `report/html_dashboard.py`

**Files:**
- Create: `incident_scraper/report/html_dashboard.py`
- Test: `tests/test_html_dashboard.py`

**Interfaces:**
- Consumes: `report.brand`, a context dict (Task 6 shape).
- Produces:
  - `render(context) -> str` — a complete self-contained HTML document (`<!doctype html>…`). All CSS inline in one `<style>`; all charts inline `<svg>`; NO `src=`/`href=` to any external resource, NO `<script>`. Sections: header (title + version + generated_at + INTERNAL ONLY + pseudonymized note), KPI tiles, opened-vs-closed monthly chart, category & severity bars, troublemakers table, positive-contributors (effort) table, sentiment overview, Weekly/Monthly/Yearly tables, recent changes. All text HTML-escaped.
  - `svg_bars(pairs, *, width=..., ...) -> str`, `svg_grouped(...)` helpers (module-level).
  - `write_html(path, context) -> None`.

- [ ] **Step 1: Write the failing test**

`tests/test_html_dashboard.py`:
```python
import re
from incident_scraper.report.html_dashboard import render

def _ctx():
    return {
        "generated_at": "2026-07-20 10:00", "version": "1.0.0", "pseudonymized": True,
        "records": [], "change_log": [{"incident_id": "1", "field": "status",
                     "old": "Review", "new": "Closed", "detected_at": "2026-07-20"}],
        "kpis": {"total": 2, "by_status": {"Closed": 1, "Review": 1}, "open_count": 1,
                 "new_this_run": 1, "updated_this_run": 1, "avg_sentiment": 0.1,
                 "tracked_turnaround_avg": 10.0},
        "periods": {"week": [], "month": [{"period": "2026-01", "opened": 2, "closed": 1,
                    "avg_turnaround": 10.0, "avg_sentiment": 0.1, "top_category": "Policy Breach"}],
                    "year": [{"period": "2026", "opened": 2, "closed": 1,
                    "avg_turnaround": 10.0, "avg_sentiment": 0.1, "top_category": "Policy Breach"}]},
        "leaderboards": {"creators": [("Creator One", 2)], "resolvers": [("Resolver One", 1)],
                         "discoverers": [("CSQA", 2)], "category_mix": [("Policy Breach", 2)],
                         "severity_mix": [("Minor", 2)],
                         "troublemakers": [{"individual": "Person X", "marks": 2,
                                            "weighted": 4.0, "reasons": {"Negligence": 1, "Oversight": 1}}]},
        "effort": [{"person": "Resolver One", "quality": 1.0, "turnaround": 1.0,
                    "volume": 1.0, "recurrence": 1.0, "score": 100.0}],
    }

def test_render_is_self_contained():
    html = render(_ctx())
    assert html.lstrip().lower().startswith("<!doctype html>")
    # no external resources / scripts
    assert "src=" not in html
    assert "<script" not in html.lower()
    assert "http://" not in html and "https://" not in html
    assert "cdn" not in html.lower()
    # key content present
    assert "INTERNAL ONLY" in html
    assert "Person X" in html
    assert "Resolver One" in html
    assert "2026-01" in html
    assert "<svg" in html

def test_html_escaping():
    ctx = _ctx()
    ctx["leaderboards"]["creators"] = [("A & <b>", 1)]
    html = render(ctx)
    assert "A &amp; &lt;b&gt;" in html
    assert "<b>" not in html.split("<body")[1].replace("<b>0", "")  # no raw injected tag
```

- [ ] **Step 2: Run to verify it fails**

Run: `venv\Scripts\python.exe -m pytest tests/test_html_dashboard.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement**

Before writing, the implementer SHOULD invoke the `frontend-design` and `dataviz` skills for visual polish guidance, but MUST keep the output fully self-contained (inline CSS + inline SVG only, no external anything) per Global Constraints.

`incident_scraper/report/html_dashboard.py`:
```python
"""Self-contained, offline HTML dashboard (inline CSS + inline-SVG charts)."""
from __future__ import annotations
from html import escape
from pathlib import Path
from .brand import PALETTE, FONT_STACK

def _bars(pairs, color, width=520, bar_h=22, gap=8, label_w=160):
    pairs = list(pairs)
    if not pairs:
        return "<p class='muted'>No data.</p>"
    maxv = max(v for _, v in pairs) or 1
    plot_w = width - label_w - 60
    rows = []
    for i, (name, val) in enumerate(pairs):
        y = i * (bar_h + gap)
        w = int(plot_w * val / maxv)
        rows.append(
            f"<text x='0' y='{y+bar_h*0.7}' class='bl'>{escape(str(name))}</text>"
            f"<rect x='{label_w}' y='{y}' width='{w}' height='{bar_h}' rx='3' fill='{color}'/>"
            f"<text x='{label_w+w+6}' y='{y+bar_h*0.7}' class='bv'>{escape(str(val))}</text>")
    h = len(pairs) * (bar_h + gap)
    return (f"<svg viewBox='0 0 {width} {h}' width='100%' height='{h}' "
            f"role='img' class='chart'>{''.join(rows)}</svg>")

def _grouped_open_closed(periods, width=640, bar_h=14, gap=4, group_gap=16, label_w=90):
    if not periods:
        return "<p class='muted'>No data.</p>"
    maxv = max(max(p['opened'], p['closed']) for p in periods) or 1
    plot_w = width - label_w - 60
    rows = []
    y = 0
    for p in periods:
        wO = int(plot_w * p['opened'] / maxv)
        wC = int(plot_w * p['closed'] / maxv)
        rows.append(
            f"<text x='0' y='{y+bar_h}' class='bl'>{escape(p['period'])}</text>"
            f"<rect x='{label_w}' y='{y}' width='{wO}' height='{bar_h}' rx='2' fill='{PALETTE['brand']}'/>"
            f"<rect x='{label_w}' y='{y+bar_h+gap}' width='{wC}' height='{bar_h}' rx='2' fill='{PALETTE['warm']}'/>")
        y += bar_h * 2 + gap + group_gap
    legend = (f"<rect x='{label_w}' y='{y}' width='12' height='12' fill='{PALETTE['brand']}'/>"
              f"<text x='{label_w+18}' y='{y+11}' class='bl'>opened</text>"
              f"<rect x='{label_w+90}' y='{y}' width='12' height='12' fill='{PALETTE['warm']}'/>"
              f"<text x='{label_w+108}' y='{y+11}' class='bl'>closed</text>")
    h = y + 20
    return (f"<svg viewBox='0 0 {width} {h}' width='100%' height='{h}' class='chart'>"
            f"{''.join(rows)}{legend}</svg>")

def _tile(label, value):
    return (f"<div class='tile'><div class='tv'>{escape(str(value))}</div>"
            f"<div class='tl'>{escape(label)}</div></div>")

def _table(headers, rows):
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in r) + "</tr>"
                   for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

def _period_table(periods):
    rows = [[p["period"], p["opened"], p["closed"],
             "n/a" if p["avg_turnaround"] is None else p["avg_turnaround"],
             p["avg_sentiment"], p["top_category"] or "—"] for p in periods]
    return _table(["Period", "Opened", "Closed", "Avg turnaround (d)",
                   "Avg sentiment", "Top category"], rows)

def render(context) -> str:
    k = context["kpis"]
    p = PALETTE
    css = f"""
    :root{{color-scheme:light}}
    *{{box-sizing:border-box}}
    body{{margin:0;font-family:{FONT_STACK};color:{p['text']};background:{p['bg']};font-size:14px}}
    .wrap{{max-width:1080px;margin:0 auto;padding:24px}}
    header{{border-bottom:3px solid {p['brand']};padding-bottom:12px;margin-bottom:20px}}
    h1{{margin:0;font-size:22px;color:{p['brand_deep']}}}
    h2{{font-size:15px;color:{p['brand_deep']};margin:26px 0 10px;border-left:4px solid {p['brand']};padding-left:8px}}
    .sub{{color:{p['muted']};font-size:12px;margin-top:4px}}
    .banner{{display:inline-block;background:{p['warm']};color:#3a2410;font-weight:600;
      border-radius:4px;padding:2px 8px;font-size:11px;letter-spacing:.04em}}
    .tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
    .tile{{background:{p['surface']};border:1px solid {p['border']};border-radius:8px;padding:14px 16px}}
    .tv{{font-size:26px;font-weight:700;color:{p['brand_deep']}}}
    .tl{{color:{p['muted']};font-size:12px;margin-top:2px}}
    .card{{background:{p['surface']};border:1px solid {p['border']};border-radius:8px;padding:16px;margin-top:10px;overflow-x:auto}}
    .cols{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
    @media(max-width:720px){{.cols{{grid-template-columns:1fr}}}}
    table{{border-collapse:collapse;width:100%;font-size:13px}}
    th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid {p['border']}}}
    th{{background:{p['surface_2']};color:{p['brand_deep']};font-weight:600}}
    .muted{{color:{p['muted']}}}
    .chart .bl{{font-size:11px;fill:{p['text']}}} .chart .bv{{font-size:11px;fill:{p['muted']}}}
    footer{{margin-top:28px;color:{p['muted']};font-size:11px;border-top:1px solid {p['border']};padding-top:10px}}
    """
    lb = context["leaderboards"]
    tm_rows = [[t["individual"], t["marks"], t["weighted"],
                ", ".join(f"{escape(r)}×{n}" for r, n in t["reasons"].items())]
               for t in lb["troublemakers"]]
    eff_rows = [[e["person"], e["score"], e["quality"], e["turnaround"], e["volume"], e["recurrence"]]
                for e in context["effort"]]
    chg_rows = [[c.get("incident_id"), c.get("field"), c.get("old"), c.get("new"), c.get("detected_at")]
                for c in context["change_log"][-50:]]
    pseudo = ("<span class='sub'>Client names pseudonymized.</span>"
              if context["pseudonymized"] else "")
    tta = k["tracked_turnaround_avg"]
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Contoso Incident Report</title><style>{css}</style></head>
<body><div class="wrap">
<header><h1>Contoso Incident Report</h1>
<div class="sub">Generated {escape(context['generated_at'])} · v{escape(context['version'])}
· <span class="banner">INTERNAL ONLY</span> {pseudo}</div></header>

<div class="tiles">
{_tile('Total incidents', k['total'])}
{_tile('Open', k['open_count'])}
{_tile('Closed', k['by_status'].get('Closed', 0))}
{_tile('New this run', k['new_this_run'])}
{_tile('Updated this run', k['updated_this_run'])}
{_tile('Avg sentiment', k['avg_sentiment'])}
{_tile('Avg turnaround (d)', 'n/a' if tta is None else tta)}
</div>

<h2>Opened vs. closed — monthly</h2>
<div class="card">{_grouped_open_closed(context['periods']['month'])}</div>

<div class="cols">
<div><h2>Top categories</h2><div class="card">{_bars(lb['category_mix'], p['brand'])}</div></div>
<div><h2>Severity mix</h2><div class="card">{_bars(lb['severity_mix'], p['brand_deep'])}</div></div>
</div>
<div class="cols">
<div><h2>Top incident creators</h2><div class="card">{_bars(lb['creators'], p['brand'])}</div></div>
<div><h2>Top resolvers</h2><div class="card">{_bars(lb['resolvers'], p['warm'])}</div></div>
</div>

<h2>Troublemakers (marked at fault)</h2>
<div class="card">{_table(['Individual','Marks','Weighted','Reasons'], tm_rows) if tm_rows else "<p class='muted'>None recorded.</p>"}</div>

<h2>Positive contributors (effort score)</h2>
<div class="card">{_table(['Person','Score','Quality','Turnaround','Volume','Recurrence'], eff_rows) if eff_rows else "<p class='muted'>No closed incidents yet.</p>"}</div>

<h2>Weekly</h2><div class="card">{_period_table(context['periods']['week'])}</div>
<h2>Monthly</h2><div class="card">{_period_table(context['periods']['month'])}</div>
<h2>Yearly</h2><div class="card">{_period_table(context['periods']['year'])}</div>

<h2>Recent changes</h2>
<div class="card">{_table(['Incident','Field','Old','New','Detected'], chg_rows) if chg_rows else "<p class='muted'>No changes recorded.</p>"}</div>

<footer>Contoso Incident Report Scraper · internal use only · offline-generated.</footer>
</div></body></html>"""
    return html

def write_html(path, context) -> None:
    Path(path).write_text(render(context), encoding="utf-8")
```

- [ ] **Step 4: Run to verify it passes**

Run: `venv\Scripts\python.exe -m pytest tests/test_html_dashboard.py -q`
Expected: `2 passed`. (If the escaping test is over-strict for your markup, keep the assertions that no raw injected `<b>` tag appears in the body and that `&amp;`/`&lt;` are present; adjust the helper check but do NOT weaken escaping.)

- [ ] **Step 5: Commit**

```bash
git add incident_scraper/report/html_dashboard.py tests/test_html_dashboard.py
git commit -m "feat: self-contained HTML dashboard with inline-SVG charts"
```

---

### Task 8: `report/excel_writer.py` + `report_build.py` (CLI) + integration test

**Files:**
- Create: `incident_scraper/report/excel_writer.py`
- Create: `incident_scraper/report_build.py`
- Test: `tests/test_excel_writer.py`
- Test: `tests/test_report_build.py`

**Interfaces:**
- Produces:
  - `excel_writer.write_workbook(path, context) -> None` — sheets: `Cover`, `Raw Incidents`, `Fault Details`, `People`, `Trends`, `Weekly`, `Monthly`, `Yearly`, `Sentiment`, `Change Log`. Header row brand-filled + frozen; `Raw Incidents` has an autofilter. No crash on empty/null fields.
  - `report_build.build_report(output_dir, *, generated_at, version="1.0.0", pseudonymize=False, weights=None, reason_weights=None) -> dict` — loads store, builds context (pseudonymizing first if asked, writing the key), writes `incidents.xlsx` + `report.html` into `output_dir`, returns `{"xlsx":path,"html":path,"total":n}`.
  - `report_build.main(argv=None) -> int` — CLI: `--output`, `--pseudonymize`, `--version`; prints the two paths.

- [ ] **Step 1: Write the failing tests**

`tests/test_excel_writer.py`:
```python
from openpyxl import load_workbook
from incident_scraper.report.excel_writer import write_workbook

def _ctx():
    rec = {"incident_id": "101", "portal_id": "10001", "title": "SAMPLE-1",
           "client_name": "Sample Client A", "status": "Closed", "assigned_to": "R1",
           "severity": "Minor", "category": "Policy Breach", "discovered_by": "CSQA",
           "created_date": "2026-01-05", "created_by": "C1", "updated_by": "R1",
           "description": "d", "initial_review_results": "", "resolution_immediate_actions": "fixed",
           "fault_details": [{"individual": "X", "marked_by": "RevA", "fault": None,
                              "reason": "Negligence", "comment": ""}],
           "observed_closed_at": "2026-01-15",
           "sentiment": {"description": 0.0, "initial_review": 0.0, "resolution": 0.3,
                         "comments": 0.0, "overall": 0.1, "label": "positive"}}
    return {"generated_at": "2026-07-20 10:00", "version": "1.0.0", "pseudonymized": False,
            "records": [rec], "change_log": [],
            "kpis": {"total": 1, "by_status": {"Closed": 1}, "open_count": 0,
                     "new_this_run": 1, "updated_this_run": 0, "avg_sentiment": 0.1,
                     "tracked_turnaround_avg": 10.0},
            "periods": {"week": [], "month": [{"period": "2026-01", "opened": 1, "closed": 1,
                        "avg_turnaround": 10.0, "avg_sentiment": 0.1, "top_category": "Policy Breach"}],
                        "year": []},
            "leaderboards": {"creators": [("C1", 1)], "resolvers": [("R1", 1)],
                             "discoverers": [("CSQA", 1)], "category_mix": [("Policy Breach", 1)],
                             "severity_mix": [("Minor", 1)],
                             "troublemakers": [{"individual": "X", "marks": 1, "weighted": 3.0,
                                                "reasons": {"Negligence": 1}}]},
            "effort": [{"person": "R1", "quality": 1.0, "turnaround": 1.0, "volume": 1.0,
                        "recurrence": 1.0, "score": 100.0}]}

def test_workbook_sheets_and_content(tmp_path):
    out = tmp_path / "incidents.xlsx"
    write_workbook(out, _ctx())
    wb = load_workbook(out)
    for s in ["Cover", "Raw Incidents", "Fault Details", "People", "Trends",
              "Weekly", "Monthly", "Yearly", "Sentiment", "Change Log"]:
        assert s in wb.sheetnames
    raw = wb["Raw Incidents"]
    headers = [c.value for c in raw[1]]
    assert "incident_id" in headers and "status" in headers
    assert raw.cell(row=2, column=1).value == "101"
    faults = wb["Fault Details"]
    assert faults.cell(row=2, column=1).value == "101"   # incident id on the fault row
```

`tests/test_report_build.py`:
```python
from pathlib import Path
from incident_scraper.report_build import build_report

STORE = Path(__file__).parent / "fixtures" / "mini_store"

def test_build_report_writes_both(tmp_path):
    # copy the synthetic mini-store into tmp output dir
    import shutil
    out = tmp_path / "out"
    shutil.copytree(STORE, out)
    res = build_report(out, generated_at="2026-07-20 10:00", version="1.0.0")
    assert Path(res["xlsx"]).exists()
    assert Path(res["html"]).exists()
    assert res["total"] == 2
    html = Path(res["html"]).read_text("utf-8")
    assert "INTERNAL ONLY" in html and "http" not in html

def test_build_report_pseudonymized(tmp_path):
    import shutil, json
    out = tmp_path / "out"
    shutil.copytree(STORE, out)
    res = build_report(out, generated_at="2026-07-20 10:00", pseudonymize=True)
    html = Path(res["html"]).read_text("utf-8")
    assert "Sample Client A" not in html          # real client name replaced
    assert "Client-0" in html
    assert (out / "state" / "client_key.json").exists()
```

- [ ] **Step 2: Run to verify they fail**

Run: `venv\Scripts\python.exe -m pytest tests/test_excel_writer.py tests/test_report_build.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement the Excel writer**

`incident_scraper/report/excel_writer.py`:
```python
"""Branded multi-sheet .xlsx via openpyxl."""
from __future__ import annotations
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from .brand import PALETTE

_HDR_FILL = PatternFill("solid", fgColor=PALETTE["brand"].lstrip("#"))
_HDR_FONT = Font(bold=True, color="FFFFFF")
_TITLE_FONT = Font(bold=True, size=16, color=PALETTE["brand_deep"].lstrip("#"))

def _sheet(wb, title, headers, rows, *, autofilter=False):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.fill = _HDR_FILL; c.font = _HDR_FONT; c.alignment = Alignment(vertical="center")
    for r in rows:
        ws.append(r)
    ws.freeze_panes = "A2"
    for i, h in enumerate(headers, start=1):
        width = max(10, min(48, max([len(str(h))] + [len(str(r[i-1])) for r in rows if i-1 < len(r)] + [0]) + 2))
        ws.column_dimensions[get_column_letter(i)].width = width
    if autofilter and rows:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows)+1}"
    return ws

_RAW_COLS = ["incident_id", "portal_id", "title", "client_name", "status", "severity",
             "category", "discovered_by", "assigned_to", "created_date", "created_by",
             "updated_by", "observed_closed_at", "sentiment_overall", "sentiment_label"]

def write_workbook(path, context) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    k = context["kpis"]

    cover = wb.create_sheet("Cover")
    cover["A1"] = "Contoso Incident Report"; cover["A1"].font = _TITLE_FONT
    meta = [("Generated", context["generated_at"]), ("Version", context["version"]),
            ("Classification", "INTERNAL ONLY"),
            ("Client names", "pseudonymized" if context["pseudonymized"] else "as-is"),
            ("Total incidents", k["total"]), ("Open", k["open_count"]),
            ("Closed", k["by_status"].get("Closed", 0)),
            ("New this run", k["new_this_run"]), ("Updated this run", k["updated_this_run"]),
            ("Avg sentiment", k["avg_sentiment"]),
            ("Avg turnaround (days)", "n/a" if k["tracked_turnaround_avg"] is None else k["tracked_turnaround_avg"])]
    for i, (label, val) in enumerate(meta, start=3):
        cover[f"A{i}"] = label; cover[f"A{i}"].font = Font(bold=True)
        cover[f"B{i}"] = val
    cover.column_dimensions["A"].width = 24; cover.column_dimensions["B"].width = 40

    raw_rows = []
    for r in context["records"]:
        s = r.get("sentiment") or {}
        raw_rows.append([r.get("incident_id"), r.get("portal_id"), r.get("title"),
                         r.get("client_name"), r.get("status"), r.get("severity"),
                         r.get("category"), r.get("discovered_by"), r.get("assigned_to"),
                         r.get("created_date"), r.get("created_by"), r.get("updated_by"),
                         r.get("observed_closed_at"), s.get("overall"), s.get("label")])
    _sheet(wb, "Raw Incidents", _RAW_COLS, raw_rows, autofilter=True)

    fault_rows = []
    for r in context["records"]:
        for fd in (r.get("fault_details") or []):
            fault_rows.append([r.get("incident_id"), fd.get("individual"), fd.get("marked_by"),
                               fd.get("fault"), fd.get("reason"), fd.get("comment")])
    _sheet(wb, "Fault Details",
           ["incident_id", "individual", "marked_by", "fault", "reason", "comment"], fault_rows)

    lb = context["leaderboards"]
    people_rows = []
    people_rows.append(["— Creators —", "", ""])
    people_rows += [[n, c, ""] for n, c in lb["creators"]]
    people_rows.append(["— Resolvers —", "", ""])
    people_rows += [[n, c, ""] for n, c in lb["resolvers"]]
    people_rows.append(["— Effort score —", "score", ""])
    people_rows += [[e["person"], e["score"], f"q{e['quality']}/t{e['turnaround']}/v{e['volume']}/r{e['recurrence']}"]
                    for e in context["effort"]]
    people_rows.append(["— Troublemakers —", "weighted", "reasons"])
    people_rows += [[t["individual"], t["weighted"],
                     ", ".join(f"{rn}×{n}" for rn, n in t["reasons"].items())]
                    for t in lb["troublemakers"]]
    _sheet(wb, "People", ["name", "value", "detail"], people_rows)

    trend_rows = ([["Category", n, c] for n, c in lb["category_mix"]]
                  + [["Severity", n, c] for n, c in lb["severity_mix"]]
                  + [["Discovered By", n, c] for n, c in lb["discoverers"]])
    _sheet(wb, "Trends", ["dimension", "value", "count"], trend_rows)

    def period_rows(pkey):
        return [[p["period"], p["opened"], p["closed"],
                 "n/a" if p["avg_turnaround"] is None else p["avg_turnaround"],
                 p["avg_sentiment"], p["top_category"]] for p in context["periods"][pkey]]
    ph = ["period", "opened", "closed", "avg_turnaround_days", "avg_sentiment", "top_category"]
    _sheet(wb, "Weekly", ph, period_rows("week"))
    _sheet(wb, "Monthly", ph, period_rows("month"))
    _sheet(wb, "Yearly", ph, period_rows("year"))

    sent_rows = []
    for r in context["records"]:
        s = r.get("sentiment") or {}
        sent_rows.append([r.get("incident_id"), s.get("description"), s.get("initial_review"),
                          s.get("resolution"), s.get("comments"), s.get("overall"), s.get("label")])
    _sheet(wb, "Sentiment",
           ["incident_id", "description", "initial_review", "resolution", "comments", "overall", "label"],
           sent_rows)

    chg_rows = [[c.get("incident_id"), c.get("field"), c.get("old"), c.get("new"), c.get("detected_at")]
                for c in context["change_log"]]
    _sheet(wb, "Change Log", ["incident_id", "field", "old", "new", "detected_at"], chg_rows)

    wb.save(str(path))
```

- [ ] **Step 4: Implement the CLI**

`incident_scraper/report_build.py`:
```python
"""Build incidents.xlsx + report.html from the scrape store."""
from __future__ import annotations
import argparse
from datetime import date
from pathlib import Path

from .analysis.store_reader import load_records, load_change_log
from .report import pseudonymize as _ps
from .report.context import build_context
from .report.excel_writer import write_workbook
from .report.html_dashboard import write_html

def build_report(output_dir, *, generated_at, version="1.0.0",
                 pseudonymize=False, weights=None, reason_weights=None) -> dict:
    output_dir = Path(output_dir)
    records = load_records(output_dir)
    change_log = load_change_log(output_dir)
    if pseudonymize:
        mapping = _ps.build_map(records)
        _ps.write_key(output_dir, mapping)
        records = _ps.apply(records, mapping)
    ctx = build_context(records, change_log, generated_at=generated_at, version=version,
                        pseudonymized=pseudonymize, weights=weights, reason_weights=reason_weights)
    xlsx = output_dir / "incidents.xlsx"
    html = output_dir / "report.html"
    write_workbook(xlsx, ctx)
    write_html(html, ctx)
    return {"xlsx": str(xlsx), "html": str(html), "total": ctx["kpis"]["total"]}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the incident report (xlsx + html)")
    ap.add_argument("--output", default="output")
    ap.add_argument("--version", default="1.0.0")
    ap.add_argument("--pseudonymize", action="store_true",
                    help="replace client names with codes in the outputs")
    args = ap.parse_args(argv)
    res = build_report(args.output, generated_at=date.today().isoformat(),
                       version=args.version, pseudonymize=args.pseudonymize)
    print(f"Wrote {res['xlsx']}")
    print(f"Wrote {res['html']}")
    print(f"Incidents: {res['total']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run to verify they pass**

Run: `venv\Scripts\python.exe -m pytest tests/test_excel_writer.py tests/test_report_build.py -q`
Expected: `4 passed`.

- [ ] **Step 6: Full offline suite + real report smoke**

Run: `venv\Scripts\python.exe -m pytest -q` → all offline green (Plan 1 live tests auto-skip).
Then, if a real store exists from a Plan 1 run (`output/data/*.json`), generate a real report and confirm it opens:
`venv\Scripts\python.exe -m incident_scraper.report_build --output output`
Expected: prints the two paths; `incidents.xlsx` opens in Excel and `report.html` opens in a browser with **zero network requests** (check DevTools Network is empty). If no real store exists yet, note that and rely on the fixture-based tests.

- [ ] **Step 7: Commit**

```bash
git add incident_scraper/report/excel_writer.py incident_scraper/report_build.py tests/test_excel_writer.py tests/test_report_build.py
git commit -m "feat: Excel workbook writer + report build CLI (xlsx + html)"
```

---

## Self-Review (completed during planning)

**Spec coverage (Plan 2 scope):**
- Offline VADER sentiment (§8.1) → Task 2. Per-incident + overall; enrich attaches to records.
- Leaderboards: creators, troublemakers (reason-weighted), resolvers, discoverers, category/severity (§8.2) → Task 4.
- Effort composite, all 4 signals, transparent components, editable weights (§8.3) → Task 4.
- Weekly/Monthly/Yearly, opened vs closed, turnaround on tracked subset only (§7, §9) → Task 3 + context.
- Excel workbook, 10 sheets, branded, autofilter/frozen header (§9.1) → Task 8.
- Self-contained offline HTML dashboard, inline SVG, INTERNAL ONLY, no network (§9.2) → Task 7.
- Pseudonymize toggle + local key (§9.3) → Task 5 + wired in Task 8 CLI.
- Reads Plan 1 store → Task 1.

**Placeholder scan:** No TBD/TODO; every code step is complete runnable code with tests.

**Type consistency:** context dict shape (Task 6) is consumed identically by `html_dashboard.render` (Task 7) and `excel_writer.write_workbook` (Task 8) and produced by `report_build.build_report` (Task 8) — keys verified across tasks (`kpis`, `periods{week,month,year}`, `leaderboards{creators,resolvers,discoverers,category_mix,severity_mix,troublemakers}`, `effort`, `records`, `change_log`, `generated_at`, `version`, `pseudonymized`). `sentiment` dict keys (`description,initial_review,resolution,comments,overall,label`) consistent between Task 2 producer and Task 7/8 consumers. `effort` item keys (`person,quality,turnaround,volume,recurrence,score`) consistent Task 4 → 7/8. `troublemakers` item keys (`individual,marks,weighted,reasons`) consistent Task 4 → 7/8.

**PII:** every fixture/test uses synthetic names/clients/ids; outputs stamped INTERNAL ONLY; pseudonymize path tested; no real data introduced.

## Next plan
- **Plan 3 — GUI & Packaging:** settings dialog + per-field creds merge, PySide6 app wrapping scrape + report_build, distinct incident icon, PyInstaller spec + build bat, versioning.
