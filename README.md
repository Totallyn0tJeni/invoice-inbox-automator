[![tests](https://github.com/Totallyn0tJeni/invoice-inbox-automator/actions/workflows/tests.yml/badge.svg)](https://github.com/Totallyn0tJeni/invoice-inbox-automator/actions/workflows/tests.yml)

# Invoice Inbox Automator

Drop invoice files into a folder, run one command, and get a spreadsheet of the vendor, invoice number, date, and total from each one. Any row the tool is unsure about goes to a separate review spreadsheet with the reason written beside it. Duplicate invoices are skipped, and every run is logged with a timestamp.

> **Privacy first.** Use only invoices you create yourself, with made-up company names, addresses, and amounts. Never commit a real invoice with personal or business details to this repository. Every sample in `samples/` is invented.

## Results

The measurements below come from 30 made-up invoices in five layouts. They are not from real invoices, so expect different numbers on your own files. The full table, including every miss, is in [`measurement/RESULTS.md`](measurement/RESULTS.md).

| Measure | Result |
|---|---|
| Vendor accuracy | 100.0% (30 of 30) |
| Invoice number accuracy | 100.0% (30 of 30) |
| Date accuracy | 96.7% (29 of 30) |
| Total accuracy | 100.0% (30 of 30) |
| Review rate | 20.0% of invoices sent to review |
| Wrong values accepted without review | 0 |
| Time saved per 100 invoices | Pending. Needs a timed manual baseline on the same invoices (see below). |

**How they were measured.** `python -m invoice_inbox evaluate` runs the same rules used in production over the sample set and compares each field with the values recorded in `measurement/ground_truth.json`. A field counts as correct only when the extracted value matches the recorded value exactly. The review rate is the share of invoices with at least one field below the confidence threshold of 0.80.

**Time saved is not measured yet.** Phase 1 of the build guide asks you to time the manual process on 20 invoices. Once you have that number, rerun `python -m invoice_inbox evaluate --manual-minutes-per-invoice <minutes> --review-minutes-per-flagged <minutes>` to fill in the table.

## Quick start

Requires Python 3.12 or newer.

```bash
pip install -r requirements.txt

# Process every invoice in a folder
python -m invoice_inbox run --inbox samples --out output

# Measure accuracy against the ground-truth file
python -m invoice_inbox evaluate
```

`run` writes three files to the output folder:

- `results.xlsx`: accepted invoices, one row each, with a confidence score.
- `review.xlsx`: flagged invoices, with the reason for each flag.
- `run_log.txt`: a timestamped line for every file, including skipped duplicates and unreadable files.

Running the same folder again adds no duplicate rows.

## How it works

```
inbox/ folder --> read text --> find fields with rules --> score confidence
                                                  |
                              high confidence --> results.xlsx
                              low confidence  --> review.xlsx
                              duplicate       --> skipped, logged
                              unreadable      --> skipped, logged
```

Each field has its own rule and returns a value and a confidence score. A labeled line such as `Invoice Number: INV-2026-0042` scores 0.95. A vendor name taken from the top of the page without a label scores 0.7, so it always goes to review. An invoice goes to review when any field scores below 0.80.

Dates are converted to the year-month-day form (`2026-03-05`). A numeric date such as `05/04/2026` could be read two ways, so the tool leaves it blank and flags it rather than guess.

## Browser upload page (optional)

```bash
python -m invoice_inbox.web
```

Then open http://127.0.0.1:5000, choose invoice files, and download a zip with both spreadsheets and the run log. Files are processed in a temporary folder and deleted afterwards.

## Running the tests

```bash
pytest -v
```

The tests use the committed sample set, so they run without any extra setup. GitHub Actions runs them on every push (see `.github/workflows/tests.yml`).

## Project layout

```
invoice_inbox/     the tool: extraction rules, spreadsheets, pipeline, measurement
samples/           made-up invoices, one duplicate, and two unreadable files
measurement/       ground-truth values and the measured results
tools/make_samples.py   regenerates the sample set
tests/             automated tests
docs/decision-log.md    the rules chosen and where they fail
```

To regenerate the sample set, install the development requirements and run `python tools/make_samples.py`.

## Known limits

- **Scanned invoices need Tesseract.** Files with no text layer are read by optical character recognition (OCR) when Tesseract is installed. Every OCR result goes to review, because OCR errors are easy to miss. Without Tesseract, scanned files are logged as skipped. See [`measurement/SCANNED_RESULTS.md`](measurement/SCANNED_RESULTS.md).
- **Unusual layouts go to review.** The rules were written for the five layouts in the sample set. Real invoices will need more rules, added only where the measurements show errors.
- **The sample set is synthetic.** Accuracy on real invoices has not been measured.
- **The browser upload page is local only.** Run `python -m invoice_inbox.web` and open http://127.0.0.1:5000. It is not hosted anywhere.

See [`docs/decision-log.md`](docs/decision-log.md) for the reasoning behind each rule and the cases where it fails.

## Stretch goal: customer feedback themes

The same flow applies to a folder of feedback comments. `python -m feedback_themes run --inbox feedback_samples --out output` counts how many comments mention each theme (delivery, price, quality, support, usability) and sends comments with no matching theme to a review workbook. `python -m feedback_themes evaluate` measures this against `measurement/feedback_ground_truth.json`. The method and its known weak points are in [`docs/feedback-decision-log.md`](docs/feedback-decision-log.md).

## License

Released under an open-source license. See [LICENSE](LICENSE).
