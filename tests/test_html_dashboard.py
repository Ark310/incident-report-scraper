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
