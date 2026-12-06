"""Itiner-AI web UI:  streamlit run app.py"""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from itinerai import ui_theme as theme
from itinerai.config import get_api_key
from itinerai.graph import build_graph, initial_state
from itinerai.llm import LLMError, get_planner

st.set_page_config(page_title="Itiner-AI", page_icon="🧭", layout="wide", initial_sidebar_state="collapsed")
st.markdown(theme.css(), unsafe_allow_html=True)
st.markdown(theme.hero_html(), unsafe_allow_html=True)

MAX_DAYS = 5
INTERESTS = ["History", "Architecture", "Food", "Nature", "Adventure", "Culture", "Shopping", "Wellness"]
today = date.today()


@st.cache_resource(show_spinner=False)
def cached_planner(offline: bool, key: str):
    """Reuse one planner per key so a model fallback is remembered between clicks."""
    return get_planner(offline=offline, api_key=key or None)


# ------------------------------------------------------------------ booking bar
with st.container(key="bar"):
    c1, c2, c3, c4, c5 = st.columns([1.5, 1, 1, 1, 0.9], vertical_alignment="center")
    city = c1.text_input("Tourist destination", "Jaipur")
    start = c2.date_input("Start date", today + timedelta(days=7), min_value=today, format="DD/MM/YYYY",
                          help="Weather: a real forecast for dates up to ~15 days away; later dates show typical weather for that time of year.")
    end = c3.date_input("End date", today + timedelta(days=9), min_value=today, format="DD/MM/YYYY")
    budget = c4.number_input("Budget (₹)", min_value=500, max_value=500000, value=6000, step=500)
    go = c5.button("Find my plan", type="primary", use_container_width=True)

with st.container(key="bar2"):
    r1, r2, r3 = st.columns([5, 1.3, 0.9], vertical_alignment="center")
    picked = r1.pills("Interests", INTERESTS, selection_mode="multi", default=["History", "Food"])
    r1.markdown('<div class="sel">Selected: <b>%s</b></div>' % (", ".join(picked) if picked
                else "none yet (a general sightseeing plan will be made)"), unsafe_allow_html=True)
    max_travel = r2.selectbox("Max travel per day", [60, 90, 120, 180, 240], index=2,
                              format_func=lambda m: f"up to {m} min")
    with r3.popover("Settings", use_container_width=True):
        offline = st.checkbox("Offline demo mode (no key needed)", value=not bool(get_api_key()),
                              help="Uses built-in Jaipur sample data and a fake LLM whose first draft is deliberately bad.")
        key_in = st.text_input("Gemini API key (optional)", type="password",
                               help="Leave empty to use GEMINI_API_KEY from your .env file")
        extra = st.text_input("Anything else? (optional)", placeholder="e.g. vegetarian, with kids")

# ------------------------------------------------------------------ run the agent
if go:
    days = (end - start).days + 1
    problem = None
    if not city.strip():
        problem = "Please enter a destination."
    elif days < 1:
        problem = "End date must be on or after the start date."
    elif days > MAX_DAYS:
        problem = f"Plans are limited to {MAX_DAYS} days to keep them fast. Pick an end date up to {MAX_DAYS - 1} days after the start."
    if problem:
        st.warning(problem)
    else:
        try:
            planner = cached_planner(offline, key_in or "")
        except LLMError as e:
            st.error(str(e))
            st.stop()
        graph = build_graph(planner, offline=offline)
        interests = [i.lower() for i in (picked or [])] + ([extra] if extra.strip() else [])
        state = initial_state(city, interests, days, budget, max_travel, start_date=start.isoformat())
        with st.container(key="status_wrap"):
            box = st.status("Itiner-AI is planning your trip...", expanded=True)
            final, seen = state, 0
            try:
                for step in graph.stream(state, stream_mode="values"):
                    final = step
                    for line in step.get("trace", [])[seen:]:
                        box.write(line)
                    seen = len(step.get("trace", []))
                box.update(label="Plan ready", state="complete", expanded=False)
                st.session_state["result"] = {"final": final, "start": start, "offline": offline}
            except LLMError as e:
                box.update(label="Planning failed", state="error")
                st.error(str(e))

# ------------------------------------------------------------------ results (kept across reruns)
res = st.session_state.get("result")
if res:
    final = res["final"]
    if final.get("status") == "error":
        st.error(final.get("final_markdown", "Something went wrong."))
    else:
        eyebrow = "Offline demo plan (sample data)" if res["offline"] else "Your itinerary"
        st.markdown(theme.results_html(final, res["start"], eyebrow), unsafe_allow_html=True)
        with st.container(key="tail"):
            st.download_button("Download plan (.md)", final["final_markdown"], "itinerary.md")
            st.markdown('<div class="sect">Route map</div>', unsafe_allow_html=True)
            if final.get("points"):
                st.map(pd.DataFrame(final["points"]), size=80, zoom=None)
            with st.expander("Agent log (what each step did and how long it took)"):
                for line in final.get("trace", []):
                    st.text(line)
st.markdown('<div class="foot">Itiner-AI · LangGraph + Gemini · places from Wikipedia, weather from Open-Meteo. '
            'Costs and travel times are estimates.</div>', unsafe_allow_html=True)
