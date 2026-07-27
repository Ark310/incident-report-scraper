"""Assemble the single ReportContext consumed by both writers.

Aggregation is separated from sentiment enrichment so it can run once per filter
slice. Enrichment is the expensive VADER step and mutates records, so it happens
exactly once for the whole build (see spec §4.2).
"""
from __future__ import annotations
from collections import Counter
from statistics import mean
from ..analysis import sentiment as _sent
from ..analysis import aggregate as _agg
from ..analysis import scoring as _score
from ..analysis import backlog as _backlog
from ..analysis import slices as _slices

_CLOSED = "Closed"
_CHANGE_LOG_TAIL = 50


def _run_markers(records, change_log):
    """The most recent scrape's markers, computed over the FULL record set.

    Slices reuse these instead of re-deriving them from their own subset: without
    that, an old month would report its own last-touched date as "this run".
    """
    first_seens = [r.get("first_seen") for r in records if r.get("first_seen")]
    detected = [e.get("detected_at") for e in change_log if e.get("detected_at")]
    return (max(first_seens) if first_seens else None,
            max(detected) if detected else None)


def _aggregate(records, change_log, *, today, eff_w, rsn_w,
               latest_first, latest_detected) -> dict:
    """Pure aggregation over an ALREADY-ENRICHED record list.

    Does no sentiment work, so it is safe (and cheap) to call once per slice.
    """
    by_status = Counter((r.get("status") or "Unknown") for r in records)
    sentiments = [(r.get("sentiment") or {}).get("overall", 0.0) for r in records]
    new_this_run = (sum(1 for r in records if r.get("first_seen") == latest_first)
                    if latest_first else 0)
    updated_this_run = (len({e.get("incident_id") for e in change_log
                             if e.get("detected_at") == latest_detected
                             and e.get("incident_id")})
                        if latest_detected else 0)
    return {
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


def build_slices(records, change_log, *, today, eff_w, rsn_w) -> dict[str, dict]:
    """{slice_key: payload}. Records MUST already be enriched."""
    latest_first, latest_detected = _run_markers(records, change_log)
    by_incident: dict[str, list[dict]] = {}
    for entry in change_log:
        by_incident.setdefault(str(entry.get("incident_id")), []).append(entry)

    out = {}
    for key, positions in _slices.build_slice_index(records).items():
        subset = [records[i] for i in positions]
        ids = [str(r.get("incident_id")) for r in subset]
        sub_log = [e for i in ids for e in by_incident.get(i, [])]
        payload = _aggregate(subset, sub_log, today=today, eff_w=eff_w, rsn_w=rsn_w,
                             latest_first=latest_first, latest_detected=latest_detected)
        payload["incident_ids"] = ids
        payload["change_log"] = sub_log[-_CHANGE_LOG_TAIL:]
        out[key] = payload
    return out


def build_context(records, change_log, *, generated_at, version, pseudonymized,
                  today, weights=None, reason_weights=None,
                  sentiment_weights=None, scope="all") -> dict:
    eff_w = {**_score._DEFAULT_WEIGHTS, **(weights or {})}
    rsn_w = {**_score._DEFAULT_REASON_WEIGHTS, **(reason_weights or {})}
    snt_w = {**_sent._WEIGHTS, **(sentiment_weights or {})}

    _sent.enrich(records, snt_w)        # ONCE for the whole build
    latest_first, latest_detected = _run_markers(records, change_log)
    agg = _aggregate(records, change_log, today=today, eff_w=eff_w, rsn_w=rsn_w,
                     latest_first=latest_first, latest_detected=latest_detected)
    slices = build_slices(records, change_log, today=today, eff_w=eff_w, rsn_w=rsn_w)

    return {
        "generated_at": generated_at,
        "version": version,
        "pseudonymized": pseudonymized,
        "today": today,
        "scope": scope,
        "scope_label": _slices.label_for(scope),
        "records": records,
        "change_log": change_log,
        "weights": {"effort": eff_w, "reason": rsn_w, "sentiment": snt_w},
        "slices": slices,
        "slice_tree": _slices.slice_tree(_slices.build_slice_index(records)),
        **agg,
    }
