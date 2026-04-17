import requests

from src.retry import retry

ENSEMBLE_API = "https://ensemble-api.open-meteo.com/v1/ensemble"


@retry(times=3, delay=2.0)
def fetch_daily_max_ensemble(lat: float, lon: float, date: str, unit: str) -> list[float]:
    # returns list of daily max temps, one per GFS ensemble member
    r = requests.get(
        ENSEMBLE_API,
        params={
            "latitude": lat,
            "longitude": lon,
            "hourly": "temperature_2m",
            "models": "gfs_seamless",
            "temperature_unit": unit,
            "start_date": date,
            "end_date": date,
            "timezone": "UTC",
        },
        timeout=30,
    )
    r.raise_for_status()

    hourly = r.json().get("hourly", {})
    member_keys = [k for k in hourly if k.startswith("temperature_2m_member")]

    if not member_keys:
        # fallback to deterministic forecast
        vals = [t for t in hourly.get("temperature_2m", []) if t is not None]
        return [max(vals)] if vals else []

    return [
        max(v for v in hourly[k] if v is not None)
        for k in member_keys
        if any(v is not None for v in hourly[k])
    ]
