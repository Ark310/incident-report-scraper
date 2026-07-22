from openpyxl import load_workbook
from incident_scraper.report.excel_writer import write_workbook

def _ctx():
    rec = {"incident_id": "101", "portal_id": "10001", "title": "T-101",
           "client_name": "Sample Client A", "status": "Review", "assigned_to": None,
           "severity": "Minor", "category": "Policy Breach", "discovered_by": "CSQA",
           "created_date": "2026-01-05", "created_by": "Creator One",
           "updated_by": "Resolver One", "description": "d",
           "initial_review_results": "", "resolution_immediate_actions": "fixed",
           "fault_details": [{"individual": "Person X", "marked_by": "Reviewer A",
                              "fault": None, "reason": "Negligence", "comment": ""}],
           "sentiment": {"description": 0.0, "initial_review": 0.0, "resolution": 0.3,
                         "comments": 0.0, "overall": 0.1, "label": "positive"}}
    return {
        "generated_at": "2026-07-20 10:00", "version": "1.0.1", "pseudonymized": False,
        "today": "2026-07-20", "records": [rec],
        "change_log": [{"incident_id": "101", "field": "status", "old": "New",
                        "new": "Review", "detected_at": "2026-07-20"}],
        "weights": {"effort": {"quality": 0.45, "volume": 0.25, "recurrence": 0.30},
                    "reason": {"Negligence": 3.0},
                    "sentiment": {"description": 0.25, "initial_review": 0.20,
                                  "resolution": 0.45, "comments": 0.10}},
        "kpis": {"total": 1, "by_status": {"Review": 1}, "open_count": 1,
                 "new_this_run": 1, "updated_this_run": 1, "avg_sentiment": 0.1},
        "periods": {"week": [], "month": [{"period": "2026-01", "opened": 1,
                    "avg_sentiment": 0.1, "top_category": "Policy Breach"}], "year": []},
        "leaderboards": {"creators": [("Creator One", 1)], "resolvers": [],
                         "discoverers": [("CSQA", 1)], "category_mix": [("Policy Breach", 1)],
                         "severity_mix": [("Minor", 1)], "reason_mix": [("Negligence", 1)],
                         "client_mix": [("Sample Client A", 1)],
                         "troublemakers": [{"individual": "Person X", "marks": 1,
                                            "weighted": 3.0, "reasons": {"Negligence": 1}}]},
        "effort": [],
        "backlog": {"open_count": 1,
                    "oldest": [{"incident_id": "101", "age_days": 196, "status": "Review",
                                "category": "Policy Breach", "severity": "Minor",
                                "assigned_to": None, "client_name": "Sample Client A",
                                "title": "T-101"}],
                    "by_category": [("Policy Breach", 1)], "by_severity": [("Minor", 1)],
                    "by_assignee": [("(unassigned)", 1)], "by_client": [("Sample Client A", 1)]},
    }

def test_workbook_sheets_and_content(tmp_path):
    out = tmp_path / "incidents.xlsx"
    write_workbook(out, _ctx())
    wb = load_workbook(out)
    for s in ["Cover", "Raw Incidents", "Fault Details", "People", "Trends", "Backlog",
              "Weekly", "Monthly", "Yearly", "Sentiment", "Methodology", "Change Log"]:
        assert s in wb.sheetnames
    raw = wb["Raw Incidents"]
    headers = [c.value for c in raw[1]]
    assert "incident_id" in headers and "status" in headers
    assert "observed_closed_at" not in headers
    assert raw.cell(row=2, column=1).value == "101"
    assert [c.value for c in wb["Monthly"][1]] == ["period", "opened", "avg_sentiment", "top_category"]
    backlog_headers = [c.value for c in wb["Backlog"][1]]
    assert "age_days" in backlog_headers
    assert wb["Backlog"].cell(row=2, column=2).value == 196
    meth = " ".join(str(c.value) for row in wb["Methodology"].iter_rows() for c in row if c.value)
    assert "quality" in meth and "0.45" in meth
    assert wb["Fault Details"].cell(row=2, column=1).value == "101"
