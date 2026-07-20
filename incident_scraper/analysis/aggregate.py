"""Time-based rollups (week/month/year) and turnaround, from ISO date fields."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date

def _parse(d: str | None) -> date | None:
    if not d:
        return None
    try:
        y, m, dd = (int(x) for x in str(d).split("-")[:3])
        return date(y, m, dd)
    except Exception:
        return None

def turnaround_days(rec: dict) -> int | None:
    a, b = _parse(rec.get("created_date")), _parse(rec.get("observed_closed_at"))
    if a and b:
        return (b - a).days
    return None

def period_key(date_str: str | None, period: str) -> str | None:
    d = _parse(date_str)
    if not d:
        return None
    if period == "year":
        return f"{d.year:04d}"
    if period == "month":
        return f"{d.year:04d}-{d.month:02d}"
    if period == "week":
        iso = d.isocalendar()
        return f"{iso[0]:04d}-W{iso[1]:02d}"
    raise ValueError(f"bad period: {period}")

def period_summary(records: list[dict], period: str) -> list[dict]:
    opened = defaultdict(int)
    closed = defaultdict(int)
    cats = defaultdict(Counter)
    sent = defaultdict(list)
    ta = defaultdict(list)
    for r in records:
        ok = period_key(r.get("created_date"), period)
        if ok:
            opened[ok] += 1
            if r.get("category"):
                cats[ok][r["category"]] += 1
            sent[ok].append((r.get("sentiment") or {}).get("overall", 0.0))
        ck = period_key(r.get("observed_closed_at"), period)
        if ck:
            closed[ck] += 1
            t = turnaround_days(r)
            if t is not None:
                ta[ck].append(t)
    keys = sorted(set(opened) | set(closed))
    rows = []
    for k in keys:
        s = sent.get(k) or []
        t = ta.get(k) or []
        rows.append({
            "period": k,
            "opened": opened.get(k, 0),
            "closed": closed.get(k, 0),
            "avg_turnaround": round(sum(t) / len(t), 1) if t else None,
            "avg_sentiment": round(sum(s) / len(s), 4) if s else 0.0,
            "top_category": cats[k].most_common(1)[0][0] if cats.get(k) else None,
        })
    return rows
