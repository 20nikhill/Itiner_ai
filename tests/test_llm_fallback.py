from itinerai import llm
from itinerai.llm import GeminiPlanner, LLMError, rank_models
from itinerai.schemas import Itinerary


def test_rank_models_prefers_stable_flash_and_skips_junk():
    names = ["deep-research-preview-04-2026", "gemini-2.5-pro", "gemini-3-flash-preview",
             "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-image", "antigravity-preview-latest"]
    r = rank_models(names)
    assert r[0] == "gemini-2.5-flash" and r[1] == "gemini-2.5-flash-lite"
    assert "gemini-2.5-flash-image" not in r and "antigravity-preview-latest" not in r


class _Struct:
    def __init__(self, model, fail): self.model, self.fail = model, fail
    def invoke(self, _):
        if self.fail:
            raise Exception("404 NOT_FOUND: models/%s is no longer available to new users" % self.model)
        return Itinerary(days=[], summary="ok from " + self.model)


def _planner(monkeypatch, bad):
    monkeypatch.setattr(llm, "discover_models", lambda key: ["m-good", "m-other"])
    class P(GeminiPlanner):
        def _make_structured(self, model): return _Struct(model, model in bad)
    return P(api_key="x", model="m-bad")


def test_falls_back_when_model_unavailable(monkeypatch):
    p = _planner(monkeypatch, bad={"m-bad"})
    assert p.generate("s", "u", {}).summary == "ok from m-good"
    assert p.model == "m-good"


def test_clear_error_when_nothing_works(monkeypatch):
    p = _planner(monkeypatch, bad={"m-bad", "m-good", "m-other"})
    try:
        p.generate("s", "u", {})
        assert False
    except LLMError as e:
        assert "No Gemini model worked" in str(e) and "no longer available" in str(e)
