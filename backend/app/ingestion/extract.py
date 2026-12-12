"""Run an extractor in a separate, limited process.

Uploaded files are untrusted and the parsers are large. In its own process, a file that crashes,
hangs or exhausts a parser cannot take down the worker. The process is also given no environment
secrets, such as the database address.
"""

import json
import os
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

from app.ingestion.extractors import EXTRACTORS
from app.ingestion.normalize import normalize
from app.ingestion.types import (
    ExtractedDocument,
    ExtractionError,
    FailureCode,
    FileType,
    Section,
)

MAX_CHARACTERS = 5_000_000
MAX_MEMORY_BYTES = 1024 * 1024 * 1024
BACKEND_ROOT = Path(__file__).resolve().parents[2]
# Windows needs these to start a process at all.
PASSED_THROUGH = ("SYSTEMROOT", "TEMP", "TMP")


def extract(path: Path, file_type: FileType, timeout_seconds: float) -> ExtractedDocument:
    env = {name: os.environ[name] for name in PASSED_THROUGH if name in os.environ}
    try:
        result = subprocess.run(  # noqa: S603  # fixed program; the path is ours, not the user's
            [sys.executable, "-m", "app.ingestion.extract", file_type.value, str(path)],
            cwd=BACKEND_ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ExtractionError(FailureCode.TOO_COMPLEX) from exc
    if result.returncode != 0:
        raise ExtractionError(FailureCode.UNREADABLE)

    payload = json.loads(result.stdout)
    if "error" in payload:
        raise ExtractionError(FailureCode(payload["error"]))
    sections = [Section(**section) for section in payload["sections"]]
    return ExtractedDocument(sections, payload["page_count"])


def extract_and_clean(path: Path, file_type: FileType) -> ExtractedDocument:
    raw = EXTRACTORS[file_type](path)
    if sum(len(section.text) for section in raw.sections) > MAX_CHARACTERS:
        raise ExtractionError(FailureCode.TOO_LONG)
    cleaned = [
        replace(
            section,
            text=normalize(section.text),
            heading=normalize(section.heading)[:300] if section.heading else None,
        )
        for section in raw.sections
    ]
    sections = [section for section in cleaned if section.text]
    if not sections:
        raise ExtractionError(FailureCode.NO_TEXT)
    return ExtractedDocument(sections, raw.page_count)


def _limit_memory() -> None:
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))


def main() -> None:
    # Keep the real output for the result, in case a library prints something.
    output, sys.stdout = sys.stdout, sys.stderr
    _limit_memory()
    payload: dict[str, object]
    file_type, path = FileType(sys.argv[1]), Path(sys.argv[2])
    try:
        document = extract_and_clean(path, file_type)
        payload = {
            "sections": [asdict(section) for section in document.sections],
            "page_count": document.page_count,
        }
    except ExtractionError as exc:
        payload = {"error": exc.code.value}
    json.dump(payload, output)


if __name__ == "__main__":
    main()
