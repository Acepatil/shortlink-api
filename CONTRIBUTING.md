# Contributing

Thanks for helping. For anything bigger than a small fix, please open an issue first so we can
agree on the approach.

## Set up

You need Python 3.13. Docker is optional.

```bash
git clone https://github.com/Acepatil/shortlink-api.git
cd shortlink-api
python -m venv .venv
source .venv/bin/activate
make install
cp .env.example .env
make run
```

`make help` lists every command.

## Make a change

1. Create a branch from `main`.
2. Add or update tests. Put them in:
   - `tests/unit` for logic that needs no database or HTTP
   - `tests/integration` for the API and database together
   - `tests/e2e` for journeys against a real running server
3. Run `make lint test`. Coverage must stay at 90% or above.
4. Open a pull request and fill in the template. CI must pass before merging.

## Change the database

1. Edit the model in `app/db.py`.
2. Run `alembic upgrade head`, then `alembic revision --autogenerate -m "describe the change"`.
3. Review the generated file. A test fails if the models and migrations differ.
4. Keep the migration compatible with the previous release, so a rollback still works.
5. If the new data has rules, add a query to `app/quality_checks/` and a test for it.

## Change dependencies

Edit `requirements.in` or `requirements-dev.in`, then run `pip install uv` and `make lock`.
Commit both the `.in` and `.txt` files.

By taking part, you agree to follow the [code of conduct](CODE_OF_CONDUCT.md).
