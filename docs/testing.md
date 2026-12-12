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
it through the web server.
