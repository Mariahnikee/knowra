# Knowra

Knowra is a document intelligence platform. You upload business documents, ask questions, and get
answers tied to the exact passages that support them.

> **Status: in development.** You can create an account and manage private knowledge bases. Document
> upload, search and question answering are **not built yet**.

| Stage | Scope | State |
|---|---|---|
| 1 | API, web app, PostgreSQL with pgvector, CI | Built |
| 2 | Accounts, sessions, knowledge bases | Built |
| 3 | Upload, text extraction, chunking, worker | Planned |
| 4 | Embeddings and vector search | Planned |
| 5 | Grounded answers, citations, abstention, history | Planned |
| 6 | Complete interface | Planned |
| 7 | RAG evaluation | Planned |
| 8 | Deployment, full documentation, security review | Planned |

## Stack

- **Backend:** Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic
- **Database:** PostgreSQL 18 with pgvector
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query

## Run with Docker

Copy `.env.example` to `.env`, replace each `change-me`, then:

```sh
docker compose up --build --wait web
```

Open http://127.0.0.1:8080.

## Run for development

You need Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22.12 or later, and PostgreSQL 18 with
pgvector. Copy `.env.example` to `.env` and replace each `change-me`.

**1. Create the databases (once).** Run the setup script as a PostgreSQL administrator, with
`KNOWRA_DB_PASSWORD` set to the value in `.env`:

```sh
KNOWRA_DB_PASSWORD=... psql -U postgres -f docker/setup-db.sql
```

If PostgreSQL runs inside Ubuntu on Windows, keep it awake with `scripts/start-db.ps1`.

**2. Start the API:**

```sh
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --reload --no-access-log
```

**3. Start the web app** in a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. API documentation is at http://127.0.0.1:8000/api/docs.

## Documentation

- [Architecture](docs/architecture.md)
- [Database schema](docs/database.md)
- [Testing](docs/testing.md)
- [Guide for coding agents](AGENTS.md)
