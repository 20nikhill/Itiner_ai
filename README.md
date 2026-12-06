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

## 2. Pick a FREE  API key

## 3. Put the key in the project
1. Open `.env` and replace `PASTE_YOUR_KEY_HERE`:

## 4. Check it works
```bash
python check_setup.py
```
It confirms the key is valid, makes a tiny real test call, and prints `GEMINI_MODEL=...` for a model that
actually works for your key. Copy that line into `.env`. (A model can be *listed* for your key yet still refuse
calls.

## 5. Run
```bash
streamlit run app.py                 # web UI (recommended)
python main.py                       # command line, asks questions
python main.py --city Jaipur --start 2026-12-20 --days 2 --interests "history, food" --budget 6000 --max-travel 120
python main.py --offline             # demo with NO key and NO internet
python main.py --diagram             # writes docs/graph.mmd (+ docs/graph.png if online)
pytest                               # run the tests
```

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
