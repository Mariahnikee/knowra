# Architecture

This describes what exists now. Planned parts are marked as planned.

```text
Browser ──► React app ──► /api ──► FastAPI ──► PostgreSQL + pgvector
```

The browser uses one origin: Vite proxies `/api` in development and nginx does in Docker. This
avoids CORS and lets the planned session cookie stay `SameSite`.

## Backend

Code is grouped by feature. Each feature owns its routes, rules and queries; `core` holds only what
every feature shares.

| Package | Responsibility |
|---|---|
| `app/core` | Settings, database sessions, error format, middleware |
| `app/health` | Liveness and readiness checks |
| Planned | `auth`, `knowledge_bases`, `documents`, `ingestion`, `retrieval`, `generation`, `conversations` |

## Decisions

**Synchronous SQLAlchemy.** FastAPI runs these routes in a thread pool. The planned ingestion worker
is CPU and I/O bound batch work, so both can share one simple database layer.

**The application is not a database administrator.** Enabling pgvector needs a superuser, so
`docker/setup-db.sql` does it once. The application role owns only its own databases.

**Migrations run separately from the API.** Starting several API processes cannot race to change the
schema.

**One error format.** Every failure returns `{"error": {"code", "message", "request_id"}}`. Messages
never include rejected input, connection details or stack traces. The request ID links a user's
report to the server log.

**Request size is enforced twice.** nginx rejects large bodies first. The API also counts bytes as
they arrive, because `Content-Length` can be missing or wrong.

## Health checks

- `GET /api/health/live`: the process responds.
- `GET /api/health/ready`: the database is migrated and a real vector operation succeeds. Returns
  503 otherwise.
