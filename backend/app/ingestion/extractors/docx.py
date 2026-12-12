import re
import zipfile
from pathlib import Path

from docx import Document
from docx.table import Table

from app.ingestion.types import ExtractedDocument, ExtractionError, FailureCode, Section

# A small file can unpack to many gigabytes, so the declared size is checked first.
MAX_UNPACKED_BYTES = 200 * 1024 * 1024
MAX_ENTRIES = 5000
_HEADING_STYLE = re.compile(r"(Title|Heading \d+)$")


def extract_docx(path: Path) -> ExtractedDocument:
    """Read body paragraphs and tables. Word files do not store reliable page numbers."""
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
        unpacked = sum(entry.file_size for entry in entries)
        if len(entries) > MAX_ENTRIES or unpacked > MAX_UNPACKED_BYTES:
            raise ExtractionError(FailureCode.TOO_COMPLEX)
        return ExtractedDocument(_read_sections(path))
    except ExtractionError:
        raise
    except Exception as exc:
        # A malformed file can raise almost anything from the zip, XML and Word layers.
        raise ExtractionError(FailureCode.UNREADABLE) from exc


def _read_sections(path: Path) -> list[Section]:
    sections: list[Section] = []
    heading: str | None = None
    blocks: list[str] = []

    for block in Document(str(path)).iter_inner_content():
        if isinstance(block, Table):
            blocks.append(_table_text(block))
            continue
        text = block.text.strip()
        if not text:
            continue
        style = block.style.name if block.style is not None else None
        if style and _HEADING_STYLE.match(style):
            sections.append(Section(text="\n\n".join(blocks), heading=heading))
            heading, blocks = text, []
        blocks.append(text)

    sections.append(Section(text="\n\n".join(blocks), heading=heading))
    return sections


def _table_text(table: Table) -> str:
    lines = []
    for row in table.rows:
        cells: list[str] = []
        previous = None
        for cell in row.cells:
            # A merged cell is listed once for every column it covers.
            if cell._tc is not previous:
                cells.append(" ".join(cell.text.split()))
            previous = cell._tc
        lines.append(" | ".join(cells))
    return "\n".join(lines)
