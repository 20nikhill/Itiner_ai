"""LLM back-ends. Both expose generate(system, user, context) -> Itinerary.

  * GeminiPlanner : real Google Gemini via langchain-google-genai (free key from AI Studio)
  * FakePlanner   : offline demo. Its FIRST draft is deliberately bad (a made-up place and an
                    over-budget cost) so you can watch the validator reject it and the graph retry.
"""
import time

from .config import get_api_key, get_model_name
from .schemas import Activity, DayPlan, Itinerary


class LLMError(Exception):
    pass


_SKIP = ("image", "tts", "audio", "live", "embedding", "robotics", "computer-use",
         "deep-research", "antigravity", "imagen", "veo", "gemma", "aqa", "learnlm", "native")


def rank_models(names):
    """Order model names for this project: stable flash first, then flash-lite, then previews, then pro."""
    ok = [n for n in names if n.startswith("gemini") and not any(k in n for k in _SKIP)]

    def score(n):
        preview = any(k in n for k in ("preview", "exp", "latest"))
        if "flash" in n and "lite" not in n:
            base = 0
        elif "flash" in n:
            base = 1
        else:
            base = 3
        return (base + (1.5 if preview else 0), n)

    return sorted(ok, key=score)


def discover_models(key):
    """Ask Google which models this key can call (generateContent), best candidates first."""
    import requests
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                     params={"key": key, "pageSize": 200}, timeout=20)
    r.raise_for_status()
    names = [m["name"].split("/")[-1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    return rank_models(names)


def _is_model_unavailable(msg):
    low = msg.lower()
    return ("404" in msg or "not found" in low or "no longer available" in low
            or "not supported" in low or "is not available" in low)


class GeminiPlanner:
    def __init__(self, api_key=None, model=None):
        self.key = api_key or get_api_key()
        if not self.key:
            raise LLMError(
                "No Gemini API key found. Create a free key at https://aistudio.google.com/app/apikey "
                "and put it in your .env file as GEMINI_API_KEY=... (see README).")
        self.model = model or get_model_name()
        self._fallbacks = None          # filled lazily if the chosen model fails
        self._tried = []
        self._structured = self._make_structured(self.model)

    def _make_structured(self, model):
        from langchain_google_genai import ChatGoogleGenerativeAI  # imported lazily
        kwargs = dict(model=model, google_api_key=self.key, temperature=0.4,
                      max_output_tokens=6000, timeout=90, max_retries=1)
        if "2.5-flash" in model:
            kwargs["thinking_budget"] = 0   # skip hidden 'thinking' tokens: much faster, plenty good for planning
        llm = ChatGoogleGenerativeAI(**kwargs)
        return llm.with_structured_output(Itinerary)

    def _switch_model(self, reason):
        """Move to the next model your key can really use. Returns False if none are left."""
        self._tried.append(self.model)
        if self._fallbacks is None:
            try:
                self._fallbacks = discover_models(self.key)
            except Exception as e:
                raise LLMError(f"Model '{self.model}' failed ({reason}) and the model list could not be "
                               f"fetched: {str(e)[:200]}") from e
        for m in self._fallbacks:
            if m not in self._tried:
                self.model = m
                self._structured = self._make_structured(m)
                return True
        return False

    def generate(self, system, user, context):
        last_err = None
        rate_waits = 0
        while True:
            try:
                out = self._structured.invoke([("system", system), ("human", user)])
                if out is None:
                    raise LLMError("Model returned no structured output; try again.")
                return out if isinstance(out, Itinerary) else Itinerary.model_validate(out)
            except LLMError:
                raise
            except Exception as e:
                msg = str(e)
                low = msg.lower()
                last_err = e
                if "429" in msg or "resource_exhausted" in low or "quota" in low:
                    if rate_waits >= 3:
                        raise LLMError("Gemini rate limit hit repeatedly. Wait a minute and try again. "
                                       f"Details: {msg[:250]}") from e
                    time.sleep(5 * (2 ** rate_waits))
                    rate_waits += 1
                    continue
                if "api key" in low or "api_key" in low or "401" in msg or "unauthenticated" in low:
                    raise LLMError("Gemini rejected the API key. Re-create it at "
                                   "https://aistudio.google.com/app/apikey and update .env. "
                                   f"Details: {msg[:250]}") from e
                if _is_model_unavailable(msg):
                    old = self.model
                    if self._switch_model(msg[:120]):
                        print(f"[info] Model '{old}' is not usable for your key "
                              f"({msg[:100]}). Switching to '{self.model}'.")
                        continue
                    raise LLMError(f"No Gemini model worked for your key. Tried: {self._tried}. "
                                   f"Last error: {msg[:300]}") from e
                raise LLMError(f"Gemini call failed on model '{self.model}': {msg[:400]}") from e


class FakePlanner:
    """Deterministic stand-in for the LLM (no key, no internet)."""

    def __init__(self):
        self.calls = 0

    def generate(self, system: str, user: str, context: dict) -> Itinerary:
        self.calls += 1
        cands = [c["name"] for c in context["candidates"]]
        days = context["days"]
        times = ["09:30", "11:00", "13:00", "15:00", "17:30"]
        plan = []
        idx = 0
        for d in range(1, days + 1):
            sights = cands[idx: idx + 3]
            idx += 3
            acts = []
            if self.calls == 1 and d == 1:
                sights = ["Hogwarts Castle"] + sights[1:]          # hallucinated place -> rule 1 fails
            for i, s in enumerate(sights[:2]):
                acts.append(Activity(time=times[i], kind="sight", place=s,
                                     description=f"Explore {s} and take photos.",
                                     cost_inr=(9000 if (self.calls == 1 and d == 1 and i == 0) else 200)))
            acts.insert(1, Activity(time="13:00", kind="meal", place="Lunch at a local restaurant",
                                    description="Try regional dishes.", cost_inr=350))
            if len(sights) > 2:
                acts.append(Activity(time="15:30", kind="sight", place=sights[2],
                                     description=f"Evening visit to {sights[2]}.", cost_inr=100))
            acts.append(Activity(time="19:30", kind="meal", place="Dinner at a popular eatery",
                                 description="Relaxed dinner.", cost_inr=450))
            plan.append(DayPlan(day=d, activities=acts))
        return Itinerary(days=plan, summary="Demo itinerary generated by the offline FakePlanner.")


def get_planner(offline: bool, api_key: str | None = None):
    return FakePlanner() if offline else GeminiPlanner(api_key=api_key)
