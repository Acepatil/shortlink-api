import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_postgres_urls_get_the_driver(scheme):
    settings = Settings(database_url=f"{scheme}://u:p@db/x", api_token="x" * 16)
    assert settings.database_url == "postgresql+psycopg://u:p@db/x"


def test_other_database_urls_are_unchanged():
    settings = Settings(database_url="sqlite:///x.db", api_token="x" * 16)
    assert settings.database_url == "sqlite:///x.db"


def test_refuses_to_start_without_a_strong_token(monkeypatch):
    monkeypatch.setenv("API_TOKEN", "short")
    with pytest.raises(ValidationError):
        Settings()
