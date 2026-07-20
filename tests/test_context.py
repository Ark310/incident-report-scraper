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
