from datetime import UTC, datetime, timedelta

import pytest

from app import quality
from app.db import Link, SessionLocal

GOOD = {"code": "good-link", "target_url": "https://example.com/", "clicks": 3}


def insert(**overrides):
    """Write straight to the database, bypassing the API's validation."""
    with SessionLocal() as session:
        session.add(Link(**{**GOOD, **overrides}))
        session.commit()


def test_clean_data_passes_every_check(capsys):
    insert()
    assert quality.main() == 0
    assert "FAIL" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("check", "bad_row"),
    [
        ("negative_clicks", {"clicks": -1}),
        ("invalid_target_url", {"target_url": "javascript:alert(1)"}),
        ("reserved_code", {"code": "Docs"}),
        ("created_in_future", {"created_at": datetime.now(UTC) + timedelta(days=2)}),
    ],
)
def test_each_check_finds_only_its_own_problem(check, bad_row, capsys):
    insert(**({"code": "bad-link"} | bad_row))
    insert()
    expected = bad_row.get("code", "bad-link")
    with SessionLocal() as session:
        results = quality.run_checks(session)
    assert results.pop(check) == [expected]
    assert not any(results.values())
    assert quality.main() == 1
    assert f"FAIL {check}: 1 rows, starting with {expected}" in capsys.readouterr().out
