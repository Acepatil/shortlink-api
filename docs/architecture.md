# Architecture

## Overview

```mermaid
flowchart LR
    Client -->|HTTP| MW[RequestMiddleware<br/>request ID, logs, metrics]
    MW --> Ops[routes/ops.py<br/>health, version, metrics]
    MW --> Links[routes/links.py<br/>create, read, delete, follow]
    Ops --> DB[(Postgres)]
    Links --> DB
    Quality[quality.py<br/>data-quality checks] --> DB
```

One stateless container serves the API, and Postgres holds all state. SQLite works in its place
for local runs and fast tests.

## Modules

| Path | Responsibility |
| --- | --- |
| `app/main.py` | Builds the app and connects the parts |
| `app/config.py` | Reads and validates environment variables |
| `app/db.py` | Engine, session and the `Link` model |
| `app/schemas.py` | Request and response shapes, input validation |
| `app/security.py` | Bearer token check |
| `app/routes/` | HTTP endpoints |
| `app/observability.py` | JSON logs, request IDs, metrics |
| `app/quality.py`, `app/quality_checks/` | SQL data-quality checks |
| `migrations/` | Alembic schema history |

## Data model

Table `links`:

| Column | Type | Notes |
| --- | --- | --- |
| `code` | `varchar(32)`, primary key | Alias or generated code |
| `target_url` | `text` | `http` or `https` only |
| `clicks` | `integer` | Starts at 0 |
| `created_at` | `timestamptz` | Set by the database |

## Following a link

1. `GET /{code}` runs one `UPDATE links SET clicks = clicks + 1 ... RETURNING target_url`.
2. If a row comes back, the API answers 307 with the target, marked `no-store` so that browsers
   ask again and every visit is counted.
3. If not, it answers 404.

A single statement means concurrent visits cannot overwrite each other's count. The cost is a
database write per redirect. At high traffic, the next step would be to buffer clicks in a queue.

## Data quality

Each `.sql` file in `app/quality_checks/` selects rows that break one rule, such as a negative
click count. `python -m app.quality` runs them all and exits with 1 if any row is found. The API
already validates input, so these checks catch problems from imports, manual edits and bugs.
CI runs them against the Postgres database used by the container test.

## Delivery

Tests, then one image build, then a smoke test of that image, a vulnerability scan, a push to
GHCR and a deploy by digest. The pipeline then polls `/version` until the new commit is live. See
[the workflow](../.github/workflows/ci-cd.yml).

## Main trade-offs

| Decision | Benefit | Cost |
| --- | --- | --- |
| Migrations run at container start | No extra deploy step | Migrations must suit the previous release too |
| One shared token | Simple to run | No per-user access |
| Metrics kept in process memory | No extra infrastructure | One worker per container |
