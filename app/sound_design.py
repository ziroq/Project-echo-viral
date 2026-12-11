from __future__ import annotations

from typing import Any


# Cues are production suggestions. The renderer only uses user-supplied, licensed audio files.
CUE_LIBRARY = {
    "hook_impact": {"family": "impact", "purpose": "mark the first visual reveal", "gain": 0.32},
    "whoosh_transition": {"family": "whoosh", "purpose": "connect a motivated scene transition", "gain": 0.22},
    "checkpoint_tick": {"family": "ui_tick", "purpose": "make progress checkpoints audible", "gain": 0.16},
    "tension_pulse": {"family": "low_pulse", "purpose": "support a genuinely unresolved question", "gain": 0.12},
    "reveal_hit": {"family": "impact", "purpose": "underline a verified reveal", "gain": 0.28},
    "comic_sting": {"family": "comedy_sting", "purpose": "lightly punctuate a real unexpected moment", "gain": 0.18},
    "payoff_hit": {"family": "impact", "purpose": "land the evidence-backed final payoff", "gain": 0.30},
}


def build_sound_design_plan(
    beats: list[dict[str, Any]],
    target_duration: float,
) -> dict[str, Any]:
    """Create a restrained, editable SFX cue sheet; never fabricate audio assets."""
    duration = max(1.0, float(target_duration))
    cues: list[dict[str, Any]] = []
    for beat in beats:
        name = str(beat.get("beat") or "")
        interval = beat.get("time_share") or [0.0, 1.0]
        try:
            start = max(0.0, min(duration, float(interval[0]) * duration))
        except (TypeError, ValueError, IndexError):
            continue
        cue_key = None
        if name == "cold_open":
            cue_key = "hook_impact"
        elif name == "rules_and_stakes":
            cue_key = "checkpoint_tick"
        elif name.startswith("escalation_"):
            cue_key = "whoosh_transition" if int(name.rsplit("_", 1)[-1]) % 2 else "tension_pulse"
        elif name == "payoff_and_resolution":
            cue_key = "payoff_hit"
        if cue_key:
            cue = CUE_LIBRARY[cue_key]
            cues.append({
                "cue": cue_key,
                "start_seconds": round(start, 3),
                "duration_seconds": 0.8 if cue_key != "tension_pulse" else 1.6,
                "gain": cue["gain"],
                "purpose": cue["purpose"],
                "asset_path": None,
                "status": "awaiting_licensed_or_original_sfx_asset",
            })
    return {
        "status": "cue_sheet_ready_assets_pending",
        "mixing_rules": [
            "Keep narration intelligible; duck music and SFX beneath speech.",
            "Use silence deliberately before a major reveal; do not fill every gap.",
            "Use a sound cue only when it reinforces a visible story beat.",
            "Avoid repetitive whooshes, constant impacts and clipping.",
            "Use only original or properly licensed sound assets.",
        ],
        "cues": cues,
        "publishable": False,
    }
