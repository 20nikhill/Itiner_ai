"""The LangGraph workflow.

    START -> gather_data --(error)--------------------------> fail -> END
                 |
                 v
             draft_itinerary  <-----------------+
                 |                              | retry (attempts < MAX_RETRIES)
                 v                              |
             validate_plan ---- invalid --------+
                 |        \\---- invalid & out of retries --> explain_failure --+
                 | valid                                                       |
                 v                                                             v
              finalize <-------------------------------------------------------+
                 |
                END
"""
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List

from langgraph.graph import END, StateGraph

from . import tools
from .config import MAX_RETRIES
from .schemas import Itinerary, PlannerState
from .validator import match_candidate, travel_minutes, validate

SYSTEM_PROMPT = """You are Itiner-AI, a careful travel planner.
Hard rules:
1. For every activity with kind="sight", the "place" MUST be copied EXACTLY from the candidate list. Never invent places.
2. Include at least 2 sights per day, plus lunch and dinner as kind="meal".
3. Group geographically close places (same zone) on the same day to keep travel short.
4. Never visit the same sight twice.
5. cost_inr is the realistic cost in Indian rupees for ONE traveller (entry fee or meal). Free places cost 0.
6. The sum of all cost_inr must stay within the total budget.
7. Prefer indoor places on days with a high chance of rain.
8. Use 24-hour times in chronological order."""


def _log(state: PlannerState, msg: str) -> List[str]:
    return list(state.get("trace", [])) + [msg]


def timed(fn):
    """Append the node's run time to the first log line it wrote, so you can see where time goes."""
    def wrapper(state):
        before = len(state.get("trace", []))
        t0 = time.perf_counter()
        out = fn(state)
        dt = time.perf_counter() - t0
        tr = out.get("trace")
        if tr and len(tr) > before:
            tr[before] += f"  [{dt:.1f}s]"
        return out
    wrapper.__name__ = fn.__name__
    return wrapper


def build_graph(planner, offline: bool = False):
    # ------------------------------------------------------------------ nodes
    def gather_data(state: PlannerState) -> dict:
        try:
            if offline:
                geo = tools.offline_geo(state["city"])
                weather = tools.offline_weather(state["days"])
                cands = tools.offline_candidates()
            else:
                geo = tools.geocode(state["city"])
                # weather and places don't depend on each other -> fetch them at the same time
                with ThreadPoolExecutor(max_workers=2) as pool:
                    f_wx = pool.submit(tools.get_trip_weather, geo["lat"], geo["lon"],
                                       state.get("start_date"), state["days"])
                    f_pl = pool.submit(tools.get_candidates, geo["lat"], geo["lon"])
                    cands = f_pl.result()          # ToolError here is fatal
                    try:
                        weather = f_wx.result()
                    except tools.ToolError:
                        weather = []               # weather is nice-to-have, not fatal
            cands = tools.assign_zones(cands)
        except tools.ToolError as e:
            return {"status": "error", "error": str(e), "trace": _log(state, f"gather_data FAILED: {e}")}
        return {"geo": geo, "weather": weather, "candidates": cands, "attempts": 0, "violations": [],
                "trace": _log(state, f"gather_data: {geo['name']} | {len(cands)} real places | weather: "
                                     f"{sum(w.get('source') != 'typical' for w in weather)} forecast + "
                                     f"{sum(w.get('source') == 'typical' for w in weather)} typical day(s)")}

    def draft_itinerary(state: PlannerState) -> dict:
        attempt = state.get("attempts", 0) + 1
        cand_txt = "\n".join(f"- {c['name']} | {(c['desc'] or 'n/a')[:70]} | {c['dist_km']} km | zone {c['zone']}"
                             for c in state["candidates"])
        def _wx_line(w):
            if w.get("source") == "typical":
                return (f"- {w['date']}: typical for this time of year (average of past years, NOT a forecast) "
                        f"{w['min_c']}-{w['max_c']} C, rain on about {w['rain_pct']}% of days")
            return f"- {w['date']}: forecast {w['min_c']}-{w['max_c']} C, rain chance {w['rain_pct']}%"
        wx = "\n".join(_wx_line(w) for w in state.get("weather", [])) or "- unavailable"
        feedback = ""
        if state.get("violations"):
            feedback = ("\n\nYour PREVIOUS draft was REJECTED by the validator for these reasons. "
                        "Fix ALL of them:\n" + "\n".join(f"- {v}" for v in state["violations"]))
        user = (f"Plan a {state['days']}-day trip to {state['geo']['name']}.\n"
                f"Traveller interests: {', '.join(state['interests'])}\n"
                f"Total budget: INR {state['budget_inr']} (whole trip, one traveller)\n"
                f"Max travel time between sights per day: {state['max_travel_min_per_day']} minutes\n"
                f"Places in the same zone are close together: keep each day inside 1-2 zones.\n\n"
                f"Weather forecast:\n{wx}\n\nCandidate places (the ONLY sights you may use):\n{cand_txt}"
                f"{feedback}")
        ctx = {"candidates": state["candidates"], "days": state["days"]}
        itin = planner.generate(SYSTEM_PROMPT, user, ctx)
        return {"itinerary": itin.model_dump(), "attempts": attempt,
                "trace": _log(state, f"draft_itinerary: attempt {attempt}")}

    def validate_plan(state: PlannerState) -> dict:
        itin = Itinerary.model_validate(state["itinerary"])
        violations, metrics = validate(itin, state["candidates"], state["days"],
                                       state["budget_inr"], state["max_travel_min_per_day"])
        msg = (f"validate_plan: attempt {state['attempts']} -> "
               + ("PASSED" if not violations else f"REJECTED ({len(violations)} problem(s))"))
        trace = _log(state, msg) + [f"    - {v}" for v in violations]
        return {"violations": violations, "metrics": metrics, "is_valid": not violations, "trace": trace}

    def explain_failure(state: PlannerState) -> dict:
        return {"status": "best_effort",
                "trace": _log(state, f"explain_failure: gave up after {state['attempts']} attempts; "
                                     f"returning best draft with warnings")}

    def finalize(state: PlannerState) -> dict:
        itin = Itinerary.model_validate(state["itinerary"])
        points, lines, view = [], [], []
        geo = state["geo"]
        lines.append(f"# {len(itin.days)}-Day Trip to {geo['name']}\n")
        lines.append(itin.summary + "\n")
        for wx_i, d in enumerate(itin.days):
            wx = state.get("weather", [])
            wline = ""
            if wx_i < len(wx):
                w = wx[wx_i]
                kind = "typical" if w.get("source") == "typical" else "forecast"
                wline = f"  ({kind}: {w['min_c']}-{w['max_c']} C, rain {w['rain_pct']}%)"
            lines.append(f"## Day {d.day}{wline}")
            prev, day_travel, day_cost, acts_view = None, 0, 0, []
            for a in sorted(d.activities, key=lambda x: x.time):
                extra, trav = "", None
                if a.kind == "sight":
                    c = match_candidate(a.place, state["candidates"])
                    if c:
                        points.append({"day": d.day, "name": c["name"], "lat": c["lat"], "lon": c["lon"]})
                        if prev:
                            trav = travel_minutes(prev, c)
                            day_travel += trav
                            extra = f" - ~{trav} min travel"
                        prev = c
                day_cost += a.cost_inr
                acts_view.append({"time": a.time, "kind": a.kind, "place": a.place,
                                  "description": a.description, "cost_inr": a.cost_inr, "travel_min": trav})
                lines.append(f"- **{a.time}** {a.place} - {a.description} (INR {a.cost_inr}){extra}")
            lines.append("")
            view.append({"day": d.day, "weather": wx[wx_i] if wx_i < len(wx) else None,
                         "activities": acts_view, "day_cost": day_cost, "day_travel": day_travel})
        m = state["metrics"]
        lines.append("## Checks")
        lines.append(f"- Total estimated cost: INR {m['total_cost_inr']} / budget INR {m['budget_inr']}")
        lines.append(f"- Estimated travel per day (min): {m['travel_min_per_day']} (limit {m['max_travel_min']})")
        lines.append(f"- Attempts used: {state['attempts']}")
        status = state.get("status", "ok")
        if state.get("violations"):
            status = "best_effort"
            lines.append("\n**Warning - could not fully satisfy these constraints:**")
            lines += [f"- {v}" for v in state["violations"]]
        else:
            lines.append("- All places verified against real nearby locations: yes")
        return {"final_markdown": "\n".join(lines), "points": points, "plan_view": view, "status": status,
                "trace": _log(state, f"finalize: status={status}")}

    def fail(state: PlannerState) -> dict:
        return {"final_markdown": f"Could not build a plan: {state.get('error', 'unknown error')}"}

    # ------------------------------------------------------------------ routing
    def after_gather(state: PlannerState) -> str:
        return "error" if state.get("status") == "error" else "ok"

    def after_validate(state: PlannerState) -> str:
        if state["is_valid"]:
            return "done"
        if state["attempts"] >= MAX_RETRIES:
            return "give_up"
        return "retry"

    # ------------------------------------------------------------------ wiring
    g = StateGraph(PlannerState)
    g.add_node("gather_data", timed(gather_data))
    g.add_node("draft_itinerary", timed(draft_itinerary))
    g.add_node("validate_plan", timed(validate_plan))
    g.add_node("explain_failure", explain_failure)
    g.add_node("finalize", finalize)
    g.add_node("fail", fail)

    g.set_entry_point("gather_data")
    g.add_conditional_edges("gather_data", after_gather, {"ok": "draft_itinerary", "error": "fail"})
    g.add_edge("draft_itinerary", "validate_plan")
    g.add_conditional_edges("validate_plan", after_validate,
                            {"done": "finalize", "retry": "draft_itinerary", "give_up": "explain_failure"})
    g.add_edge("explain_failure", "finalize")
    g.add_edge("finalize", END)
    g.add_edge("fail", END)
    return g.compile()


def initial_state(city, interests, days, budget_inr, max_travel_min_per_day, start_date=None) -> PlannerState:
    st: PlannerState = {"city": city.strip(),
                        "interests": [i.strip() for i in interests if i.strip()] or ["sightseeing"],
                        "days": int(days), "budget_inr": int(budget_inr),
                        "max_travel_min_per_day": int(max_travel_min_per_day), "trace": []}
    if start_date:
        st["start_date"] = str(start_date)
    return st
