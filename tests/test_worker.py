import logging
from incident_scraper.gui import worker

def test_log_bridge_forwards_records():
    seen = []
    handler = worker.install_log_bridge(seen.append)
    try:
        logging.getLogger("incident_scraper").warning("hello %s", "world")
        assert any("hello world" in m for m in seen)
    finally:
        logging.getLogger("incident_scraper").removeHandler(handler)

def test_worker_report_only_skips_scrape(monkeypatch):
    import incident_scraper.gui.worker as w
    calls = {"scrape": 0, "report": 0}
    def no_scrape(*a, **k):
        calls["scrape"] += 1
        raise AssertionError("scrape must not run when do_scrape=False")
    def fake_report(*a, **k):
        calls["report"] += 1
        return {"xlsx": "x", "html": "h", "total": 0}
    monkeypatch.setattr(w, "scrape", no_scrape)
    monkeypatch.setattr(w, "build_report", fake_report)
    wk = w.ReportWorker(output_dir="out", do_scrape=False, do_report=True)
    wk.run()   # emits finished with no connected slots -> harmless no-op
    assert calls == {"scrape": 0, "report": 1}

def test_worker_constructs_without_qapp():
    # ReportWorker is a QObject but must be importable/constructible for wiring.
    w = worker.ReportWorker(output_dir="out", run_date="2026-07-20",
                            workers=2, do_report=True, pseudonymize=False)
    assert w.output_dir == "out" and w.do_report is True

def test_worker_forwards_weights(monkeypatch):
    import incident_scraper.gui.worker as w
    seen = {}
    monkeypatch.setattr(w, "build_report", lambda *a, **k: seen.update(k) or
                        {"xlsx": "x", "html": "h", "total": 0})
    wk = w.ReportWorker(output_dir="out", do_scrape=False, do_report=True,
                        weights={"quality": 0.9}, reason_weights={"X": 2.0},
                        sentiment_weights={"resolution": 0.8})
    wk.run()
    assert seen["weights"] == {"quality": 0.9}
    assert seen["reason_weights"] == {"X": 2.0}
    assert seen["sentiment_weights"] == {"resolution": 0.8}

def test_progress_signal_carries_stats():
    from incident_scraper.gui.worker import ReportWorker
    w = ReportWorker(output_dir="out", do_scrape=False, do_report=False)
    got = []
    w.progress.connect(lambda d, t, st: got.append((d, t, st)))
    w.progress.emit(3, 10, {"new": 1, "updated": 2, "unchanged": 0, "failed": 0})
    assert got == [(3, 10, {"new": 1, "updated": 2, "unchanged": 0, "failed": 0})]
