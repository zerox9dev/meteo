from src.core.models import Bet


def _bet(**kwargs) -> Bet:
    defaults = dict(
        city="Atlanta", date="2026-04-19", label="74°F or higher",
        unit="°F", market_price=0.375, forecast_prob=1.0,
        edge=0.625, ensemble_mean=77.5, ensemble_n=30,
    )
    return Bet(**{**defaults, **kwargs})


def test_edge_pct():
    assert _bet(edge=0.625).edge_pct == "+62.5%"


def test_mean_str():
    assert _bet(ensemble_mean=77.5, unit="°F").mean_str == "77.5°F"


def test_negative_edge_pct():
    assert _bet(edge=-0.05).edge_pct == "-5.0%"
