# Shortlink API

![CI/CD](https://github.com/Acepatil/shortlink-api/actions/workflows/ci-cd.yml/badge.svg)

A URL shortener built to show how a small service gets to production safely: FastAPI and
Postgres, packaged with Docker, tested with pytest, and deployed by GitHub Actions on every
push to `main`.

## How a change reaches production

```mermaid
flowchart LR
    A[Push to main] --> B[Lint and test<br/>SQLite + Postgres]
    B --> C[Build image]
    C --> D[Test the container<br/>against Postgres]
    D --> E[Vulnerability scan]
    E --> F[Push to GHCR]
    F --> G[Deploy to Render<br/>by digest]
    G --> H[Verify live commit]
```

Pull requests run everything up to the scan. A failure at any step stops the release.

## Run it

Needs Docker with the Compose plugin.

```bash
git clone https://github.com/Acepatil/shortlink-api.git
cd shortlink-api
docker compose up --build
```

Then open http://localhost:8000/docs, or:

```bash
curl -X POST http://localhost:8000/api/links \
  -H "Authorization: Bearer local-dev-token-0000" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "alias": "demo"}'

curl -i http://localhost:8000/demo
```

| Endpoint | Token | Purpose |
| --- | --- | --- |
| `POST /api/links` | yes | Create a link, with an optional `alias` |
| `GET /api/links/{code}` | yes | Link details and click count |
| `DELETE /api/links/{code}` | yes | Delete a link |
| `GET /{code}` | no | Redirect to the target |
| `GET /health/live` | no | Process is up |
| `GET /health/ready` | no | Database is reachable and migrated |
| `GET /version` | no | Commit being served |
| `GET /metrics` | yes | Prometheus metrics |

## Test it

Needs Python 3.13.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
pytest                        # all tests, with coverage
pytest tests/unit --no-cov    # one group: unit, integration or e2e
ruff check . && ruff format --check .
```

Tests use a temporary SQLite database. Set `DATABASE_URL` to run them against Postgres, as
CI does. Use an empty database, because the tests delete its data.

With `make` installed, `make help` lists shortcuts for these commands.

### Check the data

SQL checks in `app/quality_checks/` look for rows that break a rule, such as negative clicks or
a target that is not a web address. With the Docker stack running:

```bash
docker compose exec api python -m app.quality
```

It exits with 1 if any check finds a problem.

## Set up auto-deploy

1. **Push to GitHub.** Create a repository named `shortlink-api` and push this project to
   `main`. The first run builds and publishes the image. The deploy job is skipped for now.
2. **Make the image public.** On GitHub, open the `shortlink-api` package, then
   Package settings > Change visibility. (To keep it private, add a registry credential in Render.)
3. **Create the service.** If you forked this project, put your own username in `render.yaml`
   and push. In Render, choose New > Blueprint and select the repository. This creates the web
   service, the database and a random `API_TOKEN`.
4. **Connect GitHub to Render.** In the repository, under Settings > Secrets and variables > Actions, add:

   | Type | Name | Value |
   | --- | --- | --- |
   | Secret | `RENDER_DEPLOY_HOOK_URL` | Deploy hook URL, from the Render service's Settings |
   | Variable | `APP_URL` | The service's URL, such as `https://shortlink-api.onrender.com` |
   | Secret, optional | `PRODUCTION_API_TOKEN` | `API_TOKEN` from Render, to test writes after each deploy |

5. **Push any change to `main`.** The deploy job now runs, and passes only once the new commit is live.

To stop merges that fail CI, add a branch rule on `main` that requires the `test` and `image` checks.

**Free plan limits:** the web service sleeps after 15 minutes without traffic and takes about
a minute to wake. The free Postgres database [expires after 30 days](https://render.com/docs/free),
so use a paid plan for anything you want to keep.

**Roll back** from the service's Deploys page in Render, or revert the commit and push.
Rolling back the image does not undo database migrations, so keep each migration compatible
with the previous release.

## Design decisions

- **Build once.** The image that passes the container test is the one that gets pushed, and
  Render deploys it by digest, so an untested image cannot slip in.
- **Verify the deploy.** A deploy hook only says a deploy has started. The pipeline polls
  `/version` until the new commit answers, then runs a smoke test.
- **Separate health checks.** Readiness checks the database and liveness does not, so a
  database outage does not cause pointless container restarts.
- **Migrations run at startup,** behind a Postgres lock so that several containers can start
  together. If a migration fails, the container exits and never takes traffic.
- **Atomic click counts.** One `UPDATE ... RETURNING` finds the link and counts the click, so
  concurrent clicks are not lost.
- **Locked-down supply chain.** Dependencies are pinned with hashes, GitHub Actions are pinned
  to commits, and Dependabot proposes updates. The container runs as a non-root user.
- **Observable.** JSON logs carry request IDs, and metrics are labelled by route template so
  that random URLs cannot create unlimited time series.

## Known limits

- One shared API token, with no user accounts or rate limiting.
- Metrics are kept per process, so run one uvicorn worker per container and scale by adding containers.
- There is no staging environment. Merging to `main` goes straight to production.

## More

- [Architecture](docs/architecture.md)
- [Contributing](CONTRIBUTING.md), including how to change the database or dependencies
- [Security policy](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)

Released under the [MIT License](LICENSE).
