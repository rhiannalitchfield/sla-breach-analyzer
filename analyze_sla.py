"""Command-line entry point for the SLA Breach Analyzer.

Usage (from Command Prompt, in this folder):

    python analyze_sla.py tickets.csv
    python analyze_sla.py tickets.csv --out report.html --open

Run `python analyze_sla.py --help` for all options.
"""

import argparse
import sys
import webbrowser
from pathlib import Path

from sla_analyzer import load_tickets, analyze, build_html, write_json, write_csv

# Sentinel: flag given without an explicit path -> derive a default name.
_AUTO = object()


def _print_console_summary(results, source_name):
    o = results["overall"]
    line = "=" * 60
    print(line)
    print(f"  SLA BREACH SUMMARY  -  {source_name}")
    print(line)
    print(f"  Tickets analyzed : {results['ticket_count']}")
    print(f"  Resolution breach: {o['breach_rate']*100:.1f}%  "
          f"({o['breached']} breached / {o['decided']} decided)")
    fr = results.get("first_response")
    if fr:
        fo = fr["overall"]
        print(f"  1st-response br. : {fo['breach_rate']*100:.1f}%  "
              f"({fo['breached']} breached / {fo['decided']} decided)")
    print(f"  Met SLA          : {o['met']}")
    print(f"  Open within SLA  : {o['pending']}")
    if o["unknown"]:
        print(f"  Undetermined     : {o['unknown']} (missing/unparseable dates)")
    print()

    for label, key in (("queue", "queue"), ("agent", "agent"),
                       ("type", "type")):
        items = results["bottlenecks"][key]
        if items:
            name, s = items[0]
            print(f"  Worst {label:<6}: {name}  "
                  f"({s['breach_rate']*100:.0f}% breach, n={s['decided']})")
    print(line)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compute SLA breach rates from a ticket CSV export and "
                    "write an HTML report with trend lines."
    )
    parser.add_argument("csv", help="Path to the ticket CSV export.")
    parser.add_argument("-o", "--out", default=None,
                        help="HTML report path (default: <csv name>_sla_report.html).")
    parser.add_argument("--open", action="store_true", dest="open_report",
                        help="Open the report in your browser when done.")
    parser.add_argument("--json", nargs="?", const=_AUTO, default=None,
                        metavar="FILE",
                        help="Also write results as JSON (default name if no "
                             "path given).")
    parser.add_argument("--csv", nargs="?", const=_AUTO, default=None,
                        metavar="FILE", dest="csv_out",
                        help="Also write a tidy long-format CSV of every group "
                             "(default name if no path given).")
    parser.add_argument("--quiet", action="store_true",
                        help="Skip the console summary.")
    args = parser.parse_args(argv)

    csv_path = Path(args.csv)
    if not csv_path.exists():
        parser.error(f"CSV not found: {csv_path}")

    try:
        tickets, warnings = load_tickets(csv_path)
    except Exception as exc:  # noqa: BLE001 - surface a friendly message
        parser.error(f"Could not read CSV: {exc}")

    if not tickets:
        parser.error("No ticket rows found in the CSV.")

    results = analyze(tickets)
    results["warnings"] = warnings

    if not args.quiet:
        _print_console_summary(results, csv_path.name)
        for w in warnings:
            print(f"  [!] {w}")

    out_path = Path(args.out) if args.out else csv_path.with_name(
        csv_path.stem + "_sla_report.html"
    )
    html = build_html(results, source_name=csv_path.name)
    out_path.write_text(html, encoding="utf-8")
    print(f"\nReport written to: {out_path.resolve()}")

    if args.json is not None:
        json_path = (Path(args.json) if args.json is not _AUTO
                     else csv_path.with_name(csv_path.stem + "_sla.json"))
        write_json(results, json_path)
        print(f"JSON written to:   {json_path.resolve()}")

    if args.csv_out is not None:
        csv_path_out = (Path(args.csv_out) if args.csv_out is not _AUTO
                        else csv_path.with_name(csv_path.stem + "_sla.csv"))
        write_csv(results, csv_path_out)
        print(f"CSV written to:    {csv_path_out.resolve()}")

    if args.open_report:
        webbrowser.open(out_path.resolve().as_uri())

    return 0


if __name__ == "__main__":
    sys.exit(main())
