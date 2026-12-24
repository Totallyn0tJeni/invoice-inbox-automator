from pathlib import Path

from invoice_inbox.evaluate import evaluate, time_saved

REPO = Path(__file__).resolve().parent.parent
SAMPLES = REPO / "samples"
TRUTH = REPO / "measurement" / "ground_truth.json"


def test_every_ground_truth_file_exists():
    import json

    truth = json.loads(TRUTH.read_text(encoding="utf-8"))
    for entry in truth["invoices"]:
        assert (SAMPLES / entry["file"]).exists(), entry["file"]
    assert len(truth["invoices"]) == 30


def test_no_wrong_value_is_accepted_without_review():
    metrics = evaluate(SAMPLES, TRUTH)
    assert metrics["wrong_accepted"] == 0, metrics["misses"]


def test_every_field_is_extracted_correctly_on_most_invoices():
    metrics = evaluate(SAMPLES, TRUTH)
    for field, accuracy in metrics["field_accuracy"].items():
        assert accuracy >= 0.9, f"{field} accuracy is {accuracy:.2%}"


def test_time_saved_needs_manual_inputs():
    metrics = evaluate(SAMPLES, TRUTH)
    assert time_saved(metrics, None, None) is None
    saving = time_saved(metrics, manual_minutes_per_invoice=4.0, review_minutes_per_flagged=1.0)
    assert saving["saved"] == saving["manual"] - saving["with_tool"]
