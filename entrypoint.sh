#!/bin/bash
set -e

echo "=== [AQAR CRM] Starting Container Initialization ==="

# Wait for PostgreSQL
if [ -n "$DB_HOST" ]; then
    echo "Waiting for PostgreSQL at $DB_HOST:${DB_PORT:-5432}..."
    while ! nc -z "$DB_HOST" "${DB_PORT:-5432}"; do
        sleep 0.5
    done
    echo "PostgreSQL is available and ready!"
fi

# Wait for Redis
if [ -n "$REDIS_HOST" ]; then
    echo "Waiting for Redis at $REDIS_HOST:${REDIS_PORT:-6379}..."
    while ! nc -z "$REDIS_HOST" "${REDIS_PORT:-6379}"; do
        sleep 0.5
    done
    echo "Redis is available and ready!"
fi

# Run Database Migrations (Only for main web app process or if RUN_MIGRATIONS is set)
if [ "$RUN_MIGRATIONS" != "false" ]; then
    echo "Applying database migrations..."
    python manage.py migrate --noinput

    echo "Seeding default SaaS subscription plans..."
    python manage.py seed_default_plans || true

    echo "Collecting static files..."
    python manage.py collectstatic --noinput || true
fi

echo "=== [AQAR CRM] Ready! Executing command: $@ ==="
exec "$@"
