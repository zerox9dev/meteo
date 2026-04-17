import json
import requests

from src.retry import retry

GAMMA_API = "https://gamma-api.polymarket.com"
TEMP_KEYWORDS = ("temperature", "highest temperature", "lowest temperature")


@retry(times=3, delay=2.0)
def fetch_temp_events() -> dict[str, dict]:
    # returns {event_id: event_dict} for all active temperature negRisk events
    r = requests.get(
        f"{GAMMA_API}/markets",
        params={"active": "true", "closed": "false", "limit": 500, "order": "volume", "ascending": "false"},
        timeout=30,
    )
    r.raise_for_status()

    seen: dict[str, dict] = {}
    for m in r.json():
        q = m.get("question", "").lower()
        if not m.get("negRisk") or not any(kw in q for kw in TEMP_KEYWORDS):
            continue
        events = m.get("events", [])
        if not events:
            continue
        ev = events[0]
        seen.setdefault(ev["id"], ev)
    return seen


@retry(times=3, delay=2.0)
def fetch_event_markets(event_id: str) -> list[dict]:
    r = requests.get(f"{GAMMA_API}/events/{event_id}", timeout=30)
    r.raise_for_status()
    return r.json().get("markets", [])


def parse_market_outcomes(market: dict) -> tuple[str, float, str] | None:
    # returns (label, yes_price, end_date) or None if data is missing
    label = market.get("groupItemTitle", "")
    prices = market.get("outcomePrices")
    end_date = market.get("endDate") or market.get("endDateIso", "")
    if not label or not prices:
        return None
    try:
        if isinstance(prices, str):
            prices = json.loads(prices)
        return label, float(prices[0]), end_date
    except (ValueError, TypeError, IndexError):
        return None
