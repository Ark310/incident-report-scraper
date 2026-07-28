import json
import pytest


def _cfg(tmp_path, **kw):
    cfg = {"output_dir": str(tmp_path), "workers": 2, "pseudonymize": False,
           "effort_weights": {}, "reason_weights": {}, "sentiment_weights": {},
           "open_last_on_startup": False, "window_geometry": None}
    cfg.update(kw)
    return cfg


def _store(tmp_path, *dates):
    data = tmp_path / "data"
    data.mkdir(parents=True, exist_ok=True)
    for i, d in enumerate(dates, start=1):
        (data / f"incident_{i}.json").write_text(json.dumps({
            "incident_id": str(i), "title": f"T{i}", "status": "Closed",
            "created_date": d, "description": "d", "fault_details": []}),
            encoding="utf-8")


def _with_report(tmp_path, **kw):
    (tmp_path / "report.html").write_text("<html></html>", encoding="utf-8")
    (tmp_path / "incidents.xlsx").write_bytes(b"x")
    payload = {"generated_at": "2026-07-27T10:54:11", "scope": "all",
               "scope_label": "All time", "records": 344, "version": "1.1.0",
               "html": str(tmp_path / "report.html"),
               "xlsx": str(tmp_path / "incidents.xlsx")}
    payload.update(kw)
    (tmp_path / "last_report.json").write_text(json.dumps(payload), encoding="utf-8")


@pytest.mark.gui
def test_main_window_builds(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    import incident_scraper
    w = MainWindow(cfg=_cfg(tmp_path))
    assert w.windowTitle().startswith("Contoso Incident Report")
    assert incident_scraper.APP_VERSION in w.version_pill.text()
    assert w.run_btn is not None
    assert w.log is not None


@pytest.mark.gui
def test_run_disabled_without_creds(qapp, monkeypatch, tmp_path):
    import incident_scraper.gui.main_window as mw
    monkeypatch.setattr(mw, "_load_credentials_safe", lambda: None)
    w = mw.MainWindow(cfg=_cfg(tmp_path))
    w.refresh_creds_status()
    assert "credential" in w.creds_label.text().lower()
    assert w.run_btn.isEnabled() is False


@pytest.mark.gui
def test_scope_defaults_to_all_time(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    _store(tmp_path, "2026-07-22")
    w = MainWindow(cfg=_cfg(tmp_path))
    assert w.rb_all.isChecked() is True
    assert w.scope_key() == "all"


@pytest.mark.gui
def test_scope_combos_are_populated_from_the_store(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    _store(tmp_path, "2026-07-22", "2025-12-31")
    w = MainWindow(cfg=_cfg(tmp_path))
    years = [w.year_combo.itemData(i) for i in range(w.year_combo.count())]
    assert years == ["2025", "2026"]
    w.rb_year.setChecked(True)
    w.year_combo.setCurrentIndex(years.index("2026"))
    assert w.scope_key() == "2026"
    w.rb_month.setChecked(True)
    months = [w.month_combo.itemData(i) for i in range(w.month_combo.count())]
    assert "2026-07" in months
    w.month_combo.setCurrentIndex(months.index("2026-07"))
    assert w.scope_key() == "2026-07"
    w.rb_day.setChecked(True)
    days = [w.day_combo.itemData(i) for i in range(w.day_combo.count())]
    assert days == ["2026-07-22"]
    assert w.scope_key() == "2026-07-22"


@pytest.mark.gui
def test_changing_the_year_repopulates_months_and_days(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    _store(tmp_path, "2026-07-22", "2025-12-31")
    w = MainWindow(cfg=_cfg(tmp_path))
    years = [w.year_combo.itemData(i) for i in range(w.year_combo.count())]
    w.year_combo.setCurrentIndex(years.index("2025"))
    assert [w.month_combo.itemData(i) for i in range(w.month_combo.count())] == ["2025-12"]
    assert [w.day_combo.itemData(i) for i in range(w.day_combo.count())] == ["2025-12-31"]


@pytest.mark.gui
def test_scope_selector_degrades_when_the_store_is_empty(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    w = MainWindow(cfg=_cfg(tmp_path))
    assert w.year_combo.count() == 0
    assert w.rb_year.isEnabled() is False
    assert w.scope_key() == "all"


@pytest.mark.gui
def test_progress_updates_bar_and_counters(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    w = MainWindow(cfg=_cfg(tmp_path))
    w._on_progress(3, 10, {"new": 1, "updated": 2, "unchanged": 0, "failed": 0})
    assert w.progress.value() == 3
    assert w.progress.maximum() == 10
    text = w.counts_label.text()
    assert "new 1" in text and "updated 2" in text and "failed 0" in text


@pytest.mark.gui
def test_progress_without_stats_still_moves_the_bar(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    w = MainWindow(cfg=_cfg(tmp_path))
    w._on_progress(2, 5, {})
    assert w.progress.value() == 2


@pytest.mark.gui
def test_log_lines_are_colour_coded_by_outcome(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow, _colour_for
    assert _colour_for("INFO [1/2] #7 T -> new") == "#1f7a4d"
    assert _colour_for("INFO [2/2] #8 T -> updated") == "#8a5a12"
    assert _colour_for("INFO [2/2] #8 T -> unchanged") == "#6b7480"
    assert _colour_for("WARNING [2/2] #9 T -> failed (TimeoutError)") == "#a32222"
    assert _colour_for("Discovering incidents (All tab)...") is None
    w = MainWindow(cfg=_cfg(tmp_path))
    w._append("INFO [1/2] #7 T -> new")
    assert "#7" in w.log.toPlainText()


@pytest.mark.gui
def test_log_escapes_markup_in_incident_titles(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    w = MainWindow(cfg=_cfg(tmp_path))
    w._append("INFO [1/1] #7 <b>bold</b> & co -> new")
    assert "<b>bold</b> & co" in w.log.toPlainText()


@pytest.mark.gui
def test_autoscroll_pauses_when_the_user_has_scrolled_up(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    w = MainWindow(cfg=_cfg(tmp_path))
    for i in range(200):
        w._append(f"INFO [{i}/200] #{i} T -> unchanged")
    bar = w.log.verticalScrollBar()
    assert bar.value() == bar.maximum()          # follows while at the bottom
    bar.setValue(0)
    w._append("INFO [201/200] #201 T -> new")
    assert bar.value() == 0                      # stays put while reading


@pytest.mark.gui
def test_last_report_bar_shows_the_timestamp_and_enables_the_buttons(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    _with_report(tmp_path)
    w = MainWindow(cfg=_cfg(tmp_path))
    assert "Mon 27 Jul 2026, 10:54 AM" in w.last_label.text()
    assert "344 incidents" in w.last_label.text()
    assert w.open_html_btn.isEnabled() is True
    assert w.open_xlsx_btn.isEnabled() is True
    assert w.open_dir_btn.isEnabled() is True


@pytest.mark.gui
def test_last_report_bar_shows_a_scoped_build(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    _with_report(tmp_path, scope="2026-07", scope_label="July 2026", records=42)
    w = MainWindow(cfg=_cfg(tmp_path))
    assert "July 2026" in w.last_label.text()


@pytest.mark.gui
def test_open_buttons_disabled_when_nothing_has_been_generated(qapp, tmp_path):
    from incident_scraper.gui.main_window import MainWindow
    w = MainWindow(cfg=_cfg(tmp_path))
    assert "No report generated yet" in w.last_label.text()
    assert w.open_html_btn.isEnabled() is False
    assert w.open_xlsx_btn.isEnabled() is False
    assert w.open_dir_btn.isEnabled() is False


@pytest.mark.gui
def test_auto_open_is_off_by_default(qapp, tmp_path, monkeypatch):
    import incident_scraper.gui.main_window as mw
    opened = []
    monkeypatch.setattr(mw, "_open_path", opened.append)
    _with_report(tmp_path)
    mw.MainWindow(cfg=_cfg(tmp_path))
    assert opened == []


@pytest.mark.gui
def test_auto_open_opens_the_report_when_enabled(qapp, tmp_path, monkeypatch):
    import incident_scraper.gui.main_window as mw
    opened = []
    monkeypatch.setattr(mw, "_open_path", opened.append)
    _with_report(tmp_path)
    mw.MainWindow(cfg=_cfg(tmp_path, open_last_on_startup=True))
    assert opened and opened[0].endswith("report.html")


@pytest.mark.gui
def test_auto_open_is_silent_when_the_report_is_missing(qapp, tmp_path, monkeypatch):
    import incident_scraper.gui.main_window as mw
    opened = []
    monkeypatch.setattr(mw, "_open_path", opened.append)
    mw.MainWindow(cfg=_cfg(tmp_path, open_last_on_startup=True))
    assert opened == []


@pytest.mark.gui
def test_failure_is_reported_without_leaving_the_buttons_disabled(qapp, tmp_path, monkeypatch):
    import incident_scraper.gui.main_window as mw
    shown = {}
    monkeypatch.setattr(mw.QMessageBox, "warning",
                        lambda parent, title, text, *a, **k: shown.setdefault("msg", text))
    w = mw.MainWindow(cfg=_cfg(tmp_path))
    w._on_failed("EmptyScopeError: No incidents created in January 2020 - nothing to report.")
    assert "January 2020" in shown["msg"]
    assert w.run_btn.isEnabled() is True
    assert w.report_btn.isEnabled() is True
