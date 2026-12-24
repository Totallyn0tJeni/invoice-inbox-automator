from invoice_inbox.extract import CONFIDENCE_THRESHOLD, extract_invoice_from_text


STACKED = """INVOICE
From: Pinecrest Catering Ltd.
Invoice Number: INV-2026-0042
Date: 2026-03-05
Description Amount
Subtotal: $1,000.00
Sales tax (13%): $130.00
Total Due: $1,130.00"""


def test_clear_invoice_scores_high_on_every_field():
    invoice = extract_invoice_from_text(STACKED)
    assert invoice.vendor.value == "Pinecrest Catering Ltd."
    assert invoice.invoice_number.value == "INV-2026-0042"
    assert invoice.date.value == "2026-03-05"
    assert invoice.total.value == "1130.00"
    assert invoice.confidence >= 0.9
    assert invoice.low_confidence_fields() == {}


def test_total_ignores_subtotal_and_tax_lines():
    invoice = extract_invoice_from_text(STACKED)
    assert invoice.total.value == "1130.00"  # not 1000.00 and not 130.00


def test_amount_due_is_read_as_the_total():
    text = "Vendor: Tessellate Parts Corp.\nInvoice #: T-17\nDate: 2026-01-09\nAmount Due: $88.50"
    invoice = extract_invoice_from_text(text)
    assert invoice.total.value == "88.50"


def test_written_out_date_is_normalised_to_iso():
    text = "Vendor: Cedar Ridge Print Co.\nInvoice No. C-9\nInvoice Date: March 5, 2026\nTotal: $10.00"
    assert extract_invoice_from_text(text).date.value == "2026-03-05"


def test_due_date_is_not_mistaken_for_invoice_date():
    text = "Vendor: Cedar Ridge Print Co.\nInvoice No. C-9\nDue Date: 2026-04-30\nTotal: $10.00"
    invoice = extract_invoice_from_text(text)
    assert invoice.date.value is None
    assert invoice.date.confidence == 0.0


def test_unambiguous_day_first_date_is_accepted():
    text = "Vendor: Halvorsen Electrical Inc.\nInvoice #: H-2\nDate: 25/04/2026\nTotal: $5.00"
    invoice = extract_invoice_from_text(text)
    assert invoice.date.value == "2026-04-25"
    assert invoice.date.confidence >= CONFIDENCE_THRESHOLD


def test_ambiguous_numeric_date_is_left_empty_and_flagged():
    text = "Vendor: Halvorsen Electrical Inc.\nInvoice #: H-3\nDate: 05/04/2026\nTotal: $5.00"
    invoice = extract_invoice_from_text(text)
    assert invoice.date.value is None  # never guess between April 5 and May 4
    assert "date" in invoice.low_confidence_fields()


def test_impossible_date_is_rejected():
    text = "Vendor: Halvorsen Electrical Inc.\nInvoice #: H-4\nDate: 2026-02-30\nTotal: $5.00"
    invoice = extract_invoice_from_text(text)
    assert invoice.date.value is None


def test_missing_vendor_is_not_invented():
    text = "TAX INVOICE\nInvoice #: X-1\nDate: 2026-06-01\nBill To: Sample Client\nTotal: $20.00"
    invoice = extract_invoice_from_text(text)
    assert invoice.vendor.value is None
    assert "vendor" in invoice.low_confidence_fields()


def test_unlabeled_vendor_from_top_of_page_is_flagged_for_review():
    text = "TAX INVOICE\nCedar Ridge Print Co.\nInvoice #: X-2\nDate: 2026-06-01\nTotal: $20.00"
    invoice = extract_invoice_from_text(text)
    assert invoice.vendor.value == "Cedar Ridge Print Co."
    assert invoice.vendor.confidence < CONFIDENCE_THRESHOLD


def test_conflicting_totals_are_flagged():
    text = "Vendor: Morrow Field Equipment Ltd.\nInvoice #: M-1\nDate: 2026-06-01\nTotal: $20.00\nTotal: $25.00"
    invoice = extract_invoice_from_text(text)
    assert "total" in invoice.low_confidence_fields()


def test_unusual_page_with_no_labels_scores_low():
    text = "Thanks for your order!\nsee attached\n???"
    invoice = extract_invoice_from_text(text)
    assert invoice.confidence < CONFIDENCE_THRESHOLD
    assert set(invoice.low_confidence_fields()) == {"vendor", "invoice_number", "date", "total"}
