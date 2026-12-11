from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any


def _local_evidence_analysis(video_path: Path, transcript: dict[str, Any]) -> dict[str, Any]:
    """Zero-API fallback: extract objective media facts; never pretend to understand visuals."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
         "-of", "json", str(video_path)],
        capture_output=True, text=True, timeout=45, check=True,
    )
    media = json.loads(probe.stdout)
    duration = float(media.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise ValueError("Could not determine reference video duration.")
    scene_result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video_path), "-vf",
         "select='gt(scene,0.35)',showinfo", "-an", "-f", "null", "-"],
        capture_output=True, text=True, timeout=600,
    )
    timestamps = []
    for match in re.finditer(r"pts_time:([0-9.]+)", scene_result.stderr):
        value = float(match.group(1))
        if 0 <= value <= duration:
            timestamps.append(round(value, 3))
    segments = transcript.get("segments", []) if isinstance(transcript, dict) else []
    transcript_text = " ".join(
        str(item.get("text", "")).strip() for item in segments if isinstance(item, dict)
    )[:30000]
    video_stream = next((s for s in media.get("streams", []) if s.get("codec_type") == "video"), {})
    scene_points = [0.0] + timestamps[:500] + [round(duration, 3)]
    scene_analysis = [
        {"scene_number": i + 1, "start_seconds": scene_points[i],
         "end_seconds": scene_points[i + 1], "visual_description": "Not analyzed by a vision model.",
         "evidence": "FFmpeg scene-change boundary only; this is not semantic scene understanding."}
        for i in range(min(len(scene_points) - 1, 500))
    ]
    return {
        "status": "degraded_local_evidence",
        "provider": "local_ffmpeg_and_transcript",
        "model": None,
        "semantic_understanding_complete": False,
        "local_evidence_available": True,
        "visual_coverage": "scene_change_timestamps_only",
        "provenance": "Offline media metadata, FFmpeg scene-change timestamps and optional local speech transcript. No cloud API used; visual meaning is not inferred.",
        "video_summary": "Local fallback extracted technical scene boundaries; semantic content requires human or vision-model review.",
        "video_format": "unknown",
        "format_confidence": "low",
        "content_structure": {"transcript_excerpt": transcript_text, "rules_or_method": [],
            "value_delivered": [], "resolution": "Not determined by local technical analysis."},
        "scene_analysis": scene_analysis,
        "escalation_analysis": {"status": "not_semantically_analyzed", "stages": []},
        "editing_language": {"retention_mechanics": [], "pattern_interrupts": [],
            "low_energy_intervals": [], "uncertainties": ["Local fallback cannot identify visual meaning, humor, stakes or narrative payoffs."]},
        "media_facts": {"duration_seconds": duration, "width": video_stream.get("width"),
            "height": video_stream.get("height"), "scene_change_count": len(timestamps),
            "transcript_segment_count": len(segments)},
        "message": "Cloud vision unavailable. Pipeline may continue in explicitly degraded mode; human review is mandatory.",
    }


def analyse_video_semantics(
    video_path: Path,
    scenes: list[dict[str, Any]],
    frames: list[dict[str, Any]],
    transcript: dict[str, Any],
) -> dict[str, Any]:
    """Try Gemini; if unavailable, return honest zero-cost local evidence rather than abort."""
    api_key = os.getenv("ECHO_GEMINI_API_KEY", "").strip()
    if not api_key:
        try:
            return _local_evidence_analysis(video_path, transcript)
        except Exception as exc:
            return {"status": "failed", "provider": "local_ffmpeg",
                    "semantic_understanding_complete": False, "local_evidence_available": False,
                    "message": f"Local evidence extraction failed: {type(exc).__name__}: {str(exc)[:700]}"}
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        try:
            return _local_evidence_analysis(video_path, transcript)
        except Exception as exc:
            return {"status": "failed", "provider": "local_ffmpeg",
                    "semantic_understanding_complete": False, "local_evidence_available": False,
                    "message": f"Gemini SDK unavailable; local extraction failed: {str(exc)[:700]}"}

    model = os.getenv("ECHO_GEMINI_MODEL", "gemini-2.5-flash")
    client = None
    uploaded = None
    try:
        client = genai.Client(api_key=api_key)
        uploaded = client.files.upload(file=str(video_path))
        import time
        deadline = time.monotonic() + 300
        while True:
            state_obj = getattr(uploaded, "state", None)
            state = getattr(state_obj, "name", str(state_obj or "")).upper()
            if state == "ACTIVE":
                break
            if state == "FAILED":
                raise RuntimeError("Gemini video processing failed.")
            if time.monotonic() >= deadline:
                raise TimeoutError("Gemini processing exceeded five minutes.")
            time.sleep(3)
            uploaded = client.files.get(name=uploaded.name)
        prompt = """Analyze the entire uploaded reference video. Return JSON only.
Do not copy dialogue or distinctive creative expression. Report only supported observations.
Return a deep, timestamped production breakdown, not a generic summary.
Required JSON keys: video_summary, video_format, format_confidence, content_structure,
scene_analysis, escalation_analysis, editing_language, audio_design, dialogue_analysis,
caption_analysis, humor_analysis, retention_analysis, uncertainties.
Scene analysis: identify every meaningful scene/beat across the FULL video, with scene_number,
start_seconds, end_seconds, visual_description, people_roles_and_actions, dialogue_summary,
on_screen_text (quote only short visible text), camera_framing_and_movement, cut_or_transition,
sound_effects, music_state, pause_or_silence, humor_type, emotional_energy, story_function,
retention_function, confidence. Do not omit scenes merely to shorten output.
Escalation analysis: identify the actual ordered stages, start/end timestamps, what changes,
why stakes/scale/complexity rise, visual evidence scene numbers, dialogue function, reveal/payoff,
and relative pacing. Never infer escalation from the title alone.
Dialogue analysis: distinguish host, co-host, participant and narration roles; summarize conversational
exchanges, question/answer patterns, jokes, callbacks and audience address. Do not copy distinctive lines.
Editing language: cut rhythm, average hold patterns, punch-ins, split screens, captions, graphic overlays,
pattern interrupts and deliberate pauses, with timestamps and function.
Audio design: music changes, impacts, whooshes, ticks, comic stings, risers, silence and speech mix,
all with timestamps where observable.
Caption analysis: caption style, timing, emphasis/highlight treatment and purpose.
Humor analysis: identify visual and conversational humour beats and their function.
Retention analysis: hook, open loops, stakes, escalation, resets, payoff and audience value.
Use timestamps. Paraphrase dialogue. Separate direct observation from inference and mark confidence.
Transcript: """ + json.dumps(transcript, ensure_ascii=False)[:30000]
        response = None
        last_error = None
        for delay in (8, 16, 32, 48, 60, 60):
            try:
                response = client.models.generate_content(
                    model=model, contents=[uploaded, prompt],
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1))
                break
            except Exception as exc:
                last_error = exc
                message = str(exc).lower()
                retryable = any(x in message for x in ("429", "500", "502", "503", "504", "unavailable", "resource_exhausted", "high demand"))
                if not retryable:
                    raise
                time.sleep(delay)
        if response is None:
            raise RuntimeError(f"Gemini retries exhausted: {last_error}")
        raw = (response.text or "").strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("scene_analysis"), list):
            raise ValueError("Gemini returned invalid scene analysis.")
        data.update({"status": "completed", "provider": "google_gemini", "model": model,
                     "semantic_understanding_complete": True,
                     "provenance": "Gemini analysis of uploaded video; verify low-confidence observations."})
        return data
    except Exception as exc:
        try:
            result = _local_evidence_analysis(video_path, transcript)
            result["primary_provider_error"] = f"{type(exc).__name__}: {str(exc)[:700]}"
            return result
        except Exception as local_exc:
            return {"status": "failed", "provider": "all_providers_failed",
                    "semantic_understanding_complete": False, "local_evidence_available": False,
                    "message": f"Gemini failed ({str(exc)[:500]}); local fallback failed ({str(local_exc)[:500]})."}
    finally:
        if uploaded is not None and client is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass
