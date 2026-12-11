from __future__ import annotations

from typing import Any

from app.retention import build_retention_script
from app.sound_design import build_sound_design_plan
from app.universal_story import build_universal_story_plan


def build_production_package(
    title: str,
    semantic: dict[str, Any],
    escalation: dict[str, Any],
    research: dict[str, Any],
    target_duration: int = 60,
    verified_evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a source-paced EDL plus a retention-first original narration plan."""
    duration = max(20, min(int(target_duration), 180))
    scenes = semantic.get("scene_analysis", []) if semantic.get("semantic_understanding_complete") else []
    stages = semantic.get("escalation_analysis", {}).get("stages", []) if scenes else []
    candidates = research.get("candidates", [])
    if not scenes or not stages:
        return {
            "status": "blocked_reference_semantics",
            "title": title,
            "target_duration_seconds": duration,
            "edit_decision_list": [],
            "retention_script": build_retention_script(title, semantic, []),
            "universal_story_plan": build_universal_story_plan(semantic, []),
            "required_before_render": ["Complete Gemini full-video semantic analysis and human-review scene timestamps."],
            "publishable": False,
        }

    usable_stages = [s for s in stages if isinstance(s, dict)]
    if not usable_stages:
        usable_stages = [{"stage_number": 1, "start_seconds": 0, "end_seconds": duration,
                          "what_changes": "Source progression requires review"}]
    edl = []
    for i, stage in enumerate(usable_stages):
        src_start = max(0.0, float(stage.get("start_seconds") or 0))
        src_end = max(src_start, float(stage.get("end_seconds") or src_start))
        start = round(duration * i / len(usable_stages), 3)
        end = round(duration * (i + 1) / len(usable_stages), 3)
        edl.append({
            "segment": i + 1, "timeline_start": start, "timeline_end": end,
            "duration_seconds": round(end - start, 3),
            "reference_start": src_start, "reference_end": src_end,
            "reference_change": stage.get("what_changes"),
            "reference_escalation_reason": stage.get("why_it_escalates"),
            "reference_evidence_scene_numbers": stage.get("visual_evidence_scene_numbers", []),
            "adaptation_visual": "Choose a real, relevant visual demonstration for this video format; for the first checkout comparison, use genuine store pages and permission-cleared screen recordings. Never substitute a mock website for a real-world claim.",
            "store_candidates": candidates[:3],
            "voiceover": None, "caption": None, "asset_path": None,
            "status": "awaiting_verified_store_evidence_and_media",
        })
    retention = build_retention_script(title, semantic, usable_stages, verified_evidence)
    universal_story = build_universal_story_plan(semantic, usable_stages)
    sound_design = build_sound_design_plan(retention.get("beats", []), duration)
    required = [
        "Human-review Gemini scene descriptions, escalation order and low-confidence observations.",
        "Select genuinely relevant stores from discovered candidates; search snippets are leads, not proof.",
        "Record both checkout journeys against identical predeclared checkpoints.",
        "Capture permission-cleared, timestamped public UI evidence; redact personal data and stop before submitting payment or personal details.",
        "Verify every displayed price, specification, delivery statement and checkout claim from the live page.",
        "Record original narration and use licensed/original music and sound effects.",
        "Supply original footage or authorized screen recordings for every EDL segment.",
        "Burn timed captions, then check caption/audio sync, visual continuity, loudness and full playback.",
    ]
    return {
        "status": "retention_script_and_edit_decision_list_ready_evidence_and_assets_pending",
        "title": title,
        "target_duration_seconds": duration,
        "reference_scene_count": len(scenes),
        "source_escalation_stage_count": len(usable_stages),
        "edit_decision_list": edl,
        "retention_script": retention,
        "universal_story_plan": universal_story,
        "detected_video_format": universal_story.get("format", {}),
        "sound_design": sound_design,
        "pacing": {
            "basis": "Gemini-detected source escalation stage count and order",
            "target_cut_interval_seconds": [1.5, 2.0],
            "rule": "Use 1.5–2.0 second visual changes where legible; hold longer for demonstrations. Preserve actual source beat order.",
        },
        "creative_rules": [
            "Transfer broad pacing and escalation mechanics, not MrBeast's identity, signature phrasing, exact shots or music.",
            "Narration is proposed original copy, never a fabricated quote or testimonial.",
            "No fake customer reactions, reviews, prices, revenue, traffic, conversion or website-build costs.",
            "Every factual claim needs a source URL and capture timestamp or is removed.",
            "No still-image slideshow: each segment must have purposeful motion or a distinct real demonstration.",
        ],
        "required_before_render": required,
        "publishable": False,
    }
