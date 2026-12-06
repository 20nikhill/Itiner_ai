"""Command-line entry point.

Examples
  python main.py                                   # asks you questions (like the original notebook)
  python main.py --city Jaipur --start 2026-12-20 --days 2 --interests "history, food" --budget 6000
  python main.py --offline --days 2                # no key / no internet: built-in demo data + fake LLM
  python main.py --diagram                         # save the graph diagram to docs/
"""
import argparse
import os
import sys
from datetime import date, timedelta

from itinerai.graph import build_graph, initial_state
from itinerai.llm import LLMError, get_planner


def ask(prompt: str, default: str) -> str:
    v = input(f"{prompt} [{default}]: ").strip()
    return v or default


def parse_date(text: str):
    try:
        d = date.fromisoformat(text.strip())
    except ValueError:
        return None, "Use the format YYYY-MM-DD, e.g. 2026-12-25."
    if d < date.today():
        return None, "That date is in the past."
    return d, ""


def ask_date(default: date) -> date:
    print("  (Weather: real forecast for dates up to ~15 days away; later dates use typical weather for that time of year.)")
    while True:
        d, err = parse_date(ask("Trip start date YYYY-MM-DD", default.isoformat()))
        if d:
            return d
        print("  " + err)


def main() -> int:
    ap = argparse.ArgumentParser(description="Itiner-AI travel planner (LangGraph + Gemini)")
    ap.add_argument("--city")
    ap.add_argument("--start", help="trip start date, YYYY-MM-DD (default: asks you)")
    ap.add_argument("--days", type=int)
    ap.add_argument("--interests", help="comma-separated, e.g. 'history, food, nature'")
    ap.add_argument("--budget", type=int, help="total budget in INR")
    ap.add_argument("--max-travel", type=int, help="max travel minutes per day")
    ap.add_argument("--offline", action="store_true", help="demo mode: no API key or internet needed")
    ap.add_argument("--save", help="save the final plan to this .md file")
    ap.add_argument("--diagram", action="store_true", help="export graph diagram and exit")
    a = ap.parse_args()

    try:
        planner = get_planner(offline=a.offline)
    except LLMError as e:
        print(f"\nSetup problem: {e}")
        return 1
    graph = build_graph(planner, offline=a.offline)

    if a.diagram:
        os.makedirs("docs", exist_ok=True)
        open("docs/graph.mmd", "w").write(graph.get_graph().draw_mermaid())
        print("Saved docs/graph.mmd (paste into https://mermaid.live to view)")
        try:
            open("docs/graph.png", "wb").write(graph.get_graph().draw_mermaid_png())
            print("Saved docs/graph.png")
        except Exception as e:
            print(f"(PNG export needs internet access to mermaid.ink: {str(e)[:80]})")
        return 0

    city = a.city or ask("Destination city", "Jaipur")
    interests = a.interests or ask("Interests (comma-separated)", "history, food")
    if a.start:
        start, err = parse_date(a.start)
        if not start:
            print(f"--start: {err}")
            return 1
    else:
        start = ask_date(date.today() + timedelta(days=7))
    days = a.days or int(ask("Number of days (1-5)", "2"))
    budget = a.budget or int(ask("Total budget in INR", "6000"))
    max_travel = a.max_travel or int(ask("Max travel minutes per day", "120"))

    if a.offline:
        print("\n[OFFLINE DEMO] Using built-in sample places (Jaipur) and a fake LLM.\n")

    state = initial_state(city, interests.split(","), days, budget, max_travel, start_date=start.isoformat())
    seen = 0
    final = state
    try:
        for step in graph.stream(state, stream_mode="values"):   # print each node's log live
            final = step
            for line in step.get("trace", [])[seen:]:
                print(line)
            seen = len(step.get("trace", []))
    except LLMError as e:
        print(f"\nLLM problem: {e}")
        return 1

    print("\n" + "=" * 60 + "\n")
    print(final.get("final_markdown", "No result."))
    if a.save and final.get("final_markdown"):
        with open(a.save, "w", encoding="utf-8") as f:
            f.write(final["final_markdown"])
        print(f"\nSaved to {a.save}")
    return 0 if final.get("status") != "error" else 1


if __name__ == "__main__":
    sys.exit(main())
