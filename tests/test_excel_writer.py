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
