from app.storyboard import build_adaptation_storyboard


def test_storyboard_has_timed_beats_and_quality_gates():
    result = build_adaptation_storyboard("A new product story", [], 30)
    assert result["status"] == "production_blueprint_draft"
    assert len(result["story_structure"]) == 5
    assert result["story_structure"][0]["start_seconds"] == 0
    assert result["story_structure"][-1]["end_seconds"] == 30
    assert result["quality_gates"]
    assert result["production_inputs_needed"]


def test_storyboard_clamps_duration_and_rejects_blank_title():
    result = build_adaptation_storyboard("Test", [], 999)
    assert result["target_duration_seconds"] == 180
    try:
        build_adaptation_storyboard(" ", [])
    except ValueError:
        pass
    else:
        raise AssertionError("Blank title must be rejected")
