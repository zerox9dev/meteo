import requests
from datetime import datetime, timedelta

from src.retry import retry

AWC_API      = "https://aviationweather.gov/api/data/metar"
MESONET_API  = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"

MISSING = -9999.0   # Iowa State sentinel for missing observations


@retry(times=3, delay=2.0)
def fetch_current_temp(icao: str, unit: str) -> float | None:
    # latest METAR observation — same ASOS network as WUnderground
    r = requests.get(
        AWC_API,
        params={"ids": icao, "format": "json", "hours": 3},
        timeout=15,
    )
    if r.status_code != 200:
        return None
    data = r.json()
    if not data:
        return None
    temp_c = data[0].get("temp")   # AWC always returns Celsius
    if temp_c is None:
        return None
    return temp_c * 9 / 5 + 32 if unit == "fahrenheit" else float(temp_c)


@retry(times=3, delay=2.0)
def fetch_daily_max(icao: str, date: str, unit: str) -> float | None:
    # historical daily max from Iowa State Mesonet ASOS archive
    # same ASOS stations used by WUnderground for Polymarket resolution
    year, month, day = date.split("-")
    r = requests.get(
        MESONET_API,
        params={
            "station": icao,
            "data": "tmpf",         # always fetch °F, convert below
            "year1": year, "month1": month, "day1": day,
            "year2": year, "month2": month, "day2": day,
            "tz": "UTC", "format": "onlycsv", "latlon": "no",
        },
        timeout=30,
    )
    if r.status_code != 200:
        return None

    temps: list[float] = []
    for line in r.text.splitlines():
        if not line or line.startswith("STATION") or line.startswith("#"):
            continue
        parts = line.split(",")
        if len(parts) < 3:
            continue
        try:
            val = float(parts[2])
            if val > MISSING:
                temps.append(val)
        except ValueError:
            continue

    if not temps:
        return None
    max_f = max(temps)
    return round((max_f - 32) * 5 / 9, 1) if unit == "celsius" else max_f


def _parse_hourly_temps(csv_text: str) -> list[float]:
    temps: list[float] = []
    for line in csv_text.splitlines():
        if not line or line.startswith("STATION") or line.startswith("#"):
            continue
        parts = line.split(",")
        if len(parts) < 3:
            continue
        try:
            val = float(parts[2])
            if val > MISSING:
                temps.append(val)
        except ValueError:
            continue
    return temps


@retry(times=3, delay=2.0)
def fetch_recent_maxima(icao: str, before_date: str, unit: str,
                        lookback_days: int = 30) -> list[float]:
    # returns daily max temps for the `lookback_days` days before `before_date`
    # using the same ASOS station as WUnderground resolution source
    end_dt   = datetime.strptime(before_date, "%Y-%m-%d") - timedelta(days=1)
    start_dt = end_dt - timedelta(days=lookback_days - 1)

    r = requests.get(
        MESONET_API,
        params={
            "station": icao,
            "data":    "tmpf",
            "year1":   start_dt.year,  "month1": start_dt.month,  "day1": start_dt.day,
            "year2":   end_dt.year,    "month2": end_dt.month,    "day2": end_dt.day,
            "tz": "UTC", "format": "onlycsv", "latlon": "no",
        },
        timeout=30,
    )
    if r.status_code != 200:
        return []

    # group hourly readings by date, then take daily max
    daily: dict[str, list[float]] = {}
    for line in r.text.splitlines():
        if not line or line.startswith("STATION") or line.startswith("#"):
            continue
        parts = line.split(",")
        if len(parts) < 3:
            continue
        date_str = parts[1][:10] if len(parts[1]) >= 10 else ""
        try:
            val = float(parts[2])
            if val > MISSING and date_str:
                daily.setdefault(date_str, []).append(val)
        except ValueError:
            continue

    if not daily:
        return []

    maxima_f = [max(readings) for readings in daily.values()]
    if unit == "celsius":
        return [round((v - 32) * 5 / 9, 1) for v in maxima_f]
    return maxima_f
