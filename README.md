# Knowra

Knowra is a document intelligence platform. You upload business documents, ask questions, and get
answers tied to the exact passages that support them.

> **Status: in development.** You can create private knowledge bases and upload PDF, DOCX and TXT
> files, search them by meaning, and ask questions. Each statement in an answer is shown beside the quote
> that supports it. A dashboard, document library, searchable history and account settings are included.
> On a small test of 44 questions over 9 invented documents, every answerable question was answered
> with a correct citation and every unanswerable one was declined. The test is easier than real use;
> see [the evaluation](docs/evaluation.md) for the method and its limits.

| Stage | Scope | State |
|---|---|---|
| 1 | API, web app, PostgreSQL with pgvector, CI | Built |
| 2 | Accounts, sessions, knowledge bases | Built |
| 3 | Upload, text extraction, chunking, worker | Built |
| 4 | Embeddings and vector search | Built |
| 5 | Grounded answers, citations, abstention, history | Built |
| 6 | Complete interface | Built |
| 7 | RAG evaluation | Built |
| 8 | Deployment, full documentation, security review | In progress |

## Stack

- **Backend:** Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic
- **Database:** PostgreSQL 18 with pgvector
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query

## Run with Docker

Copy `.env.example` to `.env`, replace each `change-me`, then:

```sh
docker compose up --build --wait web worker
```

Open http://127.0.0.1:8080.

## Host it for free

Netlify serves the website, Render runs the API and Neon holds the database, all on free plans.
[`netlify.toml`](netlify.toml) and [`render.yaml`](render.yaml) hold the settings, and
[docs/deployment.md](docs/deployment.md) has the steps.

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

**3. Start the worker** in a second terminal. It processes uploaded documents:

```sh
cd backend
uv run python -m app.ingestion.worker
```

**4. Start the web app** in a third terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. API documentation is at http://127.0.0.1:8000/api/docs.

## Documentation

- [Architecture](docs/architecture.md)
- [Document ingestion](docs/ingestion.md)
- [Search](docs/retrieval.md)
- [Answers and citations](docs/answers.md)
- [Evaluation and results](docs/evaluation.md)
- [Deployment](docs/deployment.md)
- [Security review](docs/security.md)
- [Database schema](docs/database.md)
- [Testing](docs/testing.md)
- [Guide for coding agents](AGENTS.md)
