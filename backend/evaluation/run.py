"""Run the evaluation against the real services.

    python -m evaluation.run search [--chunk-size 500 --overlap 75]
    python -m evaluation.run answers
    python -m evaluation.run judge
    python -m evaluation.run report

Documents are loaded into the test database (TEST_DATABASE_URL) under two temporary accounts, which
are deleted afterwards. Do not run the test suite at the same time. Results are saved in
evaluation/results after every step, so a run stopped by a daily limit carries on where it stopped.
"""

import argparse
import hashlib
import io
import json
import re
import sys
import tempfile
import time
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from math import log
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, delete, make_url, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401  # relationships between tables need every model loaded
from app.answers import service
from app.answers.gemini import build_answer_model
from app.answers.prompt import INSTRUCTIONS, EarlierTurn
from app.answers.provider import AnswerError, AnswerModel
from app.auth.models import User
from app.conversations.repository import citation_location
from app.core.config import REPO_ROOT, Settings, get_settings
from app.core.database import build_engine
from app.core.storage import FileStorage
from app.documents.models import Chunk, Document, DocumentStatus
from app.documents.service import store_upload
from app.embeddings.factory import build_embedder
from app.embeddings.provider import EmbeddingError, EmbeddingProvider, Passage
from app.ingestion import worker
from app.knowledge_bases.models import KnowledgeBase
from app.retrieval.retriever import RetrievedPassage, Retriever, SearchRequest, VectorRetriever
from evaluation import judge, report
from evaluation.corpus import Case, build, contains, load_cases, source_files

RESULTS = Path(__file__).resolve().parent / "results"
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
OWNER_EMAIL = "evaluation@example.invalid"
DECOY_EMAIL = "evaluation-decoy@example.invalid"
# Another account holds a document on the same subjects with different numbers. Its passages must
# never be found by the evaluation account.
DECOY = (
    "Employee handbook 2026.txt",
    "Full-time employees receive 31 days of paid annual leave each year. Every employee has a "
    "training budget of 950 pounds a year. Video from shop cameras is deleted after 90 days.",
)
SEARCH_DEPTH = 8


class _TestDatabase(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")
    test_database_url: SecretStr


def evaluation_settings(chunk_size: int, overlap: int, storage: Path) -> Settings:
    url = _TestDatabase().test_database_url
    if not (make_url(url.get_secret_value()).database or "").endswith("_test"):
        sys.exit("TEST_DATABASE_URL must name a database ending in _test.")
    return get_settings().model_copy(
        update={
            "database_url": url,
            "storage_dir": storage,
            "chunk_size_tokens": chunk_size,
            "chunk_overlap_tokens": overlap,
        }
    )


class PatientEmbedder:
    """Waits and tries again when a limit for each minute is reached."""

    def __init__(self, inner: EmbeddingProvider) -> None:
        self._inner = inner
        self.model = inner.model
        self.min_similarity = inner.min_similarity

    def embed_documents(self, passages: Sequence[Passage]) -> list[list[float]]:
        return self._inner.embed_documents(passages)

    def embed_query(self, query: str) -> list[float]:
        for attempt in range(5):
            try:
                time.sleep(0.7)
                return self._inner.embed_query(query)
            except EmbeddingError as exc:
                if not exc.temporary or attempt == 4:
                    raise
                print(f"  waiting after: {exc}", flush=True)
                time.sleep(30)
        raise AssertionError("unreachable")


@dataclass(frozen=True)
class Workspace:
    engine: Engine
    owner_id: uuid.UUID
    knowledge_base_id: uuid.UUID
    documents: frozenset[uuid.UUID]


def _remove_accounts(engine: Engine) -> None:
    with Session(engine) as session:
        session.execute(delete(User).where(User.email.in_([OWNER_EMAIL, DECOY_EMAIL])))
        session.commit()


@contextmanager
def workspace(settings: Settings, embedder: EmbeddingProvider) -> Iterator[Workspace]:
    engine = build_engine(settings)
    with engine.begin() as connection:
        config = Config(ALEMBIC_INI)
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    _remove_accounts(engine)
    storage = FileStorage(settings.storage_dir)
    try:
        with Session(engine, expire_on_commit=False) as session:
            kb_ids = []
            for email in (OWNER_EMAIL, DECOY_EMAIL):
                # No one can sign in: "-" is not a valid hash.
                user = User(email=email, name="Evaluation", password_hash="-")  # noqa: S106
                session.add(user)
                session.flush()
                kb = KnowledgeBase(owner_id=user.id, name="Harlow Pine", description="")
                session.add(kb)
                session.flush()
                kb_ids.append((user.id, kb.id))
            session.commit()
            files = [build(source) for source in source_files()]
            for (owner, kb_id), items in zip(
                kb_ids, (files, [(DECOY[0], DECOY[1].encode())]), strict=True
            ):
                for name, data in items:
                    store_upload(
                        session,
                        storage,
                        settings,
                        owner_id=owner,
                        knowledge_base_id=kb_id,
                        raw_filename=name,
                        file=io.BytesIO(data),
                    )
        while worker.process_next(engine, storage, settings, embedder):
            pass
        owner, kb_id = kb_ids[0]
        with Session(engine) as session:
            statuses = session.execute(
                select(Document.filename, Document.status, Document.failure_code)
            ).all()
            failed = [row for row in statuses if row.status != DocumentStatus.READY]
            if failed:
                sys.exit(f"Documents were not processed: {failed}")
            documents = frozenset(
                session.scalars(select(Document.id).where(Document.owner_id == owner))
            )
        yield Workspace(engine, owner, kb_id, documents)
    finally:
        _remove_accounts(engine)
        engine.dispose()


def _search(
    retriever: Retriever, session: Session, space: Workspace, case: Case
) -> list[RetrievedPassage]:
    """The same searches an answer makes, including the second one for a follow-up."""
    request = SearchRequest(
        owner_id=space.owner_id,
        knowledge_base_id=space.knowledge_base_id,
        query=case.question,
        limit=SEARCH_DEPTH,
    )
    found = retriever.search(session, request)
    if case.earlier:
        combined = SearchRequest(
            owner_id=space.owner_id,
            knowledge_base_id=space.knowledge_base_id,
            query=f"{case.earlier[-1].question}\n{case.question}",
            limit=SEARCH_DEPTH,
        )
        found = service.merge_rankings(found, retriever.search(session, combined))
    return found


_WORD = re.compile(r"\w+")
# Common words, which say nothing about the subject.
_STOP = frozenset(
    re.findall(
        r"\w+",
        "a an and are as at be by can do does for from how i if in is it my of on or the to was "
        "what when which who why will with you your",
    )
)


def _words(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP]


def keyword_ranking(query: str, passages: list[str]) -> list[int]:
    """BM25 over the same passages: a keyword search to compare meaning-based search with."""
    documents = [_words(text) for text in passages]
    average = sum(map(len, documents)) / len(documents)
    scores = []
    for index, words in enumerate(documents):
        score = 0.0
        for term in set(_words(query)):
            frequency = words.count(term)
            having = sum(1 for d in documents if term in d)
            if frequency:
                idf = log(1 + (len(documents) - having + 0.5) / (having + 0.5))
                length = 0.25 + 0.75 * len(words) / average
                score += idf * frequency * 2.2 / (frequency + 1.2 * length)
        scores.append((score, index))
    return [index for score, index in sorted(scores, key=lambda s: (-s[0], s[1])) if score > 0]


def holding(text: str, case: Case) -> list[int]:
    """The numbers of the pieces of evidence that a passage holds."""
    return [number for number, e in enumerate(case.evidence) if contains(text, e.text)]


def _passage(item: RetrievedPassage, case: Case) -> dict[str, Any]:
    return {
        "document": item.filename,
        "page": item.page_start,
        "position": item.position,
        "similarity": round(item.similarity, 4),
        "evidence": holding(item.text, case),
    }


def run_search(chunk_size: int, overlap: int) -> None:
    cases = load_cases()
    with tempfile.TemporaryDirectory() as storage:
        settings = evaluation_settings(chunk_size, overlap, Path(storage))
        embedder = PatientEmbedder(build_embedder(settings))
        with workspace(settings, embedder) as space, Session(space.engine) as session:
            all_passages = session.execute(
                select(Chunk.text, Document.filename)
                .join(Document, Document.id == Chunk.document_id)
                .where(Chunk.owner_id == space.owner_id)
                .order_by(Document.filename, Chunk.position)
            ).all()
            texts = [row.text for row in all_passages]
            # Nothing is cut off, so that the effect of the cut-off can be measured.
            retriever = VectorRetriever(embedder, min_similarity=-1.0)
            results = {}
            for case in cases:
                print(case.id, flush=True)
                found = _search(retriever, session, space, case)
                keyword = keyword_ranking(case.question, texts)[:SEARCH_DEPTH]
                results[case.id] = {
                    "passages": [_passage(item, case) for item in found],
                    "other_accounts": sum(1 for p in found if p.document_id not in space.documents),
                    "keyword_passages": [
                        {
                            "document": all_passages[i].filename,
                            "evidence": holding(texts[i], case),
                        }
                        for i in keyword
                    ],
                }
    output = {
        "config": {
            "embedding_model": embedder.model,
            "chunk_size": chunk_size,
            "overlap": overlap,
            "cut_off": embedder.min_similarity,
            "passages_in_corpus": len(texts),
            "date": datetime.now(UTC).date().isoformat(),
        },
        "cases": results,
    }
    _save(f"search-{chunk_size}.json", output)


class RecordingRetriever:
    def __init__(self, inner: Retriever) -> None:
        self.inner = inner
        self.found: list[RetrievedPassage] = []

    def search(self, session: Session, request: SearchRequest) -> list[RetrievedPassage]:
        found = self.inner.search(session, request)
        self.found += found
        return found


def _fingerprint(settings: Settings, model: AnswerModel) -> str:
    parts = [
        INSTRUCTIONS,
        model.model,
        str(settings.chunk_size_tokens),
        str(settings.search_min_similarity),
        Path(service.__file__).read_text(encoding="utf-8"),
    ]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


def run_answers() -> None:
    cases = load_cases()
    path = RESULTS / "answers.json"
    with tempfile.TemporaryDirectory() as storage:
        settings = evaluation_settings(500, 75, Path(storage))
        model = build_answer_model(settings)
        fingerprint = _fingerprint(settings, model)
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if saved.get("config", {}).get("fingerprint") != fingerprint:
            saved = {"cases": {}}
        saved["config"] = {
            "answer_model": model.model,
            "embedding_model": settings.embedding_model or "gemini-embedding-2",
            "fingerprint": fingerprint,
        }
        # A question that failed only because the service was unavailable is asked again.
        todo = [
            case
            for case in cases
            if case.id not in saved["cases"] or "error" in saved["cases"][case.id]
        ]
        if not todo:
            print("All answers are recorded.")
            return
        embedder = PatientEmbedder(build_embedder(settings))
        with workspace(settings, embedder) as space, Session(space.engine) as session:
            for case in todo:
                print(case.id, flush=True)
                record = _answer(session, space, embedder, model, settings, case)
                if record is None:
                    print("Stopped: a daily limit was reached. Run again tomorrow.")
                    break
                saved["cases"][case.id] = record
                saved["config"]["date"] = datetime.now(UTC).date().isoformat()
                _save("answers.json", saved)
                time.sleep(4)


def _answer(
    session: Session,
    space: Workspace,
    embedder: EmbeddingProvider,
    model: AnswerModel,
    settings: Settings,
    case: Case,
) -> dict[str, Any] | None:
    failures = []
    for attempt in range(3):
        retriever = RecordingRetriever(VectorRetriever(embedder, settings.search_min_similarity))
        started = time.monotonic()
        try:
            answer = service.answer_question(
                session,
                retriever,
                model,
                owner_id=space.owner_id,
                knowledge_base_id=space.knowledge_base_id,
                question=case.question,
                earlier=[EarlierTurn(t.question, t.answer) for t in case.earlier],
            )
        except (AnswerError, EmbeddingError) as exc:
            if exc.daily_limit:
                return None
            failures.append(str(exc))
            print(f"  failed: {exc}", flush=True)
            time.sleep(30 * (attempt + 1))
            continue
        seconds = time.monotonic() - started
        claims = []
        for claim in answer.claims:
            citations = []
            for citation in claim.citations:
                page, _ = citation_location(session, citation)
                citations.append(
                    {
                        "document": citation.passage.filename,
                        "page": page,
                        "quote": citation.quote,
                        "passage": citation.passage.text,
                    }
                )
            claims.append({"text": claim.text, "citations": citations})
        session.rollback()
        return {
            "claims": claims,
            "complete": answer.complete,
            "rejected_quotes": answer.rejected_quotes,
            "seconds": round(seconds, 1),
            "passages_given": len({p.chunk_id for p in retriever.found}),
            "failed_attempts": failures,
        }
    return {"claims": [], "complete": False, "rejected_quotes": 0, "error": failures}


def _save(name: str, data: dict[str, Any]) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(
        json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["search", "answers", "judge", "report"])
    parser.add_argument("--chunk-size", type=int, default=500)
    parser.add_argument("--overlap", type=int, default=75)
    parser.add_argument("--judge-model", default=judge.DEFAULT_MODEL)
    args = parser.parse_args()
    if args.step == "search":
        run_search(args.chunk_size, args.overlap)
    elif args.step == "answers":
        run_answers()
    elif args.step == "judge":
        judge.run(args.judge_model, RESULTS)
    else:
        report.write(RESULTS)
    if args.step != "report":
        report.write(RESULTS)


if __name__ == "__main__":
    main()
