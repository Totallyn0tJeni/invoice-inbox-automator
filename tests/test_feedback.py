from pathlib import Path

from feedback_themes.evaluate import evaluate
from feedback_themes.rules import classify
from feedback_themes.run import process_folder

REPO = Path(__file__).resolve().parent.parent
SAMPLES = REPO / "feedback_samples"
TRUTH = REPO / "measurement" / "feedback_ground_truth.json"


def test_themes_are_assigned_from_keywords():
    assert classify("The courier was polite and the parcel arrived on time") == {"delivery"}
    assert classify("Great value for the price") == {"price"}
    assert classify("Sturdy and easy to adjust") == {"quality", "usability"}


def test_comment_without_a_matching_keyword_is_unclear():
    assert classify("I love it.") == set()


def test_matching_ignores_case():
    assert classify("EXPENSIVE for what it is") == {"price"}


def test_every_sample_comment_has_a_recorded_answer():
    import json

    truth = json.loads(TRUTH.read_text(encoding="utf-8"))["comments"]
    assert len(truth) == 20
    for entry in truth:
        assert (SAMPLES / entry["file"]).exists()


def test_folder_run_writes_theme_and_review_workbooks(tmp_path):
    from openpyxl import load_workbook

    result = process_folder(SAMPLES, tmp_path)
    assert result.theme_counts()["support"] == 3
    assert len(result.unclear) == 3
    themes = load_workbook(tmp_path / "themes.xlsx")
    assert themes.sheetnames == ["Comments", "Theme counts"]
    review = load_workbook(tmp_path / "review.xlsx").active
    assert review.max_row - 1 == 3


def test_measurement_has_no_false_theme_claims_except_known_miss():
    metrics = evaluate(SAMPLES, TRUTH)
    # Known limit, see docs/feedback-decision-log.md: packaging damage is not tagged as delivery.
    assert metrics["wrong_accepted"] == 1
    assert [m["file"] for m in metrics["misses"]] == ["comment_20.txt"]
    assert metrics["review_rate"] == 0.15
