from itinerai.graph import build_graph, initial_state
from itinerai.llm import FakePlanner


def run(days=2, budget=6000, max_travel=300):
    g = build_graph(FakePlanner(), offline=True)
    return g.invoke(initial_state("Jaipur", ["history"], days, budget, max_travel))


def test_retry_loop_fixes_bad_first_draft():
    s = run()
    assert s["attempts"] == 2            # attempt 1 rejected, attempt 2 passed
    assert s["is_valid"] and s["status"] == "ok"
    assert "Hogwarts" not in s["final_markdown"]


def test_gives_up_when_constraint_impossible():
    s = run(budget=100)                  # far too low for any plan
    assert s["status"] == "best_effort"
    assert s["attempts"] == 3
    assert "could not fully satisfy" in s["final_markdown"]


def test_parallel_gather_and_timing(monkeypatch):
    """weather + places run at the same time (0.4s each -> well under 0.8s total) and nodes log timings."""
    import time
    from itinerai import tools
    from itinerai.llm import FakePlanner

    monkeypatch.setattr(tools, "geocode", lambda c: {"name": c, "country": "", "admin1": "", "lat": 26.9, "lon": 75.8})
    monkeypatch.setattr(tools, "get_trip_weather", lambda *a: (time.sleep(0.4), [])[1])
    monkeypatch.setattr(tools, "get_candidates", lambda *a: (time.sleep(0.4), tools.offline_candidates())[1])
    g = build_graph(FakePlanner(), offline=False)
    t0 = time.perf_counter()
    s = g.invoke(initial_state("Jaipur", ["history"], 1, 6000, 300))
    gather_line = [t for t in s["trace"] if t.startswith("gather_data")][0]
    assert "[0." in gather_line or "[1." in gather_line          # timing suffix present
    assert float(gather_line.rsplit("[", 1)[1].rstrip("s]")) < 0.75
    assert s["plan_view"] and s["plan_view"][0]["activities"]


def test_ttl_cache_returns_copies_and_skips_errors():
    from itinerai.tools import ttl_cache
    calls = []

    @ttl_cache(60)
    def f(x):
        calls.append(x)
        if x == "bad":
            raise ValueError
        return [x]

    a = f("a"); a.append("mutated")
    assert f("a") == ["a"] and calls == ["a"]
    for _ in range(2):
        try: f("bad")
        except ValueError: pass
    assert calls.count("bad") == 2
