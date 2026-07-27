import incident_scraper

def test_version():
    assert incident_scraper.APP_VERSION == "1.1.0"

def test_version_is_1_1_0():
    import incident_scraper
    assert incident_scraper.APP_VERSION == "1.1.0"
