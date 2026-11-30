"""Live rainfall from Open-Meteo with a 15-minute cache and explicit staleness.

Never substitutes simulated rain: on failure the last real snapshot is returned
marked STALE, or UNAVAILABLE when there is none.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from datetime import datetime, timedelta

from app.config import get_settings
from app.utils.timeutil import IST, iso, parse_iso, utcnow

log = logging.getLogger(__name__)

REFRESH_MIN = 15
STALE_AFTER_MIN = 60
SOURCE = "Open-Meteo Forecast API (CC BY 4.0)"


def _fetch(lat: float, lon: float) -> dict:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat:.4f}&longitude={lon:.4f}&hourly=precipitation"
        "&past_days=1&forecast_days=1&timezone=Asia%2FKolkata"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "nivara/1.0"})
    with urllib.request.urlopen(req, timeout=4) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    times = data["hourly"]["time"]
    precip = data["hourly"]["precipitation"]
    now_local = utcnow().astimezone(IST).replace(tzinfo=None)
    # last completed hour
    idx = max(i for i, t in enumerate(times) if datetime.fromisoformat(t) <= now_local - timedelta(hours=1))
    vals = [p or 0.0 for p in precip]
    observed = datetime.fromisoformat(times[idx]).replace(tzinfo=IST)
    return {
        "r1": round(vals[idx], 1),
        "r3": round(sum(vals[max(0, idx - 2): idx + 1]), 1),
        "r24": round(sum(vals[max(0, idx - 23): idx + 1]), 1),
        "observedAt": iso(observed),
        "fetchedAt": iso(utcnow()),
        "source": SOURCE,
        "lat": lat, "lon": lon,
    }


def weather_cell(lat: float, lon: float) -> str:
    """Cache key: 0.1-degree cell (~11 km). Coarser than that and the forecast model can't tell points apart."""
    return f"{round(lat, 1):.1f},{round(lon, 1):.1f}"


def current_rain(store, lat: float, lon: float) -> dict:
    """Rainfall for any coordinate in India, cached per 0.1-degree cell."""
    now = utcnow()
    cell = weather_cell(lat, lon)
    cached = store.get_weather(cell)
    if cached:
        age = (now - parse_iso(cached["fetchedAt"])).total_seconds() / 60.0
        if age < REFRESH_MIN:
            return {**cached, "state": "LIVE", "ageMin": round(age)}
    if get_settings().weather_enabled:
        try:
            fresh = _fetch(lat, lon)
            store.put_weather(cell, fresh)
            return {**fresh, "state": "LIVE", "ageMin": 0}
        except Exception as err:  # noqa: BLE001 - any network/parse failure degrades to stale
            log.warning("rainfall fetch failed: %s", err)
    if cached:
        age = (now - parse_iso(cached["fetchedAt"])).total_seconds() / 60.0
        return {**cached, "state": "LIVE" if age < STALE_AFTER_MIN else "STALE", "ageMin": round(age)}
    return {"r1": None, "r3": None, "r24": None, "observedAt": None, "fetchedAt": None,
            "source": SOURCE, "state": "UNAVAILABLE", "ageMin": None}
