# Demo: from a folder of invoices to a spreadsheet

This walkthrough uses the made-up sample set, so you can run every step without any real invoices.

## 1. Install

```bash
pip install -r requirements.txt
```

## 2. Run the tool on the sample folder

```bash
python -m invoice_inbox run --inbox samples --out output
```

The output lists one line per file. Here is the start of a real run:

```
accepted  invoice_01_stacked.pdf  confidence 0.95
duplicate invoice_01_stacked_copy.pdf  same vendor, invoice number, and total as an earlier invoice
accepted  invoice_02_tax_and_long_date.pdf  confidence 0.9
review    invoice_03_bare_header.pdf  vendor: vendor not found
...
skipped   unreadable_corrupt.pdf  could not read file (...)
totals: accepted 24, review 6, duplicate 1, skipped 2
```

## 3. Open the spreadsheets

- `output/results.xlsx` holds the 24 invoices accepted without review.
- `output/review.xlsx` holds the 6 invoices that need a person to check them. The last column gives the reason, such as "vendor: vendor not found".
- `output/run_log.txt` records every file in every run, with the time it was processed.

## 4. Run it again

```bash
python -m invoice_inbox run --inbox samples --out output
```

Both spreadsheets stay the same size. Every invoice is now a duplicate or skipped, so no rows are added.

## 5. Measure accuracy

```bash
python -m invoice_inbox evaluate
```

This compares the tool's values with the recorded correct values in `measurement/ground_truth.json` and writes `measurement/RESULTS.md`.

## 6. Use the browser page (optional)

```bash
python -m invoice_inbox.web
```

Open http://127.0.0.1:5000, choose the sample files, and download the zip file. It contains the same two spreadsheets and the run log.
