from pathlib import Path

from invoice_inbox.pipeline import dedupe_key, run_pipeline
from invoice_inbox.store import REVIEW_HEADERS, read_rows

REPO = Path(__file__).resolve().parent.parent
SAMPLES = REPO / "samples"


def _stored_row_count(out: Path) -> int:
    return len(read_rows(out / "results.xlsx")) + len(read_rows(out / "review.xlsx"))


def test_sample_run_routes_every_readable_invoice(tmp_path):
    summary = run_pipeline(SAMPLES, tmp_path)
    counts = summary.counts
    assert counts["accepted"] + counts["review"] == 30
    assert counts["duplicate"] == 1
    assert counts["skipped"] == 2
    assert counts["review"] > 0  # the bare-header layout must reach review


def test_unreadable_files_are_logged_and_do_not_stop_the_run(tmp_path):
    summary = run_pipeline(SAMPLES, tmp_path)
    skipped = {o.file for o in summary.outcomes if o.status == "skipped"}
    assert skipped == {"unreadable_corrupt.pdf", "unreadable_empty.pdf"}
    log = (tmp_path / "run_log.txt").read_text(encoding="utf-8")
    assert "unreadable_corrupt.pdf" in log and "unreadable_empty.pdf" in log


def test_duplicate_copy_is_skipped_and_logged(tmp_path):
    summary = run_pipeline(SAMPLES, tmp_path)
    dupes = [o for o in summary.outcomes if o.status == "duplicate"]
    assert [o.file for o in dupes] == ["invoice_01_stacked_copy.pdf"]
    assert "invoice_01_stacked_copy.pdf" in (tmp_path / "run_log.txt").read_text(encoding="utf-8")


def test_running_twice_adds_no_rows(tmp_path):
    run_pipeline(SAMPLES, tmp_path)
    before = _stored_row_count(tmp_path)
    second = run_pipeline(SAMPLES, tmp_path, started_at="2026-12-24T09:00:00")
    assert _stored_row_count(tmp_path) == before
    assert second.counts["accepted"] == 0
    assert second.counts["review"] == 0


def test_review_rows_carry_reasons(tmp_path):
    run_pipeline(SAMPLES, tmp_path)
    rows = read_rows(tmp_path / "review.xlsx")
    assert rows, "expected some invoices in the review list"
    assert set(REVIEW_HEADERS) == set(rows[0].keys())
    assert all(row["review_reasons"] for row in rows)


def test_every_run_is_logged_with_a_timestamp(tmp_path):
    run_pipeline(SAMPLES, tmp_path, started_at="2026-12-24T09:00:00")
    log = (tmp_path / "run_log.txt").read_text(encoding="utf-8")
    assert "run started 2026-12-24T09:00:00" in log
    assert "totals:" in log


def test_dedupe_key_does_not_merge_unnumbered_invoices_with_equal_totals():
    a = dedupe_key("a.pdf", None, None, "50.00")
    b = dedupe_key("b.pdf", None, None, "50.00")
    assert a != b


def test_dedupe_key_ignores_case_and_formatting_of_numbers():
    a = dedupe_key("a.pdf", "Cedar Ridge", "inv-1", "50")
    b = dedupe_key("b.pdf", "cedar ridge", "INV-1", 50.0)
    assert a == b


def test_valid_pdf_with_no_text_is_skipped_not_fatal(tmp_path):
    import pytest

    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    blank = canvas.Canvas(str(inbox / "blank_scan.pdf"))
    blank.showPage()
    blank.save()
    (inbox / "notes.txt").write_text("not an invoice", encoding="utf-8")

    summary = run_pipeline(inbox, tmp_path / "out")
    statuses = {o.file: o.status for o in summary.outcomes}
    assert statuses == {"blank_scan.pdf": "skipped", "notes.txt": "skipped"}
    assert "no readable text" in summary.outcomes[0].detail or "no text layer" in summary.outcomes[0].detail
