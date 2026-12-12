"""Small real files, generated so that nothing binary is kept in the repository."""

import io
import zipfile

from docx import Document
from reportlab.pdfgen.canvas import Canvas


def pdf(*pages: list[str], password: str | None = None) -> bytes:
    """A PDF with one list of lines for each page."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, encrypt=password, invariant=1)
    for lines in pages:
        for index, line in enumerate(lines):
            canvas.drawString(72, 750 - index * 16, line)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def docx() -> bytes:
    document = Document()
    document.add_paragraph("Introduction before any heading.")
    document.add_heading("Returns", level=1)
    document.add_paragraph("Items may be returned within 30 days.")
    document.add_heading("Fees", level=2)
    table = document.add_table(rows=2, cols=2)
    for row, values in zip(table.rows, (("Delivery", "Cost"), ("Standard", "$5")), strict=True):
        for cell, value in zip(row.cells, values, strict=True):
            cell.text = value
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def zip_bomb() -> bytes:
    """About 200 KB that claims to unpack to just over the limit."""
    buffer = io.BytesIO()
    with (
        zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive,
        archive.open("word/document.xml", "w") as entry,
    ):
        for _ in range(201):
            entry.write(bytes(1024 * 1024))
    return buffer.getvalue()
