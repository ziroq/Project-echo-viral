import json
from pathlib import Path

from app.engines.pipeline_state import PipelineState


def test_pipeline_state_persists_atomic_stage_ledger(tmp_path: Path):
    state = PipelineState(tmp_path)
    state.start("reference_analysis", {"reference": "reference.mp4"})
    state.complete("reference_analysis", {"scene_count": 12})

    restored = PipelineState(tmp_path)
    assert restored.data["stages"]["reference_analysis"]["status"] == "completed"
    assert restored.data["stages"]["reference_analysis"]["outputs"]["scene_count"] == 12
    assert json.loads((tmp_path / "pipeline_state.json").read_text())["version"] == 2



def test_scene_asset_plan_prefers_the_scene_evidence_domain(tmp_path: Path):
    from app.engines.asset_matching import build_scene_asset_plan

    site_dir = tmp_path / "sites"
    site_dir.mkdir()
    for name in ("alpha.webm", "beta.webm"):
        (site_dir / name).write_bytes(b"x" * 60000)

    captures = [
        {"domain": "alpha.example", "recordings": ["sites/alpha.webm"]},
        {"domain": "beta.example", "recordings": ["sites/beta.webm"]},
    ]
    evidence = [
        {"store": "alpha.example", "url": "https://alpha.example/product"},
        {"store": "beta.example", "url": "https://beta.example/product"},
    ]
    scenes = [
        {"duration_seconds": 8, "browser_evidence_index": 1, "headline": "Beta"},
        {"duration_seconds": 8, "browser_evidence_index": 0, "headline": "Alpha"},
    ]
    plan = build_scene_asset_plan(scenes, captures, evidence, tmp_path, lambda _: 20.0)

    assert plan[0]["evidence_domain"] == "beta.example"
    assert plan[1]["evidence_domain"] == "alpha.example"
    assert all(item["evidence_match"] for item in plan)


def test_escalation_analysis_accepts_list_and_object_shapes():
    from app.multimodal import _normalise_escalation_analysis

    stages = [{"start_seconds": 0, "end_seconds": 10}, {"start_seconds": 10, "end_seconds": 20}]
    assert _normalise_escalation_analysis(stages)["stages"] == stages
    assert _normalise_escalation_analysis({"stages": stages})["stages"] == stages
    assert _normalise_escalation_analysis({"stages": None})["stages"] == []
    assert _normalise_escalation_analysis(None)["stages"] == []

def test_screenplay_scene_durations_are_normalised_to_exact_target():
    from app.creative_director import _normalise_scene_durations

    beats = [{"duration_seconds": 20} for _ in range(8)]
    total = _normalise_scene_durations(beats, 180)

    assert total == 180
    assert sum(item["duration_seconds"] for item in beats) == 180
    assert all(4 <= item["duration_seconds"] <= 30 for item in beats)


def test_screenplay_duration_normalisation_rejects_impossible_scene_count():
    import pytest
    from app.creative_director import _normalise_scene_durations

    with pytest.raises(RuntimeError, match="Cannot fit"):
        _normalise_scene_durations([{"duration_seconds": 20}] * 5, 180)



def test_spoken_word_count_ignores_captions_and_counts_dialogue():
    from app.creative_director import _spoken_word_count

    beats = [
        {"narration": "A real page is visible.", "host_dialogue": "Look closely." ,
         "caption_lines": ["CAPTION WORDS MUST NOT COUNT"]},
        {"narration": "Now compare the next step.", "host_dialogue": ""},
    ]
    assert _spoken_word_count(beats) == 12


def test_product_candidate_url_accepts_common_routes_and_rejects_checkout(monkeypatch):
    import app.research as research
    monkeypatch.setattr(research, "public_http_url", lambda value: True)
    is_product_candidate_url = research.is_product_candidate_url

    assert is_product_candidate_url("https://shop.example/products/shoe", "Shoes", "shop.example")
    assert is_product_candidate_url("https://shop.example/p/123", "View product", "shop.example")
    assert is_product_candidate_url("https://shop.example/item/123", "Details", "shop.example")
    assert not is_product_candidate_url("https://shop.example/collections/shoes", "Products", "shop.example")
    assert not is_product_candidate_url("https://shop.example/checkout", "Checkout", "shop.example")
    assert not is_product_candidate_url("https://other.example/products/shoe", "Shoes", "shop.example")
