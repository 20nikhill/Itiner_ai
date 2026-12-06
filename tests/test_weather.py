"""Forecast vs typical weather logic. All network calls are mocked."""
from datetime import date, timedelta

from itinerai import tools


def _iso(d): return d.isoformat()


def test_near_dates_use_forecast_only(monkeypatch):
    today = date.today()
    seen = {}
    def fake_forecast(lat, lon, n, start):
        seen["args"] = (n, start)
        return [{"date": _iso(today + timedelta(days=i + 2)), "max_c": 25, "min_c": 12, "rain_pct": 10} for i in range(n)]
    monkeypatch.setattr(tools, "get_weather", fake_forecast)
    monkeypatch.setattr(tools, "get_climate", lambda *a: (_ for _ in ()).throw(AssertionError("climate must not be called")))
    w = tools.get_trip_weather(1, 2, _iso(today + timedelta(days=2)), 3)
    assert [x["source"] for x in w] == ["forecast"] * 3 and seen["args"][0] == 3


def test_far_dates_use_typical_only(monkeypatch):
    start = date.today() + timedelta(days=60)
    monkeypatch.setattr(tools, "get_weather", lambda *a: (_ for _ in ()).throw(AssertionError("no forecast this far out")))
    monkeypatch.setattr(tools, "get_climate", lambda lat, lon, s, n: [
        {"date": _iso(start + timedelta(days=i)), "max_c": 20, "min_c": 8, "rain_pct": 30, "source": "typical"} for i in range(n)])
    w = tools.get_trip_weather(1, 2, _iso(start), 2)
    assert [x["source"] for x in w] == ["typical", "typical"]


def test_trip_crossing_the_horizon_mixes_both(monkeypatch):
    today = date.today()
    start = today + timedelta(days=14)            # days 14,15 are forecastable; 16,17 are not
    monkeypatch.setattr(tools, "get_weather", lambda lat, lon, n, s: [
        {"date": _iso(date.fromisoformat(s) + timedelta(days=i)), "max_c": 25, "min_c": 12, "rain_pct": 5} for i in range(n)])
    monkeypatch.setattr(tools, "get_climate", lambda lat, lon, s, n: [
        {"date": _iso(date.fromisoformat(s) + timedelta(days=i)), "max_c": 22, "min_c": 9, "rain_pct": 40, "source": "typical"} for i in range(n)])
    w = tools.get_trip_weather(1, 2, _iso(start), 4)
    assert [x["source"] for x in w] == ["forecast", "forecast", "typical", "typical"]


def test_failures_are_tolerated(monkeypatch):
    def boom(*a): raise tools.ToolError("down")
    monkeypatch.setattr(tools, "get_weather", boom)
    monkeypatch.setattr(tools, "get_climate", boom)
    assert tools.get_trip_weather(1, 2, _iso(date.today() + timedelta(days=3)), 2) == []


def test_climate_averages_past_years(monkeypatch):
    """5 fake years, constant 30/20 C, rain on exactly 1 of every 5 sample days -> rain_pct 20."""
    class R:
        def __init__(self, n): self.n = n
        def raise_for_status(self): pass
        def json(self):
            return {"daily": {"temperature_2m_max": [30.0] * self.n, "temperature_2m_min": [20.0] * self.n,
                              "precipitation_sum": [5.0 if i % 5 == 0 else 0.0 for i in range(self.n)]}}
    def fake_get(url, params, **kw):
        n = (date.fromisoformat(params["end_date"]) - date.fromisoformat(params["start_date"])).days + 1
        return R(n)
    monkeypatch.setattr(tools.requests, "get", fake_get)
    tools.get_climate.cache_clear()
    out = tools.get_climate(26.9, 75.8, _iso(date.today() + timedelta(days=90)), 2)
    assert len(out) == 2 and out[0]["source"] == "typical"
    assert out[0]["max_c"] == 30.0 and out[0]["min_c"] == 20.0 and out[0]["rain_pct"] == 20


def test_ui_marks_typical_weather_and_explains_it():
    from itinerai.ui_theme import results_html
    view = [{"day": 1, "weather": {"date": "2027-02-10", "max_c": 22.0, "min_c": 9.0, "rain_pct": 20, "source": "typical"},
             "activities": [], "day_cost": 0, "day_travel": 0}]
    h = results_html({"plan_view": view, "metrics": {}, "geo": {"name": "X"}, "itinerary": {"summary": ""}}, date(2027, 2, 10))
    assert "Typical 9" in h and "not a forecast" in h
