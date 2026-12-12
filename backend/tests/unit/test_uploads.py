import io
from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.storage import FileStorage, FileTooLargeError
from app.documents.uploads import clean_filename, detect_file_type
from app.ingestion.types import FileType


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Policy 2026.pdf", "Policy 2026.pdf"),
        ("../../etc/passwd.txt", "passwd.txt"),
        ("C:\\Users\\me\\plan.docx", "plan.docx"),
        ("a\x00b\r\n.txt", "ab.txt"),
        ("invoice\N{RIGHT-TO-LEFT OVERRIDE}txt.pdf", "invoicetxt.pdf"),
        ("", ""),
    ],
)
def test_clean_filename(raw: str, expected: str) -> None:
    assert clean_filename(raw) == expected


def test_long_filename_keeps_its_extension() -> None:
    name = clean_filename("x" * 400 + ".pdf")
    assert len(name) <= 255
    assert name.endswith(".pdf")


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    [
        ("a.PDF", b"%PDF-1.7", FileType.PDF),
        ("a.docx", b"PK\x03\x04", FileType.DOCX),
        ("a.txt", b"hello", FileType.TXT),
        ("a.txt", "hello".encode("utf-16"), FileType.TXT),
        ("a.exe", b"MZ", "unsupported_type"),
        ("noextension", b"hello", "unsupported_type"),
        ("a.pdf", b"", "empty_file"),
        ("a.pdf", b"MZ program", "type_mismatch"),
        ("a.docx", b"%PDF-1.7", "type_mismatch"),
        ("a.txt", b"MZ\x00\x01", "type_mismatch"),
    ],
)
def test_detect_file_type(name: str, data: bytes, expected: FileType | str) -> None:
    if isinstance(expected, FileType):
        assert detect_file_type(name, io.BytesIO(data)) == expected
        return
    with pytest.raises(ApiError) as caught:
        detect_file_type(name, io.BytesIO(data))
    assert caught.value.code == expected


def test_storage_saves_and_deletes(tmp_path: Path) -> None:
    storage = FileStorage(tmp_path)
    stored = storage.save(io.BytesIO(b"hello"), max_bytes=5)
    assert storage.path(stored.key).read_bytes() == b"hello"
    assert stored.size == 5
    storage.delete(stored.key)
    storage.delete(stored.key)
    assert not storage.path(stored.key).exists()


def test_storage_leaves_nothing_behind_when_a_file_is_too_large(tmp_path: Path) -> None:
    with pytest.raises(FileTooLargeError):
        FileStorage(tmp_path).save(io.BytesIO(b"hello!"), max_bytes=5)
    assert not [path for path in tmp_path.rglob("*") if path.is_file()]


@pytest.mark.parametrize("key", ["../../secret", "", "A" * 32])
def test_storage_rejects_keys_it_did_not_make(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match="key"):
        FileStorage(tmp_path).path(key)


def test_overlap_setting_is_checked(unit_settings: Settings) -> None:
    with pytest.raises(ValueError, match="CHUNK_OVERLAP_TOKENS"):
        Settings(
            _env_file=None,
            database_url=unit_settings.database_url,
            chunk_size_tokens=100,
            chunk_overlap_tokens=100,
        )
