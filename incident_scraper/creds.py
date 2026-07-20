"""Load portal credentials. Password comes from the SAME keyring entry the KB
scraper uses (service ContosoKBScraper-TicketPortal, keyed by username) so the
user never re-enters it. Non-secret settings come from a local JSON file, falling
back to the KB scraper's ticket_settings.json on first run. Password is never
written anywhere."""
from __future__ import annotations
import json
import os
from pathlib import Path
import keyring

KEYRING_SERVICE = "ContosoKBScraper-TicketPortal"
DEFAULT_BASE = "https://portal.contoso.example"
KB_SETTINGS = Path(os.environ.get(
    "KB_TICKET_SETTINGS",
    r"C:\Users\USER\OneDrive"
    r"\Documents\Knowledge Base\scraper\state\ticket_settings.json"))

def _read_settings(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}

def load_credentials(settings_path: str | None = None) -> tuple[str, str, str]:
    data = {}
    if settings_path and Path(settings_path).exists():
        data = _read_settings(Path(settings_path))
    if not data.get("username") and KB_SETTINGS.exists():
        data = _read_settings(KB_SETTINGS)
    base = (data.get("portal_url") or DEFAULT_BASE).rstrip("/")
    username = data.get("username")
    if not username:
        raise RuntimeError("No portal username found; configure credentials first.")
    password = keyring.get_password(KEYRING_SERVICE, username)
    if not password:
        raise RuntimeError("No portal password in keyring for this username.")
    return base, username, password
