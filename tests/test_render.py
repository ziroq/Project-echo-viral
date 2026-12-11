from pathlib import Path

import pytest

from app.render import _inside


def test_render_asset_path_must_stay_inside_job_directory(tmp_path: Path):
    outside = tmp_path.parent / "outside.mp4"
    outside.write_bytes(b"x")
    with pytest.raises(ValueError, match="escapes"):
        _inside(tmp_path, "../outside.mp4")


def test_render_asset_must_exist(tmp_path: Path):
    with pytest.raises(ValueError, match="missing"):
        _inside(tmp_path, "missing.mp4")
