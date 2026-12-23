#!/bin/sh
# A failed migration stops the container, so a broken release never takes traffic.
set -e

alembic upgrade head

# exec makes uvicorn PID 1, so it receives SIGTERM and finishes open requests.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --timeout-graceful-shutdown 20
