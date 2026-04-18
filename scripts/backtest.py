"""
Backtest: compares our GFS-based model against resolved Polymarket temperature markets.

Methodology:
  1. Fetch resolved temperature events from Polymarket
  2. Determine the winning range (actual outcome) from market resolution
  3. Fetch GFS deterministic forecast (2 days before event) from Open-Meteo
  4. Fetch actual observed temperature from Open-Meteo archive
  5. Compute accuracy, bias, and calibration metrics
"""

import sys
import math
import statistics
import requests
from datetime import datetime, timedelta
from collections import defaultdict

sys.path.insert(0, ".")
from src.core.analyzer import parse_city_date, lookup_coords, parse_range, unit_from_labels
from src.config import lookup_icao
from src.api.metar import fetch_daily_max as fetch_metar_max

# ── config ────────────────────────────────────────────────────────────────────

LOOKBACK_DAYS = 90
MAX_EVENTS    = 500
MIN_MARKETS   = 5   # skip events with too few ranges

# ── fetchers ──────────────────────────────────────────────────────────────────

def fetch_resolved_events(days: int, max_events: int) -> list[dict]:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    events, offset = [], 0
    while len(events) < max_events:
        r = requests.get(
            "https://gamma-api.polymarket.com/events",
            params={"closed": "true", "limit": 100, "offset": offset,
                    "order": "startDate", "ascending": "false", "tag_slug": "weather"},
            timeout=30,
        )
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        for ev in batch:
            if "temperature" not in ev.get("title", "").lower():
                continue
            end = ev.get("endDate", "")[:10]
            if end < cutoff:
                return events  # sorted descending, stop when too old
            events.append(ev)
        offset += 100
        if len(batch) < 100:
            break
    return events[:max_events]


def fetch_event_markets(event_id: str) -> list[dict]:
    r = requests.get(
        f"https://gamma-api.polymarket.com/events/{event_id}", timeout=30
    )
    r.raise_for_status()
    return r.json().get("markets", [])


def fetch_observed_max(lat: float, lon: float, date: str, unit: str) -> float | None:
    # actual temperature recorded on that day
    r = requests.get(
        "https://archive-api.open-meteo.com/v1/archive",
        params={"latitude": lat, "longitude": lon, "daily": "temperature_2m_max",
                "temperature_unit": unit, "start_date": date, "end_date": date,
                "timezone": "UTC"},
        timeout=30,
    )
    if r.status_code != 200:
        return None
    vals = r.json().get("daily", {}).get("temperature_2m_max", [])
    return vals[0] if vals and vals[0] is not None else None


def fetch_forecast_max(lat: float, lon: float, date: str, unit: str,
                       forecast_days_before: int = 2) -> float | None:
    # GFS deterministic forecast made N days before the event
    forecast_date = (datetime.strptime(date, "%Y-%m-%d")
                     - timedelta(days=forecast_days_before)).strftime("%Y-%m-%d")
    try:
        r = requests.get(
            "https://historical-forecast-api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lon, "daily": "temperature_2m_max",
                    "temperature_unit": unit, "start_date": forecast_date,
                    "end_date": date, "models": "gfs_seamless", "timezone": "UTC"},
            timeout=30,
        )
    except Exception:
        return None
    if r.status_code != 200:
        return None
    daily = r.json().get("daily", {})
    times = daily.get("time", [])
    temps = daily.get("temperature_2m_max", [])
    for t, v in zip(times, temps):
        if t == date and v is not None:
            return v
    return None

# ── parsing ───────────────────────────────────────────────────────────────────

def winning_range_label(markets: list[dict]) -> str | None:
    for m in markets:
        prices = m.get("outcomePrices", [])
        try:
            if isinstance(prices, str):
                import json
                prices = json.loads(prices)
            if float(prices[0]) == 1.0:
                return m.get("groupItemTitle")
        except Exception:
            pass
    return None


def temp_in_range(temp: float, rng) -> bool:
    lo, hi = rng
    if lo is None:
        return temp <= hi
    if hi is None:
        return temp >= lo
    return lo <= temp <= hi

# ── metrics ───────────────────────────────────────────────────────────────────

def brier_score(probs: list[float], outcomes: list[int]) -> float:
    return sum((p - o) ** 2 for p, o in zip(probs, outcomes)) / len(probs)


def naive_brier(n_ranges: int) -> float:
    # uniform distribution baseline
    p = 1.0 / n_ranges
    # one range wins: (p-1)^2 + (n-1)*(p-0)^2
    return ((p - 1) ** 2 + (n_ranges - 1) * p ** 2) / n_ranges

# ── main ──────────────────────────────────────────────────────────────────────

def run():
    print(f"\n{'='*65}")
    print(f"  Polymarket Weather Backtest  (last {LOOKBACK_DAYS} days, max {MAX_EVENTS} events)")
    print(f"{'='*65}\n")

    print("Fetching resolved events...")
    events = fetch_resolved_events(LOOKBACK_DAYS, MAX_EVENTS)
    print(f"Found {len(events)} resolved temperature events\n")

    results = []
    city_stats = defaultdict(lambda: {"correct_obs": 0, "correct_fcst": 0,
                                       "n": 0, "bias": []})

    for i, ev in enumerate(events, 1):
        title = ev.get("title", "")
        city, _ = parse_city_date(title)
        if not city:
            continue
        # use endDate from the event — parse_city_date would bump past dates to next year
        date = (ev.get("endDate") or "")[:10]
        if not date:
            continue

        coords = lookup_coords(city)
        if not coords:
            continue

        lat, lon, unit_fallback = coords

        markets = fetch_event_markets(ev["id"])
        if len(markets) < MIN_MARKETS:
            continue

        labels = [m.get("groupItemTitle", "") for m in markets]
        unit = unit_from_labels(labels, unit_fallback)
        unit_sym = "°F" if unit == "fahrenheit" else "°C"

        ranges = [parse_range(lbl) for lbl in labels]
        valid = [(r, lbl) for r, lbl in zip(ranges, labels) if r is not None]
        if not valid:
            continue
        ranges_v, labels_v = zip(*valid)

        winner_label = winning_range_label(markets)
        if winner_label is None:
            continue

        winner_rng = parse_range(winner_label)
        if winner_rng is None:
            continue

        icao = lookup_icao(city)
        obs = fetch_metar_max(icao, date, unit) if icao else None
        fcst = fetch_forecast_max(lat, lon, date, unit)

        obs_correct  = obs  is not None and temp_in_range(obs,  winner_rng)
        fcst_correct = fcst is not None and temp_in_range(fcst, winner_rng)

        bias = (fcst - obs) if fcst is not None and obs is not None else None

        city_key = city.title()
        city_stats[city_key]["n"] += 1
        city_stats[city_key]["correct_obs"]  += int(obs_correct)
        city_stats[city_key]["correct_fcst"] += int(fcst_correct)
        if bias is not None:
            city_stats[city_key]["bias"].append(bias)

        results.append({
            "city": city_key, "date": date, "unit": unit_sym,
            "winner": winner_label,
            "obs": obs, "obs_correct": obs_correct,
            "fcst": fcst, "fcst_correct": fcst_correct,
            "bias": bias,
        })

        if i % 50 == 0:
            print(f"  Processed {i}/{len(events)}...")

    # ── summary ───────────────────────────────────────────────────────────────

    n = len(results)
    if n == 0:
        print("No results to report.")
        return

    obs_correct  = sum(r["obs_correct"]  for r in results)
    fcst_correct = sum(r["fcst_correct"] for r in results)
    biases = [r["bias"] for r in results if r["bias"] is not None]
    mean_bias = statistics.mean(biases) if biases else 0
    std_bias  = statistics.stdev(biases) if len(biases) > 1 else 0

    print(f"\n{'─'*65}")
    print(f"  OVERALL  (n={n} events)")
    print(f"{'─'*65}")
    print(f"  METAR    match rate : {obs_correct/n:.1%}  "
          f"(ASOS station temp in winning range)")
    print(f"  GFS forecast match  : {fcst_correct/n:.1%}  "
          f"(GFS +2d forecast in winning range)")
    print(f"  GFS bias            : {mean_bias:+.2f}°  ±{std_bias:.2f}°  "
          f"(positive = GFS runs warm)")

    print(f"\n{'─'*65}")
    print(f"  BY CITY  (min 5 events)")
    print(f"{'─'*65}")
    print(f"  {'City':<18} {'N':>4}  {'METAR%':>7}  {'GFS%':>6}  {'Bias':>7}")
    print(f"  {'─'*18} {'─'*4}  {'─'*7}  {'─'*6}  {'─'*7}")
    for city, s in sorted(city_stats.items(), key=lambda x: -x[1]["n"]):
        if s["n"] < 5:
            continue
        cb = f"{statistics.mean(s['bias']):+.1f}°" if s["bias"] else "  n/a"
        print(f"  {city:<18} {s['n']:>4}  "
              f"{s['correct_obs']/s['n']:>7.1%}  "
              f"{s['correct_fcst']/s['n']:>6.1%}  "
              f"{cb:>7}")

    print(f"\n{'─'*65}")
    print(f"  INTERPRETATION")
    print(f"{'─'*65}")
    print(f"  METAR match rate tells us how well Iowa State ASOS archive")
    print(f"  agrees with WUnderground (same station network).")
    print(f"  GFS match rate tells us how accurate our live forecast is.")
    print(f"  Bias > 0 means GFS runs warm vs actual — we may over-predict")
    print(f"  high-temperature ranges.")
    print(f"\n  Note: P&L simulation requires historical market prices")
    print(f"  (not available from Polymarket API after resolution).")
    print(f"{'='*65}\n")


if __name__ == "__main__":
    run()
