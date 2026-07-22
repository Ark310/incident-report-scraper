"""Build incidents.xlsx + report.html from the scrape store."""
from __future__ import annotations
import argparse
from datetime import date
from pathlib import Path

from .analysis.store_reader import load_records, load_change_log
from .report import pseudonymize as _ps
from .report.context import build_context
from .report.excel_writer import write_workbook
from .report.html_dashboard import write_html

def build_report(output_dir, *, generated_at, version="1.0.1",
                 pseudonymize=False, weights=None, reason_weights=None,
                 sentiment_weights=None, today=None) -> dict:
    output_dir = Path(output_dir)
    today = today or date.today().isoformat()
    records = load_records(output_dir)
    change_log = load_change_log(output_dir)
    if pseudonymize:
        mapping = _ps.build_map(records)
        _ps.write_key(output_dir, mapping)
        records = _ps.apply(records, mapping)
        change_log = _ps.apply_change_log(change_log, mapping)
    ctx = build_context(records, change_log, generated_at=generated_at, version=version,
                        pseudonymized=pseudonymize, today=today, weights=weights,
                        reason_weights=reason_weights, sentiment_weights=sentiment_weights)
    xlsx = output_dir / "incidents.xlsx"
    html = output_dir / "report.html"
    for stale in (xlsx, html):          # never leave a previous version alongside the new one
        try:
            stale.unlink()
        except FileNotFoundError:
            pass
    write_workbook(xlsx, ctx)
    write_html(html, ctx)
    return {"xlsx": str(xlsx), "html": str(html), "total": ctx["kpis"]["total"]}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the incident report (xlsx + html)")
    ap.add_argument("--output", default="output")
    ap.add_argument("--version", default="1.0.1")
    ap.add_argument("--pseudonymize", action="store_true",
                    help="replace client names with codes in the outputs")
    args = ap.parse_args(argv)
    res = build_report(args.output, generated_at=date.today().isoformat(),
                       version=args.version, pseudonymize=args.pseudonymize)
    print(f"Wrote {res['xlsx']}")
    print(f"Wrote {res['html']}")
    print(f"Incidents: {res['total']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
