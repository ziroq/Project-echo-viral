from __future__ import annotations

import os
from pathlib import Path
from typing import Any

_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}


def transcribe_audio(
    audio_path: Path,
    model_size: str | None = None,
    device: str | None = None,
    compute_type: str | None = None,
) -> dict[str, Any]:
    """Transcribe audio locally with faster-whisper; never silently invent a transcript."""
    mode = os.getenv("ECHO_TRANSCRIPTION", "off").strip().lower()
    if mode in {"off", "disabled", "false", "0"}:
        return {
            "status": "disabled",
            "provider": None,
            "language": None,
            "segments": [],
            "message": "Transcription is disabled. Set ECHO_TRANSCRIPTION=local to enable local speech recognition.",
        }
    if mode != "local":
        return {
            "status": "configuration_error",
            "provider": None,
            "language": None,
            "segments": [],
            "message": "ECHO_TRANSCRIPTION must be 'off' or 'local'.",
        }
    if not audio_path.exists() or audio_path.stat().st_size == 0:
        return {
            "status": "no_audio_file",
            "provider": None,
            "language": None,
            "segments": [],
            "message": "No extracted audio file was available.",
        }

    model_name = model_size or os.getenv("ECHO_WHISPER_MODEL", "base")
    selected_device = device or os.getenv("ECHO_WHISPER_DEVICE", "cpu")
    selected_compute = compute_type or os.getenv("ECHO_WHISPER_COMPUTE_TYPE", "int8")
    cache_key = (model_name, selected_device, selected_compute)

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return {
            "status": "dependency_missing",
            "provider": "faster-whisper",
            "model": model_name,
            "language": None,
            "segments": [],
            "message": "Install requirements-transcription.txt, then restart the service.",
        }

    try:
        model = _MODEL_CACHE.get(cache_key)
        if model is None:
            model = WhisperModel(model_name, device=selected_device, compute_type=selected_compute)
            _MODEL_CACHE[cache_key] = model

        iterator, info = model.transcribe(
            str(audio_path),
            beam_size=5,
            word_timestamps=True,
            vad_filter=True,
        )
        segments: list[dict[str, Any]] = []
        for segment in iterator:
            words = []
            for word in (getattr(segment, "words", None) or []):
                words.append({
                    "start_seconds": round(float(word.start), 3) if word.start is not None else None,
                    "end_seconds": round(float(word.end), 3) if word.end is not None else None,
                    "text": str(word.word).strip(),
                    "probability": round(float(word.probability), 4) if word.probability is not None else None,
                })
            segments.append({
                "start_seconds": round(float(segment.start), 3),
                "end_seconds": round(float(segment.end), 3),
                "text": str(segment.text).strip(),
                "average_log_probability": round(float(segment.avg_logprob), 4),
                "no_speech_probability": round(float(segment.no_speech_prob), 4),
                "words": words,
            })

        return {
            "status": "completed",
            "provider": "faster-whisper",
            "model": model_name,
            "language": getattr(info, "language", None),
            "language_probability": (
                round(float(info.language_probability), 4)
                if getattr(info, "language_probability", None) is not None else None
            ),
            "duration_seconds": (
                round(float(info.duration), 3)
                if getattr(info, "duration", None) is not None else None
            ),
            "segments": segments,
            "message": "Machine-generated transcript. Review names, numbers, accents and uncertain words before relying on it.",
        }
    except Exception as exc:
        return {
            "status": "failed",
            "provider": "faster-whisper",
            "model": model_name,
            "language": None,
            "segments": [],
            "message": f"Local transcription failed: {type(exc).__name__}: {str(exc)[:500]}",
        }
