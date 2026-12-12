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
