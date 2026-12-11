from app.retention import build_retention_script
from app.production import build_production_package


def sample_semantic():
    return {
        "semantic_understanding_complete": True,
        "scene_analysis": [{"scene_number": 1}, {"scene_number": 2}],
        "escalation_analysis": {"stages": [
            {"stage_number": 1, "start_seconds": 0, "end_seconds": 5,
             "what_changes": "The first checkout option appears", "why_it_escalates": "A new constraint is revealed"},
            {"stage_number": 2, "start_seconds": 5, "end_seconds": 10,
             "what_changes": "The final confirmation screen appears", "why_it_escalates": "The decision is now immediate"},
        ]},
    }


def test_retention_script_tracks_source_stage_count_and_has_open_loop():
    semantic = sample_semantic()
    result = build_retention_script("Checkout challenge", semantic,
                                    semantic["escalation_analysis"]["stages"])
    assert result["status"] == "draft_requires_verified_checkout_evidence"
    assert result["source_escalation_stage_count"] == 2
    assert len(result["beats"]) == 5
    assert "not_source_quotes" in result["script_type"]
    assert result["publishable"] is False


def test_retention_script_does_not_claim_a_winner_without_verified_evidence():
    semantic = sample_semantic()
    result = build_retention_script("Checkout challenge", semantic,
                                    semantic["escalation_analysis"]["stages"])
    assert "do not name a winner" in result["beats"][-1]["visual_instruction"]


def test_verified_evidence_is_explicitly_gated():
    semantic = sample_semantic()
    result = build_retention_script("Checkout challenge", semantic,
        semantic["escalation_analysis"]["stages"],
        [{"verified": False, "finding": "Fake result"},
         {"verified": True, "finding": "Guest checkout option is visible"}])
    assert result["verified_evidence_lines"] == ["Guest checkout option is visible"]


def test_production_package_includes_retention_script():
    semantic = sample_semantic()
    result = build_production_package("Checkout challenge", semantic,
        semantic["escalation_analysis"], {"candidates": []}, 40)
    assert len(result["retention_script"]["beats"]) == 5
    assert result["publishable"] is False
