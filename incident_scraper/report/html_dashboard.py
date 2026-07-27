"""Self-contained, offline HTML dashboard (inline CSS + inline-SVG charts).

Structure: sticky jump-nav, collapsible <details> sections, and a per-incident
drill-down at the bottom. No scripts, no external resources.
"""
from __future__ import annotations
from html import escape
from pathlib import Path
from .brand import PALETTE, FONT_STACK, friendly_stamp
from .faults import NO_DETAILS, real_faults

def _bars(pairs, color, width=520, bar_h=22, gap=8, label_w=170):
    pairs = list(pairs)
    if not pairs:
        return "<p class='muted'>No data.</p>"
    maxv = max(v for _, v in pairs) or 1
    plot_w = width - label_w - 60
    rows = []
    for i, (name, val) in enumerate(pairs):
        y = i * (bar_h + gap)
        w = int(plot_w * val / maxv)
        rows.append(
            f"<text x='0' y='{y+bar_h*0.7}' class='bl'>{escape(str(name))}</text>"
            f"<rect x='{label_w}' y='{y}' width='{w}' height='{bar_h}' rx='3' fill='{color}'/>"
            f"<text x='{label_w+w+6}' y='{y+bar_h*0.7}' class='bv'>{escape(str(val))}</text>")
    h = len(pairs) * (bar_h + gap)
    return (f"<svg viewBox='0 0 {width} {h}' width='100%' height='{h}' "
            f"role='img' class='chart'>{''.join(rows)}</svg>")

def _tile(label, value):
    return (f"<div class='tile'><div class='tv'>{escape(str(value))}</div>"
            f"<div class='tl'>{escape(label)}</div></div>")

def _table(headers, rows):
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c if c is not None else '—'))}</td>"
                                    for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

def _period_table(periods):
    rows = [[p["period"], p["opened"], p["avg_sentiment"], p["top_category"]]
            for p in periods]
    return _table(["Period", "Opened", "Avg sentiment", "Top category"], rows)

def _section(anchor, title, body, open_=True):
    o = " open" if open_ else ""
    return (f"<section id='{anchor}'><details{o}><summary><h2>{escape(title)}</h2></summary>"
            f"<div class='sec'>{body}</div></details></section>")

def _methodology(ctx):
    w = ctx["weights"]
    # Escape the VALUES too: weights come from user-editable config (arbitrary JSON,
    # no type validation), so a non-numeric value must not be able to inject markup.
    eff = " · ".join(f"{escape(k)} {escape(str(v))}" for k, v in w["effort"].items())
    snt = " · ".join(f"{escape(k)} {escape(str(v))}" for k, v in w["sentiment"].items())
    rsn = " · ".join(f"{escape(k)} {escape(str(v))}" for k, v in w["reason"].items()) or "(none)"
    return f"""
    <p class='muted'>All weights below are the ones actually used for this report — change them in
    the app's <strong>Settings &rarr; Analysis weights</strong>.</p>
    <h3>Sentiment</h3>
    <p>Each incident's free text is scored offline with VADER (compound score, -1 to +1).
    Fields with no text are ignored; the rest are combined as a weighted average and
    renormalised. Field weights: {snt}.</p>
    <h3>Effort score (positive contributors)</h3>
    <p>Computed per resolver over incidents with status <em>Closed</em>.
    <strong>quality</strong> = length of the resolution text (capped) boosted by its sentiment;
    <strong>volume</strong> = number of incidents resolved; <strong>recurrence</strong> = fewer
    fault marks against that person scores higher. Each component is min-max normalised across
    people, combined using the weights, and scaled 0-100. Weights: {eff}.</p>
    <h3>Troublemakers</h3>
    <p>Counts how often each individual is marked at fault, weighted by the reason.
    Reason weights: {rsn}; any reason not listed counts as 1.0.</p>
    <h3>Backlog &amp; age</h3>
    <p>The portal records no close date, so time-to-resolve cannot be computed and is not
    reported. Instead, an incident is <strong>open</strong> when its status is present and not
    <em>Closed</em>, and its <strong>age</strong> is today ({escape(ctx['today'])}) minus its
    created date. Backlog counts group open incidents by category, severity, assignee and client.</p>
    """

def _narrative(value, missing) -> str:
    text = str(value or "").strip()
    return escape(text) if text else f"<span class='muted'>{escape(missing)}</span>"


def _details_section(records):
    if not records:
        return "<p class='muted'>No incidents.</p>"
    out = []
    for r in records:
        s = r.get("sentiment") or {}
        rows = [["Portal ID", r.get("portal_id")], ["Client", r.get("client_name")],
                ["Status", r.get("status")], ["Severity", r.get("severity")],
                ["Category", r.get("category")], ["Discovered by", r.get("discovered_by")],
                ["Assigned to", r.get("assigned_to")], ["Created", r.get("created_date")],
                ["Created by", r.get("created_by")], ["Updated by", r.get("updated_by")],
                ["Sentiment", f"{s.get('overall')} ({s.get('label')})"]]
        faults = [[f.get("individual"), f.get("marked_by"), f.get("fault"),
                   f.get("reason"), f.get("comment")] for f in real_faults(r)]
        fault_html = (_table(["Individual", "Marked by", "Fault", "Reason", "Comment"], faults)
                      if faults else
                      f"<p class='muted'>{NO_DETAILS} for this incident.</p>")
        out.append(
            f"<details class='inc' data-inc='{escape(str(r.get('incident_id')))}'>"
            f"<summary>#{escape(str(r.get('incident_id')))} — "
            f"{escape(str(r.get('title') or ''))}</summary><div class='sec'>"
            f"{_table(['Field', 'Value'], rows)}"
            f"<h4>Description</h4><p>{_narrative(r.get('description'), 'No description recorded')}</p>"
            f"<h4>Initial review</h4>"
            f"<p>{_narrative(r.get('initial_review_results'), 'No initial review recorded')}</p>"
            f"<h4>Resolution / immediate actions</h4>"
            f"<p>{_narrative(r.get('resolution_immediate_actions'), 'No resolution recorded')}</p>"
            f"<h4>Incident details (fault table)</h4>{fault_html}</div></details>")
    return "".join(out)

def render(context) -> str:
    k, p, lb = context["kpis"], PALETTE, context["leaderboards"]
    bl = context["backlog"]
    css = f"""
    :root{{color-scheme:light}} *{{box-sizing:border-box}}
    body{{margin:0;font-family:{FONT_STACK};color:{p['text']};background:{p['bg']};font-size:14px}}
    .wrap{{max-width:1080px;margin:0 auto;padding:20px}}
    header{{border-bottom:3px solid {p['brand']};padding-bottom:12px;margin-bottom:12px}}
    h1{{margin:0;font-size:22px;color:{p['brand_deep']}}}
    h2{{display:inline;font-size:15px;color:{p['brand_deep']}}}
    h3{{font-size:13px;color:{p['brand_deep']};margin:14px 0 4px}}
    h4{{font-size:12px;color:{p['muted']};margin:10px 0 2px;text-transform:uppercase;letter-spacing:.04em}}
    nav{{position:sticky;top:0;z-index:5;background:{p['surface']};border:1px solid {p['border']};
      border-radius:8px;padding:8px 10px;margin-bottom:14px;display:flex;gap:14px;flex-wrap:wrap}}
    nav a{{color:{p['brand']};text-decoration:none;font-weight:600;font-size:12px}}
    nav a:hover{{text-decoration:underline}}
    .sub{{color:{p['muted']};font-size:12px;margin-top:4px}}
    .banner{{display:inline-block;background:{p['warm']};color:#3a2410;font-weight:600;
      border-radius:4px;padding:2px 8px;font-size:11px;letter-spacing:.04em}}
    .tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
    .tile{{background:{p['surface']};border:1px solid {p['border']};border-radius:8px;padding:14px 16px}}
    .tv{{font-size:26px;font-weight:700;color:{p['brand_deep']}}}
    .tl{{color:{p['muted']};font-size:12px;margin-top:2px}}
    section{{margin:10px 0}}
    details{{background:{p['surface']};border:1px solid {p['border']};border-radius:8px;padding:10px 14px}}
    summary{{cursor:pointer;list-style:none}} summary::-webkit-details-marker{{display:none}}
    summary::before{{content:'\\25B8 ';color:{p['brand']}}}
    details[open]>summary::before{{content:'\\25BE ';}}
    .sec{{padding-top:8px;overflow-x:auto}}
    .cols{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
    @media(max-width:720px){{.cols{{grid-template-columns:1fr}}}}
    table{{border-collapse:collapse;width:100%;font-size:13px}}
    th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid {p['border']}}}
    th{{background:{p['surface_2']};color:{p['brand_deep']};font-weight:600}}
    .muted{{color:{p['muted']}}}
    .inc{{margin:6px 0;background:{p['surface_2']}}}
    .chart .bl{{font-size:11px;fill:{p['text']}}} .chart .bv{{font-size:11px;fill:{p['muted']}}}
    footer{{margin-top:24px;color:{p['muted']};font-size:11px;border-top:1px solid {p['border']};padding-top:10px}}
    """
    tm_rows = [[t["individual"], t["marks"], t["weighted"],
                ", ".join(f"{r}×{n}" for r, n in t["reasons"].items())]
               for t in lb["troublemakers"]]
    eff_rows = [[e["person"], e["score"], e["quality"], e["volume"], e["recurrence"]]
                for e in context["effort"]]
    chg_rows = [[c.get("incident_id"), c.get("field"), c.get("old"), c.get("new"),
                 c.get("detected_at")] for c in context["change_log"][-50:]]
    old_rows = [[o["incident_id"], o["age_days"], o["status"], o["category"],
                 o["severity"], o["assigned_to"], o["client_name"]] for o in bl["oldest"]]
    pseudo = ("<span class='sub'>Client names pseudonymized.</span>"
              if context["pseudonymized"] else "")

    overview = f"""<div class="tiles">
{_tile('Total incidents', k['total'])}
{_tile('Open', k['open_count'])}
{_tile('Closed', k['by_status'].get('Closed', 0))}
{_tile('New this run', k['new_this_run'])}
{_tile('Updated this run', k['updated_this_run'])}
{_tile('Avg sentiment', k['avg_sentiment'])}
</div>
<h3>Status mix</h3>{_bars(sorted(k['by_status'].items(), key=lambda kv: -kv[1]), p['brand_deep'])}"""

    trends = f"""<h3>Incidents opened — monthly</h3>
{_bars([(r['period'], r['opened']) for r in context['periods']['month']], p['brand'])}
<div class="cols">
<div><h3>Most common categories</h3>{_bars(lb['category_mix'], p['brand'])}</div>
<div><h3>Severity mix</h3>{_bars(lb['severity_mix'], p['brand_deep'])}</div>
</div>
<div class="cols">
<div><h3>Most common fault reasons</h3>{_bars(lb['reason_mix'], p['warm'])}</div>
<div><h3>Incidents by client</h3>{_bars(lb['client_mix'], p['brand'])}</div>
</div>
<h3>Weekly</h3>{_period_table(context['periods']['week'])}
<h3>Monthly</h3>{_period_table(context['periods']['month'])}
<h3>Yearly</h3>{_period_table(context['periods']['year'])}"""

    people = f"""<div class="cols">
<div><h3>Top incident creators</h3>{_bars(lb['creators'], p['brand'])}</div>
<div><h3>Top resolvers</h3>{_bars(lb['resolvers'], p['warm'])}</div>
</div>
<h3>Discovered by</h3>{_bars(lb['discoverers'], p['brand_deep'])}
<h3>Troublemakers (marked at fault)</h3>
{_table(['Individual','Marks','Weighted','Reasons'], tm_rows) if tm_rows else "<p class='muted'>None recorded.</p>"}
<h3>Positive contributors (effort score)</h3>
{_table(['Person','Score','Quality','Volume','Recurrence'], eff_rows) if eff_rows else "<p class='muted'>No closed incidents yet.</p>"}"""

    backlog = f"""<div class="tiles">{_tile('Open incidents', bl['open_count'])}</div>
<h3>Oldest open incidents (age in days)</h3>
{_table(['Incident','Age (d)','Status','Category','Severity','Assignee','Client'], old_rows) if old_rows else "<p class='muted'>Nothing open.</p>"}
<div class="cols">
<div><h3>Open by category</h3>{_bars(bl['by_category'], p['brand'])}</div>
<div><h3>Open by severity</h3>{_bars(bl['by_severity'], p['brand_deep'])}</div>
</div>
<div class="cols">
<div><h3>Open by assignee</h3>{_bars(bl['by_assignee'], p['warm'])}</div>
<div><h3>Open by client</h3>{_bars(bl['by_client'], p['brand'])}</div>
</div>"""

    changes = (_table(['Incident','Field','Old','New','Detected'], chg_rows)
               if chg_rows else "<p class='muted'>No changes recorded.</p>")

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Contoso Incident Report</title><style>{css}</style></head>
<body><div class="wrap">
<header><h1>Contoso Incident Report</h1>
<div class="sub">Generated {escape(friendly_stamp(context['generated_at']))} · v{escape(context['version'])}
· scope {escape(context.get('scope_label') or 'All time')}
· <span class="banner">INTERNAL ONLY</span> {pseudo}</div></header>
<nav><a href="#overview">Overview</a><a href="#trends">Trends</a><a href="#people">People</a>
<a href="#backlog">Backlog</a><a href="#changes">Changes</a>
<a href="#methodology">Methodology</a><a href="#details">Details</a></nav>
{_section('overview', 'Overview', overview, True)}
{_section('trends', 'Trends', trends, True)}
{_section('people', 'People', people, True)}
{_section('backlog', 'Backlog & bottlenecks', backlog, True)}
{_section('changes', 'Recent changes', changes, False)}
{_section('methodology', 'How these numbers are calculated', _methodology(context), False)}
{_section('details', 'Incident details', _details_section(context['records']), False)}
<footer>Contoso Incident Report Scraper · internal use only · offline-generated.</footer>
</div></body></html>"""

def write_html(path, context) -> None:
    Path(path).write_text(render(context), encoding="utf-8")
