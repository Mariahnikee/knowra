"""Text extractors by file type.

To support another type, add it to FileType, write a function that takes a path and returns an
ExtractedDocument, and register it here. Nothing later in the pipeline needs to change.
"""

from collections.abc import Callable
from pathlib import Path

from app.ingestion.extractors.docx import extract_docx
from app.ingestion.extractors.pdf import extract_pdf
from app.ingestion.extractors.txt import extract_txt
from app.ingestion.types import ExtractedDocument, FileType

EXTRACTORS: dict[FileType, Callable[[Path], ExtractedDocument]] = {
    FileType.PDF: extract_pdf,
    FileType.DOCX: extract_docx,
    FileType.TXT: extract_txt,
}
