from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


def analyse_video_semantics(
    video_path: Path,
    scenes: list[dict[str, Any]],
    frames: list[dict[str, Any]],
    transcript: dict[str, Any],
) -> dict[str, Any]:
    """Use Gemini video understanding when configured; never fabricate a fallback."""
    api_key = os.getenv("ECHO_GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "status": "disabled",
            "provider": None,
            "message": "Set ECHO_GEMINI_API_KEY on the server to enable full-video visual and audio understanding.",
            "semantic_understanding_complete": False,
        }

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        return {
            "status": "dependency_missing",
            "provider": "google_gemini",
            "message": "Install requirements-multimodal.txt to enable Gemini analysis.",
            "semantic_understanding_complete": False,
        }

    model = os.getenv("ECHO_GEMINI_MODEL", "gemini-2.5-flash")
    client = None
    uploaded = None
    try:
        client = genai.Client(api_key=api_key)
        uploaded = client.files.upload(file=str(video_path))
        deadline = time.monotonic() + 300
        while True:
            raw_state = getattr(uploaded, "state", None)
            state = getattr(raw_state, "name", str(raw_state or "")).upper()
            if state == "ACTIVE":
                break
            if state == "FAILED":
                raise RuntimeError("Gemini reported that video processing failed.")
            if time.monotonic() >= deadline:
                raise TimeoutError("Gemini video processing exceeded five minutes.")
            time.sleep(3)
            uploaded = client.files.get(name=uploaded.name)

        prompt = f"""
You are a meticulous video editor and documentary-style scene analyst.
Analyze the ENTIRE uploaded reference video, not just its title or sampled frames.
Return only valid JSON. Do not copy dialogue or distinctive creative expression.
Report only what is visibly/audibly supported. Separate observation from inference.
Use seconds from the beginning of the video. Never invent missing details.

Required JSON shape:
{{
 "video_summary": "brief factual summary",
 "scene_analysis": [
  {{
   "scene_number": 1, "start_seconds": 0.0, "end_seconds": 2.0,
   "visible_subjects": [], "visible_actions": [],
   "shot_type_and_camera": "observed camera framing/movement or unknown",
   "location_or_setting": "observed or unknown",
   "on_screen_text": [], "dialogue_summary": "paraphrase only",
   "audio_events": [], "music_character": "audible description or unknown",
   "editing_transition": "cut/transition/uncertain",
   "story_function": "observed narrative role",
   "stakes_level": "relative descriptive label, not a fabricated amount",
   "evidence_confidence": "high/medium/low"
  }}
 ],
 "escalation_analysis": {{
  "status": "completed",
  "stages": [
   {{
    "stage_number": 1, "start_seconds": 0.0, "end_seconds": 5.0,
    "what_changes": "specific observed change",
    "why_it_escalates": "evidence-based explanation",
    "visual_evidence_scene_numbers": [],
    "relative_stakes": "relative description",
    "pacing_and_editing": "observed pacing"
   }}
  ]
 }},
 "editing_language": {{
  "average_pacing_observation": "describe",
  "recurring_shot_patterns": [], "caption_style": "observed or unknown",
  "sound_design_patterns": [], "humor_or_reaction_beats": [],
  "dead_air_or_low_energy_intervals": [],
  "opening_hook_mechanism": "describe",
  "ending_payoff_mechanism": "describe"
 }},
 "uncertainties": []
}}

Important: create as many scene entries and escalation stages as the actual video requires.
Do not force six stages. Do not infer vehicle tiers or prices from the title alone.
Every scene and escalation claim must cite scene numbers and timestamps.
Use the source title only as context, never as evidence.

Detected scene boundaries from FFmpeg (candidate cuts, not semantic truth):
{json.dumps(scenes, ensure_ascii=False)}

Transcript, if available (machine generated; may contain errors):
{json.dumps(transcript, ensure_ascii=False)[:30000]}

Sampled frame timestamps:
{json.dumps([f.get("timestamp_seconds") for f in frames], ensure_ascii=False)}
"""
        response = client.models.generate_content(
            model=model,
            contents=[uploaded, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        raw = (response.text or "").strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("scene_analysis"), list):
            raise ValueError("Gemini response did not contain the required scene_analysis array.")
        data["status"] = "completed"
        data["provider"] = "google_gemini"
        data["model"] = model
        data["semantic_understanding_complete"] = True
        data["provenance"] = "Cloud model interpretation of the uploaded video; review low-confidence observations before production."
        return data
    except Exception as exc:
        return {
            "status": "failed",
            "provider": "google_gemini",
            "model": model,
            "message": str(exc)[:1200],
            "semantic_understanding_complete": False,
        }
    finally:
        if uploaded is not None and client is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass
