from app.production import build_production_package
from app.research import public_http_url


def test_production_package_waits_for_semantic_analysis():
    result = build_production_package(
        "Checkout challenge",
        {"status": "disabled", "semantic_understanding_complete": False},
        {},
        {"candidates": []},
    )
    assert result["status"] == "blocked_reference_semantics"
    assert result["publishable"] is False
    assert result["edit_decision_list"] == []


def test_production_package_follows_actual_stage_count():
    semantic = {
        "semantic_understanding_complete": True,
        "scene_analysis": [
            {"scene_number": 1, "end_seconds": 4},
            {"scene_number": 2, "end_seconds": 9},
            {"scene_number": 3, "end_seconds": 14},
        ],
        "escalation_analysis": {
            "stages": [
                {"stage_number": 1, "start_seconds": 0, "end_seconds": 5, "what_changes": "First reveal"},
                {"stage_number": 2, "start_seconds": 5, "end_seconds": 14, "what_changes": "Final reveal"},
            ]
        },
    }
    result = build_production_package(
        "Checkout challenge", semantic, {}, {"candidates": [{"domain": "shop.example"}]}, 40
    )
    assert result["status"] == "retention_script_and_edit_decision_list_ready_evidence_and_assets_pending"
    assert result["source_escalation_stage_count"] == 2
    assert len(result["edit_decision_list"]) == 2
    assert result["publishable"] is False
    assert result["edit_decision_list"][1]["timeline_end"] == 40


def test_public_url_rejects_local_and_non_http_targets():
    assert not public_http_url("file:///etc/passwd")
    assert not public_http_url("http://127.0.0.1/admin")
    assert not public_http_url("http://localhost/")

 
def test_capture_candidate_limit_respects_requested_count():
    from scripts.run_first_video import select_capture_candidates

    candidates = [{"domain": f"store{i}.example"} for i in range(20)]
    assert len(select_capture_candidates(candidates, 20)) == 20
    assert len(select_capture_candidates(candidates, 12)) == 12
    assert len(select_capture_candidates(candidates, 100)) == 20
    assert len(select_capture_candidates(candidates, 0)) == 1
