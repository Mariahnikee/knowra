import os
from itertools import pairwise
from pathlib import Path

import pytest

from app.ingestion.chunking import chunk_document
from app.ingestion.extract import extract
from app.ingestion.normalize import normalize
from app.ingestion.types import (
    ExtractedDocument,
    ExtractionError,
    FailureCode,
    FileType,
    Section,
)
from tests import samples


def count_words(text: str) -> int:
    return len(text.split())


def extract_bytes(tmp_path: Path, data: bytes, file_type: FileType) -> ExtractedDocument:
    path = tmp_path / "file"
    path.write_bytes(data)
    return extract(path, file_type, timeout_seconds=60)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("inter\x02national", "international"),
        ("Anglo\x02American", "Anglo-American"),
        ("COVID\x0219", "COVID-19"),
        ("a\r\nb\rc", "a\nb\nc"),
        ("one\n\n\n\n two", "one\n\ntwo"),
        ("bad\x00\x07 text", "bad text"),
        ("of\N{LATIN SMALL LIGATURE FI}ce", "office"),
        ("10\N{SUPERSCRIPT TWO} m", "10\N{SUPERSCRIPT TWO} m"),
        ("half \ud800 character", "half character"),
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


def test_pdf_keeps_page_numbers_across_blank_pages(tmp_path: Path) -> None:
    data = samples.pdf(["First page text."], [], ["Third page text."])
    document = extract_bytes(tmp_path, data, FileType.PDF)
    assert document.page_count == 3
    assert [(s.page, s.text) for s in document.sections] == [
        (1, "First page text."),
        (3, "Third page text."),
    ]


def test_docx_keeps_headings_and_tables(tmp_path: Path) -> None:
    document = extract_bytes(tmp_path, samples.docx(), FileType.DOCX)
    assert [s.heading for s in document.sections] == [None, "Returns", "Fees"]
    assert document.sections[1].text == "Returns\n\nItems may be returned within 30 days."
    assert "Standard | $5" in document.sections[2].text
    assert document.page_count is None


def test_txt_accepts_utf8_and_utf16(tmp_path: Path) -> None:
    for encoding in ("utf-8", "utf-8-sig", "utf-16"):
        data = "Café costs €5".encode(encoding)
        assert extract_bytes(tmp_path, data, FileType.TXT).text == "Café costs €5"


@pytest.mark.parametrize(
    ("data", "file_type", "code"),
    [
        (samples.pdf(["x"], password="secret"), FileType.PDF, FailureCode.ENCRYPTED),
        (samples.pdf([]), FileType.PDF, FailureCode.NO_TEXT),
        (b"%PDF-1.7 not really", FileType.PDF, FailureCode.UNREADABLE),
        (b"PK\x03\x04 not really", FileType.DOCX, FailureCode.UNREADABLE),
        (samples.zip_bomb(), FileType.DOCX, FailureCode.TOO_COMPLEX),
        ("Café".encode("cp1252"), FileType.TXT, FailureCode.NOT_UTF8),
        (b" \n ", FileType.TXT, FailureCode.NO_TEXT),
    ],
)
def test_bad_files_have_a_specific_reason(
    tmp_path: Path, data: bytes, file_type: FileType, code: FailureCode
) -> None:
    with pytest.raises(ExtractionError) as caught:
        extract_bytes(tmp_path, data, file_type)
    assert caught.value.code == code


def test_extraction_that_takes_too_long_is_stopped(tmp_path: Path) -> None:
    path = tmp_path / "file"
    path.write_bytes(b"text")
    with pytest.raises(ExtractionError) as caught:
        extract(path, FileType.TXT, timeout_seconds=0.001)
    assert caught.value.code == FailureCode.TOO_COMPLEX


def test_extraction_process_gets_no_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    seen: dict[str, str] = {}
    real_run = subprocess.run

    def spy(*args: object, **kwargs: object) -> object:
        env = kwargs["env"]
        assert isinstance(env, dict)
        seen.update(env)
        return real_run(*args, **kwargs)  # type: ignore[call-overload]

    monkeypatch.setenv("DATABASE_URL", "secret")
    monkeypatch.setattr(subprocess, "run", spy)
    extract_bytes(tmp_path, b"text", FileType.TXT)
    assert set(seen) <= {"SYSTEMROOT", "TEMP", "TMP"}
    assert "DATABASE_URL" in os.environ


SENTENCES = [f"Sentence number {n} has exactly seven words." for n in range(40)]


def test_chunks_are_exact_slices_and_cover_everything() -> None:
    document = ExtractedDocument(
        [Section(" ".join(SENTENCES[:20]), page=1), Section(" ".join(SENTENCES[20:]), page=2)], 2
    )
    chunks = chunk_document(document, size=50, overlap=14, count=count_words)
    assert len(chunks) > 5
    for chunk in chunks:
        assert document.text[chunk.start : chunk.end] == chunk.text
        assert chunk.token_count <= 50
        assert chunk.text.startswith("Sentence") and chunk.text.endswith("words.")
    for sentence in SENTENCES:
        assert any(sentence in chunk.text for chunk in chunks)


def test_neighbouring_chunks_overlap_by_whole_sentences() -> None:
    document = ExtractedDocument([Section(" ".join(SENTENCES))])
    chunks = chunk_document(document, size=50, overlap=14, count=count_words)
    for before, after in pairwise(chunks):
        shared = document.text[after.start : before.end]
        assert count_words(shared) == 14
    separate = chunk_document(document, size=50, overlap=0, count=count_words)
    for before, after in pairwise(separate):
        assert after.start > before.end


def test_chunk_records_the_pages_it_spans() -> None:
    document = ExtractedDocument([Section("One two.", page=4), Section("Three four.", page=5)], 5)
    [chunk] = chunk_document(document, size=50, overlap=0, count=count_words)
    assert (chunk.page_start, chunk.page_end) == (4, 5)


def test_new_heading_starts_a_new_chunk() -> None:
    document = ExtractedDocument(
        [Section(" ".join(SENTENCES[:4]), heading="A"), Section("Short text.", heading="B")]
    )
    chunks = chunk_document(document, size=50, overlap=14, count=count_words)
    assert [chunk.heading for chunk in chunks] == ["A", "B"]
    assert chunks[1].text == "Short text."


def test_text_without_sentences_or_spaces_still_fits() -> None:
    document = ExtractedDocument([Section("word " * 200 + "\n\n" + "x" * 500)])
    chunks = chunk_document(document, size=60, overlap=10, count=len)
    assert all(chunk.token_count <= 60 for chunk in chunks)
    assert chunks[-1].end == len(document.text)


def test_overlap_must_be_smaller_than_size() -> None:
    with pytest.raises(ValueError, match="overlap"):
        chunk_document(ExtractedDocument([Section("x")]), size=10, overlap=10, count=len)
