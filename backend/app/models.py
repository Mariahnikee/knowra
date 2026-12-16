"""Imports every model module so migrations can see the complete schema."""

from app.auth import models as auth_models
from app.conversations import models as conversation_models
from app.core import storage as storage_models
from app.documents import models as document_models
from app.knowledge_bases import models as knowledge_base_models
from app.usage import models as usage_models

__all__ = [
    "auth_models",
    "conversation_models",
    "document_models",
    "knowledge_base_models",
    "storage_models",
    "usage_models",
]
