"""Core analysis: classify each ticket, then aggregate breach rates.

Outcome model (per ticket):
  - "met"      : resolved within its SLA target
  - "breached" : resolved after target, OR still open and already past target
  - "pending"  : still open but within target (outcome not yet decided)

Breach rate = breached / (met + breached). Pending tickets are reported
separately and never counted in the rate, so an early-stage queue full of
fresh tickets doesn't look artificially good or bad.
"""

from collections import defaultdict

from . import config

# Metric definitions: which ticket field marks the "end" of the clock, and
# which thresholds/defaults apply. Lets the same machinery score both the
# resolution SLA and the first-response SLA.
METRICS = {
    "resolution": {
        "end_field": "resolved_at",
        "thresholds": config.SLA_THRESHOLDS_HOURS,
        "default": config.DEFAULT_THRESHOLD_HOURS,
        "label": "Resolution",
    },
    "first_response": {
        "end_field": "first_response_at",
        "thresholds": config.FIRST_RESPONSE_THRESHOLDS_HOURS,
        "default": config.DEFAULT_FIRST_RESPONSE_THRESHOLD_HOURS,
        "label": "First response",
    },
}


def _threshold_hours(metric, priority):
    spec = METRICS[metric]
    return spec["thresholds"].get(priority, spec["default"])


def classify(tickets, metric="resolution", as_of=None):
    """Attach an outcome + elapsed_hours to each ticket for one metric.

    Returns (decorated, as_of). `as_of` defaults to the latest timestamp seen
    in the data, which keeps "still open past SLA" deterministic across runs.
    """
    end_field = METRICS[metric]["end_field"]

    if as_of is None:
        stamps = [t.created_at for t in tickets if t.created_at]
        stamps += [getattr(t, end_field) for t in tickets
                   if getattr(t, end_field)]
        as_of = max(stamps) if stamps else None

    decorated = []
    for t in tickets:
        threshold = _threshold_hours(metric, t.priority)
        end = getattr(t, end_field)
        outcome = "unknown"
        elapsed_hours = None

        if t.created_at is None:
            outcome = "unknown"
        elif end is not None:
            elapsed_hours = (end - t.created_at).total_seconds() / 3600.0
            outcome = "breached" if elapsed_hours > threshold else "met"
        elif as_of is not None:
            open_hours = (as_of - t.created_at).total_seconds() / 3600.0
            outcome = "breached" if open_hours > threshold else "pending"

        decorated.append(
            {
                "ticket": t,
                "threshold_hours": threshold,
                "elapsed_hours": elapsed_hours,
                "outcome": outcome,
            }
        )
    return decorated, as_of


def _blank_stats():
    return {"total": 0, "met": 0, "breached": 0, "pending": 0, "unknown": 0}


def _finalize(stats):
    decided = stats["met"] + stats["breached"]
    stats["decided"] = decided
    stats["breach_rate"] = (stats["breached"] / decided) if decided else 0.0
    return stats


def aggregate(decorated, key_fn):
    """Group decorated tickets by key_fn(ticket) -> stats dict per key."""
    groups = defaultdict(_blank_stats)
    for d in decorated:
        key = key_fn(d["ticket"])
        s = groups[key]
        s["total"] += 1
        s[d["outcome"]] += 1
    return {k: _finalize(v) for k, v in groups.items()}


def overall(decorated):
    s = _blank_stats()
    for d in decorated:
        s["total"] += 1
        s[d["outcome"]] += 1
    return _finalize(s)


def by_hour_of_day(decorated):
    """Breach stats bucketed by the HOUR the ticket was created (0-23)."""
    groups = {h: _blank_stats() for h in range(24)}
    for d in decorated:
        t = d["ticket"]
        if t.created_at is None:
            continue
        s = groups[t.created_at.hour]
        s["total"] += 1
        s[d["outcome"]] += 1
    return {h: _finalize(s) for h, s in groups.items()}


def daily_trend(decorated):
    """Ordered list of (date, breach_rate, decided) for created-date days."""
    groups = defaultdict(_blank_stats)
    for d in decorated:
        t = d["ticket"]
        if t.created_at is None:
            continue
        day = t.created_at.date()
        s = groups[day]
        s["total"] += 1
        s[d["outcome"]] += 1

    rows = []
    for day in sorted(groups):
        s = _finalize(groups[day])
        rows.append((day, s["breach_rate"], s["decided"]))
    return rows


def bottlenecks(group_stats, min_volume=None, top_n=5):
    """Worst groups by breach rate, filtered to a minimum decided volume."""
    if min_volume is None:
        min_volume = config.MIN_VOLUME_FOR_BOTTLENECK
    eligible = [
        (name, s)
        for name, s in group_stats.items()
        if s["decided"] >= min_volume
    ]
    eligible.sort(key=lambda kv: (kv[1]["breach_rate"], kv[1]["breached"]),
                  reverse=True)
    return eligible[:top_n]


def analyze_metric(tickets, metric, as_of=None):
    """Full breakdown for a single metric ('resolution' or 'first_response')."""
    decorated, as_of = classify(tickets, metric=metric, as_of=as_of)
    by_queue = aggregate(decorated, lambda t: t.queue)
    by_agent = aggregate(decorated, lambda t: t.agent)
    by_type = aggregate(decorated, lambda t: t.ticket_type)
    by_priority = aggregate(decorated, lambda t: t.priority or "(none)")

    return {
        "metric": metric,
        "label": METRICS[metric]["label"],
        "as_of": as_of,
        "overall": overall(decorated),
        "by_queue": by_queue,
        "by_agent": by_agent,
        "by_type": by_type,
        "by_priority": by_priority,
        "by_hour": by_hour_of_day(decorated),
        "trend": daily_trend(decorated),
        "bottlenecks": {
            "queue": bottlenecks(by_queue),
            "agent": bottlenecks(by_agent),
            "type": bottlenecks(by_type),
        },
    }


def analyze(tickets, as_of=None):
    """Run the full analysis and return a single results dict.

    The resolution-SLA breakdown lives at the top level (backwards compatible).
    A parallel first-response breakdown lives under ``first_response`` whenever
    the export carried a first-response timestamp.
    """
    res = analyze_metric(tickets, "resolution", as_of=as_of)

    results = dict(res)  # resolution stats at top level
    results["ticket_count"] = len(tickets)

    has_fr = any(t.first_response_at is not None for t in tickets)
    results["has_first_response"] = has_fr
    if has_fr:
        results["first_response"] = analyze_metric(
            tickets, "first_response", as_of=as_of
        )

    return results
