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
