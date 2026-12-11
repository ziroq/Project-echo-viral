from app.universal_story import classify_video_format, build_universal_story_plan


def test_video_format_is_taken_from_semantic_analysis_not_title():
    semantic = {
        "semantic_understanding_complete": True,
        "video_format": "tutorial",
        "format_confidence": "high",
        "video_summary": "A practical walkthrough.",
        "content_structure": {"value_delivered": ["Shows how to complete a task"]},
    }
    result = classify_video_format(semantic, "100 MILLION DOLLAR CHALLENGE")
    assert result["format"] == "tutorial"
    assert result["value_delivered"] == ["Shows how to complete a task"]


def test_universal_story_plan_preserves_actual_stage_count():
    semantic = {
        "semantic_understanding_complete": True,
        "video_format": "documentary",
        "format_confidence": "medium",
    }
    stages = [
        {"stage_number": 1, "start_seconds": 0, "end_seconds": 8, "what_changes": "Context is established"},
        {"stage_number": 2, "start_seconds": 8, "end_seconds": 18, "what_changes": "New evidence appears"},
        {"stage_number": 3, "start_seconds": 18, "end_seconds": 30, "what_changes": "The question is resolved"},
    ]
    result = build_universal_story_plan(semantic, stages)
    assert result["status"] == "story_spine_ready_for_human_review"
    assert len(result["beats"]) == 3
    assert result["format"]["format"] == "documentary"


def test_universal_story_plan_blocks_missing_semantics():
    result = build_universal_story_plan({"semantic_understanding_complete": False}, [])
    assert result["status"] == "blocked_reference_semantics"
    assert result["beats"] == []
