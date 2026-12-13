import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.conversations.models import Conversation, Turn
from app.retrieval.router import QueryText


class QuestionBody(BaseModel):
    question: QueryText
    # Left out to start a new conversation.
    conversation_id: uuid.UUID | None = None


class CitationResponse(BaseModel):
    document_id: uuid.UUID
    filename: str
    quote: str
    passage_position: int
    page: int | None
    heading: str | None


class ClaimResponse(BaseModel):
    text: str
    # Empty if every document it came from has since been deleted.
    citations: list[CitationResponse]


class TurnResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    question: str
    # Empty when the documents did not contain an answer.
    claims: list[ClaimResponse]
    complete: bool
    created_at: datetime

    @classmethod
    def build(cls, turn: Turn) -> "TurnResponse":
        return cls(
            id=turn.id,
            conversation_id=turn.conversation_id,
            question=turn.question,
            complete=turn.complete,
            created_at=turn.created_at,
            claims=[
                ClaimResponse(
                    text=claim.text,
                    citations=[
                        CitationResponse(
                            document_id=citation.document_id,
                            filename=citation.document.filename,
                            quote=citation.quote,
                            passage_position=citation.passage_position,
                            page=citation.page,
                            heading=citation.heading,
                        )
                        for citation in claim.citations
                    ],
                )
                for claim in turn.claims
            ],
        )


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationResponse(ConversationSummary):
    turns: list[TurnResponse]

    @classmethod
    def build(cls, conversation: Conversation) -> "ConversationResponse":
        summary = ConversationSummary.model_validate(conversation)
        turns = [TurnResponse.build(turn) for turn in conversation.turns]
        return cls(**summary.model_dump(), turns=turns)
