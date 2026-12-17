#!/bin/sh
# Starts the Knowra API. Hosts without a separate migration step, such as Render's free plan,
# set MIGRATE_ON_START=true so the database is brought up to date first.
set -e
if [ "${MIGRATE_ON_START:-false}" = "true" ]; then
  alembic upgrade head
fi
exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log
