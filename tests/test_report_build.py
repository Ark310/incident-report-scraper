from pathlib import Path
from incident_scraper.report_build import build_report

STORE = Path(__file__).parent / "fixtures" / "mini_store"

def test_build_report_writes_both(tmp_path):
    # copy the synthetic mini-store into tmp output dir
    import shutil
    out = tmp_path / "out"
    shutil.copytree(STORE, out)
    res = build_report(out, generated_at="2026-07-20 10:00", version="1.0.0", today="2026-07-20")
    assert Path(res["xlsx"]).exists()
    assert Path(res["html"]).exists()
    assert res["total"] == 2
    html = Path(res["html"]).read_text("utf-8")
    assert "INTERNAL ONLY" in html and "http" not in html

def test_build_report_pseudonymized(tmp_path):
    import shutil, json
    out = tmp_path / "out"
    shutil.copytree(STORE, out)
    res = build_report(out, generated_at="2026-07-20 10:00", pseudonymize=True, today="2026-07-20")
    html = Path(res["html"]).read_text("utf-8")
    assert "Sample Client A" not in html          # real client name replaced
    assert "Client-0" in html
    assert (out / "state" / "client_key.json").exists()
    # xlsx must also be scrubbed — including the title column, which embeds the
    # client name (e.g. "SAMPLE-1 - Sample Client A - ...")
    from openpyxl import load_workbook
    wb = load_workbook(res["xlsx"])
    raw = wb["Raw Incidents"]
    cells = " ".join(str(c.value) for row in raw.iter_rows() for c in row if c.value)
    assert "Sample Client A" not in cells and "Sample Client B" not in cells
    assert "Client-0" in cells

def test_pseudonymize_scrubs_change_log_in_both_outputs(tmp_path):
    import json
    from openpyxl import load_workbook
    out = tmp_path / "out"
    (out / "data").mkdir(parents=True)
    (out / "state").mkdir(parents=True)
    (out / "data" / "incident_1.json").write_text(json.dumps({
        "incident_id": "1", "client_name": "Sample Client A", "status": "Closed",
        "title": "T - Sample Client A - x", "created_date": "2026-01-01",
        "fault_details": []}), encoding="utf-8")
    # a change-log row whose diff values embed the real client name
    (out / "state" / "change_log.jsonl").write_text(json.dumps({
        "incident_id": "1", "field": "title", "old": "T - Sample Client A - x",
        "new": "T2 - Sample Client A - y", "detected_at": "2026-01-02"}) + "\n",
        encoding="utf-8")
    res = build_report(out, generated_at="2026-07-20 10:00", pseudonymize=True, today="2026-07-20")
    html = Path(res["html"]).read_text("utf-8")
    wb = load_workbook(res["xlsx"])
    changelog = " ".join(str(c.value) for row in wb["Change Log"].iter_rows()
                         for c in row if c.value)
    assert "Sample Client A" not in html
    assert "Sample Client A" not in changelog
    assert "Client-001" in changelog

def test_build_report_replaces_stale_outputs(tmp_path):
    import shutil
    out = tmp_path / "out"
    shutil.copytree(STORE, out)
    (out / "incidents.xlsx").write_text("STALE", encoding="utf-8")
    (out / "report.html").write_text("STALE", encoding="utf-8")
    res = build_report(out, generated_at="2026-07-20 10:00", today="2026-07-20")
    assert "STALE" not in Path(res["html"]).read_text("utf-8")
    assert Path(res["xlsx"]).stat().st_size > 100     # real workbook, not the stub
