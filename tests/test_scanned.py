from pathlib import Path

import pytest

import invoice_inbox.extract as extract
from invoice_inbox.evaluate import evaluate
from invoice_inbox.extract import OCR_CONFIDENCE_CAP, UnreadableInvoice, extract_invoice_from_pdf, ocr_available
from invoice_inbox.pipeline import run_pipeline

REPO = Path(__file__).resolve().parent.parent
SCANNED = REPO / "scanned_samples"
SCANNED_TRUTH = REPO / "measurement" / "scanned_ground_truth.json"
needs_ocr = pytest.mark.skipif(not ocr_available(), reason="Tesseract OCR is not installed here")


@needs_ocr
def test_scanned_invoice_is_read_by_ocr_and_capped_below_threshold():
    invoice = extract_invoice_from_pdf(SCANNED / "scan_invoice_01_stacked.pdf")
    assert invoice.total.value == "1505.59"
    assert all(r.confidence <= OCR_CONFIDENCE_CAP for r in invoice.fields().values())
    assert set(invoice.low_confidence_fields()) == {"vendor", "invoice_number", "date", "total"}


@needs_ocr
def test_ocr_accuracy_on_scanned_set():
    metrics = evaluate(SCANNED, SCANNED_TRUTH)
    assert metrics["wrong_accepted"] == 0
    assert metrics["review_rate"] == 1.0  # by design: OCR output always gets a person's check
    for field, accuracy in metrics["field_accuracy"].items():
        assert accuracy >= 0.9, field


def test_scanned_file_is_skipped_when_ocr_is_not_installed(monkeypatch, tmp_path):
    monkeypatch.setattr(extract, "ocr_available", lambda: False)
    summary = run_pipeline(SCANNED, tmp_path)
    assert summary.counts["skipped"] == len(list(SCANNED.glob("*.pdf")))
    assert all("OCR is not installed" in o.detail for o in summary.outcomes if o.status == "skipped")


def test_ocr_not_installed_raises_unreadable(monkeypatch):
    monkeypatch.setattr(extract, "ocr_available", lambda: False)
    with pytest.raises(UnreadableInvoice):
        extract_invoice_from_pdf(SCANNED / "scan_invoice_01_stacked.pdf")
