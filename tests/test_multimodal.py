from pathlib import Path

from app import multimodal


def test_no_api_key_uses_local_evidence_fallback(monkeypatch):
    monkeypatch.delenv("ECHO_GEMINI_API_KEY", raising=False)
    expected = {"status": "degraded_local_evidence", "local_evidence_available": True,
                "semantic_understanding_complete": False}
    monkeypatch.setattr(multimodal, "_local_evidence_analysis", lambda *args: expected)
    result = multimodal.analyse_video_semantics(Path("reference.mp4"), [], [], {})
    assert result is expected


def test_local_fallback_failure_is_reported_without_fabricating_success(monkeypatch):
    monkeypatch.delenv("ECHO_GEMINI_API_KEY", raising=False)
    def fail(*args):
        raise RuntimeError("ffmpeg unavailable")
    monkeypatch.setattr(multimodal, "_local_evidence_analysis", fail)
    result = multimodal.analyse_video_semantics(Path("reference.mp4"), [], [], {})
    assert result["status"] == "failed"
    assert result["local_evidence_available"] is False
    assert result["semantic_understanding_complete"] is False


def test_gemini_failure_falls_back_to_local_evidence(monkeypatch):
    monkeypatch.setenv("ECHO_GEMINI_API_KEY", "test-key")
    expected = {"status": "degraded_local_evidence", "local_evidence_available": True,
                "semantic_understanding_complete": False}
    monkeypatch.setattr(multimodal, "_local_evidence_analysis", lambda *args: expected)
    import sys
    import types

    class FakeFiles:
        def upload(self, file):
            raise RuntimeError("503 Service Unavailable")

    class FakeClient:
        files = FakeFiles()

    google = types.ModuleType("google")
    genai_module = types.ModuleType("google.genai")
    genai_module.Client = lambda api_key: FakeClient()
    types_module = types.ModuleType("google.genai.types")
    types_module.GenerateContentConfig = lambda **kwargs: kwargs
    genai_module.types = types_module
    google.genai = genai_module
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai_module)
    monkeypatch.setitem(sys.modules, "google.genai.types", types_module)

    result = multimodal.analyse_video_semantics(Path("reference.mp4"), [], [], {})
    assert result["status"] == "degraded_local_evidence"
    assert "503" in result["primary_provider_error"]
