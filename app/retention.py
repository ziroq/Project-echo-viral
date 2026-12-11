from __future__ import annotations

from typing import Any


def _clean(value: Any, limit: int = 220) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit]


def build_retention_script(
    title: str,
    semantic: dict[str, Any],
    stages: list[dict[str, Any]],
    verified_evidence: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Create original retention devices; never fabricate source dialogue or factual claims."""
    evidence = verified_evidence or []
    evidence_lines = [
        _clean(item.get("finding") or item.get("observation"))
        for item in evidence
        if isinstance(item, dict) and item.get("verified") is True
    ]
    evidence_lines = [line for line in evidence_lines if line]
    scene_count = len(semantic.get("scene_analysis", []))
    if not semantic.get("semantic_understanding_complete") or not stages or not scene_count:
        return {
            "status": "blocked_reference_semantics",
            "script_type": "proposed_original_narration_not_source_quotes",
            "hook_options": [],
            "beats": [],
            "evidence_lines": [],
            "publishable": False,
        }

    first_stage = stages[0] if stages else {}
    last_stage = stages[-1] if stages else {}
    first_change = _clean(first_stage.get("what_changes"))
    final_change = _clean(last_stage.get("what_changes"))
    hooks = [
        {
            "line": "A checkout can look simple—until you try to finish the purchase. Which experience actually holds up?",
            "visual": "Open mid-action on a real checkout interaction; cut to a contrasting verified interface before the question finishes.",
            "claim_status": "framing_question_not_a_factual_result",
        },
        {
            "line": "We are putting two checkout experiences through the same test. The final step is where the difference matters.",
            "visual": "Fast alternating close-ups of the two real interfaces; show the test criteria on screen.",
            "claim_status": "use_only_after_both_experiences_are_selected_and_tested",
        },
        {
            "line": "The first screen is only the beginning. Watch what happens as we move closer to payment.",
            "visual": "Start at the product page, then use a visible progress marker as the recording advances through the journey.",
            "claim_status": "narrative_setup; do_not_imply_a_result_before_testing",
        },
    ]
    beats = [{
        "beat": "cold_open",
        "time_share": [0.0, 0.06],
        "narration": hooks[0]["line"],
        "on_screen_text": "THE REAL TEST IS CHECKOUT",
        "visual_instruction": hooks[0]["visual"],
        "retention_device": "specific question plus unresolved comparison",
        "evidence_required": ["Show an actual, permission-cleared interface; do not imply a result not yet observed."],
    }, {
        "beat": "rules_and_stakes",
        "time_share": [0.06, 0.16],
        "narration": "Same journey. Same checkpoints. We will judge what the screen actually lets a shopper do—not what a brand claims.",
        "on_screen_text": "SAME CHECKPOINTS. REAL EVIDENCE.",
        "visual_instruction": "Show a short, readable checklist of the exact checkpoints before beginning the comparison.",
        "retention_device": "clear rules make the outcome understandable",
        "evidence_required": ["Define identical checkpoints for every candidate before recording."],
    }]
    for index, stage in enumerate(stages):
        change = _clean(stage.get("what_changes")) or "A new step in the checkout journey"
        reason = _clean(stage.get("why_it_escalates"))
        beat = {
            "beat": "escalation_" + str(index + 1),
            "source_stage_number": stage.get("stage_number", index + 1),
            "source_time_range": [stage.get("start_seconds"), stage.get("end_seconds")],
            "time_share": [round(0.16 + 0.68 * index / len(stages), 3),
                           round(0.16 + 0.68 * (index + 1) / len(stages), 3)],
            "narration": (
                f"Checkpoint {index + 1}: {change}. "
                "Here is what the recording shows."
            ),
            "on_screen_text": f"CHECKPOINT {index + 1}",
            "visual_instruction": "Show the actual interaction in motion, then a close-up of the exact field, choice or response being discussed. Keep the cursor/tap visible.",
            "retention_device": "one new question or obstacle per stage; resolve it with visible evidence",
            "source_escalation_reason": reason,
            "evidence_required": [
                "Timestamped screen recording of this exact step.",
                "Show the complete relevant UI state; redact personal data.",
            ],
        }
        beats.append(beat)
    beats.append({
        "beat": "payoff_and_resolution",
        "time_share": [0.84, 1.0],
        "narration": (
            "Now the comparison is complete. Here is the evidence from every checkpoint—and the one difference that mattered most."
            if evidence_lines else
            "That is the full journey. We will only call a winner when every checkpoint has been recorded and checked."
        ),
        "on_screen_text": "THE EVIDENCE. THE RESULT.",
        "visual_instruction": "Replay the decisive verified moment, then show a side-by-side checkpoint summary. If no verified result exists, end with the open question unresolved and do not name a winner.",
        "retention_device": "close the opening loop; no unsupported winner or manufactured twist",
        "evidence_required": ["A complete evidence log for all compared checkpoints."],
    })
    return {
        "status": "draft_requires_verified_checkout_evidence",
        "script_type": "proposed_original_narration_not_source_quotes",
        "source_scene_count": scene_count,
        "source_escalation_stage_count": len(stages),
        "hook_options": hooks,
        "beats": beats,
        "verified_evidence_lines": evidence_lines,
        "retention_rules": [
            "Open on action, not a logo or channel introduction.",
            "State the comparison and rules early; keep the final result unresolved until evidence is shown.",
            "Every escalation must add a genuinely new checkpoint, constraint or consequence.",
            "Use a visible progress marker and pay off each open question before introducing the next.",
            "Cut or change visual emphasis roughly every 1.5–2 seconds when the action remains clear; hold longer for legible demonstrations.",
            "Use pattern interrupts only to clarify or intensify the story, never as random motion.",
            "Narration lines are original proposed voiceover, not quotations from the reference creator or real participants.",
            "Do not claim viewers will stay, guarantee retention, or invent a winner, stakes, prices or results.",
        ],
        "publishable": False,
    }
