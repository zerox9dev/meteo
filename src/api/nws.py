import requests

from src.retry import retry

NWS_API = "https://api.weather.gov"
# NWS requires a User-Agent header identifying the application
_HEADERS = {"User-Agent": "meteop/1.0 (weather market scanner)"}


@retry(times=3, delay=2.0)
def fetch_daily_max(lat: float, lon: float, date: str, unit: str) -> float | None:
    # NWS hourly point forecast — MOS-corrected, calibrated to local ASOS stations
    r = requests.get(
        f"{NWS_API}/points/{lat:.4f},{lon:.4f}",
        headers=_HEADERS,
        timeout=15,
    )
    if r.status_code != 200:
        return None

    hourly_url = r.json().get("properties", {}).get("forecastHourly")
    if not hourly_url:
        return None

    r2 = requests.get(hourly_url, headers=_HEADERS, timeout=15)
    if r2.status_code != 200:
        return None

    temps: list[float] = []
    for period in r2.json().get("properties", {}).get("periods", []):
        if period.get("startTime", "")[:10] != date:
            continue
        temp = period.get("temperature")
        if temp is None:
            continue
        # NWS returns °F for US — convert if caller wants Celsius
        if period.get("temperatureUnit") == "F" and unit == "celsius":
            temp = round((temp - 32) * 5 / 9, 1)
        elif period.get("temperatureUnit") == "C" and unit == "fahrenheit":
            temp = round(temp * 9 / 5 + 32, 1)
        temps.append(temp)

    return max(temps) if temps else None
