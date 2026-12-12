import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr

from app.core.fields import ShortText

Email = Annotated[EmailStr, AfterValidator(str.lower)]


class SignUpRequest(BaseModel):
    name: ShortText
    email: Email
    # Length matters more than mixed symbols. The upper limit bounds the hashing work.
    password: SecretStr = Field(min_length=12, max_length=128)


class LogInRequest(BaseModel):
    email: Email
    password: SecretStr = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
