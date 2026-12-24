import io
import zipfile
from pathlib import Path

import pytest

from invoice_inbox.web import MAX_FILES, create_app

REPO = Path(__file__).resolve().parent.parent
SAMPLES = REPO / "samples"


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def _upload(name: str, data: bytes):
    return (io.BytesIO(data), name)


def test_upload_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b'name="invoices"' in response.data


def test_processing_returns_zip_with_spreadsheets_and_log(client):
    files = [_upload(p.name, p.read_bytes()) for p in sorted(SAMPLES.glob("invoice_0[1-4]*.pdf"))]
    response = client.post("/process", data={"invoices": files}, content_type="multipart/form-data")
    assert response.status_code == 200
    assert response.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        names = set(archive.namelist())
    assert {"results.xlsx", "review.xlsx", "run_log.txt"} <= names
    assert "run_log.txt" in names


def test_no_files_is_rejected(client):
    response = client.post("/process", data={}, content_type="multipart/form-data")
    assert response.status_code == 400
    assert b"Choose at least one invoice file" in response.data


def test_too_many_files_is_rejected(client):
    files = [_upload(f"f{i}.pdf", b"x") for i in range(MAX_FILES + 1)]
    response = client.post("/process", data={"invoices": files}, content_type="multipart/form-data")
    assert response.status_code == 400


def test_unsafe_file_name_is_cleaned_and_bad_file_is_skipped(client):
    files = [_upload("../../etc/passwd.pdf", b"not a real pdf")]
    response = client.post("/process", data={"invoices": files}, content_type="multipart/form-data")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        log = archive.read("run_log.txt").decode("utf-8")
    assert "passwd.pdf" in log
    assert "../" not in log
    assert "skipped" in log
