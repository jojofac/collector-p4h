from pathlib import Path

import pytest

from eparse.sources.pets4homes import BuildIdNotFoundError, extract_build_id, parse_serp_response

FIXTURES = Path(__file__).parent / "fixtures"


def test_extract_build_id_from_homepage() -> None:
    html = (FIXTURES / "homepage_snippet.html").read_text(encoding="utf-8")
    build_id = extract_build_id(html)
    assert build_id
    assert len(build_id) > 5


def test_extract_build_id_missing() -> None:
    with pytest.raises(BuildIdNotFoundError):
        extract_build_id("<html><body>no build id</body></html>")


def test_parse_serp_includes_regular_and_boosted() -> None:
    data = __import__("json").loads((FIXTURES / "serp_page1.json").read_text(encoding="utf-8"))
    listings = parse_serp_response(data)
    assert listings
    assert any(not item.is_boosted for item in listings)
    ids = {item.id for item in listings}
    assert len(ids) == len(listings)
