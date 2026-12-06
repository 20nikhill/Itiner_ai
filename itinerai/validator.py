"""Hard-coded rule checks. Numbers and facts are checked by code, NOT by the LLM -
this is what stops the model from hallucinating places or breaking the budget."""
import difflib
import re
from typing import Dict, List, Optional, Tuple

from .config import HOP_OVERHEAD_MIN, TRAVEL_SPEED_KMH
from .schemas import Itinerary
from .tools import haversine_km


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def match_candidate(place: str, candidates: List[dict]) -> Optional[dict]:
    """Return the candidate this place name refers to, or None if it is not a real candidate."""
    target = _norm(place)
    best, best_score = None, 0.0
    for c in candidates:
        score = difflib.SequenceMatcher(None, target, _norm(c["name"])).ratio()
        if score > best_score:
            best, best_score = c, score
    return best if best_score >= 0.85 else None


def travel_minutes(a: dict, b: dict) -> int:
    km = haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
    return round(km / TRAVEL_SPEED_KMH * 60 + HOP_OVERHEAD_MIN)


def validate(itin: Itinerary, candidates: List[dict], days: int,
             budget_inr: int, max_travel_min: int) -> Tuple[List[str], Dict]:
    """Return (violations, metrics). Empty violations list == valid plan."""
    violations: List[str] = []
    seen_sights: set = set()
    total_cost = 0
    per_day_travel: List[int] = []

    if len(itin.days) != days:
        violations.append(f"Plan has {len(itin.days)} day(s) but exactly {days} were requested.")

    for d in itin.days:
        sights = [a for a in d.activities if a.kind == "sight"]
        if len(sights) < 2:
            violations.append(f"Day {d.day} has only {len(sights)} sight(s); include at least 2.")

        coords: List[dict] = []
        for a in sights:
            c = match_candidate(a.place, candidates)
            if c is None:
                violations.append(
                    f"Day {d.day}: '{a.place}' is not in the candidate list (possible hallucination). "
                    f"Use only places copied exactly from the list.")
                continue
            if c["name"] in seen_sights:
                violations.append(f"'{c['name']}' is visited more than once.")
            seen_sights.add(c["name"])
            coords.append(c)

        day_travel = sum(travel_minutes(coords[i], coords[i + 1]) for i in range(len(coords) - 1))
        per_day_travel.append(day_travel)
        if day_travel > max_travel_min:
            violations.append(
                f"Day {d.day}: estimated travel is {day_travel} min, above the {max_travel_min} min limit. "
                f"Group nearby places together.")
        total_cost += sum(a.cost_inr for a in d.activities)

    if total_cost > budget_inr:
        violations.append(f"Total estimated cost INR {total_cost} exceeds the budget of INR {budget_inr}. "
                          f"Choose cheaper meals or free sights.")

    metrics = {"total_cost_inr": total_cost, "budget_inr": budget_inr,
               "travel_min_per_day": per_day_travel, "max_travel_min": max_travel_min}
    return violations, metrics
