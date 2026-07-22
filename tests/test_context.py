from incident_scraper.report.context import build_context

def _rec(iid, status="Closed", created="2026-01-05", client="Sample Client A",
         sent_text="great fix, thorough"):
    return {"incident_id": iid, "status": status, "created_date": created,
            "client_name": client, "category": "Policy Breach", "severity": "Minor",
            "created_by": "Creator One", "assigned_to": "Resolver One",
            "updated_by": "Resolver One", "discovered_by": "CSQA",
            "description": "", "initial_review_results": "",
            "resolution_immediate_actions": sent_text, "fault_details": [],
            "first_seen": "2026-01-05", "title": f"T-{iid}"}

def _ctx(recs, **kw):
    return build_context(recs, [], generated_at="2026-07-20 10:00", version="1.0.1",
                         pseudonymized=False, today="2026-07-20", **kw)

def test_context_shape_and_no_turnaround():
    ctx = _ctx([_rec("1"), _rec("2", status="Review")])
    assert ctx["kpis"]["total"] == 2
    assert ctx["kpis"]["open_count"] == 1
    assert "tracked_turnaround_avg" not in ctx["kpis"]
    assert set(ctx["periods"]) == {"week", "month", "year"}
    assert "closed" not in ctx["periods"]["month"][0]
    for k in ("creators", "reason_mix", "client_mix", "troublemakers"):
        assert k in ctx["leaderboards"]
    assert set(ctx["backlog"]) == {"open_count", "oldest", "by_category",
                                   "by_severity", "by_assignee", "by_client"}
    assert ctx["backlog"]["open_count"] == 1
    assert ctx["today"] == "2026-07-20"

def test_context_exposes_resolved_weights():
    ctx = _ctx([_rec("1")], weights={"quality": 0.9})
    assert ctx["weights"]["effort"]["quality"] == 0.9
    assert ctx["weights"]["effort"]["volume"] == 0.25      # default filled in
    assert ctx["weights"]["reason"]["Negligence"] == 3.0
    assert ctx["weights"]["sentiment"]["resolution"] == 0.45
