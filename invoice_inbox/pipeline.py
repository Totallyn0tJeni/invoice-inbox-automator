"""Process every invoice in a folder: extract, score, route, skip duplicates, and log the run."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .extract import CONFIDENCE_THRESHOLD, extract_invoice_from_pdf
from .store import REVIEW_HEADERS, RESULT_HEADERS, append_rows, read_rows

STATUSES = ("accepted", "review", "duplicate", "skipped")
RESULTS_FILE = "results.xlsx"
REVIEW_FILE = "review.xlsx"
LOG_FILE = "run_log.txt"


@dataclass(frozen=True)
class Outcome:
    file: str
    status: str  # one of STATUSES
    detail: str


@dataclass
class RunSummary:
    started_at: str
    seconds: float
    outcomes: list[Outcome] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for outcome in self.outcomes if outcome.status == status)

    @property
    def counts(self) -> dict[str, int]:
        return {status: self.count(status) for status in STATUSES}


def dedupe_key(file: str, vendor, invoice_number, total) -> tuple:
    """Identify an invoice. Vendor, invoice number, and total decide it when a number exists.

    Without an invoice number the file name is the only safe identity, so two
    different unnumbered invoices with the same total are never merged.
    """
    if invoice_number:
        amount = "" if total in (None, "") else f"{float(total):.2f}"
        return ("invoice", str(vendor or "").strip().lower(), str(invoice_number).strip().upper(), amount)
    return ("file", file)


def run_pipeline(
    inbox: Path,
    out_dir: Path,
    threshold: float = CONFIDENCE_THRESHOLD,
    started_at: str | None = None,
) -> RunSummary:
    inbox = Path(inbox)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    started = started_at or datetime.now().isoformat(timespec="seconds")
    began = time.perf_counter()

    results_path = out_dir / RESULTS_FILE
    review_path = out_dir / REVIEW_FILE

    seen = set()
    for row in read_rows(results_path) + read_rows(review_path):
        seen.add(dedupe_key(row.get("file"), row.get("vendor"), row.get("invoice_number"), row.get("total")))

    outcomes: list[Outcome] = []
    accepted_rows: list[list] = []
    review_rows: list[list] = []

    for path in sorted(p for p in inbox.iterdir() if p.is_file()):
        name = path.name
        if path.suffix.lower() != ".pdf":
            outcomes.append(Outcome(name, "skipped", "not a PDF file"))
            continue
        try:
            invoice = extract_invoice_from_pdf(path)
        except Exception as exc:  # a bad file must never stop the run
            outcomes.append(Outcome(name, "skipped", f"could not read file ({type(exc).__name__}: {exc})"))
            continue

        values = {name_: result.value for name_, result in invoice.fields().items()}
        key = dedupe_key(name, values["vendor"], values["invoice_number"], values["total"])
        if key in seen:
            outcomes.append(Outcome(name, "duplicate", "same vendor, invoice number, and total as an earlier invoice"))
            continue
        seen.add(key)

        total = float(values["total"]) if values["total"] else None
        row = [name, values["vendor"], values["invoice_number"], values["date"], total,
               round(invoice.confidence, 2), started]
        low = invoice.low_confidence_fields(threshold)
        if low:
            reasons = "; ".join(f"{field_name}: {why}" for field_name, why in low.items())
            review_rows.append(row + [reasons])
            outcomes.append(Outcome(name, "review", reasons))
        else:
            accepted_rows.append(row)
            outcomes.append(Outcome(name, "accepted", f"confidence {round(invoice.confidence, 2)}"))

    if accepted_rows:
        append_rows(results_path, RESULT_HEADERS, accepted_rows)
    if review_rows:
        append_rows(review_path, REVIEW_HEADERS, review_rows)

    summary = RunSummary(started_at=started, seconds=time.perf_counter() - began, outcomes=outcomes)
    _write_log(out_dir / LOG_FILE, summary)
    return summary


def _write_log(path: Path, summary: RunSummary) -> None:
    lines = [f"run started {summary.started_at} (took {summary.seconds:.2f} seconds)"]
    lines += [f"  {o.status:<9} {o.file}  {o.detail}" for o in summary.outcomes]
    totals = ", ".join(f"{status} {summary.count(status)}" for status in STATUSES)
    lines += [f"  totals: {totals}", ""]
    with path.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
