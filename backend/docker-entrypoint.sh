#!/bin/sh
set -e

APP_STARTED_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
export APP_STARTED_AT

python manage.py migrate --noinput
# Shown on the "Tizim ma'lumotlari" page; must never keep the server from starting.
python manage.py record_deployment || true

# Tasks completed before the archive existed; does nothing when they are already there.
python manage.py build_archive || true

if [ "$SEED_DEMO" = "true" ]; then
  # Fills an empty database only; skipped (non-fatal) once users exist.
  python manage.py seed_demo || true
fi

if [ -n "$ADMIN_PHONE" ]; then
  python manage.py ensure_admin --phone "$ADMIN_PHONE" --full-name "${ADMIN_FULL_NAME:-Tizim administratori}"
fi

exec "$@"
