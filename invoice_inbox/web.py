"""Optional browser upload page (Phase 8).

Upload invoice files, get back one zip with the results spreadsheet, the review
spreadsheet, and the run log. Files are processed in a temporary folder that is
deleted when the request finishes.

Run locally:  python -m invoice_inbox.web   then open http://127.0.0.1:5000
"""
from __future__ import annotations

import io
import tempfile
import zipfile
from pathlib import Path

from flask import Flask, Response, render_template_string, request
from werkzeug.utils import secure_filename

from .pipeline import run_pipeline

MAX_FILES = 50
MAX_FILE_BYTES = 10 * 1024 * 1024

PAGE = """<!doctype html>
<meta charset="utf-8">
<title>Invoice Inbox</title>
<h1>Invoice Inbox</h1>
<p>Choose up to {{ max_files }} invoice files. You will get back a zip file with the results
spreadsheet, the review spreadsheet, and a run log. Files are deleted once processing finishes.</p>
<p>Use only invoices with made-up details. Do not upload real personal or business invoices to a shared copy of this page.</p>
<form method="post" action="/process" enctype="multipart/form-data">
  <input type="file" name="invoices" accept=".pdf" multiple required>
  <button type="submit">Process invoices</button>
</form>
{% if error %}<p><strong>{{ error }}</strong></p>{% endif %}
"""


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILES * MAX_FILE_BYTES

    def page(error: str | None = None, status: int = 200) -> tuple[str, int]:
        return render_template_string(PAGE, max_files=MAX_FILES, error=error), status

    @app.get("/")
    def index():
        return page()

    @app.post("/process")
    def process():
        uploads = [f for f in request.files.getlist("invoices") if f.filename]
        if not uploads:
            return page("Choose at least one invoice file.", 400)
        if len(uploads) > MAX_FILES:
            return page(f"Upload at most {MAX_FILES} files at a time.", 400)

        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp) / "inbox"
            output = Path(tmp) / "output"
            inbox.mkdir()
            for index, upload in enumerate(uploads, start=1):
                data = upload.read(MAX_FILE_BYTES + 1)
                if len(data) > MAX_FILE_BYTES:
                    return page(f"{upload.filename} is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB.", 400)
                name = secure_filename(upload.filename) or f"upload_{index}"
                target = inbox / name
                if target.exists():  # two uploads with the same name must both be kept
                    target = inbox / f"{index}_{name}"
                target.write_bytes(data)

            run_pipeline(inbox, output)

            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for produced in sorted(output.iterdir()):
                    archive.write(produced, arcname=produced.name)

        return Response(
            buffer.getvalue(),
            mimetype="application/zip",
            headers={"Content-Disposition": "attachment; filename=invoice_results.zip"},
        )

    @app.errorhandler(413)
    def too_large(_error):
        return page(f"The upload is too large. Limit: {MAX_FILES} files, {MAX_FILE_BYTES // (1024 * 1024)} MB each.", 413)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
