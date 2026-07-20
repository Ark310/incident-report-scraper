"""Branded multi-sheet .xlsx via openpyxl."""
from __future__ import annotations
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from .brand import PALETTE

_HDR_FILL = PatternFill("solid", fgColor=PALETTE["brand"].lstrip("#"))
_HDR_FONT = Font(bold=True, color="FFFFFF")
_TITLE_FONT = Font(bold=True, size=16, color=PALETTE["brand_deep"].lstrip("#"))

def _sheet(wb, title, headers, rows, *, autofilter=False):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.fill = _HDR_FILL; c.font = _HDR_FONT; c.alignment = Alignment(vertical="center")
    for r in rows:
        ws.append(r)
    ws.freeze_panes = "A2"
    for i, h in enumerate(headers, start=1):
        width = max(10, min(48, max([len(str(h))] + [len(str(r[i-1])) for r in rows if i-1 < len(r)] + [0]) + 2))
        ws.column_dimensions[get_column_letter(i)].width = width
    if autofilter and rows:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows)+1}"
    return ws

_RAW_COLS = ["incident_id", "portal_id", "title", "client_name", "status", "severity",
             "category", "discovered_by", "assigned_to", "created_date", "created_by",
             "updated_by", "observed_closed_at", "sentiment_overall", "sentiment_label"]

def write_workbook(path, context) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    k = context["kpis"]

    cover = wb.create_sheet("Cover")
    cover["A1"] = "Contoso Incident Report"; cover["A1"].font = _TITLE_FONT
    meta = [("Generated", context["generated_at"]), ("Version", context["version"]),
            ("Classification", "INTERNAL ONLY"),
            ("Client names", "pseudonymized" if context["pseudonymized"] else "as-is"),
            ("Total incidents", k["total"]), ("Open", k["open_count"]),
            ("Closed", k["by_status"].get("Closed", 0)),
            ("New this run", k["new_this_run"]), ("Updated this run", k["updated_this_run"]),
            ("Avg sentiment", k["avg_sentiment"]),
            ("Avg turnaround (days)", "n/a" if k["tracked_turnaround_avg"] is None else k["tracked_turnaround_avg"])]
    for i, (label, val) in enumerate(meta, start=3):
        cover[f"A{i}"] = label; cover[f"A{i}"].font = Font(bold=True)
        cover[f"B{i}"] = val
    cover.column_dimensions["A"].width = 24; cover.column_dimensions["B"].width = 40

    raw_rows = []
    for r in context["records"]:
        s = r.get("sentiment") or {}
        raw_rows.append([r.get("incident_id"), r.get("portal_id"), r.get("title"),
                         r.get("client_name"), r.get("status"), r.get("severity"),
                         r.get("category"), r.get("discovered_by"), r.get("assigned_to"),
                         r.get("created_date"), r.get("created_by"), r.get("updated_by"),
                         r.get("observed_closed_at"), s.get("overall"), s.get("label")])
    _sheet(wb, "Raw Incidents", _RAW_COLS, raw_rows, autofilter=True)

    fault_rows = []
    for r in context["records"]:
        for fd in (r.get("fault_details") or []):
            fault_rows.append([r.get("incident_id"), fd.get("individual"), fd.get("marked_by"),
                               fd.get("fault"), fd.get("reason"), fd.get("comment")])
    _sheet(wb, "Fault Details",
           ["incident_id", "individual", "marked_by", "fault", "reason", "comment"], fault_rows)

    lb = context["leaderboards"]
    people_rows = []
    people_rows.append(["— Creators —", "", ""])
    people_rows += [[n, c, ""] for n, c in lb["creators"]]
    people_rows.append(["— Resolvers —", "", ""])
    people_rows += [[n, c, ""] for n, c in lb["resolvers"]]
    people_rows.append(["— Effort score —", "score", ""])
    people_rows += [[e["person"], e["score"], f"q{e['quality']}/t{e['turnaround']}/v{e['volume']}/r{e['recurrence']}"]
                    for e in context["effort"]]
    people_rows.append(["— Troublemakers —", "weighted", "reasons"])
    people_rows += [[t["individual"], t["weighted"],
                     ", ".join(f"{rn}×{n}" for rn, n in t["reasons"].items())]
                    for t in lb["troublemakers"]]
    _sheet(wb, "People", ["name", "value", "detail"], people_rows)

    trend_rows = ([["Category", n, c] for n, c in lb["category_mix"]]
                  + [["Severity", n, c] for n, c in lb["severity_mix"]]
                  + [["Discovered By", n, c] for n, c in lb["discoverers"]])
    _sheet(wb, "Trends", ["dimension", "value", "count"], trend_rows)

    def period_rows(pkey):
        return [[p["period"], p["opened"], p["closed"],
                 "n/a" if p["avg_turnaround"] is None else p["avg_turnaround"],
                 p["avg_sentiment"], p["top_category"]] for p in context["periods"][pkey]]
    ph = ["period", "opened", "closed", "avg_turnaround_days", "avg_sentiment", "top_category"]
    _sheet(wb, "Weekly", ph, period_rows("week"))
    _sheet(wb, "Monthly", ph, period_rows("month"))
    _sheet(wb, "Yearly", ph, period_rows("year"))

    sent_rows = []
    for r in context["records"]:
        s = r.get("sentiment") or {}
        sent_rows.append([r.get("incident_id"), s.get("description"), s.get("initial_review"),
                          s.get("resolution"), s.get("comments"), s.get("overall"), s.get("label")])
    _sheet(wb, "Sentiment",
           ["incident_id", "description", "initial_review", "resolution", "comments", "overall", "label"],
           sent_rows)

    chg_rows = [[c.get("incident_id"), c.get("field"), c.get("old"), c.get("new"), c.get("detected_at")]
                for c in context["change_log"]]
    _sheet(wb, "Change Log", ["incident_id", "field", "old", "new", "detected_at"], chg_rows)

    wb.save(str(path))
