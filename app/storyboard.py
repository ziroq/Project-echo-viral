from __future__ import annotations

from typing import Any

BEATS = [
    ("Pattern interrupt", 0.00, 0.08, "Earn attention with a specific question, contrast or surprising demonstration.", "Open on the clearest verifiable product-in-use visual; no logo intro."),
    ("Problem and context", 0.08, 0.20, "Explain the real use case and why it matters.", "Show the relevant everyday situation and context."),
    ("Product reveal", 0.20, 0.34, "Make the product identity clear early.", "Show supplied product footage and one real detail or interaction."),
    ("Proof sequence", 0.34, 0.70, "Build belief through demonstrations, not unsupported adjectives.", "Use distinct demonstrations, close-ups or documented details."),
    ("Objection and answer", 0.70, 0.86, "Address one realistic purchase question honestly.", "Show sizing, compatibility, a relevant detail or a limitation."),
    ("Payoff and CTA", 0.86, 1.00, "Resolve the opening question and give a clear next step.", "Return to the product in context; finish on a clean product frame."),
]


def build_adaptation_storyboard(
    new_title: str,
    reference_timeline: list[dict[str, Any]],
    target_duration_seconds: int = 45,
) -> dict[str, Any]:
    """Create an original timed production plan; reference semantics remain unverified."""
    title = " ".join(new_title.split())
    if len(title) < 3:
        raise ValueError("A video title of at least 3 characters is required.")
    if not 15 <= int(target_duration_seconds) <= 180:
        raise ValueError("Storyboard duration must be between 15 and 180 seconds.")
    duration = int(target_duration_seconds)
    shots = []
    for index, (name, start_ratio, end_ratio, purpose, direction) in enumerate(BEATS, start=1):
        start = round(duration * start_ratio, 2)
        end = round(duration * end_ratio, 2)
        shots.append({
            "shot": index, "beat": name, "start_seconds": start, "end_seconds": end,
            "duration_seconds": round(end - start, 2), "purpose": purpose,
            "creative_direction": direction,
            "on_screen_text_direction": "Use concise, readable text; every factual statement must be verified.",
            "audio_direction": "Use clear narration and licensed/original sound; synchronize captions to final audio.",
            "visuals_required": [],
            "voiceover": None,
            "on_screen_text": None,
            "evidence_requirements": [
                "Attach a real product/store source for factual claims or label the scene as a proposal.",
                "Verify every price, specification, discount and product claim before publishing.",
                "Never stage a reaction and present it as genuine.",
            ],
            "status": "awaiting_product_and_evidence_inputs",
        })
    reference_patterns = [{
        "reference_scene": scene.get("scene_index"),
        "start_seconds": scene.get("start_seconds"),
        "end_seconds": scene.get("end_seconds"),
        "duration_seconds": scene.get("duration_seconds"),
        "available_dialogue": scene.get("dialogue", []),
        "available_frame_samples": scene.get("sampled_frames", []),
        "visual_interpretation": "not_assessed",
        "transfer_decision": "human_review_required",
    } for scene in reference_timeline]
    return {
        "title": title, "target_duration_seconds": duration,
        "status": "creative_plan_requires_product_facts_and_human_approval",
        "story_structure": shots, "reference_pattern_index": reference_patterns,
        "reference_review": {
            "timeline_scene_count": len(reference_timeline),
            "semantic_understanding_complete": False,
            "instruction": "The reference timeline is timestamped evidence for human review, not automatically understood story meaning.",
        },
        "production_inputs_needed": [
            "No store or product URLs are requested from the operator; discover candidates automatically from the recreated title and research brief.",
            "The research engine must collect public evidence for each candidate store and checkout flow before selection.",
            "Permission-cleared product/store footage or screenshots captured by the production system.",
            "Verified product specifications and current prices only when mentioned in the video.",
            "Authentic customer footage only with documented consent and provenance; otherwise use demonstrative screen capture, not fabricated reactions.",
            "Deployment-level output format settings; do not add these to the three-field operator intake.",
        ],
        "quality_gates": [
            "Opening visual communicates the premise without relying on audio.",
            "Product and checkout experience are shown through changing, purposeful visuals rather than a static page under continuous narration.",
            "The adaptation escalation follows the reference’s verified progression and relative pacing.",
            "Every escalation step has a distinct, evidence-backed e-commerce example.",
            "Every factual claim has a source URL or is removed.",
            "No fabricated prices, metrics, reviews, testimonials or reactions.",
            "Captions are checked against final audio.",
            "Music and footage rights are documented.",
            "Watch the final export from beginning to end with sound on and off.",
        ],
        "provenance_policy": {
            "observed": "Directly visible or audible in source media.",
            "transcribed": "Machine-generated speech text; must be checked.",
            "inferred": "Interpretation, never present as verified fact.",
            "proposed": "New creative direction for the e-commerce video.",
            "unverified": "Must not be published as fact.",
        },
        "fact_and_rights_gates": [
            "Do not invent prices, discounts, shipping terms, product results, reviews or performance metrics.",
            "A product price is not website development cost.",
            "Never label a scripted reaction as a genuine customer reaction.",
            "Use only media with permission; do not impersonate or copy distinctive material from the reference creator.",
        ],
    }
