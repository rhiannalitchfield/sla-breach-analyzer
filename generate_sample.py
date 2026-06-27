"""Generate a realistic Zendesk-style sample CSV so you can try the analyzer
without real data. Patterns are deliberately skewed so bottlenecks show up:

  - the "Tier 2 Escalations" queue runs hot
  - overnight tickets (roughly 22:00-05:00) breach more often
  - "Billing" tickets are slower than the rest
  - breach rate drifts upward over the date range

    python generate_sample.py            # writes sample_tickets.csv
    python generate_sample.py --rows 1500 --out big.csv
"""

import argparse
import csv
import random
from datetime import datetime, timedelta

QUEUES = ["Tier 1 Support", "Tier 2 Escalations", "Onboarding", "Billing Ops"]
AGENTS = ["Alex Kim", "Jordan Lee", "Priya Patel", "Sam Okoro",
          "Morgan Diaz", "Riley Chen", "Taylor Brooks", "Casey Nguyen"]
TYPES = ["Question", "Incident", "Billing", "Bug", "Feature Request"]
PRIORITIES = ["urgent", "high", "normal", "low"]

# Base SLA targets (hours) mirror sla_analyzer/config.py defaults.
TARGET = {"urgent": 1, "high": 4, "normal": 8, "low": 24}
FR_TARGET = {"urgent": 0.25, "high": 1, "normal": 4, "low": 8}


def _resolution_hours(priority, queue, ttype, created, rng):
    """Pick a plausible resolution time, nudged by the skew factors."""
    base = TARGET[priority] * rng.uniform(0.25, 1.05)

    if queue == "Tier 2 Escalations":
        base *= rng.uniform(1.4, 2.1)
    if ttype == "Billing":
        base *= rng.uniform(1.2, 1.6)
    if created.hour >= 22 or created.hour < 5:
        base *= rng.uniform(1.2, 1.7)

    # Upward drift across the window: later tickets are a bit slower.
    return base


def _first_response_hours(priority, created, rng):
    """First-reply latency. Overnight tickets wait noticeably longer."""
    base = FR_TARGET[priority] * rng.uniform(0.2, 1.1)
    if created.hour >= 22 or created.hour < 6:
        base *= rng.uniform(1.5, 3.0)  # thin overnight coverage
    return base


def generate(rows, seed=7):
    rng = random.Random(seed)
    start = datetime(2026, 5, 1, 0, 0, 0)
    span_days = 56

    records = []
    for i in range(rows):
        day_offset = rng.randint(0, span_days)
        # Bias creation hour toward business hours, but keep some overnight.
        hour = rng.choices(
            population=list(range(24)),
            weights=[2, 2, 1, 1, 1, 2, 3, 5, 8, 9, 9, 8,
                     7, 8, 8, 7, 6, 5, 4, 3, 3, 3, 2, 2],
            k=1,
        )[0]
        created = start + timedelta(
            days=day_offset, hours=hour,
            minutes=rng.randint(0, 59), seconds=rng.randint(0, 59),
        )

        queue = rng.choice(QUEUES)
        agent = rng.choice(AGENTS)
        ttype = rng.choice(TYPES)
        priority = rng.choices(PRIORITIES, weights=[1, 3, 6, 2], k=1)[0]

        res_hours = _resolution_hours(priority, queue, ttype, created, rng)
        # Late-window drift.
        res_hours *= 1.0 + (day_offset / span_days) * 0.35

        # First agent reply. A few tickets (~4%) never got a first response.
        fr_hours = _first_response_hours(priority, created, rng)
        if rng.random() < 0.04:
            first_reply_str = ""
        else:
            first_reply = created + timedelta(hours=fr_hours)
            first_reply_str = first_reply.strftime("%Y-%m-%d %H:%M:%S")

        # ~12% of tickets are still open (no resolved timestamp).
        still_open = rng.random() < 0.12
        if still_open:
            solved_str = ""
        else:
            solved = created + timedelta(hours=res_hours)
            solved_str = solved.strftime("%Y-%m-%d %H:%M:%S")

        records.append({
            "Id": 100000 + i,
            "Subject": f"Sample ticket {i}",
            "Priority": priority.capitalize(),
            "Status": "Open" if still_open else "Solved",
            "Group": queue,
            "Assignee": agent,
            "Type": ttype,
            "Created at": created.strftime("%Y-%m-%d %H:%M:%S"),
            "First reply time": first_reply_str,
            "Solved at": solved_str,
        })

    return records


def main():
    parser = argparse.ArgumentParser(description="Generate sample ticket CSV.")
    parser.add_argument("--rows", type=int, default=800)
    parser.add_argument("--out", default="sample_tickets.csv")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    records = generate(args.rows, seed=args.seed)
    fields = ["Id", "Subject", "Priority", "Status", "Group", "Assignee",
              "Type", "Created at", "First reply time", "Solved at"]
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)
    print(f"Wrote {len(records)} rows to {args.out}")


if __name__ == "__main__":
    main()
