"""Inline SVG chart builders. No dependencies; returns SVG strings that get
embedded straight into the HTML report.

Colors come from CSS custom properties defined in report.py, so the charts
follow the report's light/dark styling automatically.
"""

from html import escape


def _rate_color(rate):
    """Green -> amber -> red as breach rate climbs."""
    if rate >= 0.5:
        return "var(--bad)"
    if rate >= 0.25:
        return "var(--warn)"
    return "var(--ok)"


def bar_chart(rows, width=620, bar_height=26, gap=10, pad_left=160):
    """Horizontal bars. `rows` = list of (label, rate, decided_count)."""
    if not rows:
        return "<p class='empty'>No data.</p>"

    pad_right = 70
    pad_top = 10
    plot_w = width - pad_left - pad_right
    height = pad_top * 2 + len(rows) * (bar_height + gap)

    parts = [
        f"<svg viewBox='0 0 {width} {height}' role='img' "
        f"class='chart' preserveAspectRatio='xMinYMin meet'>"
    ]
    # gridlines at 25/50/75/100%
    for frac in (0.25, 0.5, 0.75, 1.0):
        x = pad_left + plot_w * frac
        parts.append(
            f"<line x1='{x:.1f}' y1='{pad_top}' x2='{x:.1f}' "
            f"y2='{height - pad_top}' class='grid'/>"
        )
        parts.append(
            f"<text x='{x:.1f}' y='{height - pad_top + 14}' "
            f"class='axis' text-anchor='middle'>{int(frac * 100)}%</text>"
        )

    y = pad_top
    for label, rate, count in rows:
        bar_w = max(plot_w * rate, 1)
        color = _rate_color(rate)
        parts.append(
            f"<text x='{pad_left - 10}' y='{y + bar_height * 0.68:.1f}' "
            f"class='barlabel' text-anchor='end'>{escape(_trunc(label))}</text>"
        )
        parts.append(
            f"<rect x='{pad_left}' y='{y}' width='{plot_w}' "
            f"height='{bar_height}' class='bartrack'/>"
        )
        parts.append(
            f"<rect x='{pad_left}' y='{y}' width='{bar_w:.1f}' "
            f"height='{bar_height}' rx='3' fill='{color}'/>"
        )
        parts.append(
            f"<text x='{pad_left + plot_w + 8}' y='{y + bar_height * 0.68:.1f}' "
            f"class='barval'>{rate * 100:.0f}% "
            f"<tspan class='count'>(n={count})</tspan></text>"
        )
        y += bar_height + gap

    parts.append("</svg>")
    return "".join(parts)


def hour_chart(hour_stats, width=720, height=240):
    """Vertical bars for breach rate by hour-of-day (0-23)."""
    pad_left, pad_bottom, pad_top, pad_right = 44, 34, 16, 12
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    slot = plot_w / 24.0
    bar_w = slot * 0.7

    parts = [
        f"<svg viewBox='0 0 {width} {height}' role='img' "
        f"class='chart' preserveAspectRatio='xMinYMin meet'>"
    ]
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        yv = pad_top + plot_h * (1 - frac)
        parts.append(
            f"<line x1='{pad_left}' y1='{yv:.1f}' x2='{width - pad_right}' "
            f"y2='{yv:.1f}' class='grid'/>"
        )
        parts.append(
            f"<text x='{pad_left - 8}' y='{yv + 4:.1f}' class='axis' "
            f"text-anchor='end'>{int(frac * 100)}%</text>"
        )

    for h in range(24):
        s = hour_stats[h]
        rate = s["breach_rate"]
        decided = s["decided"]
        x = pad_left + h * slot + (slot - bar_w) / 2
        bar_h = plot_h * rate
        yv = pad_top + plot_h - bar_h
        color = "var(--muted-bar)" if decided == 0 else _rate_color(rate)
        title = f"{h:02d}:00  breach {rate*100:.0f}%  (n={decided})"
        parts.append(
            f"<rect x='{x:.1f}' y='{yv:.1f}' width='{bar_w:.1f}' "
            f"height='{max(bar_h, 0.5):.1f}' rx='2' fill='{color}'>"
            f"<title>{escape(title)}</title></rect>"
        )
        if h % 3 == 0:
            parts.append(
                f"<text x='{x + bar_w / 2:.1f}' y='{height - pad_bottom + 16}' "
                f"class='axis' text-anchor='middle'>{h:02d}</text>"
            )
    parts.append(
        f"<text x='{pad_left + plot_w / 2:.1f}' y='{height - 4}' "
        f"class='axis-title' text-anchor='middle'>hour of day "
        f"(ticket created)</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def line_chart(points, width=720, height=260):
    """Trend line. `points` = list of (date, rate, decided)."""
    if not points:
        return "<p class='empty'>Not enough dated tickets to plot a trend.</p>"
    if len(points) == 1:
        d, r, n = points[0]
        return (f"<p class='empty'>Only one day of data "
                f"({d.isoformat()}): breach rate {r*100:.0f}% (n={n}).</p>")

    pad_left, pad_bottom, pad_top, pad_right = 44, 40, 16, 14
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    n = len(points)

    def xy(i, rate):
        x = pad_left + (plot_w * i / (n - 1))
        y = pad_top + plot_h * (1 - rate)
        return x, y

    parts = [
        f"<svg viewBox='0 0 {width} {height}' role='img' "
        f"class='chart' preserveAspectRatio='xMinYMin meet'>"
    ]
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        yv = pad_top + plot_h * (1 - frac)
        parts.append(
            f"<line x1='{pad_left}' y1='{yv:.1f}' x2='{width - pad_right}' "
            f"y2='{yv:.1f}' class='grid'/>"
        )
        parts.append(
            f"<text x='{pad_left - 8}' y='{yv + 4:.1f}' class='axis' "
            f"text-anchor='end'>{int(frac * 100)}%</text>"
        )

    coords = [xy(i, r) for i, (_, r, _) in enumerate(points)]
    path = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in coords)
    area = (path + f" L {coords[-1][0]:.1f} {pad_top + plot_h:.1f}"
            f" L {coords[0][0]:.1f} {pad_top + plot_h:.1f} Z")
    parts.append(f"<path d='{area}' class='area'/>")
    parts.append(f"<path d='{path}' class='trendline'/>")

    for i, (d, r, cnt) in enumerate(points):
        x, y = coords[i]
        parts.append(
            f"<circle cx='{x:.1f}' cy='{y:.1f}' r='3.2' class='dot'>"
            f"<title>{escape(d.isoformat())}: {r*100:.0f}% (n={cnt})</title>"
            f"</circle>"
        )
        # Label first, last, and a few in between to avoid crowding.
        step = max(1, n // 6)
        if i == 0 or i == n - 1 or i % step == 0:
            parts.append(
                f"<text x='{x:.1f}' y='{height - pad_bottom + 16}' "
                f"class='axis' text-anchor='middle'>{_short_date(d)}</text>"
            )
    parts.append("</svg>")
    return "".join(parts)


def _short_date(d):
    return f"{d.month}/{d.day}"


def _trunc(label, limit=24):
    label = str(label)
    return label if len(label) <= limit else label[: limit - 1] + "…"
