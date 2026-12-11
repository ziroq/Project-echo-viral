import pytest

from app.storyboard import build_adaptation_storyboard


def test_storyboard_has_six_timed_beats_and_quality_gates():
    result = build_adaptation_storyboard("A new product story", [], 45)
    assert result["status"] == "creative_plan_requires_product_facts_and_human_approval"
    assert len(result["story_structure"]) == 6
    assert result["story_structure"][0]["start_seconds"] == 0
    assert result["story_structure"][-1]["end_seconds"] == 45
    assert result["reference_review"]["semantic_understanding_complete"] is False
    assert result["quality_gates"]
    assert result["production_inputs_needed"]


@pytest.mark.parametrize("duration", [0, 14, 181, 999])
def test_storyboard_rejects_duration_outside_supported_range(duration):
    with pytest.raises(ValueError):
        build_adaptation_storyboard("Valid title", [], duration)


def test_storyboard_rejects_blank_title():
    with pytest.raises(ValueError):
        build_adaptation_storyboard("  ", [])
