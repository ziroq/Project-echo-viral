from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any


def _local_evidence_analysis(video_path: Path, transcript: dict[str, Any]) -> dict[str, Any]:
    """Technical-only fallback. It never claims to understand the video's visuals."""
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
    timestamps = [round(float(m.group(1)), 3) for m in re.finditer(r"pts_time:([0-9.]+)", scene_result.stderr)]
    segments = transcript.get("segments", []) if isinstance(transcript, dict) else []
    transcript_text = " ".join(str(x.get("text", "")).strip() for x in segments if isinstance(x, dict))[:30000]
    stream = next((s for s in media.get("streams", []) if s.get("codec_type") == "video"), {})
    points = [0.0] + timestamps[:500] + [round(duration, 3)]
    scenes = [{"scene_number": i + 1, "start_seconds": points[i], "end_seconds": points[i + 1],
               "visual_description": "Not analyzed by a vision model.",
               "evidence": "FFmpeg scene-change boundary only; not semantic understanding."}
              for i in range(min(len(points) - 1, 500))]
    return {
        "status": "degraded_local_evidence", "provider": "local_ffmpeg_and_transcript",
        "model": None, "semantic_understanding_complete": False, "local_evidence_available": True,
        "visual_coverage": "scene_change_timestamps_only",
        "provenance": "Offline media metadata, FFmpeg scene-change timestamps and optional speech transcript.",
        "video_summary": "Technical scene boundaries extracted; visual meaning was not analyzed.",
        "video_format": "unknown", "format_confidence": "low",
        "content_structure": {"transcript_excerpt": transcript_text, "rules_or_method": [],
                              "value_delivered": [], "resolution": "Not determined."},
        "scene_analysis": scenes,
        "escalation_analysis": {"status": "not_semantically_analyzed", "stages": []},
        "editing_language": {"retention_mechanics": [], "pattern_interrupts": [],
                             "low_energy_intervals": [], "uncertainties": ["No semantic vision analysis."]},
        "media_facts": {"duration_seconds": duration, "width": stream.get("width"),
                        "height": stream.get("height"), "scene_change_count": len(timestamps),
                        "transcript_segment_count": len(segments)},
        "message": "Vision analysis unavailable; human review is required.",
    }


def _extract_timestamped_frames(video_path: Path, duration: float, folder: Path, max_frames: int = 36) -> list[tuple[float, Path]]:
    """Extract a bounded, evenly distributed visual sample without uploading the whole video."""
    count = max(12, min(max_frames, int(duration // 12) + 1))
    interval = duration / count
    frames: list[tuple[float, Path]] = []
    for index in range(count):
        timestamp = min(max(0.0, index * interval + interval * 0.35), max(0.0, duration - 0.15))
        target = folder / f"frame_{index:03d}.jpg"
        result = subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{timestamp:.3f}",
             "-i", str(video_path), "-frames:v", "1", "-vf", "scale='min(768,iw)':-2",
             "-q:v", "5", str(target)],
            capture_output=True, text=True, timeout=45,
        )
        if result.returncode == 0 and target.exists() and target.stat().st_size > 1000:
            frames.append((timestamp, target))
    if len(frames) < 8:
        raise RuntimeError(f"Only {len(frames)} usable reference frames could be extracted.")
    return frames


def _normalise_escalation_analysis(value: Any) -> dict[str, Any]:
    """Accept Gemini's object shape and common list-only variants."""
    if isinstance(value, dict):
        stages = value.get("stages", [])
        if isinstance(stages, dict):
            stages = [stages]
        if not isinstance(stages, list):
            stages = []
        return {**value, "stages": [item for item in stages if isinstance(item, dict)]}
    if isinstance(value, list):
        return {"status": "normalised_from_list", "stages": [item for item in value if isinstance(item, dict)]}
    return {"status": "missing_or_invalid", "stages": []}


def analyse_video_semantics(
    video_path: Path,
    scenes: list[dict[str, Any]],
    frames: list[dict[str, Any]],
    transcript: dict[str, Any],
) -> dict[str, Any]:
    """Analyze timestamped visual samples plus transcript with Gemini; retain honest fallback diagnostics."""
    api_key = os.getenv("ECHO_GEMINI_API_KEY", "").strip()
    if not api_key:
        try:
            result = _local_evidence_analysis(video_path, transcript)
            result["primary_provider_error"] = "ECHO_GEMINI_API_KEY is not configured."
            return result
        except Exception as exc:
            return {"status": "failed", "provider": "local_ffmpeg", "semantic_understanding_complete": False,
                    "local_evidence_available": False, "message": f"Local evidence extraction failed: {type(exc).__name__}: {str(exc)[:700]}"}

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        result = _local_evidence_analysis(video_path, transcript)
        result["primary_provider_error"] = f"google-genai import failed: {exc}"
        return result

    model = os.getenv("ECHO_GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    try:
        client = genai.Client(api_key=api_key)
        media = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video_path)],
            capture_output=True, text=True, timeout=45, check=True,
        )
        duration = float(json.loads(media.stdout).get("format", {}).get("duration") or 0)
        if duration <= 0:
            raise ValueError("Reference duration is invalid.")
        with tempfile.TemporaryDirectory(prefix="echo-reference-frames-") as temp:
            sampled = _extract_timestamped_frames(video_path, duration, Path(temp))
            transcript_text = json.dumps(transcript, ensure_ascii=False)[:42000]
            prompt = f"""You are the reference-video analyst for a professional original-video production.
Analyze the ENTIRE reference using the supplied timestamped visual frames in chronological order and the transcript.
The frames are evenly distributed samples, not continuous footage. Do not claim to observe details between samples.
Return valid JSON only, with keys: video_summary, video_format, format_confidence, content_structure,
scene_analysis, escalation_analysis, editing_language, audio_design, dialogue_analysis,
caption_analysis, humor_analysis, retention_analysis, uncertainties.
Create at least 8 meaningful scene/beat entries spanning the full {duration:.1f}-second runtime.
Each scene entry must include scene_number, start_seconds, end_seconds, visual_description,
people_roles_and_actions, dialogue_summary, on_screen_text, camera_framing_and_movement,
cut_or_transition, sound_effects, music_state, pause_or_silence, humor_type,
emotional_energy, story_function, retention_function, confidence.
Create at least 3 ordered escalation stages grounded in the evidence, each with start_seconds,
end_seconds, what_changes, why_stakes_or_scale_rise, visual_evidence_scene_numbers,
dialogue_function, reveal_or_payoff, relative_pacing. If the reference does not support
three genuine escalation stages, state that honestly and describe the observed structure.
Describe editing rhythm, captions, punch-ins, pattern interrupts, music/SFX shifts, pauses,
host/co-host roles, jokes/callbacks, hook, open loops, resets and payoff.
Do not copy distinctive dialogue or suggest copying creator identity, exact shots, signature graphics or music.
Separate direct observation from inference. Mark uncertainty. Never invent metrics or facts.
Transcript (speech may be imperfectly transcribed):
{transcript_text}
"""
            content: list[Any] = [prompt]
            for timestamp, frame_path in sampled:
                content.append(f"FRAME TIMESTAMP: {timestamp:.2f} seconds")
                content.append(types.Part.from_bytes(data=frame_path.read_bytes(), mime_type="image/jpeg"))

            response = None
            last_error: Exception | None = None
            for delay in (0, 8, 20, 40):
                if delay:
                    time.sleep(delay)
                try:
                    response = client.models.generate_content(
                        model=model,
                        contents=content,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            temperature=0.1,
                            max_output_tokens=8192,
                        ),
                    )
                    break
                except Exception as exc:
                    last_error = exc
                    message = str(exc).lower()
                    retryable = any(token in message for token in (
                        "429", "500", "502", "503", "504", "unavailable",
                        "resource_exhausted", "high demand", "deadline", "timeout",
                    ))
                    if not retryable:
                        raise
            if response is None:
                raise RuntimeError(f"Gemini image+transcript analysis retries exhausted: {last_error}")
            raw = (response.text or "").strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
            data = json.loads(raw)
            if not isinstance(data, dict) or not isinstance(data.get("scene_analysis"), list):
                raise ValueError("Gemini returned invalid semantic JSON.")
            scene_items = data["scene_analysis"]
            escalation = _normalise_escalation_analysis(data.get("escalation_analysis"))
            data["escalation_analysis"] = escalation
            stages = escalation["stages"]
            if len(scene_items) < 8:
                raise ValueError(f"Gemini returned only {len(scene_items)} semantic scenes; at least 8 are required.")
            if len(stages) < 3:
                raise ValueError(f"Gemini returned only {len(stages)} escalation stages; at least 3 are required.")
            data.update({
                "status": "completed", "provider": "google_gemini_timestamped_frames",
                "model": model, "semantic_understanding_complete": True,
                "sampled_frame_count": len(sampled), "reference_duration_seconds": duration,
                "provenance": "Gemini analyzed timestamped visual samples and transcript; unsampled moments remain inferred.",
            })
            return data
    except Exception as exc:
        try:
            result = _local_evidence_analysis(video_path, transcript)
            result["primary_provider_error"] = f"{type(exc).__name__}: {str(exc)[:1200]}"
            return result
        except Exception as local_exc:
            return {
                "status": "failed", "provider": "all_providers_failed",
                "semantic_understanding_complete": False, "local_evidence_available": False,
                "message": f"Gemini failed ({type(exc).__name__}: {str(exc)[:700]}); local extraction failed ({str(local_exc)[:500]}).",
            }
