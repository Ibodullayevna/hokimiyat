#!/bin/sh
set -e

python manage.py migrate --noinput

if [ "$SEED_DEMO" = "true" ]; then
  # Fills an empty database only; skipped (non-fatal) once users exist.
  python manage.py seed_demo || true
fi

if [ -n "$ADMIN_PHONE" ]; then
  python manage.py ensure_admin --phone "$ADMIN_PHONE" --full-name "${ADMIN_FULL_NAME:-Tizim administratori}"
fi

exec "$@"
