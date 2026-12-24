# Measured results

Measured on 6 made-up invoices (sample set in scanned_samples). Review threshold: confidence below 0.80 goes to the review list.

These figures come from synthetic samples written for this project, not real invoices. Expect different numbers on real invoices.

## Accuracy by field

| Field | Correct | Accuracy |
|---|---|---|
| vendor | 6 of 6 | 100.0% |
| invoice_number | 6 of 6 | 100.0% |
| date | 6 of 6 | 100.0% |
| total | 6 of 6 | 100.0% |

## Review and safety

| Measure | Value |
|---|---|
| Review rate (sent to review list) | 100.0% |
| Wrong values accepted without review | 0 |
| Wrong share among accepted invoices | 0.0% |
| Tool run time per invoice | 0.621 seconds |

## Time saved per 100 invoices

Pending. Time the manual process on the same invoices (Phase 1), then rerun `python -m invoice_inbox evaluate` with `--manual-minutes-per-invoice` and `--review-minutes-per-flagged`.

## Misses

| File | Field | Expected | Got | Flagged for review |
|---|---|---|---|---|
