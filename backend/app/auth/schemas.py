import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr

from app.core.fields import ShortText

Email = Annotated[EmailStr, AfterValidator(str.lower)]
# Length matters more than mixed symbols. The upper limit bounds the hashing work.
NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]
GivenPassword = Annotated[SecretStr, Field(min_length=1, max_length=128)]


class SignUpRequest(BaseModel):
    name: ShortText
    email: Email
    password: NewPassword


class LogInRequest(BaseModel):
    email: Email
    password: GivenPassword


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
