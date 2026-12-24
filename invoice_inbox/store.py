"""Read and write the results and review spreadsheets (Excel-compatible .xlsx files)."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

RESULT_HEADERS = ["file", "vendor", "invoice_number", "date", "total", "confidence", "processed_at"]
REVIEW_HEADERS = RESULT_HEADERS + ["review_reasons"]


def read_rows(path: Path) -> list[dict]:
    """Return each data row of a workbook as a dict keyed by its header. Missing file gives []."""
    path = Path(path)
    if not path.exists():
        return []
    workbook = load_workbook(path, read_only=True)
    try:
        rows = list(workbook.active.iter_rows(values_only=True))
    finally:
        workbook.close()
    if not rows:
        return []
    header = rows[0]
    return [dict(zip(header, row)) for row in rows[1:] if any(v is not None for v in row)]


def append_rows(path: Path, headers: list[str], rows: list[list]) -> None:
    """Append rows to the first sheet, creating the workbook with a bold header if needed."""
    path = Path(path)
    if path.exists():
        workbook = load_workbook(path)
        sheet = workbook.active
    else:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Invoices"
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "A2"
        for index, header in enumerate(headers, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = max(14, len(header) + 4)
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    workbook.close()
