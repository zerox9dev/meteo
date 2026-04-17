# meteop

Value bet scanner for weather markets on [Polymarket](https://polymarket.com/weather).

Compares market prices against GFS ensemble forecasts (30 members) to find temperature ranges where the market underestimates probability.

## How it works

1. Fetches all active temperature events from the Polymarket Gamma API
2. For each city and date, pulls an ensemble forecast from [Open-Meteo](https://open-meteo.com/) (free, no API key required)
3. Counts the fraction of ensemble members falling in each temperature range — that's the forecast probability
4. Sends signals to Telegram where `forecast_prob − market_price ≥ 5%`

## Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # add your TELEGRAM_TOKEN
python main.py
```

## Docker

```bash
docker compose up -d
```

## Structure

```
main.py              — entry point, scheduler, graceful shutdown
src/
  config.py          — city coordinates, edge threshold
  env.py             — startup env validation
  logger.py          — logging setup
  retry.py           — retry decorator
  api/
    polymarket.py    — Polymarket Gamma API client
    weather.py       — Open-Meteo Ensemble API client
  core/
    analyzer.py      — parsing, edge calculation
    models.py        — Bet dataclass
    dedup.py         — deduplication of sent signals
  bot/
    telegram.py      — Telegram notifications
tests/               — unit tests
```

## Adding a city

Add an entry to `CITY_COORDS` in [`src/config.py`](src/config.py):

```python
"city name": (lat, lon, "celsius"),  # ICAO station code
```

Coordinates come from the market's `resolutionSource` (Weather Underground link).

## License

MIT

---

> Not financial advice.
