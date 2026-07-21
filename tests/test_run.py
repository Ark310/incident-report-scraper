import json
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
                       "unchanged": 0, "failed": 0, "failed_ids": []}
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

async def test_empty_parse_is_failed_not_stored(tmp_path):
    """A detail page that didn't render (no detail-only fields) must be counted as
    failed and NOT written, even when list-row data (created_on) is present."""
    rows = [{"incident_id": "1", "created_on": "07/01/2026"}]
    empty = {"1": {"fields": {}, "dropdowns": {}, "textareas": {}, "faults": [], "title": ""}}
    summary = await scrape(tmp_path, "2026-07-17", portal_ops=FakeOps(rows, empty))
    assert summary["failed"] == 1
    assert summary["failed_ids"] == ["1"]
    assert summary["new"] == 0
    assert not (tmp_path / "data" / "incident_1.json").exists()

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

def test_main_returns_2_on_credentials_error(monkeypatch):
    import incident_scraper.run as run
    def boom(*_a, **_k):
        raise RuntimeError("No portal username found; configure credentials first.")
    monkeypatch.setattr(run, "load_credentials", boom)
    assert run.main(["--output", "unused"]) == 2
