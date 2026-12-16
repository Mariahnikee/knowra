# Testing

## Backend

Run from `backend`:

```sh
uv run pytest                        # everything
uv run pytest -m "not integration"   # no database needed
uv run ruff check . && uv run mypy
```

- **Unit tests** use a database address that cannot connect, so they never depend on a real one.
- **Integration tests** use the PostgreSQL database in `TEST_DATABASE_URL`. They fail, rather than
  skip, when it is missing. Its name must end in `_test`, because the tests rebuild its tables.

- **Gemini and OpenAI are never called** by default. Unit tests check both clients against simulated
  HTTP replies.
  Integration tests use real pgvector search with `FakeEmbeddings`, which only compares words. They
  prove that filtering and ranking work, not that results are good.
- **Live tests** call the configured service, use a little of its quota and need its API key:
  `uv run pytest -m live`
- **The evaluation** measures answer quality with real models. It is not a test that passes or
  fails; see [evaluation.md](evaluation.md).

## Frontend

Run from `frontend`:

```sh
npm run lint
npm test
npm run build
```

Component tests replace `fetch`, so they need no running API.

## CI

GitHub Actions runs all of the above, then builds the Docker images, starts the full stack and checks
it through the web server. CI has no API key, so the Docker check expects an uploaded document to
stop at the indexing step.
