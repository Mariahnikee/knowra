"""Data passed between the steps of the ingestion pipeline."""

from dataclasses import dataclass
from enum import StrEnum

SECTION_SEPARATOR = "\n\n"


class FileType(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"


class FailureCode(StrEnum):
    ENCRYPTED = "encrypted"
    UNREADABLE = "unreadable"
    NO_TEXT = "no_text"
    NOT_UTF8 = "not_utf8"
    TOO_LONG = "too_long"
    TOO_COMPLEX = "too_complex"
    INDEXING = "indexing"
    INTERNAL = "internal"


class ExtractionError(Exception):
    """The file itself is the problem, so trying again would fail the same way."""

    def __init__(self, code: FailureCode) -> None:
        super().__init__(code.value)
        self.code = code


@dataclass(frozen=True)
class Section:
    """A page of a PDF, the part of a DOCX under one heading, or a whole TXT file."""

    text: str
    page: int | None = None
    heading: str | None = None


@dataclass(frozen=True)
class ExtractedDocument:
    sections: list[Section]
    page_count: int | None = None

    @property
    def text(self) -> str:
        """The full text. Every stored offset counts characters from the start of this."""
        return SECTION_SEPARATOR.join(section.text for section in self.sections)

    @property
    def section_starts(self) -> list[int]:
        starts, position = [], 0
        for section in self.sections:
            starts.append(position)
            position += len(section.text) + len(SECTION_SEPARATOR)
        return starts
