#!/bin/sh
# Start script for hosts with one free web service and no separate worker (Render free tier).
set -eu

echo "[start] applying migrations"
n=0
until alembic upgrade head; do
  n=$((n + 1))
  if [ "$n" -ge 10 ]; then echo "[start] migrations failed after $n attempts"; exit 1; fi
  echo "[start] database not ready, retrying in 5s ($n/10)"
  sleep 5
done

echo "[start] bootstrap"
python -m app.bootstrap || echo "[start] bootstrap failed; continuing without it"

if [ "${RUN_EMBEDDED_WORKER:-true}" = "true" ]; then
  echo "[start] starting embedded celery worker + beat (solo pool)"
  celery -A app.worker.celery_app worker --beat --pool=solo --loglevel=INFO \
    --schedule=/tmp/celerybeat-schedule &
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --workers 1 \
  --proxy-headers --forwarded-allow-ips='*'
