"""Keyword rules that assign feedback comments to themes.

A theme is assigned when any of its patterns appears in the comment (case
ignored). A comment with no theme match is unclear and goes to review. The
rules are kept as written before measuring; see docs/feedback-decision-log.md.
"""
from __future__ import annotations

import re

THEME_PATTERNS: dict[str, list[str]] = {
    "delivery": [r"deliver", r"shipping", r"\blate\b", r"arriv", r"courier", r"delay", r"postage"],
    "price": [r"price", r"expensive", r"\bcost", r"\bvalue\b", r"\bfee", r"cheap"],
    "quality": [r"broken", r"defect", r"\bquality", r"sturdy", r"flimsy", r"scratch", r"dent", r"works well", r"damag"],
    "support": [r"support", r"\bstaff\b", r"\brude\b", r"customer service", r"repl(?:y|ies|ied)", r"refund"],
    "usability": [r"confus", r"\beasy\b", r"set[ -]?up", r"instruction", r"\bmanual\b", r"\bapp\b", r"hard to"],
}

_COMPILED = {theme: [re.compile(p, re.IGNORECASE) for p in patterns] for theme, patterns in THEME_PATTERNS.items()}


def classify(text: str) -> set[str]:
    """Return the set of themes whose patterns appear in the text. Empty set means unclear."""
    return {theme for theme, patterns in _COMPILED.items() if any(p.search(text) for p in patterns)}
