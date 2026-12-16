"""Answering a question: find passages, ask the model, and check every quote."""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import replace

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.answers.citations import CheckedAnswer, check
from app.answers.prompt import INSTRUCTIONS, Draft, EarlierTurn, build_prompt, reply_schema
from app.answers.provider import AnswerError, AnswerModel
from app.retrieval.retriever import RetrievedPassage, Retriever, SearchRequest

logger = logging.getLogger(__name__)

PASSAGES_PER_ANSWER = 8


def answer_question(
    session: Session,
    retriever: Retriever,
    model: AnswerModel,
    *,
    owner_id: uuid.UUID,
    knowledge_base_id: uuid.UUID,
    question: str,
    earlier: Sequence[EarlierTurn],
) -> CheckedAnswer:
    """Raises EmbeddingError or AnswerError. Ends the session's transaction before it waits."""
    request = SearchRequest(
        owner_id=owner_id,
        knowledge_base_id=knowledge_base_id,
        query=question,
        limit=PASSAGES_PER_ANSWER,
    )
    found = retriever.search(session, request)
    if earlier:
        # "What about part-time staff?" only makes sense together with the question before it.
        combined = replace(request, query=f"{earlier[-1].question}\n{question}")
        found = merge_rankings(found, retriever.search(session, combined))
    # Writing an answer takes seconds, and a database connection should not be held for that.
    session.rollback()
    if not found:
        return CheckedAnswer([], complete=False, rejected_quotes=0)

    # Short labels are easy to copy, and cannot name a passage that was not retrieved.
    passages = {f"P{number}": passage for number, passage in enumerate(found, start=1)}
    reply = model.generate(
        INSTRUCTIONS, build_prompt(question, passages, earlier), reply_schema(list(passages))
    )
    try:
        draft = Draft.model_validate_json(reply)
    except ValidationError:
        raise AnswerError("The reply did not match the requested format") from None
    answer = check(draft, passages)
    if answer.rejected_quotes:
        logger.warning("Rejected %d quotes that are not in the passages", answer.rejected_quotes)
    return answer


def merge_rankings(*rankings: list[RetrievedPassage]) -> list[RetrievedPassage]:
    best: dict[uuid.UUID, RetrievedPassage] = {}
    for passage in (passage for ranking in rankings for passage in ranking):
        known = best.get(passage.chunk_id)
        if known is None or passage.similarity > known.similarity:
            best[passage.chunk_id] = passage
    ranked = sorted(best.values(), key=lambda passage: passage.similarity, reverse=True)
    return ranked[:PASSAGES_PER_ANSWER]
