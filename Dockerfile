# --- Build stage: install dependencies into a virtualenv ---
FROM python:3.15-slim AS build
WORKDIR /app
RUN python -m venv --without-pip /venv
COPY requirements.txt .
RUN pip --python /venv/bin/python install --no-cache-dir --require-hashes -r requirements.txt

# --- Runtime stage: only the virtualenv and the application ---
FROM python:3.15-slim
ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# pip is not needed at runtime, so do not ship it.
RUN pip uninstall --yes pip && useradd --system --uid 10001 app
WORKDIR /app
COPY --from=build /venv /venv
COPY alembic.ini entrypoint.sh ./
COPY migrations ./migrations
COPY app ./app
USER 10001

# Last, because it changes on every commit and would invalidate the layers below it.
ARG GIT_SHA=dev
ENV GIT_SHA=$GIT_SHA

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request as r; r.urlopen(f\"http://127.0.0.1:{os.getenv('PORT') or 8000}/health/live\", timeout=2)"]
CMD ["sh", "entrypoint.sh"]
