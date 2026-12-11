from __future__ import annotations

from typing import Any


ESCALATION_FUNCTIONS = [
    ("entry", "Establish the baseline", "Show the simplest verified checkout experience and make the starting point instantly understandable.", "Make the starting point visually unmistakable."),
    ("step_up", "Raise the first meaningful contrast", "Introduce a clearly stronger or more involved experience, with a visible reason it is different.", "Make the first difference obvious through a new visual demonstration."),
    ("bigger_leap", "Increase the gap", "Make the next comparison feel materially more ambitious; change the visual language, not just the narration.", "Use a noticeably different setting, scale or interaction."),
    ("high_stakes", "Deliver the major escalation", "Use the strongest verified example available so far and make the difference legible on screen.", "Increase visual intensity while keeping the evidence visible."),
    ("extreme", "Reach the upper extreme", "Reserve the most exceptional verified example for this stage; do not label it with an invented monetary value.", "Give the exceptional example a distinct reveal and enough screen time to register."),
    ("payoff", "Resolve the comparison", "Connect the final reveal back to the opening premise and deliver a clear, evidence-backed conclusion.", "Close the visual loop with a clear final comparison."),
]


def build_escalation_plan(
    reference_title: str,
    recreated_title: str,
    reference_timeline: list[dict[str, Any]],
) -> dict[str, Any]:
    """Create a source-paced escalation scaffold without pretending to know scene meaning."""
    source_title = " ".join(reference_title.split())
    target_title = " ".join(recreated_title.split())
    if not source_title or not target_title:
        raise ValueError("Both original and recreated titles are required.")

    scenes = sorted(
        [s for s in reference_timeline if isinstance(s, dict)],
        key=lambda s: float(s.get("start_seconds", 0)),
    )
    if not scenes:
        return {
            "status": "waiting_for_reference_timeline",
            "reference_title": source_title,
            "recreated_title": target_title,
            "semantic_escalation_understood": False,
            "stages": [],
            "warning": "No timestamped reference scenes are available. Do not invent the source's escalation order.",
        }

    # Divide the source chronology into six ordered windows. This preserves its
    # overall progression and pacing envelope while leaving semantic labels unverified.
    count = len(scenes)
    stages = []
    for index, (key, name, purpose, direction) in enumerate(ESCALATION_FUNCTIONS):
        lo = round(index * count / len(ESCALATION_FUNCTIONS))
        hi = round((index + 1) * count / len(ESCALATION_FUNCTIONS))
        assigned = scenes[lo:hi]
        if not assigned and scenes:
            nearest = min(count - 1, round((index + 0.5) * count / len(ESCALATION_FUNCTIONS) - 0.5))
            assigned = [scenes[nearest]]
        start = float(assigned[0].get("start_seconds", 0)) if assigned else None
        end = float(assigned[-1].get("end_seconds", start or 0)) if assigned else None
        stages.append({
            "stage": index + 1,
            "function": key,
            "name": name,
            "purpose": purpose,
            "visual_direction": direction,
            "reference_scene_indices": [s.get("scene_index") for s in assigned],
            "reference_start_seconds": start,
            "reference_end_seconds": end,
            "reference_scene_count": len(assigned),
            "source_stakes_description": None,
            "ecommerce_equivalent": None,
            "store_candidates": [],
            "verified_evidence": [],
            "semantic_status": "requires_multimodal_analysis_and_review",
            "production_status": "blocked_until_store_and_claim_evidence_exists",
        })

    return {
        "status": "chronology_mapped_semantics_pending",
        "reference_title": source_title,
        "recreated_title": target_title,
        "semantic_escalation_understood": False,
        "source_scene_count": count,
        "stages": stages,
        "pacing_rule": {
            "basis": "timestamped reference scene chronology",
            "instruction": "Preserve the source's escalation order and relative pacing only after semantic analysis confirms what each stage does.",
            "avoid": [
                "Do not assume the source's car tiers from its title alone.",
                "Do not invent website build costs, store revenue, traffic or conversion metrics.",
                "Do not rank a store by a monetary tier unless the metric and evidence are explicit.",
                "Do not fill missing source stages with fabricated examples.",
            ],
        },
        "required_analysis": [
            "Identify what changes at each source escalation: subject, value, scale, difficulty, risk or reveal.",
            "Record the exact timestamps and evidence supporting each escalation step.",
            "Explain why each step feels bigger than the previous one.",
            "Map each source step to a distinct e-commerce checkout contrast that can be demonstrated visually.",
            "Keep the number and order of adaptation stages aligned to the source's actual escalation, not a fixed six-hook template.",
            "Use real store pages and timestamped screen recordings or screenshots as evidence for each selected checkout example.",
        ],
    }
