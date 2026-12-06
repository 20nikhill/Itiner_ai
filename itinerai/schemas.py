"""Data shapes: the LLM's structured output and the LangGraph shared state."""
from typing import List, Literal, TypedDict
from pydantic import BaseModel, Field


class Activity(BaseModel):
    time: str = Field(description="Start time in 24h format, e.g. 09:30")
    kind: Literal["sight", "meal"] = Field(
        description="'sight' = a place from the candidate list; 'meal' = breakfast/lunch/dinner")
    place: str = Field(
        description="For kind='sight' this MUST be copied exactly from the candidate list. "
                    "For kind='meal' use a short label such as 'Lunch at a local thali place'.")
    description: str = Field(description="One short sentence on what to do there")
    cost_inr: int = Field(ge=0, description="Estimated cost in INR for the traveller (entry fee or meal)")


class DayPlan(BaseModel):
    day: int = Field(description="Day number starting at 1")
    activities: List[Activity]


class Itinerary(BaseModel):
    days: List[DayPlan]
    summary: str = Field(description="Two sentences describing the trip")


class PlannerState(TypedDict, total=False):
    # ---- user inputs ----
    city: str
    interests: List[str]
    days: int
    budget_inr: int
    max_travel_min_per_day: int
    start_date: str        # optional ISO date, used for the weather forecast
    # ---- gathered by tools ----
    geo: dict
    weather: List[dict]
    candidates: List[dict]
    # ---- agent loop ----
    itinerary: dict
    violations: List[str]
    metrics: dict
    attempts: int
    is_valid: bool
    status: str            # "ok" | "best_effort" | "error"
    error: str
    final_markdown: str
    points: List[dict]     # sight coordinates for drawing a map
    plan_view: List[dict]  # day cards ready for the UI (weather, travel minutes, costs)
    trace: List[str]       # human-readable log of what each node did
