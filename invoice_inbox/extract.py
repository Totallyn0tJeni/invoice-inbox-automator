"""Rules that pull the vendor, invoice number, date, and total out of invoice text.

Every rule returns a FieldResult: the value it found (or None), a confidence
score from 0 to 1, and a short reason. An invoice whose lowest field
confidence falls below the threshold goes to the review list.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import pdfplumber

CONFIDENCE_THRESHOLD = 0.8
OCR_CONFIDENCE_CAP = 0.75  # below the threshold, so scanned invoices always reach review
FIELD_NAMES = ("vendor", "invoice_number", "date", "total")

MONTHS: dict[str, int] = {}
for _n in range(1, 13):
    MONTHS[calendar.month_name[_n].lower()] = _n
    MONTHS[calendar.month_abbr[_n].lower()] = _n
MONTHS["sept"] = 9


class UnreadableInvoice(Exception):
    """Raised when a file contains no text the rules can read."""


@dataclass(frozen=True)
class FieldResult:
    value: str | None
    confidence: float
    reason: str


@dataclass(frozen=True)
class Invoice:
    source: str
    vendor: FieldResult
    invoice_number: FieldResult
    date: FieldResult
    total: FieldResult

    def fields(self) -> dict[str, FieldResult]:
        return {name: getattr(self, name) for name in FIELD_NAMES}

    @property
    def confidence(self) -> float:
        return min(result.confidence for result in self.fields().values())

    def low_confidence_fields(self, threshold: float = CONFIDENCE_THRESHOLD) -> dict[str, str]:
        """Map each field below the threshold to the reason it was flagged."""
        return {
            name: result.reason
            for name, result in self.fields().items()
            if result.confidence < threshold
        }


# ---------------------------------------------------------------- vendor
_VENDOR_LABEL = re.compile(
    r"^[ \t]*(?:Vendor|From|Bill From|Supplier|Seller)[ \t]*:[ \t]*(.+?)[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_NOT_A_VENDOR_LINE = re.compile(
    r"\b(invoice|bill|ship|description|amount|item|qty|total|date|due)\b", re.IGNORECASE
)


def find_vendor(text: str) -> FieldResult:
    match = _VENDOR_LABEL.search(text)
    if match:
        return FieldResult(match.group(1).strip(), 0.95, "labeled vendor line")
    # Fallback: a plain company name near the top of the page. Less certain.
    for line in (raw.strip() for raw in text.splitlines()[:3]):
        if not line or ":" in line or re.search(r"\d", line) or _NOT_A_VENDOR_LINE.search(line):
            continue
        return FieldResult(line, 0.7, "no vendor label; taken from top of page")
    return FieldResult(None, 0.0, "vendor not found")


# ---------------------------------------------------------------- invoice number
_INVOICE_NUMBER = re.compile(
    r"\bInvoice[ \t]*(?:Number|No\.?|#)[ \t]*:?[ \t]*([A-Za-z0-9][A-Za-z0-9\-/]*)",
    re.IGNORECASE,
)


def find_invoice_number(text: str) -> FieldResult:
    match = _INVOICE_NUMBER.search(text)
    if match:
        return FieldResult(match.group(1), 0.95, "labeled invoice number")
    return FieldResult(None, 0.0, "invoice number label not found")


# ---------------------------------------------------------------- date
_DATE_LABEL = r"(?:^|\n)[ \t]*(?:Invoice[ \t]+)?Date[ \t]*:[ \t]*"
_ISO_DATE = re.compile(_DATE_LABEL + r"(\d{4})-(\d{1,2})-(\d{1,2})\b", re.IGNORECASE)
_LONG_DATE = re.compile(_DATE_LABEL + r"([A-Za-z]+)\.?[ \t]+(\d{1,2}),?[ \t]+(\d{4})\b", re.IGNORECASE)
_SLASH_DATE = re.compile(_DATE_LABEL + r"(\d{1,2})/(\d{1,2})/(\d{4})\b", re.IGNORECASE)


def _make_date(year: int, month: int, day: int, confidence: float, reason: str) -> FieldResult:
    try:
        value = date(year, month, day)
    except ValueError:
        return FieldResult(None, 0.0, "date is not a real calendar date")
    return FieldResult(value.isoformat(), confidence, reason)


def find_date(text: str) -> FieldResult:
    match = _ISO_DATE.search(text)
    if match:
        return _make_date(int(match[1]), int(match[2]), int(match[3]), 0.95, "year-month-day date")

    match = _LONG_DATE.search(text)
    if match:
        month = MONTHS.get(match[1].lower())
        if month is None:
            return FieldResult(None, 0.0, "month name not recognised")
        return _make_date(int(match[3]), month, int(match[2]), 0.9, "written-out date")

    match = _SLASH_DATE.search(text)
    if match:
        first, second, year = int(match[1]), int(match[2]), int(match[3])
        if first > 12 and second <= 12:  # day first, e.g. 25/04/2026
            return _make_date(year, second, first, 0.9, "day-first numeric date")
        if second > 12 and first <= 12:  # month first, e.g. 04/25/2026
            return _make_date(year, first, second, 0.9, "month-first numeric date")
        if first <= 12 and second <= 12:
            return FieldResult(None, 0.3, "ambiguous numeric date: day and month both 12 or less")
        return FieldResult(None, 0.0, "numeric date is not valid")

    return FieldResult(None, 0.0, "date label not found")


# ---------------------------------------------------------------- total
_TOTAL_LINE = re.compile(
    r"^[ \t]*(Total[ \t]+Due|Amount[ \t]+Due|Balance[ \t]+Due|Grand[ \t]+Total|Total)"
    r"[ \t]*:?[ \t]*\$?[ \t]*(\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
# Lower rank wins. "Subtotal" and "Sales tax" lines never match these labels.
_TOTAL_RANK = {"total due": 0, "amount due": 0, "balance due": 0, "grand total": 1, "total": 2}


def find_total(text: str) -> FieldResult:
    hits = []
    for match in _TOTAL_LINE.finditer(text):
        label = " ".join(match[1].lower().split())
        hits.append((_TOTAL_RANK[label], float(match[2].replace(",", ""))))
    if not hits:
        return FieldResult(None, 0.0, "total label not found")
    best_rank = min(rank for rank, _ in hits)
    values = [value for rank, value in hits if rank == best_rank]
    chosen = values[-1]
    if len(set(values)) > 1:
        return FieldResult(f"{chosen:.2f}", 0.5, "several different totals found")
    return FieldResult(f"{chosen:.2f}", 0.95, "single total line")


# ---------------------------------------------------------------- entry points
def extract_invoice_from_text(text: str, source: str = "") -> Invoice:
    return Invoice(
        source=source,
        vendor=find_vendor(text),
        invoice_number=find_invoice_number(text),
        date=find_date(text),
        total=find_total(text),
    )


def read_pdf_text(path: str | Path) -> str:
    with pdfplumber.open(path) as pdf:
        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    if not text.strip():
        raise UnreadableInvoice("no text layer found")
    return text


def ocr_available() -> bool:
    """True when the Tesseract program and the Python wrapper are both installed."""
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def ocr_pdf_text(path: str | Path, resolution: int = 300) -> str:
    """Read the text of a scanned PDF page by page with Tesseract optical character recognition."""
    import pytesseract

    parts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            image = page.to_image(resolution=resolution).original
            parts.append(pytesseract.image_to_string(image))
    return "\n".join(parts)


def _cap_for_ocr(invoice: Invoice) -> Invoice:
    """OCR errors are easy to miss, so every OCR-read field stays below the review threshold."""
    capped = {
        name: FieldResult(result.value, min(result.confidence, OCR_CONFIDENCE_CAP),
                          f"{result.reason} (read by OCR)")
        for name, result in invoice.fields().items()
    }
    return replace(invoice, **capped)


def extract_invoice_from_pdf(path: str | Path) -> Invoice:
    path = Path(path)
    try:
        return extract_invoice_from_text(read_pdf_text(path), source=path.name)
    except UnreadableInvoice:
        if not ocr_available():
            raise UnreadableInvoice("no text layer found and OCR is not installed (scanned files need OCR)")
    text = ocr_pdf_text(path)
    if not text.strip():
        raise UnreadableInvoice("no readable text (no text layer, and OCR found nothing)")
    return _cap_for_ocr(extract_invoice_from_text(text, source=path.name))
