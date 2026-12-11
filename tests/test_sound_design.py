from app.sound_design import build_sound_design_plan


def test_sound_design_maps_story_beats_to_sfx_cues():
    plan = build_sound_design_plan([
        {"beat": "cold_open", "time_share": [0.0, 0.06]},
        {"beat": "rules_and_stakes", "time_share": [0.06, 0.16]},
        {"beat": "escalation_1", "time_share": [0.16, 0.4]},
        {"beat": "payoff_and_resolution", "time_share": [0.84, 1.0]},
    ], 60)
    assert [cue["cue"] for cue in plan["cues"]] == [
        "hook_impact", "checkpoint_tick", "whoosh_transition", "payoff_hit"
    ]
    assert all(cue["asset_path"] is None for cue in plan["cues"])
    assert plan["publishable"] is False
