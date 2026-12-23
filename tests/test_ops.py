import json
import logging

import pytest
from alembic import command
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.db import get_session
from app.main import app
from app.observability import JsonFormatter


class BrokenSession:
    def execute(self, *_):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    get = scalar = execute


@pytest.fixture
def broken_database():
    app.dependency_overrides[get_session] = BrokenSession
    yield
    app.dependency_overrides.clear()


def test_health_and_version(anonymous):
    assert anonymous.get("/health/live").json() == {"status": "ok"}
    assert anonymous.get("/health/ready").json() == {"status": "ok"}
    assert anonymous.get("/version").json() == {"git_sha": "abc123"}


def test_database_outage_fails_readiness_but_not_liveness(anonymous, broken_database):
    assert anonymous.get("/health/ready").status_code == 503
    assert anonymous.get("/health/live").status_code == 200


def test_unhandled_error_is_a_plain_500_and_is_counted(client, broken_database):
    response = client.get("/anything")
    assert response.status_code == 500
    assert "connection refused" not in response.text
    metrics = client.get("/metrics").text
    assert 'http_requests_total{method="GET",route="/{code}",status="500"}' in metrics


def test_metrics_use_route_templates(client):
    client.get("/api/links/unique-code-xyz")
    metrics = client.get("/metrics").text
    assert 'route="/api/links/{code}"' in metrics
    assert "unique-code-xyz" not in metrics


def test_request_id_is_echoed_or_generated(anonymous):
    echoed = anonymous.get("/health/live", headers={"X-Request-ID": "trace-42"})
    assert echoed.headers["x-request-id"] == "trace-42"
    replaced = anonymous.get("/health/live", headers={"X-Request-ID": "bad id {}"})
    assert len(replaced.headers["x-request-id"]) == 32


def test_logs_are_json():
    record = logging.makeLogRecord({"msg": "hello", "levelname": "INFO", "fields": {"a": 1}})
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "hello"
    assert entry["a"] == 1


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_postgres_urls_get_the_driver(scheme):
    settings = Settings(database_url=f"{scheme}://u:p@db/x", api_token="x" * 16)
    assert settings.database_url == "postgresql+psycopg://u:p@db/x"


def test_refuses_to_start_without_a_strong_token(monkeypatch):
    monkeypatch.setenv("API_TOKEN", "short")
    with pytest.raises(ValidationError):
        Settings()


def test_models_match_migrations(alembic_config):
    """Fails if someone changes a model and forgets the migration."""
    command.check(alembic_config)


def test_migrations_can_be_rolled_back(alembic_config):
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
