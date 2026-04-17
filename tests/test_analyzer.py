import pytest
from src.core.analyzer import parse_city_date, parse_range, ensemble_probs, lookup_coords


def test_parse_range_interval():
    assert parse_range("54-55°F") == (54.0, 55.0)


def test_parse_range_higher():
    assert parse_range("66°F or higher") == (66.0, None)


def test_parse_range_below():
    assert parse_range("47°F or below") == (None, 47.0)


def test_parse_range_celsius():
    assert parse_range("15°C") == (15.0, 15.0)


def test_parse_range_invalid():
    assert parse_range("no numbers here") is None


def test_parse_city_date_basic():
    city, date = parse_city_date("Highest temperature in NYC on April 19?")
    assert city == "nyc"
    assert date.endswith("-04-19")


def test_parse_city_date_no_match():
    city, date = parse_city_date("Something unrelated")
    assert city is None
    assert date is None


def test_ensemble_probs_basic():
    maxima = [50.0, 52.0, 54.0, 56.0]
    ranges = [(None, 51.0), (52.0, 55.0), (56.0, None)]
    probs = ensemble_probs(maxima, ranges)
    assert probs == [0.25, 0.5, 0.25]


def test_ensemble_probs_empty():
    assert ensemble_probs([], [(50.0, 55.0)]) == [0.0]


def test_lookup_coords_found():
    result = lookup_coords("New York City")
    assert result is not None
    lat, lon, unit = result
    assert unit == "fahrenheit"


def test_lookup_coords_not_found():
    assert lookup_coords("Nowhere Land") is None
