from __future__ import annotations

from typing import Any


def build_reference_timeline(
    scenes: list[dict[str, Any]],
    frames: list[dict[str, Any]],
    transcript: dict[str, Any],
) -> list[dict[str, Any]]:
    """Join measurable media events into time-coded review units without semantic guesses."""
    segments = transcript.get("segments", []) if isinstance(transcript, dict) else []
    timeline = []
    for scene in scenes:
        start = float(scene["start_seconds"])
        end = float(scene["end_seconds"])
        scene_frames = [
            frame for frame in frames
            if start <= float(frame["timestamp_seconds"]) < end
        ]
        dialogue = []
        for segment in segments:
            seg_start = float(segment.get("start_seconds", 0))
            seg_end = float(segment.get("end_seconds", seg_start))
            if seg_start < end and seg_end >= start:
                dialogue.append({
                    "start_seconds": segment.get("start_seconds"),
                    "end_seconds": segment.get("end_seconds"),
                    "text": segment.get("text", ""),
                    "source": "machine_transcription",
                    "requires_review": True,
                })
        timeline.append({
            "scene_index": scene["index"],
            "start_seconds": start,
            "end_seconds": end,
            "duration_seconds": scene["duration_seconds"],
            "visual_change": {
                "value": "scene_boundary_candidate",
                "source": "ffmpeg_scene_detection",
                "semantic_meaning": "not_assessed",
            },
            "sampled_frames": scene_frames,
            "dialogue": dialogue,
            "review_tasks": [
                "Describe visible subject and action from the sampled frames.",
                "Check whether a cut, transition, zoom or camera movement is present.",
                "Identify overlays, captions and on-screen text.",
                "Review dialogue and note sound effects or music separately.",
                "Label interpretation as inference, not observation.",
            ],
            "evidence_status": "partially_observed_requires_human_visual_review",
        })
    return timeline
