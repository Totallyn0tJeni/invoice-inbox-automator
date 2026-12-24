"""Command line entry point: python -m invoice_inbox run | evaluate."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .evaluate import evaluate, render_markdown, time_saved
from .extract import CONFIDENCE_THRESHOLD
from .pipeline import STATUSES, run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="invoice_inbox", description="Read invoices from a folder into a spreadsheet.")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="process every invoice in a folder")
    run.add_argument("--inbox", required=True, type=Path, help="folder of invoice files")
    run.add_argument("--out", required=True, type=Path, help="folder for the spreadsheets and run log")
    run.add_argument("--threshold", type=float, default=CONFIDENCE_THRESHOLD,
                     help=f"confidence below this goes to review (default {CONFIDENCE_THRESHOLD})")

    ev = sub.add_parser("evaluate", help="measure accuracy against the ground-truth file")
    ev.add_argument("--samples", type=Path, default=Path("samples"))
    ev.add_argument("--truth", type=Path, default=Path("measurement/ground_truth.json"))
    ev.add_argument("--report", type=Path, default=Path("measurement/RESULTS.md"))
    ev.add_argument("--threshold", type=float, default=CONFIDENCE_THRESHOLD)
    ev.add_argument("--manual-minutes-per-invoice", type=float,
                    help="your timed manual minutes per invoice (Phase 1 baseline)")
    ev.add_argument("--review-minutes-per-flagged", type=float,
                    help="minutes you spend checking one flagged invoice by hand")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "run":
        summary = run_pipeline(args.inbox, args.out, threshold=args.threshold)
        for outcome in summary.outcomes:
            print(f"{outcome.status:<9} {outcome.file}  {outcome.detail}")
        print("totals: " + ", ".join(f"{s} {summary.count(s)}" for s in STATUSES))
        print(f"spreadsheets and log written to {args.out}")
        return 0

    metrics = evaluate(args.samples, args.truth, threshold=args.threshold)
    saving = time_saved(metrics, args.manual_minutes_per_invoice, args.review_minutes_per_flagged)
    report = render_markdown(metrics, saving, sample_count_note=f"sample set in {args.samples}")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report, encoding="utf-8")
    print(report)
    print(f"written to {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
