"""SLA Breach Analyzer.

Reads a Zendesk/Salesforce-style ticket CSV, computes SLA breach rates by
queue, agent, ticket type, and time of day, and writes an HTML report with
trend lines. Pure standard library, no third-party dependencies.
"""

from .ingest import load_tickets, Ticket
from .core import analyze, analyze_metric
from .report import build_html
from .export import write_json, write_csv

__version__ = "0.2.0"
__all__ = [
    "load_tickets", "Ticket", "analyze", "analyze_metric",
    "build_html", "write_json", "write_csv",
]
