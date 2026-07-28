"""What the app knows about the report already sitting on disk.

The manifest (last_report.json, written by report_build) is the good path but is not
required: a report built by an older version, or one whose manifest write failed,
still shows up via the file mtime. The bar degrades rather than claiming there is no
report when there plainly is one.

The report FILES are the source of truth for existence - a manifest with no files
beside it describes a report that is gone.
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

from ..report.brand import friendly_stamp


def read_last_report(output_dir) -> dict | None:
    out = Path(output_dir)
    html, xlsx = out / "report.html", out / "incidents.xlsx"
    if not html.exists() and not xlsx.exists():
        return None

    data = {}
    manifest = out / "last_report.json"
    try:
        if manifest.exists():
            loaded = json.loads(manifest.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
    except Exception:
        data = {}

    iso = data.get("generated_at")
    if not iso:
        src = html if html.exists() else xlsx
        iso = datetime.fromtimestamp(src.stat().st_mtime).isoformat(timespec="seconds")

    return {
        "generated_at": iso,
        "label": friendly_stamp(iso),
        "records": data.get("records"),
        "scope_label": data.get("scope_label") or "All time",
        "version": data.get("version"),
        "html": str(html) if html.exists() else "",
        "xlsx": str(xlsx) if xlsx.exists() else "",
        "dir": str(out),
    }
