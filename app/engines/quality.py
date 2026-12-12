from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def inspect_final_video(path: Path, expected_duration: float, tolerance: float = 2.5) -> dict[str, Any]:
    path = Path(path)
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required for final media quality checks.")
    if not path.is_file() or path.stat().st_size < 100_000:
        raise RuntimeError("Final video is missing or unexpectedly small.")
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,width,height,codec_name",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=90,
    )
    if proc.returncode:
        raise RuntimeError("FFprobe could not read the final MP4.")
    data = json.loads(proc.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float((data.get("format") or {}).get("duration") or 0)
    checks = {
        "video_stream_present": bool(video),
        "audio_stream_present": bool(audio),
        "vertical_1080x1920": bool(video and video.get("width") == 1080 and video.get("height") == 1920),
        "duration_within_tolerance": abs(duration - expected_duration) <= tolerance,
        "file_nonempty": path.stat().st_size >= 100_000,
    }
    result = {
        "status": "passed" if all(checks.values()) else "failed",
        "duration_seconds": duration,
        "size_bytes": path.stat().st_size,
        "checks": checks,
        "publishable": False,
        "human_review_required": ["Watch the complete video", "Review evidence accuracy", "Review rights and captions"],
    }
    if not all(checks.values()):
        raise RuntimeError("Final video quality gate failed: " + json.dumps(result, sort_keys=True))
    return result
