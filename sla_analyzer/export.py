"""Export analysis results to JSON and CSV.

JSON mirrors the in-memory results dict (datetimes rendered as ISO strings).
CSV is a tidy long-format table: one row per (metric, dimension, group), which
drops cleanly into a spreadsheet or BI tool.
"""

import csv
import json
from datetime import date, datetime


# Metrics that may appear in the results dict, with where to find each.
def _metric_blocks(results):
    """Yield (metric_name, block_dict) for every metric present."""
    yield results.get("metric", "resolution"), results
    if results.get("first_response"):
        yield "first_response", results["first_response"]


def _jsonable(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def write_json(results, path):
    """Write the full results dict as pretty JSON."""
    payload = _jsonable(results)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    return path


# Dimensions to flatten into rows, mapped to the results key that holds them.
_DIMENSIONS = [
    ("queue", "by_queue"),
    ("agent", "by_agent"),
    ("type", "by_type"),
    ("priority", "by_priority"),
    ("hour_of_day", "by_hour"),
]

_CSV_FIELDS = [
    "metric", "dimension", "group",
    "total", "met", "breached", "pending", "decided", "breach_rate",
]


def _rows_for_block(metric, block):
    for dimension, key in _DIMENSIONS:
        group_stats = block.get(key, {})
        for group, s in group_stats.items():
            label = f"{int(group):02d}:00" if dimension == "hour_of_day" else group
            yield {
                "metric": metric,
                "dimension": dimension,
                "group": label,
                "total": s["total"],
                "met": s["met"],
                "breached": s["breached"],
                "pending": s["pending"],
                "decided": s["decided"],
                "breach_rate": round(s["breach_rate"], 4),
            }
    # Daily trend rows: only rate + decided are meaningful.
    for day, rate, decided in block.get("trend", []):
        yield {
            "metric": metric,
            "dimension": "trend_day",
            "group": day.isoformat() if hasattr(day, "isoformat") else str(day),
            "total": "",
            "met": "",
            "breached": "",
            "pending": "",
            "decided": decided,
            "breach_rate": round(rate, 4),
        }


def write_csv(results, path):
    """Write a tidy long-format CSV of every group across every metric."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=_CSV_FIELDS)
        writer.writeheader()
        for metric, block in _metric_blocks(results):
            for row in _rows_for_block(metric, block):
                writer.writerow(row)
    return path
