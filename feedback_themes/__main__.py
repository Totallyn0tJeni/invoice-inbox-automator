"""Command line: python -m feedback_themes run | evaluate."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .evaluate import evaluate, render_markdown
from .run import process_folder


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="feedback_themes")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="count themes in a folder of comments")
    run.add_argument("--inbox", required=True, type=Path)
    run.add_argument("--out", required=True, type=Path)
    ev = sub.add_parser("evaluate", help="measure against recorded answers")
    ev.add_argument("--samples", type=Path, default=Path("feedback_samples"))
    ev.add_argument("--truth", type=Path, default=Path("measurement/feedback_ground_truth.json"))
    ev.add_argument("--report", type=Path, default=Path("measurement/FEEDBACK_RESULTS.md"))
    args = parser.parse_args(argv)

    if args.command == "run":
        result = process_folder(args.inbox, args.out)
        print("theme counts:", result.theme_counts())
        print(f"unclear (sent to review): {len(result.unclear)}")
        print(f"written to {args.out}")
        return 0
    metrics = evaluate(args.samples, args.truth)
    report = render_markdown(metrics)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
