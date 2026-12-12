FROM ghcr.io/astral-sh/uv:0.13.15 AS uv

FROM python:3.12-slim AS build
COPY --from=uv /uv /bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /srv/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev
# Fetches the token counting data now, so the running container does not need to.
ENV TIKTOKEN_CACHE_DIR=/srv/tiktoken
RUN .venv/bin/python -c "import tiktoken; tiktoken.get_encoding('cl100k_base')"

FROM python:3.12-slim
RUN useradd --system --no-create-home knowra && install -d -o knowra -m 700 /srv/storage
WORKDIR /srv/backend
COPY --from=build /srv/backend/.venv .venv
COPY --from=build /srv/tiktoken /srv/tiktoken
COPY backend/alembic.ini ./
COPY backend/migrations migrations
COPY backend/app app
ENV PATH=/srv/backend/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    TIKTOKEN_CACHE_DIR=/srv/tiktoken STORAGE_DIR=/srv/storage
USER knowra
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
