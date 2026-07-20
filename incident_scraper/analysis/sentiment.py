"""Offline sentiment scoring via VADER (deterministic, no network)."""
from __future__ import annotations
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_ANALYZER = SentimentIntensityAnalyzer()
_WEIGHTS = {"description": 0.25, "initial_review": 0.20, "resolution": 0.45, "comments": 0.10}

def score_text(text: str | None) -> float:
    if not text or not str(text).strip():
        return 0.0
    return round(_ANALYZER.polarity_scores(str(text))["compound"], 4)

def label(score: float) -> str:
    if score >= 0.05:
        return "positive"
    if score <= -0.05:
        return "negative"
    return "neutral"

def score_incident(rec: dict) -> dict:
    comments = " ".join(
        (fd.get("comment") or "") for fd in (rec.get("fault_details") or []))
    texts = {
        "description": rec.get("description") or "",
        "initial_review": rec.get("initial_review_results") or "",
        "resolution": rec.get("resolution_immediate_actions") or "",
        "comments": comments,
    }
    parts = {k: score_text(t) for k, t in texts.items()}
    # "present" = fields with real (non-whitespace) text — applied consistently to
    # all four so a blank/whitespace-only field never dilutes the weighted overall.
    present = {k for k, t in texts.items() if t.strip()}
    if present:
        wsum = sum(_WEIGHTS[k] for k in present)
        overall = round(sum(parts[k] * _WEIGHTS[k] for k in present) / wsum, 4)
    else:
        overall = 0.0
    return {**parts, "overall": overall, "label": label(overall)}

def enrich(records: list[dict]) -> None:
    for rec in records:
        rec["sentiment"] = score_incident(rec)
