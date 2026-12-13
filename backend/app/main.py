"""Application factory. Run with: uvicorn app.main:create_app --factory"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.answers.gemini import build_answer_model
from app.auth.account import router as account_router
from app.auth.router import router as auth_router
from app.conversations.router import router as conversations_router
from app.core.config import Settings, get_settings
from app.core.database import build_engine
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    BodySizeLimitMiddleware,
    CrossSiteRequestMiddleware,
    RequestContextMiddleware,
)
from app.core.storage import FileStorage
from app.documents.router import UPLOAD_PATH
from app.documents.router import router as documents_router
from app.embeddings.factory import build_embedder
from app.health.router import router as health_router
from app.knowledge_bases.router import router as knowledge_bases_router
from app.overview.router import router as overview_router
from app.retrieval.router import router as retrieval_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = build_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(
        title="Knowra API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.docs_enabled else None,
    )
    app.state.engine = engine
    app.state.settings = settings
    app.state.embedder = build_embedder(settings)
    app.state.answer_model = build_answer_model(settings)
    app.state.storage = FileStorage(settings.storage_dir)

    # The last one added runs first, so every response gets a request ID.
    app.add_middleware(
        BodySizeLimitMiddleware,
        max_bytes=settings.max_request_bytes,
        # Form encoding adds a little to the size of the file itself.
        overrides=[(UPLOAD_PATH, settings.max_upload_bytes + 16 * 1024)],
    )
    app.add_middleware(CrossSiteRequestMiddleware)
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)

    api = APIRouter(prefix="/api")
    api.include_router(health_router)
    api.include_router(auth_router)
    api.include_router(account_router)
    api.include_router(overview_router)
    api.include_router(knowledge_bases_router)
    api.include_router(documents_router)
    api.include_router(retrieval_router)
    api.include_router(conversations_router)
    app.include_router(api)
    return app
