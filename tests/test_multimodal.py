from pathlib import Path

from app.multimodal import analyse_video_semantics


def test_semantic_analysis_disabled_only_when_no_provider_keys(monkeypatch):
    monkeypatch.delenv("ECHO_GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ECHO_FALLBACK_API_KEY", raising=False)
    result = analyse_video_semantics(Path("reference.mp4"), [], [], {})
    assert result["status"] == "disabled"
    assert result["semantic_understanding_complete"] is False
    assert "ECHO_GEMINI_API_KEY" in result["message"]


def test_secondary_provider_is_used_when_gemini_key_is_missing(monkeypatch):
    monkeypatch.delenv("ECHO_GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("ECHO_FALLBACK_API_KEY", "test-secondary-key")
    expected = {
        "status": "completed",
        "provider": "openai_compatible_fallback",
        "semantic_understanding_complete": True,
        "scene_analysis": [],
    }
    monkeypatch.setattr("app.multimodal._analyse_with_fallback", lambda *args: expected)
    result = analyse_video_semantics(Path("reference.mp4"), [], [], {})
    assert result is expected


def test_secondary_provider_is_used_after_gemini_failure(monkeypatch):
    monkeypatch.setenv("ECHO_GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("ECHO_FALLBACK_API_KEY", "test-secondary-key")
    from app import multimodal

    class FakeFiles:
        def upload(self, file):
            raise RuntimeError("503 Service Unavailable")

    class FakeClient:
        files = FakeFiles()

    class FakeGenai:
        @staticmethod
        def Client(api_key):
            return FakeClient()

    monkeypatch.setattr(multimodal, "time", multimodal.time)
    monkeypatch.setattr(multimodal, "_analyse_with_fallback", lambda *args: {
        "status": "completed",
        "provider": "openai_compatible_fallback",
        "semantic_understanding_complete": True,
        "scene_analysis": [],
    })
    # The Google SDK is optional in CI; inject a minimal SDK surface.
    import sys
    import types
    google = types.ModuleType("google")
    genai_module = types.ModuleType("google.genai")
    genai_module.Client = FakeGenai.Client
    types_module = types.ModuleType("google.genai.types")
    types_module.GenerateContentConfig = lambda **kwargs: kwargs
    genai_module.types = types_module
    google.genai = genai_module
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai_module)
    monkeypatch.setitem(sys.modules, "google.genai.types", types_module)
    result = multimodal.analyse_video_semantics(Path("reference.mp4"), [], [], {})
    assert result["provider"] == "openai_compatible_fallback"
    assert result["semantic_understanding_complete"] is True
    assert "503" in result["primary_provider_error"]
