from pathlib import Path

import pytest

from app.drive import validate_drive_link
from app.blueprint import build_reference_timeline


@pytest.mark.parametrize("url", [
    "https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view?usp=sharing",
    "https://drive.google.com/open?id=1AbCdEfGhIjKlMnOp",
])
def test_accepts_supported_drive_share_links(url):
    assert "https://drive.google.com/uc?id=1AbCdEfGhIjKlMnOp" == validate_drive_link(url)


@pytest.mark.parametrize("url", [
    "http://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view",
    "https://example.com/file/d/1AbCdEfGhIjKlMnOp",
    "https://drive.google.com/uc?id=short",
    "https://drive.google.com/",
])
def test_rejects_unsupported_or_unsafe_links(url):
    with pytest.raises(ValueError):
        validate_drive_link(url)


def test_timeline_aligns_dialogue_and_frames_to_scene():
    scenes = [{"index": 1, "start_seconds": 0.0, "end_seconds": 5.0, "duration_seconds": 5.0}]
    frames = [{"timestamp_seconds": 2.0, "file": "frames/frame_0001.jpg"}]
    transcript = {"segments": [{"start_seconds": 1.0, "end_seconds": 3.0, "text": "Hello"}]}
    result = build_reference_timeline(scenes, frames, transcript)
    assert result[0]["sampled_frames"] == frames
    assert result[0]["dialogue"][0]["text"] == "Hello"
    assert result[0]["evidence_status"] == "partially_observed_requires_human_visual_review"
