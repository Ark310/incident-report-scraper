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
