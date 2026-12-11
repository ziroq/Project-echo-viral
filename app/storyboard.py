from __future__ import annotations

from typing import Any


def build_adaptation_storyboard(
    new_title: str,
    reference_timeline: list[dict[str, Any]],
    target_duration_seconds: int = 30,
) -> dict[str, Any]:
    """Create an editable production plan from reference timing, without inventing product facts."""
    duration = max(15, min(int(target_duration_seconds), 180))
    if not new_title.strip():
        raise ValueError("A new video title is required.")

    # These are creative functions, not claims that the reference contains these exact beats.
    beats = [
        ("Hook", 0.00, 0.10, "Open a curiosity gap; show the product or problem immediately."),
        ("Context", 0.10, 0.22, "State the product category and what the viewer will learn."),
        ("Demonstration", 0.22, 0.62, "Show real product use, close-ups and verifiable details."),
        ("Proof", 0.62, 0.84, "Use only authentic demonstrations, sourced facts or clearly labelled opinions."),
        ("Payoff and CTA", 0.84, 1.00, "Resolve the opening question and give one clear next step."),
    ]
    shots = []
    for index, (name, start_ratio, end_ratio, direction) in enumerate(beats, start=1):
        start = round(duration * start_ratio, 2)
        end = round(duration * end_ratio, 2)
        shots.append({
            "shot": index,
            "beat": name,
            "start_seconds": start,
            "end_seconds": end,
            "duration_seconds": round(end - start, 2),
            "creative_direction": direction,
            "visuals_required": [],
            "voiceover": None,
            "on_screen_text": None,
            "audio_direction": "Add licensed/original music and sound effects only after picture edit.",
            "evidence_requirements": [
                "Attach the real product/store URL or mark this shot as a creative proposal.",
                "Verify every price, specification and product claim before publishing.",
                "Do not stage or script a reaction and present it as genuine.",
            ],
            "status": "awaiting_product_and_evidence_inputs",
        })

    reference_patterns = []
    for scene in reference_timeline:
        reference_patterns.append({
            "reference_scene": scene.get("scene_index"),
            "start_seconds": scene.get("start_seconds"),
            "end_seconds": scene.get("end_seconds"),
            "duration_seconds": scene.get("duration_seconds"),
            "available_dialogue": scene.get("dialogue", []),
            "available_frame_samples": scene.get("sampled_frames", []),
            "visual_interpretation": "not_assessed",
            "transfer_decision": "human_review_required",
        })

    return {
        "title": new_title.strip(),
        "target_duration_seconds": duration,
        "status": "production_blueprint_draft",
        "story_structure": shots,
        "reference_pattern_index": reference_patterns,
        "production_inputs_needed": [
            "Product name and official product URL",
            "Permission-cleared product footage or images",
            "Verified product specifications and current price, if mentioned",
            "Brand assets and approved wording",
            "Authentic customer footage only when consent and provenance are documented",
            "Preferred platform and aspect ratio",
        ],
        "quality_gates": [
            "Opening visual communicates the premise without relying on audio.",
            "Product appears before the demonstration section ends.",
            "Every factual claim has a source URL or is removed.",
            "No fabricated prices, metrics, reviews, testimonials or reactions.",
            "Captions are checked against the final audio.",
            "Music and footage rights are documented.",
            "Final export is watched from beginning to end with sound on and off.",
        ],
        "provenance_policy": {
            "observed": "Directly visible or audible in source media.",
            "transcribed": "Machine-generated speech text; must be checked.",
            "inferred": "Interpretation, never present as a verified fact.",
            "proposed": "New creative direction for the e-commerce video.",
            "unverified": "Must not be published as fact.",
        },
    }
