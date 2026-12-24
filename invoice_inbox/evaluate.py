"""Measure the tool against invoices whose correct values are recorded in a ground-truth file."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .extract import CONFIDENCE_THRESHOLD, FIELD_NAMES, extract_invoice_from_pdf


def _normalise(field_name: str, value):
    if value is None or value == "":
        return None
    if field_name == "total":
        return f"{float(value):.2f}"
    return str(value).strip()


def evaluate(samples_dir: Path, truth_path: Path, threshold: float = CONFIDENCE_THRESHOLD) -> dict:
    samples_dir = Path(samples_dir)
    entries = json.loads(Path(truth_path).read_text(encoding="utf-8"))["invoices"]

    correct = {name: 0 for name in FIELD_NAMES}
    flagged = 0
    wrong_accepted = 0
    misses = []

    began = time.perf_counter()
    for entry in entries:
        flag_by_failure = False
        try:
            invoice = extract_invoice_from_pdf(samples_dir / entry["file"])
            extracted = {name: result.value for name, result in invoice.fields().items()}
            low = invoice.low_confidence_fields(threshold)
        except Exception as exc:
            extracted = {name: None for name in FIELD_NAMES}
            low = {"file": f"could not read ({type(exc).__name__})"}
            flag_by_failure = True

        mismatches = []
        for name in FIELD_NAMES:
            expected = _normalise(name, entry.get(name))
            actual = _normalise(name, extracted[name])
            if expected == actual:
                correct[name] += 1
            else:
                mismatches.append((name, expected, actual))

        is_flagged = flag_by_failure or bool(low)
        if is_flagged:
            flagged += 1
        elif mismatches:
            wrong_accepted += 1
        for name, expected, actual in mismatches:
            misses.append({"file": entry["file"], "field": name, "expected": expected,
                           "got": actual, "flagged": is_flagged})
    seconds = time.perf_counter() - began

    n = len(entries)
    accepted = n - flagged
    return {
        "invoices": n,
        "threshold": threshold,
        "field_accuracy": {name: correct[name] / n for name in FIELD_NAMES},
        "review_rate": flagged / n,
        "wrong_accepted": wrong_accepted,
        "wrong_accepted_rate": wrong_accepted / accepted if accepted else 0.0,
        "seconds_per_invoice": seconds / n,
        "misses": misses,
    }


def time_saved(metrics: dict, manual_minutes_per_invoice: float | None,
               review_minutes_per_flagged: float | None) -> dict | None:
    """Minutes per 100 invoices: manual process versus tool run plus hand review of flagged rows.

    Returns None until both manual inputs are supplied. The manual figure must
    come from timing the manual process yourself (Phase 1 of the guide).
    """
    if manual_minutes_per_invoice is None or review_minutes_per_flagged is None:
        return None
    manual = manual_minutes_per_invoice * 100
    tool_run = metrics["seconds_per_invoice"] * 100 / 60
    review = metrics["review_rate"] * 100 * review_minutes_per_flagged
    with_tool = tool_run + review
    return {"manual": manual, "with_tool": with_tool, "saved": manual - with_tool}


def render_markdown(metrics: dict, saving: dict | None, sample_count_note: str) -> str:
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    lines = [
        "# Measured results",
        "",
        f"Measured on {metrics['invoices']} made-up invoices ({sample_count_note}). "
        f"Review threshold: confidence below {metrics['threshold']:.2f} goes to the review list.",
        "",
        "These figures come from synthetic samples written for this project, not real invoices. "
        "Expect different numbers on real invoices.",
        "",
        "## Accuracy by field",
        "",
        "| Field | Correct | Accuracy |",
        "|---|---|---|",
    ]
    for name, value in metrics["field_accuracy"].items():
        lines.append(f"| {name} | {round(value * metrics['invoices'])} of {metrics['invoices']} | {pct(value)} |")
    lines += [
        "",
        "## Review and safety",
        "",
        "| Measure | Value |",
        "|---|---|",
        f"| Review rate (sent to review list) | {pct(metrics['review_rate'])} |",
        f"| Wrong values accepted without review | {metrics['wrong_accepted']} |",
        f"| Wrong share among accepted invoices | {pct(metrics['wrong_accepted_rate'])} |",
        f"| Tool run time per invoice | {metrics['seconds_per_invoice']:.3f} seconds |",
        "",
        "## Time saved per 100 invoices",
        "",
    ]
    if saving is None:
        lines.append("Pending. Time the manual process on the same invoices (Phase 1), then rerun "
                     "`python -m invoice_inbox evaluate` with `--manual-minutes-per-invoice` and "
                     "`--review-minutes-per-flagged`.")
    else:
        lines += [
            "| Process | Minutes per 100 invoices |",
            "|---|---|",
            f"| Manual | {saving['manual']:.1f} |",
            f"| Tool plus review | {saving['with_tool']:.1f} |",
            f"| Saved | {saving['saved']:.1f} |",
        ]
    lines += ["", "## Misses", "", "| File | Field | Expected | Got | Flagged for review |", "|---|---|---|---|---|"]
    for miss in metrics["misses"]:
        lines.append(f"| {miss['file']} | {miss['field']} | {miss['expected']} | {miss['got']} | "
                     f"{'yes' if miss['flagged'] else 'no'} |")
    lines.append("")
    return "\n".join(lines)
