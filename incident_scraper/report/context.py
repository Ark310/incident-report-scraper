"""Assemble the single ReportContext consumed by both writers."""
from __future__ import annotations
from collections import Counter
from statistics import mean
from ..analysis import sentiment as _sent
from ..analysis import aggregate as _agg
from ..analysis import scoring as _score
from ..analysis import backlog as _backlog

_CLOSED = "Closed"

def build_context(records, change_log, *, generated_at, version, pseudonymized,
                  today, weights=None, reason_weights=None,
                  sentiment_weights=None) -> dict:
    eff_w = {**_score._DEFAULT_WEIGHTS, **(weights or {})}
    rsn_w = {**_score._DEFAULT_REASON_WEIGHTS, **(reason_weights or {})}
    snt_w = {**_sent._WEIGHTS, **(sentiment_weights or {})}

    _sent.enrich(records, snt_w)
    by_status = Counter((r.get("status") or "Unknown") for r in records)
    sentiments = [(r.get("sentiment") or {}).get("overall", 0.0) for r in records]

    first_seens = [r.get("first_seen") for r in records if r.get("first_seen")]
    latest_first = max(first_seens) if first_seens else None
    new_this_run = sum(1 for r in records if r.get("first_seen") == latest_first) if latest_first else 0
    detected = [e.get("detected_at") for e in change_log if e.get("detected_at")]
    latest_detected = max(detected) if detected else None
    updated_this_run = len({e.get("incident_id") for e in change_log
                            if e.get("detected_at") == latest_detected and e.get("incident_id")}) if latest_detected else 0

    return {
        "generated_at": generated_at,
        "version": version,
        "pseudonymized": pseudonymized,
        "today": today,
        "records": records,
        "change_log": change_log,
        "weights": {"effort": eff_w, "reason": rsn_w, "sentiment": snt_w},
        "kpis": {
            "total": len(records),
            "by_status": dict(by_status),
            "open_count": sum(v for k, v in by_status.items() if k != _CLOSED),
            "new_this_run": new_this_run,
            "updated_this_run": updated_this_run,
            "avg_sentiment": round(mean(sentiments), 4) if sentiments else 0.0,
        },
        "periods": {p: _agg.period_summary(records, p) for p in ("week", "month", "year")},
        "leaderboards": {
            "creators": _score.creators(records),
            "resolvers": _score.resolvers(records),
            "discoverers": _score.discoverers(records),
            "category_mix": _score.category_mix(records),
            "severity_mix": _score.severity_mix(records),
            "reason_mix": _score.reason_mix(records),
            "client_mix": _score.client_mix(records),
            "troublemakers": _score.troublemakers(records, rsn_w),
        },
        "effort": _score.effort_scores(records, eff_w),
        "backlog": {
            "open_count": len(_backlog.open_incidents(records)),
            "oldest": _backlog.oldest_open(records, today, limit=20),
            "by_category": _backlog.backlog_by(records, "category"),
            "by_severity": _backlog.backlog_by(records, "severity"),
            "by_assignee": _backlog.backlog_by(records, "assigned_to"),
            "by_client": _backlog.backlog_by(records, "client_name"),
        },
    }
