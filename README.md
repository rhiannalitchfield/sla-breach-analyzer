# SLA Breach Analyzer

Takes a ticket CSV export (Zendesk, Salesforce Case, or similar) and computes
SLA breach rates by **queue, agent, ticket type, and time of day**, then writes
a self-contained HTML report with **trend lines** and a bottleneck summary.

Pure Python standard library. No `pip install`, no pandas, nothing to set up
beyond Python itself (3.8+).

## Quick start (Windows, Command Prompt)

From inside the `sla-breach-analyzer` folder:

```
python generate_sample.py
python analyze_sla.py sample_tickets.csv --open
```

The first line writes a realistic `sample_tickets.csv`. The second analyzes it,
prints a summary, writes `sample_tickets_sla_report.html`, and `--open` pops it
open in your browser.

To run it on your own export:

```
python analyze_sla.py path\to\your_export.csv --open
```

Options:

| Flag | Meaning |
|------|---------|
| `-o`, `--out FILE` | Where to write the HTML (default: `<csv name>_sla_report.html`) |
| `--open` | Open the report in your browser when done |
| `--json [FILE]` | Also write results as JSON (default: `<csv name>_sla.json`) |
| `--csv [FILE]` | Also write a tidy long-format CSV of every group (default: `<csv name>_sla.csv`) |
| `--quiet` | Skip the console summary |

Example with exports:

```
python analyze_sla.py sample_tickets.csv --json --csv --open
```

## How a "breach" is defined

Each ticket is compared against an SLA **resolution** target based on its
priority. Every ticket lands in one of three buckets:

- **met** — resolved within its target
- **breached** — resolved *after* target, or still open and already past target
- **pending** — still open but within target (outcome not yet decided)

> Breach rate = breached / (met + breached)

Pending tickets are reported separately and never counted in the rate, so a
queue full of fresh tickets isn't unfairly flattered or punished.

## Configuring the SLA targets

Edit `sla_analyzer/config.py`. The defaults (in hours) are:

| Priority | Target |
|----------|--------|
| Urgent | 1h |
| High | 4h |
| Normal / Medium | 8h |
| Low | 24h |

Same file holds `MIN_VOLUME_FOR_BOTTLENECK` (how many decided tickets a group
needs before it can be flagged a bottleneck) and the column-name mapping.

### First-response SLA (second metric)

If your export includes a first-response timestamp (e.g. Zendesk's
`First reply time`), the tool *also* scores the gap between ticket creation and
the first agent reply against a separate set of targets, and adds a parallel
"First-response SLA" section to the report (its own trend line, time-of-day,
and per-queue/agent/type breakdowns). Defaults in `config.py`:

| Priority | First-response target |
|----------|-----------------------|
| Urgent | 15m |
| High | 1h |
| Normal / Medium | 4h |
| Low | 8h |

No first-response column in your data? The tool just skips that section, so
older exports keep working unchanged.

## What columns does it need?

It matches headers case-insensitively against a list of common names, so most
Zendesk and Salesforce exports work as-is. The fields it looks for:

| Logical field | Example headers it recognizes |
|---------------|-------------------------------|
| id | `Id`, `Ticket ID`, `Case Number` |
| priority | `Priority`, `Case Priority` |
| queue | `Group`, `Queue`, `Owner`, `Team` |
| agent | `Assignee`, `Assigned To`, `Agent` |
| ticket type | `Type`, `Case Type`, `Category` |
| created | `Created at`, `CreatedDate`, `Opened` |
| resolved | `Solved at`, `Resolved`, `Closed`, `ClosedDate` |

If your export uses a different header, add it to `COLUMN_CANDIDATES` in
`config.py`. Dates are parsed from ISO 8601 (including a trailing `Z` or a
timezone offset) plus several common US/EU formats; add more to `DATE_FORMATS`
if needed. Unparseable or missing dates are flagged in the report rather than
silently dropped.

## What's in the report

- KPI strip: total tickets, overall breach rate, breached / met / pending
- Bottleneck cards: worst queue, worst agent, worst ticket type, worst hour
- Breach-rate **trend line** by day created
- Breach rate by **hour of day** (catches overnight coverage gaps)
- Ranked breach-rate bars + full tables for queue, agent, and ticket type
- Breach rate by priority

The report is a single HTML file with inline SVG charts and CSS (including a
dark-mode variant). It works offline and is easy to email or attach.

## Exports (CSV / JSON)

- `--json` writes the full results structure (every per-group stat plus the
  daily trend series) as JSON, good for feeding other tooling.
- `--csv` writes a **tidy long-format** table, one row per
  `(metric, dimension, group)`:

  | metric | dimension | group | total | met | breached | pending | decided | breach_rate |
  |--------|-----------|-------|-------|-----|----------|---------|---------|-------------|
  | resolution | queue | Tier 2 Escalations | 211 | 46 | 165 | 0 | 211 | 0.7820 |
  | first_response | hour_of_day | 02:00 | 14 | 9 | 5 | 0 | 14 | 0.3571 |

  `dimension` is one of `queue`, `agent`, `type`, `priority`, `hour_of_day`, or
  `trend_day` (daily breach rate over time). This shape pivots cleanly in Excel
  or any BI tool.

## Project layout

```
sla-breach-analyzer/
  analyze_sla.py          CLI entry point
  generate_sample.py      makes a realistic sample CSV
  sla_analyzer/
    config.py             SLA targets + column/date config (edit me)
    ingest.py             CSV reading + normalization
    core.py               breach classification + aggregation (both metrics)
    charts.py             inline SVG chart builders
    report.py             HTML assembly
    export.py             JSON + tidy CSV writers
```

## Using it as a library

```python
from sla_analyzer import load_tickets, analyze, build_html

tickets, warnings = load_tickets("export.csv")
results = analyze(tickets)
print(results["overall"]["breach_rate"])
open("report.html", "w", encoding="utf-8").write(
    build_html(results, source_name="export.csv")
)
```

`results` is a plain dict (breach stats per queue/agent/type/hour/priority,
plus the daily `trend` series), so it's easy to feed into other tooling or
dump to JSON.
