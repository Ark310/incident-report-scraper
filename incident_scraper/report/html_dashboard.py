"""Self-contained, offline HTML dashboard (inline CSS + inline-SVG charts)."""
from __future__ import annotations
from collections import Counter
from html import escape
from pathlib import Path
from .brand import PALETTE, FONT_STACK

def _bars(pairs, color, width=520, bar_h=22, gap=8, label_w=160):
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

def _grouped_open_closed(periods, width=640, bar_h=14, gap=4, group_gap=16, label_w=90):
    if not periods:
        return "<p class='muted'>No data.</p>"
    maxv = max(max(p['opened'], p['closed']) for p in periods) or 1
    plot_w = width - label_w - 60
    rows = []
    y = 0
    for p in periods:
        wO = int(plot_w * p['opened'] / maxv)
        wC = int(plot_w * p['closed'] / maxv)
        rows.append(
            f"<text x='0' y='{y+bar_h}' class='bl'>{escape(p['period'])}</text>"
            f"<rect x='{label_w}' y='{y}' width='{wO}' height='{bar_h}' rx='2' fill='{PALETTE['brand']}'/>"
            f"<rect x='{label_w}' y='{y+bar_h+gap}' width='{wC}' height='{bar_h}' rx='2' fill='{PALETTE['warm']}'/>")
        y += bar_h * 2 + gap + group_gap
    legend = (f"<rect x='{label_w}' y='{y}' width='12' height='12' fill='{PALETTE['brand']}'/>"
              f"<text x='{label_w+18}' y='{y+11}' class='bl'>opened</text>"
              f"<rect x='{label_w+90}' y='{y}' width='12' height='12' fill='{PALETTE['warm']}'/>"
              f"<text x='{label_w+108}' y='{y+11}' class='bl'>closed</text>")
    h = y + 20
    return (f"<svg viewBox='0 0 {width} {h}' width='100%' height='{h}' class='chart'>"
            f"{''.join(rows)}{legend}</svg>")

def _tile(label, value):
    return (f"<div class='tile'><div class='tv'>{escape(str(value))}</div>"
            f"<div class='tl'>{escape(label)}</div></div>")

def _table(headers, rows):
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in r) + "</tr>"
                   for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

def _period_table(periods):
    rows = [[p["period"], p["opened"], p["closed"],
             "n/a" if p["avg_turnaround"] is None else p["avg_turnaround"],
             p["avg_sentiment"], p["top_category"] or "—"] for p in periods]
    return _table(["Period", "Opened", "Closed", "Avg turnaround (d)",
                   "Avg sentiment", "Top category"], rows)

def render(context) -> str:
    k = context["kpis"]
    p = PALETTE
    css = f"""
    :root{{color-scheme:light}}
    *{{box-sizing:border-box}}
    body{{margin:0;font-family:{FONT_STACK};color:{p['text']};background:{p['bg']};font-size:14px}}
    .wrap{{max-width:1080px;margin:0 auto;padding:24px}}
    header{{border-bottom:3px solid {p['brand']};padding-bottom:12px;margin-bottom:20px}}
    h1{{margin:0;font-size:22px;color:{p['brand_deep']}}}
    h2{{font-size:15px;color:{p['brand_deep']};margin:26px 0 10px;border-left:4px solid {p['brand']};padding-left:8px}}
    .sub{{color:{p['muted']};font-size:12px;margin-top:4px}}
    .banner{{display:inline-block;background:{p['warm']};color:#3a2410;font-weight:600;
      border-radius:4px;padding:2px 8px;font-size:11px;letter-spacing:.04em}}
    .tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
    .tile{{background:{p['surface']};border:1px solid {p['border']};border-radius:8px;padding:14px 16px}}
    .tv{{font-size:26px;font-weight:700;color:{p['brand_deep']}}}
    .tl{{color:{p['muted']};font-size:12px;margin-top:2px}}
    .card{{background:{p['surface']};border:1px solid {p['border']};border-radius:8px;padding:16px;margin-top:10px;overflow-x:auto}}
    .cols{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
    @media(max-width:720px){{.cols{{grid-template-columns:1fr}}}}
    table{{border-collapse:collapse;width:100%;font-size:13px}}
    th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid {p['border']}}}
    th{{background:{p['surface_2']};color:{p['brand_deep']};font-weight:600}}
    .muted{{color:{p['muted']}}}
    .chart .bl{{font-size:11px;fill:{p['text']}}} .chart .bv{{font-size:11px;fill:{p['muted']}}}
    footer{{margin-top:28px;color:{p['muted']};font-size:11px;border-top:1px solid {p['border']};padding-top:10px}}
    """
    lb = context["leaderboards"]
    client_mix = Counter(r.get("client_name") for r in context["records"]
                         if r.get("client_name")).most_common()
    tm_rows = [[t["individual"], t["marks"], t["weighted"],
                ", ".join(f"{r}×{n}" for r, n in t["reasons"].items())]
               for t in lb["troublemakers"]]  # _table() escapes each cell; don't pre-escape
    eff_rows = [[e["person"], e["score"], e["quality"], e["turnaround"], e["volume"], e["recurrence"]]
                for e in context["effort"]]
    chg_rows = [[c.get("incident_id"), c.get("field"), c.get("old"), c.get("new"), c.get("detected_at")]
                for c in context["change_log"][-50:]]
    pseudo = ("<span class='sub'>Client names pseudonymized.</span>"
              if context["pseudonymized"] else "")
    tta = k["tracked_turnaround_avg"]
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Contoso Incident Report</title><style>{css}</style></head>
<body><div class="wrap">
<header><h1>Contoso Incident Report</h1>
<div class="sub">Generated {escape(context['generated_at'])} · v{escape(context['version'])}
· <span class="banner">INTERNAL ONLY</span> {pseudo}</div></header>

<div class="tiles">
{_tile('Total incidents', k['total'])}
{_tile('Open', k['open_count'])}
{_tile('Closed', k['by_status'].get('Closed', 0))}
{_tile('New this run', k['new_this_run'])}
{_tile('Updated this run', k['updated_this_run'])}
{_tile('Avg sentiment', k['avg_sentiment'])}
{_tile('Avg turnaround (d)', 'n/a' if tta is None else tta)}
</div>

<h2>Opened vs. closed — monthly</h2>
<div class="card">{_grouped_open_closed(context['periods']['month'])}</div>

<h2>Incidents by client</h2>
<div class="card">{_bars(client_mix, p['brand'])}</div>

<div class="cols">
<div><h2>Top categories</h2><div class="card">{_bars(lb['category_mix'], p['brand'])}</div></div>
<div><h2>Severity mix</h2><div class="card">{_bars(lb['severity_mix'], p['brand_deep'])}</div></div>
</div>
<div class="cols">
<div><h2>Top incident creators</h2><div class="card">{_bars(lb['creators'], p['brand'])}</div></div>
<div><h2>Top resolvers</h2><div class="card">{_bars(lb['resolvers'], p['warm'])}</div></div>
</div>

<h2>Troublemakers (marked at fault)</h2>
<div class="card">{_table(['Individual','Marks','Weighted','Reasons'], tm_rows) if tm_rows else "<p class='muted'>None recorded.</p>"}</div>

<h2>Positive contributors (effort score)</h2>
<div class="card">{_table(['Person','Score','Quality','Turnaround','Volume','Recurrence'], eff_rows) if eff_rows else "<p class='muted'>No closed incidents yet.</p>"}</div>

<h2>Weekly</h2><div class="card">{_period_table(context['periods']['week'])}</div>
<h2>Monthly</h2><div class="card">{_period_table(context['periods']['month'])}</div>
<h2>Yearly</h2><div class="card">{_period_table(context['periods']['year'])}</div>

<h2>Recent changes</h2>
<div class="card">{_table(['Incident','Field','Old','New','Detected'], chg_rows) if chg_rows else "<p class='muted'>No changes recorded.</p>"}</div>

<footer>Contoso Incident Report Scraper · internal use only · offline-generated.</footer>
</div></body></html>"""
    return html

def write_html(path, context) -> None:
    Path(path).write_text(render(context), encoding="utf-8")
