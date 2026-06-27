"""Configuration for the SLA Breach Analyzer.

Everything you'd want to tweak lives here: the SLA targets per priority and
the list of column names we'll accept from different CSV exports.
"""

# ---------------------------------------------------------------------------
# SLA targets, in HOURS, keyed by lowercased priority.
# A ticket "breaches" if its resolution time exceeds the target for its
# priority. Edit these to match your team's real SLA policy.
# ---------------------------------------------------------------------------
SLA_THRESHOLDS_HOURS = {
    "urgent": 1,
    "high": 4,
    "normal": 8,
    "medium": 8,
    "low": 24,
}

# Used when a ticket's priority is missing or unrecognized.
DEFAULT_THRESHOLD_HOURS = 8

# ---------------------------------------------------------------------------
# First-response SLA targets, in HOURS, keyed by lowercased priority. These
# apply to the gap between ticket creation and the first agent reply, and are
# only used when the export includes a first-response timestamp column.
# ---------------------------------------------------------------------------
FIRST_RESPONSE_THRESHOLDS_HOURS = {
    "urgent": 0.25,   # 15 minutes
    "high": 1,
    "normal": 4,
    "medium": 4,
    "low": 8,
}

DEFAULT_FIRST_RESPONSE_THRESHOLD_HOURS = 4

# Minimum number of decided tickets a group needs before we'll call it a
# "bottleneck". Stops a single late ticket from topping the leaderboard.
MIN_VOLUME_FOR_BOTTLENECK = 5

# ---------------------------------------------------------------------------
# Column mapping. Each logical field lists candidate header names we'll look
# for (case-insensitive, ignoring surrounding whitespace). Covers common
# Zendesk and Salesforce exports. Add your own column names here if needed.
# ---------------------------------------------------------------------------
COLUMN_CANDIDATES = {
    "id": ["id", "ticket id", "case number", "casenumber", "ticket number"],
    "priority": ["priority", "case priority"],
    "queue": ["group", "group name", "queue", "owner", "team", "case origin"],
    "agent": ["assignee", "assigned to", "agent", "owner name", "assignee name"],
    "ticket_type": ["type", "ticket type", "case type", "category", "subject type"],
    "created_at": ["created at", "created", "createddate", "created date",
                   "opened", "date/time opened", "open time"],
    "resolved_at": ["solved at", "solved", "resolved at", "resolved",
                    "closed", "closeddate", "closed date", "date/time closed",
                    "close time"],
    "first_response_at": ["first reply time", "first response at",
                          "first response", "responded at"],
}

# Date formats we'll try, in order. fromisoformat() is attempted first in the
# parser, so this list mainly mops up non-ISO exports.
DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %I:%M %p",
    "%d/%m/%Y %H:%M",
    "%Y-%m-%d",
    "%m/%d/%Y",
]
