# Decision log

This log records each rule chosen, why it was chosen, and where it fails. Update it whenever a measurement shows a new error.

## Confidence scores

| Situation | Score | Why |
|---|---|---|
| Labeled field (for example `Invoice Number:`) | 0.95 | The label is explicit, so the value is almost certainly right. |
| Written-out date (`March 5, 2026`) | 0.90 | Unambiguous, but the month-name lookup can still fail on unusual wording. |
| Day-first or month-first numeric date with one part over 12 | 0.90 | Only one reading is possible. |
| Vendor taken from the top of the page with no label | 0.70 | A plain line near the top is often the vendor, but not always. Always routed to review. |
| Ambiguous numeric date (both parts 12 or less) | left blank, 0.30 | Guessing would risk a silently wrong date. |
| Several different totals on the page | 0.50 | The total is uncertain, so the invoice goes to review. |

**Threshold: 0.80.** Any field below this sends the invoice to review. The threshold is a default. Change it with `--threshold` once real invoices show where the errors fall.

## Rules by field

**Vendor.** The labeled line (`Vendor:`, `From:`, `Supplier:`, and similar) is used first. Otherwise the first plain line in the top three lines is used, skipping lines with a colon, a digit, or a word such as "invoice", "bill to", or "description". The top-three limit keeps table headers from being mistaken for a vendor name.
- *Fails when:* a vendor appears only as a logo or image, or when the page has no label and the vendor is not in the top three lines. The tool then reports the vendor as not found and does not invent one.

**Invoice number.** Matches `Invoice Number`, `Invoice No.`, or `Invoice #`, followed by the value.
- *Fails when:* the label is written as something else, such as `Inv. #` or `Reference`. Add a pattern only after a real invoice shows the label.

**Date.** Checked in this order: `Date:` with a year-month-day value, then a written-out date, then a numeric date. A label of `Due Date` is never read as the invoice date.
- *Fails when:* the invoice has only a numeric date with both parts 12 or less. The field is left blank and flagged.

**Total.** The tool looks for `Total Due`, `Amount Due`, `Balance Due`, `Grand Total`, and `Total`, in that order of priority, and takes the last matching line in the strongest group. `Subtotal` and tax lines never match.
- *Fails when:* the total is printed without a label, or a page lists several totals under the same label. The second case is flagged for review.

## Duplicates

An invoice is a duplicate when its vendor, invoice number, and total match an invoice already in either spreadsheet. Matching ignores letter case and spacing, and totals are compared to the cent.

**Decision: an invoice without an invoice number is never matched on its contents.** Two unrelated invoices can have the same total, and merging them would silently drop one. Such invoices are identified by file name instead, so rerunning the same folder still adds no duplicate rows.

## Failure handling

- A file that is not a portable document (.pdf) file is logged as skipped.
- A file that cannot be opened, is empty, or has no text layer is logged as skipped with the reason. The run continues.
- Scanned files (no text layer) are read with Tesseract optical character recognition when it is installed. Without it, they are logged as skipped with the reason.

## Scanned invoices (OCR)

- **Every OCR-read field is capped at 0.75,** below the 0.80 threshold, so every scanned invoice goes to review. Recognition errors such as a 5 read as an S are easy to miss on a quick look, so a person checks each one.
- **Measured on six clean rendered scans:** 100% field accuracy and 0 wrong values accepted. Real scans (skewed, low resolution, stamped) will score lower. Measure them before relying on OCR.
- **Resolution 300 dpi** is used when rendering each page for OCR.

## Known weak points

1. **Bare-header layout.** In the sample set, every invoice with an unlabeled vendor goes to review. This is deliberate, but it means a 20% review rate. Labeled vendors on real invoices may bring that down.
2. **Ambiguous dates.** Numeric dates with a day and month of 12 or less are never guessed. Some real invoices will always need a manual date.
3. **Synthetic samples.** Every layout in the sample set was written with these rules in mind. Real invoices will differ, and the measured accuracy will probably fall.
4. **Vendor on a logo.** Vendor names printed inside an image are invisible to the tool.
5. **Unusual totals.** A total printed as "Amount: 1,234.56" with no label is not detected.

## Measurement history

| Date | Change | Effect on sample set |
|---|---|---|
| 2026-12-23 | First version of the rules and the sample set | 0 wrong values accepted; 20% sent to review; date accuracy 96.7% |
