"""Create the made-up sample invoice set and its ground-truth file.

Run from the repository root:  python tools/make_samples.py

Every vendor, invoice number, address, and amount is invented. The set has
30 invoices in five layouts, plus one duplicate copy and two unreadable files.
Layout 3 (bare header) has no vendor label, and three of its invoices have no
vendor name at all. Its dates use day-first numbers, and some are ambiguous.
"""
from __future__ import annotations

import json
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
TRUTH = ROOT / "measurement" / "ground_truth.json"
SEED = 2026

VENDORS = [
    "Brightwater Office Supply Ltd.",
    "Cedar Ridge Print Co.",
    "Halvorsen Electrical Inc.",
    "Pinecrest Catering Ltd.",
    "Quillfeather Software Inc.",
    "Tessellate Parts Corp.",
    "Larkspur Cleaning Services",
    "Morrow Field Equipment Ltd.",
]
LAYOUTS = ["stacked", "tax_and_long_date", "bare_header", "table", "balance_due"]
MISSING_VENDOR_INDEXES = {2, 7, 12}  # all in the bare_header layout
TAX_RATE = 0.13


def money(amount: float) -> str:
    return f"{amount:,.2f}"


def make_record(index: int, rng: random.Random) -> dict:
    layout = LAYOUTS[index % len(LAYOUTS)]
    issued = date(2026, 1, 1) + timedelta(days=rng.randint(0, 320))
    subtotal = round(rng.uniform(80, 4000), 2)
    taxed = layout in ("stacked", "tax_and_long_date")
    tax = round(subtotal * TAX_RATE, 2) if taxed else 0.0
    return {
        "index": index,
        "layout": layout,
        "vendor": None if index in MISSING_VENDOR_INDEXES else VENDORS[index % len(VENDORS)],
        "invoice_number": f"INV-2026-{index + 1:04d}",
        "issued": issued,
        "due": issued + timedelta(days=30),
        "subtotal": subtotal,
        "tax": tax,
        "total": round(subtotal + tax, 2),
    }


def lines_for(record: dict) -> list[str]:
    r = record
    iso, due_iso = r["issued"].isoformat(), r["due"].isoformat()
    total, sub, tax, vendor = money(r["total"]), money(r["subtotal"]), money(r["tax"]), r["vendor"]
    if r["layout"] == "stacked":
        return [
            "INVOICE",
            f"From: {vendor}",
            f"Invoice Number: {r['invoice_number']}",
            f"Date: {iso}",
            "",
            "Description                          Amount",
            f"Consulting services                  {sub}",
            f"Subtotal: ${sub}",
            f"Sales tax (13%): ${tax}",
            f"Total Due: ${total}",
        ]
    if r["layout"] == "tax_and_long_date":
        long_date = f"{r['issued']:%B} {r['issued'].day}, {r['issued'].year}"
        return [
            f"Vendor: {vendor}",
            f"Invoice No. {r['invoice_number']}",
            f"Invoice Date: {long_date}",
            f"Due Date: {due_iso}",
            "",
            "Printing and supplies",
            f"Subtotal: ${sub}",
            f"Sales tax (13%): ${tax}",
            f"Total Due: ${total}",
        ]
    if r["layout"] == "bare_header":
        top = ["TAX INVOICE"] + ([vendor] if vendor else [])
        return top + [
            f"Invoice #: {r['invoice_number']}",
            f"Date: {r['issued']:%d/%m/%Y}",
            f"Bill To: Sample Client {r['index'] + 1}",
            "",
            "Description    Amount",
            f"Services       {total}",
            f"Total: ${total}",
        ]
    if r["layout"] == "table":
        first = round(r["subtotal"] * 0.4, 2)
        second = round(r["subtotal"] - first, 2)
        return [
            f"Vendor: {vendor}",
            f"Invoice Number: {r['invoice_number']}",
            f"Date: {iso}",
            "",
            "Item            Qty    Unit price    Amount",
            f"Widget A          1        {money(first)}    {money(first)}",
            f"Widget B          1        {money(second)}    {money(second)}",
            "",
            f"Total: ${total}",
        ]
    # balance_due
    return [
        f"Vendor: {vendor}",
        f"Invoice #: {r['invoice_number']}",
        f"Invoice Date: {iso}",
        f"Due Date: {due_iso}",
        "Payment terms: Net 30",
        "",
        f"Amount Due: ${total}",
    ]


def write_pdf(path: Path, lines: list[str]) -> None:
    pdf = canvas.Canvas(str(path), pagesize=letter, invariant=1)
    pdf.setFont("Helvetica", 11)
    y = 740
    for line in lines:
        pdf.drawString(72, y, line)
        y -= 18
    pdf.save()


def main() -> None:
    rng = random.Random(SEED)
    SAMPLES.mkdir(parents=True, exist_ok=True)
    TRUTH.parent.mkdir(parents=True, exist_ok=True)
    for old in SAMPLES.glob("*"):
        old.unlink()

    invoices = []
    for index in range(30):
        record = make_record(index, rng)
        filename = f"invoice_{index + 1:02d}_{record['layout']}.pdf"
        write_pdf(SAMPLES / filename, lines_for(record))
        invoices.append({
            "file": filename,
            "layout": record["layout"],
            "vendor": record["vendor"],
            "invoice_number": record["invoice_number"],
            "date": record["issued"].isoformat(),
            "total": f"{record['total']:.2f}",
        })

    # One duplicate copy of invoice 1, same bytes, to test duplicate skipping.
    shutil.copyfile(SAMPLES / invoices[0]["file"], SAMPLES / "invoice_01_stacked_copy.pdf")
    # Two unreadable files to test that bad input is logged and skipped.
    (SAMPLES / "unreadable_corrupt.pdf").write_bytes(b"%PDF-1.4\n this is not a real invoice \x00\xff\xfe garbage")
    (SAMPLES / "unreadable_empty.pdf").write_bytes(b"")

    truth = {
        "note": "Made-up invoices. Vendor is null where the sample has no vendor name.",
        "invoices": invoices,
        "unreadable": ["unreadable_corrupt.pdf", "unreadable_empty.pdf"],
        "duplicates": ["invoice_01_stacked_copy.pdf"],
    }
    TRUTH.write_text(json.dumps(truth, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(invoices)} invoices, 1 duplicate, 2 unreadable files to {SAMPLES}")


if __name__ == "__main__":
    main()
