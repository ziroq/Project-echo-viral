import pytest

from app.escalation import build_escalation_plan


def test_escalation_plan_preserves_reference_order_and_maps_six_functions():
    timeline = [
        {"scene_index": i, "start_seconds": (i - 1) * 4, "end_seconds": i * 4}
        for i in range(1, 13)
    ]
    result = build_escalation_plan(
        "Original reference title",
        "One Dollar Battles $100,000,000 Checkout Experience",
        timeline,
    )
    assert result["status"] == "chronology_mapped_semantics_pending"
    assert result["semantic_escalation_understood"] is False
    assert len(result["stages"]) == 6
    assigned = [n for stage in result["stages"] for n in stage["reference_scene_indices"]]
    assert assigned == list(range(1, 13))
    assert result["stages"][0]["function"] == "entry"
    assert result["stages"][-1]["function"] == "payoff"
    assert all(stage["ecommerce_equivalent"] is None for stage in result["stages"])


def test_empty_timeline_does_not_invent_escalation():
    result = build_escalation_plan("Original", "Recreated", [])
    assert result["status"] == "waiting_for_reference_timeline"
    assert result["stages"] == []
    assert result["semantic_escalation_understood"] is False


def test_titles_are_required():
    with pytest.raises(ValueError):
        build_escalation_plan("", "Recreated", [])
