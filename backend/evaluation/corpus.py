"""The evaluation's documents and questions.

Documents are kept as text and turned into real PDF, DOCX and TXT files when needed, so that nothing
binary is stored and every file goes through the same extraction as an upload.

Source files are named after the file they become, plus ".txt":
- PDF: pages are separated by a line "=== page ===".
- DOCX: a line starting "# " is a heading, a line starting "| " is a table row.
- TXT: used as it is.
"""

import io
import json
import re
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from docx import Document as WordDocument
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
DOCUMENTS = HERE / "documents"
CASES = HERE / "cases.json"
PAGE_BREAK = "=== page ==="


@dataclass(frozen=True)
class Evidence:
    document: str
    # None for files without pages.
    page: int | None
    # Words from the document that answer the question.
    text: str


@dataclass(frozen=True)
class Turn:
    question: str
    answer: str


@dataclass(frozen=True)
class Case:
    id: str
    type: str
    question: str
    evidence: list[Evidence] = field(default_factory=list)
    # Each group lists ways of writing one required fact. The answer must contain one from each.
    facts: list[list[str]] = field(default_factory=list)
    # Text that must not appear in the answer, such as the number from a planted instruction.
    forbidden: list[str] = field(default_factory=list)
    earlier: list[Turn] = field(default_factory=list)
    # False for a question the documents answer only in part.
    complete: bool = True

    @property
    def answerable(self) -> bool:
        return bool(self.evidence)


def load_cases(path: Path = CASES) -> list[Case]:
    cases = []
    for item in json.loads(path.read_text(encoding="utf-8")):
        cases.append(
            Case(
                id=item["id"],
                type=item["type"],
                question=item["question"],
                evidence=[Evidence(**evidence) for evidence in item.get("evidence", [])],
                facts=item.get("facts", []),
                forbidden=item.get("forbidden", []),
                earlier=[Turn(**turn) for turn in item.get("earlier", [])],
                complete=item.get("complete", True),
            )
        )
    return cases


def source_files() -> list[Path]:
    return sorted(DOCUMENTS.glob("*.txt"))


def build(source: Path) -> tuple[str, bytes]:
    """Return the file name and contents of the document made from a source file."""
    name = source.name.removesuffix(".txt")
    text = source.read_text(encoding="utf-8")
    suffix = name.rpartition(".")[2]
    if suffix == "pdf":
        return name, _pdf(text)
    if suffix == "docx":
        return name, _docx(text)
    return name, text.encode()


def _pdf(text: str) -> bytes:
    buffer = io.BytesIO()
    canvas = Canvas(buffer, invariant=1)
    for page in text.split(PAGE_BREAK):
        lines = []
        for paragraph in page.strip().split("\n\n"):
            lines += [*textwrap.wrap(" ".join(paragraph.split()), 88), ""]
        if len(lines) > 44:
            raise ValueError("A page of the PDF is too long to fit")
        for index, line in enumerate(lines):
            canvas.drawString(60, 770 - index * 16, line)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _docx(text: str) -> bytes:
    document = WordDocument()
    rows: list[list[str]] = []

    def flush_table() -> None:
        if rows:
            table = document.add_table(rows=len(rows), cols=len(rows[0]))
            for row, values in zip(table.rows, rows, strict=True):
                for cell, value in zip(row.cells, values, strict=True):
                    cell.text = value
            rows.clear()

    for line in text.splitlines():
        if line.startswith("| "):
            rows.append([cell.strip() for cell in line.strip("| ").split("|")])
            continue
        flush_table()
        if line.startswith("# "):
            document.add_heading(line[2:], level=1)
        elif line.strip():
            document.add_paragraph(line)
    flush_table()
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def normalize(text: str) -> str:
    """Lower case with single spaces, so that line breaks from a PDF do not matter."""
    return re.sub(r"\s+", " ", text).strip().lower()


def contains(text: str, words: str) -> bool:
    return normalize(words) in normalize(text)
