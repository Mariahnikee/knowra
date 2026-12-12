"""Private storage for uploaded files.

Files are named with random keys. The name a user gives a file is never used as a path.
"""

import hashlib
import logging
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, BinaryIO

from fastapi import Depends, Request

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


class FileStorage:
    """Files on a local disk. Another backend needs only these same three methods."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, key: str) -> Path:
        if not _KEY.fullmatch(key):
            raise ValueError("Invalid storage key")
        return self.root / key[:2] / key

    def save(self, source: BinaryIO, max_bytes: int) -> StoredFile:
        key = uuid.uuid4().hex
        target = self.path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        digest, size = hashlib.sha256(), 0
        try:
            with target.open("xb") as output:
                while block := source.read(_BLOCK):
                    size += len(block)
                    if size > max_bytes:
                        raise FileTooLargeError
                    digest.update(block)
                    output.write(block)
        except BaseException:
            self.delete(key)
            raise
        return StoredFile(key, size, digest.digest())

    def delete(self, key: str) -> None:
        """Remove a file. A failure is logged, since the record that used it is already gone."""
        try:
            self.path(key).unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not delete stored file key=%s", key)


def get_storage(request: Request) -> FileStorage:
    storage: FileStorage = request.app.state.storage
    return storage


StorageDep = Annotated[FileStorage, Depends(get_storage)]
