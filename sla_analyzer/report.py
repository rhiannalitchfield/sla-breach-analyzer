"""Assemble a single self-contained HTML report from analysis results."""

from datetime import datetime
from html import escape

from . import charts, config


def _rate_badge(rate):
    if rate >= 0.5:
        cls = "bad"
    elif rate >= 0.25:
        cls = "warn"
    else:
        cls = "ok"
    return f"<span class='badge {cls}'>{rate * 100:.0f}%</span>"


def _sorted_rows(group_stats):
    """(label, rate, decided) sorted worst-first, decided groups only."""
    rows = [
        (name, s["breach_rate"], s["decided"])
        for name, s in group_stats.items()
        if s["decided"] > 0
    ]
    rows.sort(key=lambda r: (r[1], r[2]), reverse=True)
    return rows


def _stat_table(group_stats, label_header):
    rows = sorted(
        group_stats.items(),
        key=lambda kv: (kv[1]["breach_rate"], kv[1]["breached"]),
        reverse=True,
    )
    body = []
    for name, s in rows:
        body.append(
            "<tr>"
            f"<td>{escape(str(name))}</td>"
            f"<td class='num'>{s['total']}</td>"
            f"<td class='num'>{s['met']}</td>"
            f"<td class='num'>{s['breached']}</td>"
            f"<td class='num'>{s['pending']}</td>"
            f"<td class='num'>{_rate_badge(s['breach_rate'])}</td>"
            "</tr>"
        )
    return (
        "<table class='data'><thead><tr>"
        f"<th>{escape(label_header)}</th><th class='num'>Total</th>"
        "<th class='num'>Met</th><th class='num'>Breached</th>"
        "<th class='num'>Pending</th><th class='num'>Breach rate</th>"
        "</tr></thead><tbody>" + "".join(body) + "</tbody></table>"
    )


def _bottleneck_cards(results):
    labels = {"queue": "Worst queue", "agent": "Worst agent",
              "type": "Worst ticket type"}
    cards = []
    for key, title in labels.items():
        items = results["bottlenecks"][key]
        if items:
            name, s = items[0]
            cards.append(
                f"<div class='card'><div class='card-title'>{title}</div>"
                f"<div class='card-val'>{escape(str(name))}</div>"
                f"<div class='card-sub'>{_rate_badge(s['breach_rate'])} "
                f"breach &middot; {s['breached']}/{s['decided']} decided</div>"
                "</div>"
            )
        else:
            cards.append(
                f"<div class='card'><div class='card-title'>{title}</div>"
                f"<div class='card-val'>&mdash;</div>"
                f"<div class='card-sub'>below volume threshold</div></div>"
            )

    # Worst hour bucket.
    hour_rows = [
        (h, s) for h, s in results["by_hour"].items() if s["decided"] >= 3
    ]
    if hour_rows:
        h, s = max(hour_rows, key=lambda kv: kv[1]["breach_rate"])
        cards.append(
            f"<div class='card'><div class='card-title'>Worst hour</div>"
            f"<div class='card-val'>{h:02d}:00&ndash;{(h+1)%24:02d}:00</div>"
            f"<div class='card-sub'>{_rate_badge(s['breach_rate'])} breach "
            f"&middot; {s['breached']}/{s['decided']} decided</div></div>"
        )
    return "".join(cards)


def _format_hours(h):
    if h < 1:
        return f"{int(round(h * 60))}m"
    return f"{h:g}h"


def _thresholds_summary(thresholds):
    parts = [
        f"{escape(p.title())} &le; {_format_hours(h)}"
        for p, h in sorted(thresholds.items(), key=lambda kv: kv[1])
    ]
    return " &middot; ".join(parts)


def _metric_sections(block, anchor):
    """Trend + time-of-day + per-dimension charts/tables for one metric."""
    return f"""
  <h3>Trend (by day created)</h3>
  <div class="panel">{charts.line_chart(block['trend'])}</div>

  <h3>By time of day</h3>
  <div class="panel">{charts.hour_chart(block['by_hour'])}</div>

  <h3>By queue</h3>
  <div class="panel">{charts.bar_chart(_sorted_rows(block['by_queue']))}</div>
  {_stat_table(block['by_queue'], 'Queue')}

  <h3>By agent</h3>
  <div class="panel">{charts.bar_chart(_sorted_rows(block['by_agent']))}</div>
  {_stat_table(block['by_agent'], 'Agent')}

  <h3>By ticket type</h3>
  <div class="panel">{charts.bar_chart(_sorted_rows(block['by_type']))}</div>
  {_stat_table(block['by_type'], 'Ticket type')}

  <h3>By priority</h3>
  {_stat_table(block['by_priority'], 'Priority')}
"""


def build_html(results, source_name="(unknown)"):
    o = results["overall"]
    as_of = results["as_of"]
    as_of_text = as_of.strftime("%Y-%m-%d %H:%M") if as_of else "n/a"

    fr = results.get("first_response")
    fr_threshold_line = ""
    fr_kpi = ""
    fr_section = ""
    if fr:
        fr_o = fr["overall"]
        fr_threshold_line = (
            f"<p class='sub'>First-response targets: "
            f"{_thresholds_summary(config.FIRST_RESPONSE_THRESHOLDS_HOURS)}</p>"
        )
        fr_kpi = (
            f"<div class='kpi'><div class='n'>{fr_o['breach_rate']*100:.0f}%</div>"
            f"<div class='l'>First-response breach</div></div>"
        )
        fr_section = (
            "<h2>First-response SLA</h2>"
            "<p class='sub'>Time from ticket creation to the first agent "
            "reply, scored against the first-response targets above.</p>"
            + _metric_sections(fr, "fr")
        )

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SLA Breach Report &mdash; {escape(source_name)}</title>
<style>
:root {{
  --bg:#f6f7f9; --panel:#ffffff; --ink:#1c2330; --muted:#5b6675;
  --line:#e4e8ee; --grid:#eef1f5;
  --ok:#1f9d55; --warn:#e8a317; --bad:#d93838; --muted-bar:#c8cfd9;
  --accent:#2f6fed;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg:#11151c; --panel:#1a212b; --ink:#e8edf4; --muted:#9aa6b5;
    --line:#2a3340; --grid:#222a35;
    --ok:#33c071; --warn:#f0b94a; --bad:#f06464; --muted-bar:#3a4452;
    --accent:#6ea0ff;
  }}
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink);
  font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif; }}
.wrap {{ max-width:980px; margin:0 auto; padding:32px 20px 64px; }}
h1 {{ font-size:24px; margin:0 0 4px; }}
h2 {{ font-size:17px; margin:36px 0 10px; padding-bottom:6px;
  border-bottom:2px solid var(--line); }}
h3 {{ font-size:13px; margin:20px 0 8px; color:var(--muted);
  text-transform:uppercase; letter-spacing:.04em; }}
.sub {{ color:var(--muted); font-size:13px; margin:0 0 4px; }}
.panel {{ background:var(--panel); border:1px solid var(--line);
  border-radius:12px; padding:18px 20px; margin-top:14px; }}
.kpis {{ display:flex; flex-wrap:wrap; gap:14px; margin-top:16px; }}
.kpi {{ flex:1 1 150px; background:var(--panel); border:1px solid var(--line);
  border-radius:12px; padding:14px 16px; }}
.kpi .n {{ font-size:26px; font-weight:650; }}
.kpi .l {{ color:var(--muted); font-size:12px; text-transform:uppercase;
  letter-spacing:.04em; }}
.cards {{ display:flex; flex-wrap:wrap; gap:14px; margin-top:6px; }}
.card {{ flex:1 1 200px; background:var(--panel); border:1px solid var(--line);
  border-radius:12px; padding:14px 16px; }}
.card-title {{ color:var(--muted); font-size:12px; text-transform:uppercase;
  letter-spacing:.04em; }}
.card-val {{ font-size:18px; font-weight:600; margin:6px 0 6px; }}
.card-sub {{ color:var(--muted); font-size:13px; }}
.badge {{ display:inline-block; padding:1px 8px; border-radius:999px;
  font-weight:650; font-size:12px; color:#fff; }}
.badge.ok {{ background:var(--ok); }} .badge.warn {{ background:var(--warn); }}
.badge.bad {{ background:var(--bad); }}
table.data {{ width:100%; border-collapse:collapse; font-size:14px; }}
table.data th, table.data td {{ padding:8px 10px;
  border-bottom:1px solid var(--line); text-align:left; }}
table.data th.num, table.data td.num {{ text-align:right; }}
table.data thead th {{ color:var(--muted); font-weight:600; font-size:12px;
  text-transform:uppercase; letter-spacing:.03em; }}
.chart {{ width:100%; height:auto; }}
.grid {{ stroke:var(--grid); stroke-width:1; }}
.axis {{ fill:var(--muted); font-size:11px; }}
.axis-title {{ fill:var(--muted); font-size:12px; }}
.barlabel {{ fill:var(--ink); font-size:13px; }}
.barval {{ fill:var(--ink); font-size:12px; }}
.barval .count {{ fill:var(--muted); }}
.bartrack {{ fill:var(--grid); }}
.trendline {{ fill:none; stroke:var(--accent); stroke-width:2.2;
  stroke-linejoin:round; stroke-linecap:round; }}
.area {{ fill:var(--accent); opacity:.10; }}
.dot {{ fill:var(--accent); }}
.empty {{ color:var(--muted); font-style:italic; }}
.foot {{ color:var(--muted); font-size:12px; margin-top:36px; }}
.warns {{ background:rgba(232,163,23,.12); border:1px solid var(--warn);
  border-radius:10px; padding:10px 14px; font-size:13px; margin-top:14px; }}
.warns ul {{ margin:6px 0 0; padding-left:18px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>SLA Breach Report</h1>
  <p class="sub">Source: <strong>{escape(source_name)}</strong> &middot;
     {results['ticket_count']} tickets &middot; analyzed as of {as_of_text}</p>
  <p class="sub">Resolution targets: {_thresholds_summary(config.SLA_THRESHOLDS_HOURS)}</p>
  {fr_threshold_line}

  {_warnings_block(results.get('warnings'))}

  <div class="kpis">
    <div class="kpi"><div class="n">{o['total']}</div>
      <div class="l">Tickets</div></div>
    <div class="kpi"><div class="n">{o['breach_rate']*100:.0f}%</div>
      <div class="l">Resolution breach</div></div>
    {fr_kpi}
    <div class="kpi"><div class="n">{o['breached']}</div>
      <div class="l">Breached</div></div>
    <div class="kpi"><div class="n">{o['met']}</div>
      <div class="l">Met SLA</div></div>
    <div class="kpi"><div class="n">{o['pending']}</div>
      <div class="l">Open, within SLA</div></div>
  </div>

  <h2>Bottlenecks at a glance</h2>
  <p class="sub">Ranked by resolution-SLA breach rate.</p>
  <div class="cards">{_bottleneck_cards(results)}</div>

  <h2>Resolution SLA</h2>
  {_metric_sections(results, "res")}

  {fr_section}

  <p class="foot">Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by
     SLA Breach Analyzer. Breach rate = breached / (met + breached); tickets
     still open and within their SLA target are counted as "pending" and
     excluded from the rate.</p>
</div>
</body>
</html>"""
    return html


def _warnings_block(warnings):
    if not warnings:
        return ""
    items = "".join(f"<li>{escape(w)}</li>" for w in warnings)
    return f"<div class='warns'><strong>Heads up:</strong><ul>{items}</ul></div>"
