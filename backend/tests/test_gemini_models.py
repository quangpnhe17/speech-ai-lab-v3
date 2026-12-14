from app.providers.stt.gemini import _api_version
from app.services.experiments import _estimate_run_cost


def test_speech_models_use_v1beta_others_keep_sdk_default():
    assert _api_version("gemini-3.5-transcribe") == "v1beta"
    assert _api_version("gemini-transcribe-1") == "v1beta"
    assert _api_version("gemini-3.5-flash-lite") is None
    assert _api_version("gemini-3.8-flash") is None
    assert _api_version(None) is None


def test_cost_is_unknown_not_invented_for_models_without_a_verified_price():
    assert _estimate_run_cost("gemini", 60, "gemini-3.5-flash-lite") == 0.0025
    for m in ("gemini-3.5-transcribe", "gemini-transcribe-1", "gemini-3.8-flash"):
        assert _estimate_run_cost("gemini", 60, m) is None
    assert _estimate_run_cost("azure-speech", 60, "x") == 0.0167
    assert _estimate_run_cost("parakeet", 60, "x") == 0.0


def test_gemini_variants_are_seeded():
    from app.db.database import DEFAULT_MODELS
    ids = {m["id"] for m in DEFAULT_MODELS if m["adapter_id"] == "gemini"}
    assert {"gemini", "gemini-3.5-transcribe", "gemini-transcribe-1", "gemini-3.8-flash"} <= ids
    names = [m["display_name"] for m in DEFAULT_MODELS if m["adapter_id"] == "gemini"]
    assert len(names) == len(set(names)), "labels in a side-by-side comparison must be distinct"
