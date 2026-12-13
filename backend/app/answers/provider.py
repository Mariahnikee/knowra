"""What the rest of the app needs from a language model."""

from typing import Annotated, Any, Protocol

from fastapi import Depends, Request


class AnswerError(Exception):
    """No usable reply. The message is safe to log: it never holds a key or document text."""

    def __init__(self, reason: str, *, daily_limit: bool = False) -> None:
        super().__init__(reason)
        self.daily_limit = daily_limit


class AnswerModel(Protocol):
    @property
    def model(self) -> str: ...

    def generate(self, instructions: str, prompt: str, schema: dict[str, Any]) -> str:
        """Return JSON text that should match the schema, or raise AnswerError."""
        ...


class UnconfiguredAnswers:
    """Stands in when no API key is set."""

    def __init__(self, model: str) -> None:
        self.model = model

    def generate(self, instructions: str, prompt: str, schema: dict[str, Any]) -> str:
        raise AnswerError("GEMINI_API_KEY is not set")


def get_answer_model(request: Request) -> AnswerModel:
    model: AnswerModel = request.app.state.answer_model
    return model


AnswerModelDep = Annotated[AnswerModel, Depends(get_answer_model)]
