from itinerai.schemas import Activity, DayPlan, Itinerary
from itinerai.tools import offline_candidates
from itinerai.validator import match_candidate, validate

C = offline_candidates()


def plan(places, cost=100, days=1):
    acts = [Activity(time="10:00", kind="sight", place=p, description="x", cost_inr=cost) for p in places]
    return Itinerary(days=[DayPlan(day=d + 1, activities=acts if d == 0 else
                                   [Activity(time="10:00", kind="sight", place=p, description="x", cost_inr=cost)
                                    for p in places]) for d in range(days)], summary="s")


def test_match_is_fuzzy_but_strict():
    assert match_candidate("hawa mahal", C)["name"] == "Hawa Mahal"
    assert match_candidate("Hogwarts Castle", C) is None


def test_valid_plan_passes():
    v, m = validate(plan(["City Palace", "Hawa Mahal"]), C, days=1, budget_inr=1000, max_travel_min=120)
    assert v == [] and m["total_cost_inr"] == 200


def test_hallucinated_place_rejected():
    v, _ = validate(plan(["City Palace", "Hogwarts Castle"]), C, 1, 1000, 120)
    assert any("not in the candidate list" in x for x in v)


def test_budget_exceeded():
    v, _ = validate(plan(["City Palace", "Hawa Mahal"], cost=900), C, 1, 1000, 120)
    assert any("exceeds the budget" in x for x in v)


def test_travel_limit():
    v, _ = validate(plan(["Amber Fort", "Birla Mandir, Jaipur"]), C, 1, 5000, 20)
    assert any("travel" in x for x in v)


def test_wrong_day_count():
    v, _ = validate(plan(["City Palace", "Hawa Mahal"]), C, days=2, budget_inr=5000, max_travel_min=300)
    assert any("exactly 2" in x for x in v)
