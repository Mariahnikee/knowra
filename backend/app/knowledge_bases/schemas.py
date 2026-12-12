import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from app.core.fields import LongText, ShortText


class KnowledgeBaseCreate(BaseModel):
    name: ShortText
    description: LongText = ""


class KnowledgeBaseUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    name: ShortText | None = None
    description: LongText | None = None

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send a name or a description to change.")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("A field can be left out, but it cannot be null.")
        return self


class KnowledgeBaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    created_at: datetime
    updated_at: datetime
