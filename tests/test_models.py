from src.core.models import Bet


def _bet(**kwargs) -> Bet:
    defaults = dict(
        city="Atlanta", date="2026-04-19", label="74°F or higher",
        unit="°F", market_price=0.375, forecast_prob=1.0,
        edge=0.625, ensemble_mean=77.5, ensemble_std=1.2,
        ensemble_n=30, event_slug="highest-temperature-in-atlanta-on-april-19-2026",
        end_date="2026-04-19T12:00:00Z",
    )
    return Bet(**{**defaults, **kwargs})


def test_edge_pct():
    assert _bet(edge=0.625).edge_pct == "+62.5%"


def test_mean_str():
    assert _bet(ensemble_mean=77.5, unit="°F").mean_str == "77.5°F"


def test_negative_edge_pct():
    assert _bet(edge=-0.05).edge_pct == "-5.0%"


def test_kelly():
    # edge=0.625, market_price=0.375 → kelly = 0.625 / 0.625 = 1.0
    assert abs(_bet().kelly - 1.0) < 0.001


def test_signal_strength_strong():
    # kelly = 0.625 / 0.625 = 1.0 → Strong
    assert "Strong" in _bet().signal_strength


def test_signal_strength_medium():
    # market=0.5, forecast=0.6 → kelly = 0.10/0.50 = 0.20 → Medium
    assert "Medium" in _bet(market_price=0.5, forecast_prob=0.6, edge=0.1).signal_strength


def test_confidence_high():
    assert "High" in _bet(ensemble_std=1.0).confidence


def test_confidence_low():
    assert "Low" in _bet(ensemble_std=4.0).confidence


def test_market_url():
    bet = _bet()
    assert "polymarket.com/event/" in bet.market_url


def test_time_left_closed():
    assert _bet(end_date="2020-01-01T00:00:00Z").time_left == "closed"
