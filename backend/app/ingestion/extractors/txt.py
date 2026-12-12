import codecs
from pathlib import Path

from app.ingestion.types import ExtractedDocument, ExtractionError, FailureCode, Section


def extract_txt(path: Path) -> ExtractedDocument:
    data = path.read_bytes()
    is_utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    try:
        text = data.decode("utf-16" if is_utf16 else "utf-8-sig")
    except UnicodeDecodeError as exc:
        # Guessing another encoding could silently corrupt names and amounts.
        raise ExtractionError(FailureCode.NOT_UTF8) from exc
    if "\x00" in text:
        raise ExtractionError(FailureCode.UNREADABLE)
    return ExtractedDocument([Section(text=text)])
