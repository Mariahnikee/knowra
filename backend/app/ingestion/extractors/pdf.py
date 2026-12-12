from pathlib import Path

import pypdfium2 as pdfium

from app.ingestion.types import ExtractedDocument, ExtractionError, FailureCode, Section

MAX_PAGES = 2000


def extract_pdf(path: Path) -> ExtractedDocument:
    try:
        document = pdfium.PdfDocument(path)
    except pdfium.PdfiumError as exc:
        locked = getattr(exc, "err_code", None) == pdfium.raw.FPDF_ERR_PASSWORD
        code = FailureCode.ENCRYPTED if locked else FailureCode.UNREADABLE
        raise ExtractionError(code) from exc
    try:
        if len(document) > MAX_PAGES:
            raise ExtractionError(FailureCode.TOO_LONG)
        sections = [
            Section(text=document[index].get_textpage().get_text_bounded(), page=index + 1)
            for index in range(len(document))
        ]
        return ExtractedDocument(sections, page_count=len(document))
    except pdfium.PdfiumError as exc:
        # Skipping a damaged page would silently leave a gap in the answers.
        raise ExtractionError(FailureCode.UNREADABLE) from exc
    finally:
        document.close()
