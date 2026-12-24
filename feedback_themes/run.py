"""Process a folder of feedback comments (plain .txt files) into theme spreadsheets."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import Workbook

from .rules import THEME_PATTERNS, classify


@dataclass
class FeedbackRun:
    themes_by_file: dict[str, set[str]] = field(default_factory=dict)
    unclear: list[str] = field(default_factory=list)

    def theme_counts(self) -> dict[str, int]:
        return {theme: sum(1 for themes in self.themes_by_file.values() if theme in themes)
                for theme in THEME_PATTERNS}


def process_folder(inbox: Path, out: Path) -> FeedbackRun:
    inbox, out = Path(inbox), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    run = FeedbackRun()
    for path in sorted(inbox.glob("*.txt")):
        themes = classify(path.read_text(encoding="utf-8"))
        if themes:
            run.themes_by_file[path.name] = themes
        else:
            run.unclear.append(path.name)
    _write_workbooks(run, inbox, out)
    return run


def _write_workbooks(run: FeedbackRun, inbox: Path, out: Path) -> None:
    book = Workbook()
    sheet = book.active
    sheet.title = "Comments"
    sheet.append(["file", "themes"])
    for name in sorted(run.themes_by_file):
        sheet.append([name, ", ".join(sorted(run.themes_by_file[name]))])
    counts = book.create_sheet("Theme counts")
    counts.append(["theme", "comments"])
    for theme, count in run.theme_counts().items():
        counts.append([theme, count])
    book.save(out / "themes.xlsx")

    review = Workbook()
    sheet = review.active
    sheet.title = "Review"
    sheet.append(["file", "comment", "reason"])
    for name in sorted(run.unclear):
        text = (inbox / name).read_text(encoding="utf-8").strip()
        sheet.append([name, text, "no theme matched"])
    review.save(out / "review.xlsx")
