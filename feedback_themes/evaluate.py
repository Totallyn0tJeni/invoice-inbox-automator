"""Measure theme assignment against the recorded answers in measurement/feedback_ground_truth.json."""
from __future__ import annotations

import json
from pathlib import Path

from .rules import THEME_PATTERNS, classify


def evaluate(samples: Path, truth_path: Path) -> dict:
    truth = json.loads(Path(truth_path).read_text(encoding="utf-8"))["comments"]
    n = len(truth)
    exact = accepted = flagged = wrong_accepted = 0
    per_theme = {t: {"tp": 0, "fp": 0, "fn": 0} for t in THEME_PATTERNS}
    misses = []

    for entry in truth:
        predicted = classify((Path(samples) / entry["file"]).read_text(encoding="utf-8"))
        expected = set(entry["themes"])
        if not predicted:
            flagged += 1
        else:
            accepted += 1
            if predicted == expected:
                exact += 1
            else:
                wrong_accepted += 1
                misses.append({"file": entry["file"], "expected": sorted(expected), "got": sorted(predicted)})
        for theme in THEME_PATTERNS:
            if theme in predicted and theme in expected:
                per_theme[theme]["tp"] += 1
            elif theme in predicted:
                per_theme[theme]["fp"] += 1
            elif theme in expected:
                per_theme[theme]["fn"] += 1

    def ratio(a, b):
        return a / b if b else 0.0

    return {
        "comments": n,
        "review_rate": flagged / n,
        "exact_match_rate_on_accepted": ratio(exact, accepted),
        "wrong_accepted": wrong_accepted,
        "per_theme": {
            t: {"precision": ratio(v["tp"], v["tp"] + v["fp"]), "recall": ratio(v["tp"], v["tp"] + v["fn"])}
            for t, v in per_theme.items()
        },
        "misses": misses,
    }


def render_markdown(metrics: dict) -> str:
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    lines = [
        "# Feedback themes: measured results",
        "",
        f"Measured on {metrics['comments']} made-up feedback comments. These come from samples written for this "
        "project, not real customer comments.",
        "",
        "| Measure | Value |",
        "|---|---|",
        f"| Review rate (no theme matched) | {pct(metrics['review_rate'])} |",
        f"| Exact theme match on comments that were not sent to review | {pct(metrics['exact_match_rate_on_accepted'])} |",
        f"| Comments assigned wrong themes without review | {metrics['wrong_accepted']} |",
        "",
        "## By theme",
        "",
        "| Theme | Precision | Recall |",
        "|---|---|---|",
    ]
    for theme, v in metrics["per_theme"].items():
        lines.append(f"| {theme} | {pct(v['precision'])} | {pct(v['recall'])} |")
    lines += ["", "## Misses", "", "| File | Expected | Got |", "|---|---|---|"]
    for miss in metrics["misses"]:
        lines.append(f"| {miss['file']} | {', '.join(miss['expected']) or 'none'} | {', '.join(miss['got'])} |")
    lines.append("")
    return "\n".join(lines)
