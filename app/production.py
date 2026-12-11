from __future__ import annotations

from typing import Any


def build_production_package(
    title: str,
    semantic: dict[str, Any],
    escalation: dict[str, Any],
    research: dict[str, Any],
    target_duration: int = 60,
) -> dict[str, Any]:
    """Convert analyzed reference and public research leads into a gated edit plan."""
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
            "required_before_render": ["Complete Gemini full-video semantic analysis and human-review scene timestamps."],
            "publishable": False,
        }

    # Build beats from Gemini's actual source escalation count, not a fixed six-part template.
    usable_stages = [s for s in stages if isinstance(s, dict)]
    if not usable_stages:
        usable_stages = [{"stage_number": 1, "start_seconds": 0, "end_seconds": duration, "what_changes": "Source progression requires review"}]
    source_duration = max(
        float(s.get("end_seconds") or 0) for s in scenes
    ) or 1.0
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
            "adaptation_visual": "Show a real candidate store/product page or permission-cleared screen recording; use a distinct close-up, scroll, tap or comparison shot.",
            "store_candidates": candidates[:3],
            "voiceover": None, "caption": None, "asset_path": None,
            "status": "awaiting_verified_store_evidence_and_media",
        })
    required = [
        "Human-review Gemini scene descriptions, escalation order and low-confidence observations.",
        "Select a genuinely relevant store from discovered candidates.",
        "Capture permission-cleared, timestamped public product and checkout UI evidence.",
        "Verify every displayed price, specification, delivery statement and checkout claim from the live page.",
        "Supply original or licensed narration, music and sound effects.",
        "Supply original footage or authorized screen recordings for every EDL segment.",
        "Run final render, caption/audio sync, visual continuity, loudness and full-playback checks.",
    ]
    return {
        "status": "edit_decision_list_ready_assets_and_claims_pending",
        "title": title,
        "target_duration_seconds": duration,
        "reference_scene_count": len(scenes),
        "source_escalation_stage_count": len(usable_stages),
        "edit_decision_list": edl,
        "pacing": {
            "basis": "Gemini-detected source escalation stage count and order",
            "target_cut_interval_seconds": [1.5, 2.0],
            "rule": "Use 1.5–2.0 second visual changes only where the action remains legible; hold longer for important demonstrations. Do not force cuts over the source's actual beat structure.",
        },
        "creative_rules": [
            "Transfer broad pacing and escalation mechanics, not MrBeast's identity, signature phrasing, exact shots or music.",
            "No fake customer reactions, reviews, prices, revenue, traffic, conversion or website-build costs.",
            "Every claim needs a source URL and capture timestamp or is removed.",
            "No still-image slideshow: each segment must have purposeful motion or a distinct real demonstration.",
        ],
        "required_before_render": required,
        "publishable": False,
    }
