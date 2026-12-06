# Itiner-AI: Travel Planner with LangGraph + Gemini

An agentic travel planner. Instead of one LLM prompt, a LangGraph workflow:
1. **gather_data** - geocodes the city, fetches the weather forecast (Open-Meteo) and real nearby places (Wikipedia). All free, no keys.
2. **draft_itinerary** - Gemini writes a structured plan, allowed to use ONLY the real places found.
3. **validate_plan** - plain Python rules check: places are real (no hallucinations), total cost <= budget, travel time per day <= limit, correct number of days, no repeats.
4. **retry loop** - if a rule fails, the problems are fed back to Gemini and it redrafts (max 3 attempts). If still failing, it returns the best draft with a clear warning (no infinite loop).

```
START -> gather_data -> draft_itinerary -> validate_plan -> finalize -> END
              |              ^                 |  \-- invalid, retries left --+
              v              +-----------------+                             |
            fail                                \-- out of retries -> explain_failure -> finalize
```

## 1. Install
Requires Python 3.10+.
```bash
cd itiner_ai
python -m venv .venv
# Windows:  .venv\Scripts\activate        Mac/Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Get a FREE Gemini API key
1. Open **https://aistudio.google.com/app/apikey** (Google AI Studio).
2. Sign in with any Google account.
3. Click **Create API key** (or **Get API key** in the left sidebar, then **Create API key**). Pick or create a project when asked.
4. Copy the key (a long string, usually starting with `AIza...`).
No credit card is needed for the free tier. The free tier has rate limits, which this project handles by backing off and retrying.

## 3. Put the key in the project
1. In the `itiner_ai` folder, copy `.env.example` to a new file named exactly `.env`
   (Windows: `copy .env.example .env`; Mac/Linux: `cp .env.example .env`).
2. Open `.env` and replace `PASTE_YOUR_KEY_HERE`:
```
GEMINI_API_KEY=AIzaSy...your-real-key...
GEMINI_MODEL=gemini-2.5-flash
```
3. Never share `.env` or upload it to GitHub (it is already in `.gitignore`).

## 4. Check it works
```bash
python check_setup.py
```
It confirms the key is valid, makes a tiny real test call, and prints `GEMINI_MODEL=...` for a model that
actually works for your key. Copy that line into `.env`. (A model can be *listed* for your key yet still refuse
calls, e.g. when Google retires it for new users. The app also auto-switches to a working model and prints
`[info] Switching to ...` if that happens.)

## 5. Run
```bash
streamlit run app.py                 # web UI (recommended)
python main.py                       # command line, asks questions
python main.py --city Jaipur --start 2026-12-20 --days 2 --interests "history, food" --budget 6000 --max-travel 120
python main.py --offline             # demo with NO key and NO internet
python main.py --diagram             # writes docs/graph.mmd (+ docs/graph.png if online)
pytest                               # run the tests
```
**Tip for screenshots:** run `python main.py --offline` to see the self-correction loop: the fake first draft
invents "Hogwarts Castle" and blows the budget, the validator rejects it, and attempt 2 passes.

## How the weather works (it does not "predict" anything itself)
Itiner-AI never predicts weather. It asks **Open-Meteo**, a free service that publishes forecasts from national
weather-model data, for the exact dates of your trip. What you get depends on how far away the dates are:

| Trip dates | What the app uses | Reliability |
|---|---|---|
| Today to ~3 days away | Real forecast | Very good |
| 4-7 days away | Real forecast | Good |
| 8-15 days away | Real forecast | Rough trend only; rain amounts are uncertain |
| More than ~15 days away | **Typical weather**: average of the same dates over the last 5 years (Open-Meteo historical archive) | Climate, **not** a forecast; shown with a dashed badge |

A trip that crosses the 15-day line gets a mix (forecast days, then typical days).
Gemini does not predict weather either: it only reads these numbers and, for example, prefers indoor places
when the rain chance is high. If the weather service is unreachable, the plan is still made without weather.

## Choosing a date
- Web app: the **Start date** and **End date** fields in the bar (the number of days is worked out from them, max 5).
- Command line: it asks `Trip start date YYYY-MM-DD`, or pass `--start 2026-12-20`.

## Why it was slow, and what is now faster
Most of the wait is the Gemini call itself (each attempt is one call; a rejected draft costs a second call). Changes:
- **Gemini "thinking" switched off** for 2.5-flash models (`thinking_budget=0`): hidden reasoning tokens were most of the latency.
- **Weather and places are fetched in parallel**, and results are **cached** (places 6 h, weather 30 min, city lookup 24 h), so repeating a city is instant.
- **Fewer retries**: places are tagged with geographic *zones* and Gemini is told to keep each day inside 1-2 zones, so travel-time violations are rarer.
- **Smaller prompt** (30 places, shorter descriptions) and a capped output length.
- The **Agent log** shows seconds per step, e.g. `draft_itinerary: attempt 1 [6.2s]`, so you can see where time goes.
Tips: use a `flash-lite` model for the fastest/cheapest runs; plan 1-3 days (each extra day makes the answer longer).

## Customising the look
The UI is in `itinerai/ui_theme.py` (colours/CSS in the `_CSS` string, headline text in `hero_html`).
To use your own hero photo, save it as `assets/hero.jpg` (or `.png` / `.webp`): it replaces the built-in drawn mountains.

## Project layout
```
app.py              Streamlit UI
main.py             CLI
check_setup.py      verifies your key / lists models
itinerai/
  config.py         reads .env
  schemas.py        Pydantic output models + LangGraph state
  tools.py          geocoding, weather, nearby places, offline sample
  llm.py            Gemini planner + offline fake planner
  validator.py      rule checks (budget, travel time, real places)
  ui_theme.py       CSS, hero scenery and result cards for the web UI
  graph.py          the LangGraph workflow
tests/              pytest tests: validator, retry loop, model fallback, parallel fetch, caching
assets/             optional hero.jpg
.streamlit/         dark theme config
```

## Troubleshooting
| Message | Fix |
|---|---|
| No Gemini API key found | `.env` missing or not in the folder you run from |
| Gemini rejected the API key | Re-create the key in AI Studio, update `.env` |
| No Gemini model worked | Read the 'Last error' text; run `check_setup.py`; check key restrictions, region, quota |
| Rate limit hit repeatedly | Free tier limit - wait a minute, or reduce days |
| Could not find a city | Check spelling; try "Jaipur" not "Jaipur city" |

## How to explain this in your report
Base idea adapted from NirDiamant/GenAI_Agents (simple_travel_planner_langgraph). My additions: richer state
(budget, days, travel limit), live tools (weather, real places), structured output, rule-based validator,
conditional retry loop with a retry cap, Gemini integration, and a Streamlit UI.
