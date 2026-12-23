import os
import tempfile
from pathlib import Path

# Settings are read when the app is imported, so set them first.
# CI provides DATABASE_URL and runs the same tests against Postgres.
TOKEN = "test-token-0123456789"
os.environ["API_TOKEN"] = TOKEN
os.environ["PUBLIC_URL"] = "https://sho.rt"
os.environ["GIT_SHA"] = "abc123"
if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete  # noqa: E402

from app.db import Link, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(ROOT / "alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def migrated_database(alembic_config):
    """Build the schema with the real migrations, so they are tested too."""
    command.upgrade(alembic_config, "head")


@pytest.fixture(autouse=True)
def empty_table(migrated_database):
    yield
    with SessionLocal() as session:
        session.execute(delete(Link))
        session.commit()


@pytest.fixture
def anonymous():
    with TestClient(app, follow_redirects=False, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def client(anonymous):
    anonymous.headers["Authorization"] = f"Bearer {TOKEN}"
    return anonymous
