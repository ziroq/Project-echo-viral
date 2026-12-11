from pathlib import Path

from app.transcription import transcribe_audio


def test_transcription_disabled_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("ECHO_TRANSCRIPTION", raising=False)
    result = transcribe_audio(tmp_path / "missing.wav")
    assert result["status"] == "disabled"
    assert result["segments"] == []


def test_transcription_rejects_unknown_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHO_TRANSCRIPTION", "magic")
    result = transcribe_audio(tmp_path / "missing.wav")
    assert result["status"] == "configuration_error"


def test_local_transcription_requires_audio_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHO_TRANSCRIPTION", "local")
    result = transcribe_audio(tmp_path / "missing.wav")
    assert result["status"] == "no_audio_file"
