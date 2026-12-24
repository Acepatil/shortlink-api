import pytest
from pydantic import ValidationError

from app.schemas import RESERVED, LinkCreate

URL = "https://example.com/"


@pytest.mark.parametrize("alias", ["abcd", "My_link-1", "a" * 32, None])
def test_valid_aliases(alias):
    assert LinkCreate(url=URL, alias=alias).alias == alias


@pytest.mark.parametrize("alias", ["abc", "a" * 33, "has space", "has/slash", "é" * 5, ""])
def test_invalid_aliases(alias):
    with pytest.raises(ValidationError):
        LinkCreate(url=URL, alias=alias)


@pytest.mark.parametrize("alias", sorted(RESERVED))
def test_reserved_aliases_are_rejected_in_any_case(alias):
    for variant in (alias, alias.upper()):
        with pytest.raises(ValidationError):
            LinkCreate(url=URL, alias=variant)
