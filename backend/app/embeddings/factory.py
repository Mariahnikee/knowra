"""Choosing the embedding service from the settings."""

import openai

from app.core.config import Settings
from app.core.gemini import build_client
from app.embeddings import gemini
from app.embeddings import openai as openai_embeddings
from app.embeddings.provider import EmbeddingProvider, UnconfiguredEmbeddings


def build_embedder(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "openai":
        model = settings.embedding_model or openai_embeddings.DEFAULT_MODEL
        key = settings.openai_api_key.get_secret_value().strip()
        if not key:
            return UnconfiguredEmbeddings(model, "OPENAI_API_KEY")
        client = openai.OpenAI(
            api_key=key, timeout=openai_embeddings.TIMEOUT_SECONDS, max_retries=2
        )
        return openai_embeddings.OpenAIEmbeddings(client, model)

    model = settings.embedding_model or gemini.DEFAULT_MODEL
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        return UnconfiguredEmbeddings(model, "GEMINI_API_KEY")
    return gemini.GeminiEmbeddings(build_client(key, settings.embedding_timeout_seconds), model)
