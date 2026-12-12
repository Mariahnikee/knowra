"""Checks on an uploaded file before it is stored."""

import codecs
import re
import unicodedata
from typing import BinaryIO

from app.core.errors import ApiError
from app.ingestion.types import FileType

_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f]")
# Invisible marks that can make "fdp.exe" read as "exe.pdf".
_DIRECTION_MARKS = re.compile(
    "[\N{LEFT-TO-RIGHT MARK}\N{RIGHT-TO-LEFT MARK}"
    "\N{LEFT-TO-RIGHT EMBEDDING}-\N{RIGHT-TO-LEFT OVERRIDE}"
    "\N{LEFT-TO-RIGHT ISOLATE}-\N{POP DIRECTIONAL ISOLATE}]"
)


def clean_filename(raw: str) -> str:
    """Return a name that is safe to show. It is never used as a path."""
    name = raw.encode("utf-8", "ignore").decode("utf-8")
    name = re.split(r"[/\\]", unicodedata.normalize("NFC", name))[-1]
    name = _DIRECTION_MARKS.sub("", _CONTROL.sub("", name)).strip()
    stem, dot, extension = name.rpartition(".")
    if len(name) > 255:
        name = f"{stem[: 254 - len(extension)]}{dot}{extension}"[:255]
    return name


def detect_file_type(filename: str, file: BinaryIO) -> FileType:
    """Check that the extension is supported and that the content matches it."""
    extension = filename.rpartition(".")[2].lower()
    try:
        file_type = FileType(extension)
    except ValueError as exc:
        raise ApiError(
            415, "unsupported_type", "Only PDF, DOCX and TXT files can be uploaded."
        ) from exc

    head = file.read(1024)
    file.seek(0)
    if not head:
        raise ApiError(422, "empty_file", "This file is empty.")
    matches = {
        FileType.PDF: b"%PDF-" in head,
        FileType.DOCX: head.startswith(b"PK\x03\x04"),
        FileType.TXT: b"\x00" not in head
        or head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)),
    }
    if not matches[file_type]:
        raise ApiError(
            422, "type_mismatch", f"This does not look like a real {extension.upper()} file."
        )
    return file_type
