import json
from datetime import date
from pathlib import Path

from src.core.models import Bet

_CACHE_FILE = Path(".cache/sent.json")


def _load() -> dict:
    if not _CACHE_FILE.exists():
        return {}
    return json.loads(_CACHE_FILE.read_text())


def _save(data: dict) -> None:
    _CACHE_FILE.parent.mkdir(exist_ok=True)
    _CACHE_FILE.write_text(json.dumps(data, indent=2))


def _key(bet: Bet) -> str:
    return f"{bet.city}:{bet.date}:{bet.label}"


def filter_new(bets: list[Bet]) -> list[Bet]:
    today = date.today().isoformat()
    # drop entries for past dates on every read
    cache = {k: v for k, v in _load().items() if v >= today}
    return [b for b in bets if _key(b) not in cache]


def mark_sent(bets: list[Bet]) -> None:
    cache = _load()
    for b in bets:
        cache[_key(b)] = b.date
    _save(cache)
