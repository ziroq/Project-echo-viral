from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any



def _analyse_with_fallback(video_path: Path, prompt: str) -> dict[str, Any]:
    """OpenAI-compatible secondary vision provider using sampled video frames."""
    import base64
    import subprocess
    import tempfile
    import httpx

    api_key = os.getenv("ECHO_FALLBACK_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "Gemini failed and no secondary provider is configured. "
            "Set ECHO_FALLBACK_API_KEY, ECHO_FALLBACK_BASE_URL and ECHO_FALLBACK_MODEL."
        )
    base_url = os.getenv(
        "ECHO_FALLBACK_BASE_URL", "https://api.openai.com/v1"
    ).rstrip("/")
    model = os.getenv("ECHO_FALLBACK_MODEL", "gpt-4.1-mini")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
        capture_output=True, text=True, timeout=30, check=True,
    )
    duration = max(1.0, float(probe.stdout.strip()))
    timestamps = sorted(set(
        min(duration - 0.1, max(0.0, duration * fraction))
        for fraction in (0.02, 0.12, 0.25, 0.40, 0.55, 0.70, 0.85, 0.97)
    ))
    content: list[dict[str, Any]] = [
        {"type": "text", "text": (
            prompt + "\n\nSECONDARY PROVIDER INSTRUCTIONS: Analyze these "
            "timestamped sampled frames together with the supplied transcript "
            "and scene-boundary metadata. State clearly that visual coverage "
            "is sampled, not continuous. Do not claim to have heard audio "
            "unless supported by the transcript. Return the requested JSON only."
        )}
    ]
    with tempfile.TemporaryDirectory(prefix="echo-fallback-") as temp:
        for index, stamp in enumerate(timestamps):
            frame = Path(temp) / f"frame_{index:02d}.jpg"
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                 "-ss", str(stamp), "-i", str(video_path), "-frames:v", "1",
                 "-vf", "scale=768:-2", "-q:v", "5", str(frame)],
                capture_output=True, timeout=45, check=True,
            )
            encoded = base64.b64encode(frame.read_bytes()).decode("ascii")
            content.append({"type": "text", "text": f"Frame timestamp: {stamp:.2f}s"})
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{encoded}", "detail": "low"},
            })
        request_body = {
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": content}],
        }
        last_error = None
        for attempt, delay in enumerate((5, 10, 20, 30), start=1):
            try:
                response = httpx.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=request_body,
                    timeout=httpx.Timeout(240.0, connect=20.0),
                )
                if response.status_code in (408, 429, 500, 502, 503, 504):
                    response.raise_for_status()
                response.raise_for_status()
                break
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                retryable = status is None or status in (408, 429, 500, 502, 503, 504)
                if not retryable or attempt == 4:
                    raise
                time.sleep(delay)
        else:
            raise RuntimeError(f"Secondary provider failed after retries: {last_error}")
        payload = response.json()
        raw = payload["choices"][0]["message"]["content"]
        if isinstance(raw, list):
            raw = "".join(part.get("text", "") for part in raw if isinstance(part, dict))
        data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("scene_analysis"), list):
        raise ValueError("Secondary provider returned invalid analysis JSON.")
    data.update({
        "status": "completed",
        "provider": "openai_compatible_fallback",
        "model": model,
        "semantic_understanding_complete": True,
        "visual_coverage": "sampled_frames",
        "provenance": "Secondary vision model analysis of timestamped sampled frames and supplied transcript; not continuous video analysis.",
    })
    return data


def analyse_video_semantics(
    video_path: Path,
    scenes: list[dict[str, Any]],
    frames: list[dict[str, Any]],
    transcript: dict[str, Any],
) -> dict[str, Any]:
    """Use Gemini video understanding when configured; never fabricate a fallback."""
    api_key = os.getenv("ECHO_GEMINI_API_KEY", "").strip()
    fallback_key = os.getenv("ECHO_FALLBACK_API_KEY", "").strip()

    if not api_key and not fallback_key:
        return {
            "status": "disabled",
            "provider": "none",
            "message": "Configure ECHO_GEMINI_API_KEY or ECHO_FALLBACK_API_KEY.",
            "semantic_understanding_complete": False,
        }

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        if not fallback_key:
            return {
                "status": "dependency_missing",
                "provider": "google_gemini",
                "message": "Install requirements-multimodal.txt or configure the secondary provider.",
                "semantic_understanding_complete": False,
            }
        genai = None
        types = None

    model = os.getenv("ECHO_GEMINI_MODEL", "gemini-3.5-flash-lite")
    fallback_prompt = (
        "Analyze this reference video for its format, structure, hook, escalation, "
        "retention devices, editing, audience value and payoff. Return JSON with "
        "video_summary, video_format, content_structure, scene_analysis (array), "
        "escalation_analysis, editing_language and uncertainties. Paraphrase "
        "dialogue; distinguish observations from inference; never invent facts. "
        "Transcript: " + json.dumps(transcript, ensure_ascii=False)[:30000] +
        " Scene metadata: " + json.dumps(scenes, ensure_ascii=False)[:12000]
    )
    client = None
    uploaded = None
    try:
        if not api_key:
            raise RuntimeError("Gemini key is not configured; using secondary provider.")
        if genai is None:
            raise RuntimeError("Gemini SDK is unavailable; using secondary provider.")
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

        prompt = """
You are a meticulous video editor and documentary-style scene analyst.
Analyze the ENTIRE uploaded reference video, not just its title or sampled frames.
Return only valid JSON. Do not copy dialogue or distinctive creative expression.
Report only what is visibly/audibly supported. Separate observation from inference.
Use seconds from the beginning of the video. Never invent missing details.

Required JSON shape:
{{
 "video_summary": "brief factual summary",
 "video_format": "challenge/documentary/tutorial/review/comparison/experiment/story/explainer/interview/product_demo/investigation/travel/reaction/unknown",
 "format_confidence": "high/medium/low",
 "content_structure": {
  "core_promise": "what the video offers viewers",
  "objective": "what the creator is trying to accomplish",
  "rules_or_method": [],
  "constraints": [],
  "conflict_or_question": "central tension or question",
  "value_delivered": [],
  "resolution": "what is resolved or left open",
  "audience_value_moments": []
 },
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
  "opening_hook_mechanism": "describe with exact timestamps and visual/audio evidence",
  "ending_payoff_mechanism": "describe with exact timestamps and visual/audio evidence",
  "retention_mechanics": [
   {{"start_seconds": 0.0, "end_seconds": 3.0, "device": "specific hook mechanism", "evidence_scene_numbers": [], "confidence": "high/medium/low"}}
  ],
  "curiosity_gaps_and_payoffs": [
   {{"question_created": "paraphrase", "created_at_seconds": 0.0, "payoff_at_seconds": 10.0, "payoff_description": "observed resolution or unresolved", "evidence_scene_numbers": []}}
  ],
  "stakes_ladder": [
   {{"stage_number": 1, "what_is_at_stake": "relative descriptive stakes", "what_changes": "observable escalation", "scene_numbers": [], "timestamp_range": [0.0, 5.0]}}
  ],
  "pattern_interrupts": [
   {{"timestamp_seconds": 0.0, "visual_or_audio_change": "observed", "story_purpose": "observed or uncertain", "scene_number": 1}}
  ],
  "quote_and_caption_analysis": {
   "short_spoken_hook_paraphrase": "paraphrase only; never reproduce dialogue",
   "recurring_caption_functions": [],
   "caption_density_and_timing": "observed or unknown"
  },
  "low_energy_intervals": [
   {{"start_seconds": 0.0, "end_seconds": 0.0, "reason": "observed or uncertain"}}
  ]
 }},
 "uncertainties": []
}}

Universal format analysis is mandatory:
- Classify the actual video format from its content, not its title.
- Extract the creator objective, rules/method, constraints, central question, useful information and resolution.
- Identify concrete audience-value moments: demonstrations, explanations, discoveries, comparisons or answers.
- Preserve the source genre. Do not force a challenge, product review or ecommerce template onto a tutorial, interview, documentary or unrelated format.
- Clearly separate observed facts, inference and unknowns.

Retention analysis is a core requirement, not an optional summary:
- Identify the actual opening hook, why it creates a question, and the exact evidence/timestamps.
- Track each curiosity gap: when it is introduced and when/how it is paid off. Mark unresolved gaps honestly.
- Build the complete stakes ladder in source order. Describe what concretely changes at each step; do not confuse louder editing with higher stakes.
- Identify every meaningful pattern interrupt (visual, sound, caption, reveal, reaction, location or camera change) and its story purpose.
- Measure observed pacing in timestamp ranges; distinguish fast cutting from meaningful story progression.
- Identify short spoken hook/caption functions, but paraphrase all dialogue. Do not copy exact quotes, catchphrases or signature wording.
- Note low-energy intervals and why they feel low-energy, grounded in the footage.
- Do not invent audience-retention percentages, viewer psychology, or guaranteed performance.
- For the adaptation, transfer the underlying mechanism with original wording and distinct visuals.
Important: create as many scene entries and escalation stages as the actual video requires.
Do not force six stages. Do not infer vehicle tiers or prices from the title alone.
Every scene and escalation claim must cite scene numbers and timestamps.
Use the source title only as context, never as evidence.

Detected scene boundaries from FFmpeg (candidate cuts, not semantic truth):
__SCENES_JSON__

Transcript, if available (machine generated; may contain errors):
__TRANSCRIPT_JSON__

Sampled frame timestamps:
__FRAME_TIMESTAMPS_JSON__
"""
        prompt = (
            prompt.replace("__SCENES_JSON__", json.dumps(scenes, ensure_ascii=False))
            .replace("__TRANSCRIPT_JSON__", json.dumps(transcript, ensure_ascii=False)[:30000])
            .replace("__FRAME_TIMESTAMPS_JSON__", json.dumps([f.get("timestamp_seconds") for f in frames], ensure_ascii=False))
        )
        # Gemini can return transient 429/5xx overload responses even when the
        # model name and API key are valid. Retry the same request with bounded
        # exponential backoff before failing the production job.
        generation_config = types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        )
        response = None
        retry_delays = (8, 16, 32, 48, 60, 60)
        last_error = None
        for attempt, delay in enumerate(retry_delays, start=1):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=[uploaded, prompt],
                    config=generation_config,
                )
                break
            except Exception as exc:
                last_error = exc
                error_text = str(exc).lower()
                transient = any(token in error_text for token in (
                    "503", "unavailable", "high demand", "429",
                    "resource_exhausted", "500", "502", "504",
                    "internal server error", "temporarily unavailable",
                ))
                if not transient or attempt == len(retry_delays):
                    raise
                print(
                    f"Gemini temporarily unavailable (attempt {attempt}/"
                    f"{len(retry_delays)}); retrying in {delay}s.",
                    flush=True,
                )
                time.sleep(delay)
        if response is None:
            raise RuntimeError(
                "Gemini generation failed after transient-error retries: "
                + str(last_error)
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
        gemini_error = f"{type(exc).__name__}: {str(exc)[:900]}"
        try:
            fallback = _analyse_with_fallback(
                video_path, prompt if "prompt" in locals() else fallback_prompt
            )
            fallback["primary_provider_error"] = gemini_error
            return fallback
        except Exception as fallback_exc:
            return {
                "status": "failed",
                "provider": "all_configured_providers_failed",
                "model": model,
                "message": (
                    "Gemini failed: " + gemini_error +
                    " | Secondary provider failed: " +
                    f"{type(fallback_exc).__name__}: {str(fallback_exc)[:900]}"
                ),
                "semantic_understanding_complete": False,
            }
    finally:
        if uploaded is not None and client is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass
