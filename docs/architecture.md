# Architecture

This describes what exists now. Planned parts are marked as planned.

```text
Browser ──► React app ──► /api ──► FastAPI ──► PostgreSQL + pgvector ◄── Worker
                                      │                                   │
                                      └────────► Private files ◄──────────┘
```

The browser uses one origin: Vite proxies `/api` in development, nginx does in Docker, and Netlify
does on free hosting. This avoids CORS and lets the session cookie stay `SameSite`.

On free hosting the worker runs as a thread inside the API and files are stored in PostgreSQL,
because the host offers no separate worker and no lasting disk. Both are settings, so the code is the
same everywhere. [deployment.md](deployment.md) explains the differences.

## Backend

Code is grouped by feature. Each feature owns its routes, rules and queries; `core` holds only what
every feature shares.

| Package | Responsibility |
|---|---|
| `app/core` | Settings, database sessions, error format, middleware |
| `app/health` | Liveness and readiness checks |
| `app/auth` | Accounts, passwords, sessions, login limits |
| `app/knowledge_bases` | Knowledge bases and their ownership rules |
| `app/documents` | Uploads, document records, passages |
| `app/ingestion` | Text extraction, clean-up, chunking, job queue, worker |
| `app/embeddings` | Embedding interface, with Gemini and OpenAI versions |
| `app/retrieval` | Vector search and its API |
| `app/answers` | Prompt, language model, quote checking |
| `app/conversations` | Questions API and saved history |
| `app/usage` | Limits on paid actions, for each user and shared by all |
| `app/overview` | Counts and recent items for the dashboard |

## Decisions

**Synchronous SQLAlchemy.** FastAPI runs these routes in a thread pool. The ingestion worker is
batch work, so both share one simple database layer.

**The application is not a database administrator.** In Docker, enabling pgvector needs a
superuser, so `docker/setup-db.sql` does it once and the application role owns only its own
databases. On Neon, the database owner may enable pgvector, so the first migration does it.

**Migrations run before the API starts.** In Docker they are a separate step, so several API
processes cannot race to change the schema. On free hosting there is one process, which migrates
and then starts.

**One error format.** Every failure returns `{"error": {"code", "message", "request_id"}}`. Messages
never include rejected input, connection details or stack traces. The request ID links a user's
report to the server log.

**Jobs are queued in PostgreSQL.** A document and its job are saved in one transaction, so neither
can exist without the other, and there is no extra service to run.

**Request size is enforced twice.** nginx rejects large bodies first. The API also counts bytes as
they arrive, because `Content-Length` can be missing or wrong.

## Accounts and access

**Passwords** are hashed with Argon2id. At most four are hashed at once in each API process, because
every hash uses 64 MiB of memory. An unknown email takes as long to reject as a wrong password.

**Sessions** are random 256-bit tokens in an `HttpOnly`, `SameSite=Lax` cookie. The database stores
only a SHA-256 hash of each token. Unlike a signed token such as a JWT, a session stops working the
moment the user logs out. Sessions last 14 days by default.

**Account changes.** Changing a password or deleting an account needs the current password, under the
same attempt limits as a login. A new password ends every other session. Deleting an account removes
its knowledge bases, documents, stored files, questions and answers.

**Cross-site requests** that change data are refused using the `Sec-Fetch-Site` or `Origin` header,
in addition to the cookie's `SameSite` rule.

**Attempt limits** live in PostgreSQL, so every API process shares them:

| Action | Limit for each client address |
|---|---|
| Log in to one account | 5 failures in 15 minutes |
| Log in to any account | 30 failures in 15 minutes |
| Sign up | 10 attempts in an hour |

**Ownership** is part of every query: repository functions require the owner's ID and filter by it in
SQL. Someone else's item returns the same 404 as one that does not exist.

### Known limits

- Email addresses are not verified, and there is no password reset yet. Both need an email service.
- Sign-up reveals whether an email already has an account. Hiding that also needs email.
- Attackers who spread guesses over many addresses get five tries from each.
- The client address is correct only when nginx is the first proxy. Behind another load balancer,
  configure nginx to trust that balancer's address header, or all users will share one limit.

## Health checks

- `GET /api/health/live`: the process responds.
- `GET /api/health/ready`: the database is migrated and a real vector operation succeeds. Returns
  503 otherwise.
