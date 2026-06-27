"""CSV ingestion: read a raw export and normalize it into Ticket records.

We try to be forgiving about column names and date formats so the same tool
works on a Zendesk export, a Salesforce Case export, or something hand-rolled.
"""

import csv
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from . import config


@dataclass
class Ticket:
    id: str
    priority: str          # lowercased; "" if missing
    queue: str
    agent: str
    ticket_type: str
    created_at: Optional[datetime]
    resolved_at: Optional[datetime]
    first_response_at: Optional[datetime]


def _build_header_index(fieldnames):
    """Map each logical field to the actual header in this file (or None)."""
    normalized = {h.strip().lower(): h for h in fieldnames if h}
    resolved = {}
    for field, candidates in config.COLUMN_CANDIDATES.items():
        resolved[field] = next(
            (normalized[c] for c in candidates if c in normalized), None
        )
    return resolved


def _parse_date(value):
    if not value:
        return None
    text = value.strip()
    if not text:
        return None

    # Handle ISO strings, including a trailing 'Z' and timezone offsets.
    iso_text = text.replace("Z", "+00:00") if text.endswith("Z") else text
    try:
        dt = datetime.fromisoformat(iso_text)
        # Drop tzinfo so all comparisons are naive/consistent.
        return dt.replace(tzinfo=None)
    except ValueError:
        pass

    for fmt in config.DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _get(row, header_index, field):
    col = header_index.get(field)
    if not col:
        return ""
    return (row.get(col) or "").strip()


def load_tickets(path):
    """Read a CSV file and return (tickets, warnings)."""
    warnings = []
    tickets = []

    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError("CSV appears to be empty (no header row).")

        header_index = _build_header_index(reader.fieldnames)

        for field in ("created_at", "priority"):
            if header_index.get(field) is None:
                warnings.append(
                    f"No column matched '{field}'. Results may be incomplete. "
                    f"See config.COLUMN_CANDIDATES to add your column name."
                )

        unparsed_dates = 0
        for i, row in enumerate(reader, start=2):  # row 1 is the header
            created = _parse_date(_get(row, header_index, "created_at"))
            resolved = _parse_date(_get(row, header_index, "resolved_at"))
            responded = _parse_date(_get(row, header_index, "first_response_at"))

            if _get(row, header_index, "created_at") and created is None:
                unparsed_dates += 1

            tickets.append(
                Ticket(
                    id=_get(row, header_index, "id") or f"row-{i}",
                    priority=_get(row, header_index, "priority").lower(),
                    queue=_get(row, header_index, "queue") or "(unassigned)",
                    agent=_get(row, header_index, "agent") or "(unassigned)",
                    ticket_type=_get(row, header_index, "ticket_type") or "(none)",
                    created_at=created,
                    resolved_at=resolved,
                    first_response_at=responded,
                )
            )

        if unparsed_dates:
            warnings.append(
                f"{unparsed_dates} row(s) had a created date we couldn't parse. "
                f"Add the format to config.DATE_FORMATS if needed."
            )

    return tickets, warnings
