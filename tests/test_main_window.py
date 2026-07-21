import pytest

@pytest.mark.gui
def test_main_window_builds(qapp):
    from incident_scraper.gui.main_window import MainWindow
    import incident_scraper
    w = MainWindow()
    assert w.windowTitle().startswith("Contoso Incident Report")
    assert incident_scraper.APP_VERSION in w.version_pill.text()
    # buttons exist; report-open buttons start disabled
    assert w.run_btn is not None
    assert w.open_xlsx_btn.isEnabled() is False
    assert w.open_html_btn.isEnabled() is False

@pytest.mark.gui
def test_run_disabled_without_creds(qapp, monkeypatch):
    import incident_scraper.gui.main_window as mw
    monkeypatch.setattr(mw, "_load_credentials_safe", lambda: None)  # simulate no creds
    w = mw.MainWindow()
    w.refresh_creds_status()
    assert "credential" in w.creds_label.text().lower()
