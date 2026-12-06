"""Real-world data tools. All free and keyless:
  * Open-Meteo geocoding + forecast  -> city coordinates and weather
  * Wikipedia geosearch              -> real nearby places (this grounds the plan)
Plus a built-in offline sample so the whole graph can be demoed without internet.
"""
import copy
import functools
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import List, Optional

import requests

HEADERS = {"User-Agent": "Itiner-AI-student-project/1.0 (educational)"}
TIMEOUT = 20


class ToolError(Exception):
    """Raised when a data tool cannot return usable data."""


def ttl_cache(seconds: int):
    """Cache a function's result for a while. Repeat searches for the same city are then instant.
    Errors are never cached, and callers get a private copy so they can't corrupt the cache."""
    def deco(fn):
        store: dict = {}

        @functools.wraps(fn)
        def wrapper(*args):
            hit = store.get(args)
            if hit and time.time() - hit[0] < seconds:
                return copy.deepcopy(hit[1])
            val = fn(*args)
            store[args] = (time.time(), copy.deepcopy(val))
            return val
        wrapper.cache_clear = store.clear
        return wrapper
    return deco


# --------------------------------------------------------------------------- maths
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# --------------------------------------------------------------------------- live tools
@ttl_cache(24 * 3600)
def geocode(city: str) -> dict:
    try:
        r = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                         params={"name": city, "count": 1, "language": "en"},
                         headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        results = r.json().get("results")
    except requests.RequestException as e:
        raise ToolError(f"Geocoding service unreachable: {e}") from e
    if not results:
        raise ToolError(f"Could not find a city called '{city}'. Check the spelling.")
    g = results[0]
    return {"name": g["name"], "country": g.get("country", ""), "admin1": g.get("admin1", ""),
            "lat": g["latitude"], "lon": g["longitude"]}


@ttl_cache(30 * 60)
def get_weather(lat: float, lon: float, days: int, start_date: Optional[str] = None) -> List[dict]:
    """Daily forecast. If start_date (YYYY-MM-DD) is given, forecasts exactly the trip dates
    (Open-Meteo only forecasts ~16 days ahead; beyond that a ToolError is raised and callers skip weather)."""
    params = {"latitude": lat, "longitude": lon, "timezone": "auto",
              "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max"}
    if start_date:
        end = date.fromisoformat(start_date) + timedelta(days=max(1, days) - 1)
        params.update({"start_date": start_date, "end_date": end.isoformat()})
    else:
        params["forecast_days"] = max(1, min(days, 16))
    try:
        r = requests.get("https://api.open-meteo.com/v1/forecast", params=params,
                         headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        d = r.json()["daily"]
    except (requests.RequestException, KeyError) as e:
        raise ToolError(f"Weather service failed: {e}") from e
    return [{"date": d["time"][i], "max_c": d["temperature_2m_max"][i],
             "min_c": d["temperature_2m_min"][i],
             "rain_pct": d["precipitation_probability_max"][i]} for i in range(len(d["time"]))]


FORECAST_HORIZON_DAYS = 15   # Open-Meteo forecasts reach about 16 days (today + 15)


@ttl_cache(24 * 3600)
def get_climate(lat: float, lon: float, start_date: str, days: int, years: int = 5, window: int = 2) -> List[dict]:
    """'Typical' weather for dates too far ahead to forecast: the average of the same calendar dates
    (+/- `window` days) over the last `years` years, from Open-Meteo's historical archive.
    This is climate, NOT a forecast, and results are labelled source='typical'."""
    start = date.fromisoformat(start_date)
    this_year = date.today().year

    def fetch(y: int):
        try:
            sy = start.replace(year=y)
        except ValueError:                       # 29 Feb in a non-leap year
            sy = start.replace(year=y, day=28)
        a, b = sy - timedelta(days=window), sy + timedelta(days=days - 1 + window)
        try:
            r = requests.get("https://archive-api.open-meteo.com/v1/archive", params={
                "latitude": lat, "longitude": lon, "start_date": a.isoformat(), "end_date": b.isoformat(),
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum", "timezone": "auto",
            }, headers=HEADERS, timeout=TIMEOUT)
            r.raise_for_status()
            d = r.json()["daily"]
            return d["temperature_2m_max"], d["temperature_2m_min"], d["precipitation_sum"]
        except (requests.RequestException, KeyError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=5) as pool:
        got = [g for g in pool.map(fetch, range(this_year - years, this_year)) if g]
    if not got:
        raise ToolError("Historical weather service unavailable.")

    out = []
    for i in range(days):
        tmax, tmin, rain = [], [], []
        for mx, mn, pr in got:
            for k in range(i, i + 2 * window + 1):
                if k < len(mx) and mx[k] is not None:
                    tmax.append(mx[k])
                if k < len(mn) and mn[k] is not None:
                    tmin.append(mn[k])
                if k < len(pr) and pr[k] is not None:
                    rain.append(pr[k])
        if not tmax or not tmin:
            continue
        out.append({"date": (start + timedelta(days=i)).isoformat(),
                    "max_c": round(sum(tmax) / len(tmax), 1), "min_c": round(sum(tmin) / len(tmin), 1),
                    "rain_pct": round(100 * sum(1 for x in rain if x >= 1.0) / len(rain)) if rain else 0,
                    "source": "typical"})
    return out


def get_trip_weather(lat: float, lon: float, start_date: Optional[str], days: int) -> List[dict]:
    """Best available weather for each trip day:
       * dates within ~15 days from today -> real forecast        (source='forecast')
       * later dates                      -> typical for that time (source='typical')
    Anything that cannot be fetched is simply left out (weather is a nice-to-have)."""
    today = date.today()
    start = date.fromisoformat(start_date) if start_date else today
    dates = [start + timedelta(days=i) for i in range(days)]
    horizon = today + timedelta(days=FORECAST_HORIZON_DAYS)
    in_fc = [d for d in dates if today <= d <= horizon]
    out: dict = {}
    if in_fc:
        try:
            for w in get_weather(lat, lon, len(in_fc), in_fc[0].isoformat()):
                w["source"] = "forecast"
                out[w["date"]] = w
        except ToolError:
            pass
    if any(d.isoformat() not in out for d in dates):
        try:
            for w in get_climate(lat, lon, start.isoformat(), days):
                out.setdefault(w["date"], w)
        except ToolError:
            pass
    return [out[d.isoformat()] for d in dates if d.isoformat() in out]


@ttl_cache(6 * 3600)
def get_candidates(lat: float, lon: float, limit: int = 30, radius_m: int = 10000) -> List[dict]:
    """Real places near the city centre (Wikipedia articles that have coordinates)."""
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", params={
            "action": "query", "format": "json", "generator": "geosearch",
            "ggscoord": f"{lat}|{lon}", "ggsradius": radius_m, "ggslimit": limit,
            "prop": "coordinates|description", "colimit": limit,
        }, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
    except requests.RequestException as e:
        raise ToolError(f"Places service unreachable: {e}") from e
    out = []
    for p in pages.values():
        coords = p.get("coordinates")
        if not coords:
            continue
        c = coords[0]
        out.append({"name": p["title"], "desc": p.get("description", ""),
                    "lat": c["lat"], "lon": c["lon"],
                    "dist_km": round(haversine_km(lat, lon, c["lat"], c["lon"]), 1)})
    out.sort(key=lambda x: x["dist_km"])
    if not out:
        raise ToolError("No nearby places were found for this city.")
    return out


def assign_zones(cands: List[dict], radius_km: float = 3.0) -> List[dict]:
    """Greedy geographic clustering: places within ~3 km of a zone's first place share a zone letter.
    Telling the LLM 'keep each day within 1-2 zones' cuts travel-time violations, so fewer slow retries."""
    anchors: List[dict] = []
    for c in cands:
        for i, a in enumerate(anchors):
            if haversine_km(a["lat"], a["lon"], c["lat"], c["lon"]) <= radius_km:
                c["zone"] = chr(65 + i % 26)
                break
        else:
            anchors.append(c)
            c["zone"] = chr(65 + (len(anchors) - 1) % 26)
    return cands


# --------------------------------------------------------------------------- offline sample
_SAMPLE = [
    ("City Palace", "Royal palace complex in Jaipur", 26.9258, 75.8237),
    ("Hawa Mahal", "Palace with a honeycomb pink sandstone facade", 26.9239, 75.8267),
    ("Jantar Mantar, Jaipur", "18th-century astronomical observatory", 26.9247, 75.8246),
    ("Amber Fort", "Hilltop fort-palace complex", 26.9855, 75.8513),
    ("Nahargarh Fort", "Fort on the Aravalli ridge with city views", 26.9372, 75.8156),
    ("Jaigarh Fort", "Fort known for the world's largest cannon on wheels", 26.9857, 75.8231),
    ("Jal Mahal", "Palace in the middle of Man Sagar Lake", 26.9535, 75.8460),
    ("Albert Hall Museum", "Oldest museum of the state", 26.9118, 75.8195),
    ("Birla Mandir, Jaipur", "White marble Hindu temple", 26.8924, 75.8157),
    ("Govind Dev Ji Temple", "Krishna temple inside the City Palace complex", 26.9255, 75.8277),
    ("Johari Bazaar", "Famous jewellery and textile market", 26.9187, 75.8237),
    ("Panna Meena ka Kund", "Historic stepwell near Amber", 26.9871, 75.8575),
    ("Sisodia Rani Garden", "Terraced Mughal-style garden and palace", 26.8960, 75.8497),
    ("Galta Ji", "Hindu pilgrimage site with natural springs", 26.9189, 75.8656),
]


def offline_geo(city: str) -> dict:
    return {"name": "Jaipur (demo data)", "country": "India", "admin1": "Rajasthan",
            "lat": 26.9124, "lon": 75.7873}


def offline_weather(days: int) -> List[dict]:
    return [{"date": f"Day {i + 1}", "max_c": 27, "min_c": 14, "rain_pct": 10 if i != 1 else 60}
            for i in range(max(1, min(days, 16)))]


def offline_candidates() -> List[dict]:
    out = [{"name": n, "desc": d, "lat": la, "lon": lo,
            "dist_km": round(haversine_km(26.9124, 75.7873, la, lo), 1)} for n, d, la, lo in _SAMPLE]
    out.sort(key=lambda x: x["dist_km"])
    return out
