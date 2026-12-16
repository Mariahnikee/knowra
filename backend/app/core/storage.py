"""Private storage for uploaded files.

Files are named with random keys. The name a user gives a file is never used as a path.

Two backends share one interface: a folder on disk, and a table in the database for hosts whose disk
is wiped on every restart, such as free web services.
"""

import hashlib
import logging
import os
import re
import tempfile
import uuid
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, BinaryIO, Protocol

from fastapi import Depends, Request
from sqlalchemy import DateTime, Engine, LargeBinary, String, delete, func, insert, select
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import Settings
from app.core.database import Base

logger = logging.getLogger(__name__)

_KEY = re.compile(r"[0-9a-f]{32}")
_BLOCK = 1024 * 1024


@dataclass(frozen=True)
class StoredFile:
    key: str
    size: int
    sha256: bytes


class FileTooLargeError(Exception):
    pass


def _check(key: str) -> str:
    if not _KEY.fullmatch(key):
        raise ValueError("Invalid storage key")
    return key


def _blocks(source: BinaryIO, max_bytes: int) -> Iterator[bytes]:
    """Read a file in blocks, stopping with FileTooLargeError as soon as it passes the limit."""
    size = 0
    while block := source.read(_BLOCK):
        size += len(block)
        if size > max_bytes:
            raise FileTooLargeError
        yield block


class Storage(Protocol):
    def save(self, source: BinaryIO, max_bytes: int) -> StoredFile:
        """Store a file under a new key. Raises FileTooLargeError and then stores nothing."""
        ...

    def local_copy(self, key: str) -> AbstractContextManager[Path | None]:
        """A path to the file while the block runs, or None if the file is missing."""
        ...

    def read(self, key: str) -> bytes | None:
        """The whole file, or None if it is missing."""
        ...

    def delete(self, key: str) -> None:
        """Remove a file. A failure is logged, since the record that used it is already gone."""
        ...


class FileStorage:
    """Files in a folder on a local disk."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, key: str) -> Path:
        _check(key)
        return self.root / key[:2] / key

    def save(self, source: BinaryIO, max_bytes: int) -> StoredFile:
        key = uuid.uuid4().hex
        target = self.path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        digest, size = hashlib.sha256(), 0
        try:
            with target.open("xb") as output:
                for block in _blocks(source, max_bytes):
                    size += len(block)
                    digest.update(block)
                    output.write(block)
        except BaseException:
            self.delete(key)
            raise
        return StoredFile(key, size, digest.digest())

    @contextmanager
    def local_copy(self, key: str) -> Iterator[Path | None]:
        path = self.path(key)
        yield path if path.is_file() else None

    def read(self, key: str) -> bytes | None:
        path = self.path(key)
        return path.read_bytes() if path.is_file() else None

    def delete(self, key: str) -> None:
        try:
            self.path(key).unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not delete stored file key=%s", key)


class StoredFileRow(Base):
    """A file kept in the database, linked to its document only by key, like a file on disk."""

    __tablename__ = "stored_files"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DatabaseStorage:
    """Files in a database table, for hosts without a lasting disk.

    Each call uses its own short transaction, so files behave like files on disk: a saved file
    exists even if the request that saved it later fails, and the caller removes it.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def save(self, source: BinaryIO, max_bytes: int) -> StoredFile:
        key = uuid.uuid4().hex
        data = b"".join(_blocks(source, max_bytes))
        with self._engine.begin() as connection:
            connection.execute(insert(StoredFileRow).values(key=key, data=data))
        return StoredFile(key, len(data), hashlib.sha256(data).digest())

    @contextmanager
    def local_copy(self, key: str) -> Iterator[Path | None]:
        data = self.read(key)
        if data is None:
            yield None
            return
        # Readable only by this user, and removed as soon as the block ends.
        handle, name = tempfile.mkstemp(prefix="knowra-")
        try:
            with os.fdopen(handle, "wb") as output:
                output.write(data)
            yield Path(name)
        finally:
            Path(name).unlink(missing_ok=True)

    def read(self, key: str) -> bytes | None:
        with self._engine.connect() as connection:
            return connection.scalar(
                select(StoredFileRow.data).where(StoredFileRow.key == _check(key))
            )

    def delete(self, key: str) -> None:
        try:
            with self._engine.begin() as connection:
                connection.execute(delete(StoredFileRow).where(StoredFileRow.key == _check(key)))
        except Exception:
            logger.exception("Could not delete stored file key=%s", key)


def build_storage(settings: Settings, engine: Engine) -> Storage:
    if settings.storage_backend == "database":
        return DatabaseStorage(engine)
    return FileStorage(settings.storage_dir)


def get_storage(request: Request) -> Storage:
    storage: Storage = request.app.state.storage
    return storage


StorageDep = Annotated[Storage, Depends(get_storage)]
