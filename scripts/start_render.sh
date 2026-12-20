#!/bin/sh
set -eu

db_url=${EVENTIFY_DB_URL:-${DATABASE_URL:-}}
if [ -z "$db_url" ]; then
    echo "EVENTIFY_DB_URL or DATABASE_URL must point to Neon PostgreSQL" >&2
    exit 2
fi
case "$db_url" in
    postgres://*|postgresql://*|postgresql+psycopg://*) ;;
    *) echo "Hosted EVENTIFY_DB_URL must be PostgreSQL; refusing local SQLite" >&2; exit 2 ;;
esac
if [ -n "${EVENTIFY_MIGRATION_DB_URL:-}" ]; then
    case "$EVENTIFY_MIGRATION_DB_URL" in
        postgres://*|postgresql://*|postgresql+psycopg://*) ;;
        *) echo "EVENTIFY_MIGRATION_DB_URL must be PostgreSQL" >&2; exit 2 ;;
    esac
fi
if [ -n "${EVENTIFY_ENV:-}" ] && [ "$EVENTIFY_ENV" != "production" ]; then
    echo "EVENTIFY_ENV must be production on Render" >&2
    exit 2
fi
export EVENTIFY_ENV=production
export EVENTIFY_SECURE_COOKIES=1
export PORT="${PORT:-10000}"

python -m backend.migrate
exec python -m uvicorn backend.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-proxy-headers
