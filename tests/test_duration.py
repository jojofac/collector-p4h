import pytest

from eparse.duration import parse_duration


def test_parse_duration_hours() -> None:
    assert parse_duration("24h").total_seconds() == 24 * 3600


def test_parse_duration_days() -> None:
    assert parse_duration("7d").days == 7


def test_parse_duration_invalid() -> None:
    with pytest.raises(ValueError):
        parse_duration("invalid")
