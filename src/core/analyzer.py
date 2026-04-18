import math
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from src.config import CITY_COORDS, EDGE_THRESHOLD, RELIABLE_CITIES, lookup_icao
from src.api.polymarket import fetch_temp_events, fetch_event_markets, parse_market_outcomes
from src.api.metar import fetch_current_temp, fetch_recent_maxima
from src.core.models import Bet
from src import logger

log = logger.get(__name__)

Range = tuple[float | None, float | None]

_TASK_TIMEOUT = 60


def parse_city_date(event_title: str) -> tuple[str, str] | tuple[None, None]:
    # "Highest temperature in NYC on April 19?" -> ("nyc", "2026-04-19")
    m = re.search(r"in (.+?) on ([a-z]+ \d+)", event_title.lower())
    if not m:
        return None, None
    city = m.group(1).strip()
    try:
        dt = datetime.strptime(f"{m.group(2).strip()} {datetime.now().year}", "%B %d %Y")
        if dt.date() < datetime.now().date():
            dt = dt.replace(year=datetime.now().year + 1)
        return city, dt.strftime("%Y-%m-%d")
    except ValueError:
        return None, None


def lookup_coords(city: str) -> tuple[float, float, str] | None:
    city = city.lower()
    for key, val in CITY_COORDS.items():
        if key in city or city in key:
            return val
    return None


def parse_range(label: str) -> Range | None:
    # "54-55°F" -> (54, 55) | "66°F or higher" -> (66, None) | "47°F or below" -> (None, 47)
    s = label.replace("°F", "").replace("°C", "").strip()
    if "or higher" in s or "or above" in s:
        m = re.search(r"[\d.]+", s)
        return (float(m.group()), None) if m else None
    if "or below" in s or "or lower" in s:
        m = re.search(r"[\d.]+", s)
        return (None, float(m.group())) if m else None
    m = re.search(r"([\d.]+)[^\d]+([\d.]+)", s)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"[\d.]+", s)
    if m:
        v = float(m.group())
        return v, v
    return None


def ensemble_probs(maxima: list[float], ranges: list[Range]) -> list[float]:
    n = len(maxima)
    if n == 0:
        return [0.0] * len(ranges)
    result = []
    for lo, hi in ranges:
        if lo is None:
            result.append(sum(1 for t in maxima if t <= hi) / n)
        elif hi is None:
            result.append(sum(1 for t in maxima if t >= lo) / n)
        else:
            result.append(sum(1 for t in maxima if lo <= t <= hi) / n)
    return result


def unit_from_labels(labels: list[str], fallback: str) -> str:
    for lbl in labels:
        if "°C" in lbl:
            return "celsius"
        if "°F" in lbl:
            return "fahrenheit"
    return fallback


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / len(values))


def find_bets() -> list[Bet]:
    events = fetch_temp_events()
    log.info(f"Found {len(events)} temperature events")

    bets: list[Bet] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            pool.submit(_process_event, eid, ev): ev.get("title", "")
            for eid, ev in events.items()
        }
        for future in as_completed(futures, timeout=_TASK_TIMEOUT * len(futures) or 60):
            title = futures[future]
            try:
                bets.extend(future.result(timeout=_TASK_TIMEOUT))
            except TimeoutError:
                log.warning(f"Timeout for '{title}' ({_TASK_TIMEOUT}s)")
            except Exception as e:
                log.warning(f"Skipping '{title}': {e}")

    bets.sort(key=lambda b: b.edge, reverse=True)
    log.info(f"Value bets found: {len(bets)}")
    return bets


def _process_event(eid: str, ev: dict) -> list[Bet]:
    title = ev.get("title", "")
    event_slug = ev.get("slug", "")

    city, date = parse_city_date(title)
    if not city or not date:
        return []

    if not any(key in city or city in key for key in RELIABLE_CITIES):
        log.debug(f"Skipping unreliable city: {city}")
        return []

    coords = lookup_coords(city)
    if not coords:
        log.debug(f"No coordinates for: {city}")
        return []

    lat, lon, unit_fallback = coords

    outcomes = [parse_market_outcomes(m) for m in fetch_event_markets(eid)]
    outcomes = [o for o in outcomes if o is not None]
    if not outcomes:
        return []

    labels_raw, prices_raw, end_dates_raw = zip(*outcomes)
    # parse_range called once per label, result reused
    parsed = [
        (parse_range(lbl), mp, lbl, ed)
        for lbl, mp, ed in zip(labels_raw, prices_raw, end_dates_raw)
    ]
    valid = [(rng, mp, lbl, ed) for rng, mp, lbl, ed in parsed if rng is not None]
    if not valid:
        return []

    ranges, market_prices, labels, end_dates = zip(*valid)
    ranges = list(ranges)
    market_prices = list(market_prices)
    labels = list(labels)
    end_dates = list(end_dates)

    unit = unit_from_labels(labels, unit_fallback)
    icao = lookup_icao(city)
    if not icao:
        log.debug(f"No ICAO for {city} — skipping")
        return []
    maxima = fetch_recent_maxima(icao, date, unit)
    if not maxima:
        log.warning(f"No METAR history for {icao} ({title})")
        return []

    mean = sum(maxima) / len(maxima)
    std = _std(maxima)
    unit_sym = "°F" if unit == "fahrenheit" else "°C"
    probs = ensemble_probs(maxima, ranges)

    metar_temp = None
    if icao:
        try:
            metar_temp = fetch_current_temp(icao, unit)
        except Exception as e:
            log.debug(f"METAR unavailable for {icao}: {e}")

    return [
        Bet(
            city=city.title(), date=date, label=lbl, unit=unit_sym,
            market_price=mp, forecast_prob=fp, edge=fp - mp,
            ensemble_mean=mean, ensemble_std=std, ensemble_n=len(maxima),
            event_slug=event_slug, end_date=ed, metar_temp=metar_temp,
        )
        for lbl, mp, fp, ed in zip(labels, market_prices, probs, end_dates)
        if fp - mp >= EDGE_THRESHOLD
    ]
