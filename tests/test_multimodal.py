from pathlib import Path

from app.multimodal import analyse_video_semantics


def test_semantic_analysis_is_explicitly_disabled_without_api_key(monkeypatch):
    monkeypatch.delenv("ECHO_GEMINI_API_KEY", raising=False)
    result = analyse_video_semantics(Path("reference.mp4"), [], [], {})
    assert result["status"] == "disabled"
    assert result["semantic_understanding_complete"] is False
    assert "ECHO_GEMINI_API_KEY" in result["message"]
