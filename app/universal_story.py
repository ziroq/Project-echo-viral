from __future__ import annotations

from typing import Any


SUPPORTED_FORMATS = {
    "challenge", "documentary", "tutorial", "review", "comparison",
    "experiment", "story", "explainer", "interview", "product_demo",
    "investigation", "travel", "reaction", "unknown",
}


def classify_video_format(semantic: dict[str, Any], title: str = "") -> dict[str, Any]:
    """Use analyzed content to route many video genres; title alone is never proof."""
    declared = str(semantic.get("video_format") or "unknown").strip().lower()
    if declared not in SUPPORTED_FORMATS:
        declared = "unknown"
    summary = str(semantic.get("video_summary") or "").strip()
    structure = semantic.get("content_structure") if isinstance(semantic.get("content_structure"), dict) else {}
    return {
        "format": declared,
        "confidence": semantic.get("format_confidence", "unknown"),
        "summary": summary,
        "core_promise": structure.get("core_promise"),
        "objective": structure.get("objective"),
        "rules_or_method": structure.get("rules_or_method", []),
        "constraints": structure.get("constraints", []),
        "conflict_or_question": structure.get("conflict_or_question"),
        "value_delivered": structure.get("value_delivered", []),
        "resolution": structure.get("resolution"),
        "audience_value_moments": structure.get("audience_value_moments", []),
        "adaptation_rule": "Preserve the source's actual format and useful information; do not force a challenge or ecommerce structure onto unrelated material.",
    }


def build_universal_story_plan(semantic: dict[str, Any], stages: list[dict[str, Any]]) -> dict[str, Any]:
    """Create a format-neutral story spine from observed source evidence."""
    if not semantic.get("semantic_understanding_complete") or not stages:
        return {"status": "blocked_reference_semantics", "beats": [], "publishable": False}
    beats = []
    for index, stage in enumerate(stages, 1):
        beats.append({
            "sequence": index,
            "source_time_range": [stage.get("start_seconds"), stage.get("end_seconds")],
            "observed_change": stage.get("what_changes"),
            "observed_escalation": stage.get("why_it_escalates"),
            "source_scene_numbers": stage.get("visual_evidence_scene_numbers", []),
            "adaptation_instruction": "Recreate the narrative function with original footage, real demonstrations and verified facts relevant to this video's own subject.",
            "viewer_value_check": "This beat must teach, demonstrate, reveal or resolve something concrete; remove it if it only adds noise.",
        })
    return {
        "status": "story_spine_ready_for_human_review",
        "format": classify_video_format(semantic),
        "beats": beats,
        "rules": [
            "Do not force the same template onto every video genre.",
            "Every beat must deliver information, demonstration, progress or a meaningful reveal.",
            "Escalation must come from real new information, constraints, consequences or discoveries.",
            "Retain useful explanations and demonstrations even when they need a longer hold.",
        ],
        "publishable": False,
    }
