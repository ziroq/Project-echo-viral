from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _run(args: list[str], timeout: int = 1800) -> None:
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg render failed")[-3000:])


def _inside(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    base = root.resolve()
    if candidate != base and base not in candidate.parents:
        raise ValueError("Asset path escapes the job directory.")
    if not candidate.is_file():
        raise ValueError(f"Required media asset is missing: {relative}")
    return candidate


def render_vertical_video(
    job_dir: Path,
    edit_decision_list: list[dict[str, Any]],
    output_name: str = "echo_viral_final.mp4",
    voiceover_path: str | None = None,
    music_path: str | None = None,
) -> dict[str, Any]:
    """Render supplied, permission-cleared video assets into a 9:16 MP4."""
    if not edit_decision_list:
        raise ValueError("No edit decision list segments were supplied.")
    if Path(output_name).name != output_name or not output_name.lower().endswith(".mp4"):
        raise ValueError("Output name must be a simple MP4 filename.")
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("FFmpeg and FFprobe are required.")

    work = job_dir / "render_work"
    work.mkdir(parents=True, exist_ok=True)
    rendered_parts: list[Path] = []
    manifest: list[dict[str, Any]] = []
    for index, shot in enumerate(edit_decision_list, start=1):
        asset_value = shot.get("asset_path")
        if not asset_value:
            raise ValueError(f"Segment {index} has no approved video asset_path.")
        source = _inside(job_dir, str(asset_value))
        duration = float(shot.get("duration_seconds") or 0)
        if not 0.25 <= duration <= 60:
            raise ValueError(f"Segment {index} duration must be between 0.25 and 60 seconds.")
        output = work / f"part_{index:03d}.mp4"
        caption = str(shot.get("caption") or "").strip()
        args = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source), "-t", f"{duration:.3f}",
            "-an", "-vf",
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,format=yuv420p",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-movflags", "+faststart", str(output),
        ]
        _run(args)
        rendered_parts.append(output)
        manifest.append({
            "segment": index, "source": str(source.relative_to(job_dir)),
            "duration_seconds": duration, "caption": caption,
            "caption_status": "not_burned_in; requires final caption timing pass" if caption else "none",
        })

    concat_file = work / "concat.txt"
    concat_file.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in rendered_parts),
        encoding="utf-8",
    )
    silent = work / "picture_only.mp4"
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", str(silent),
    ])
    final = job_dir / output_name
    audio_inputs: list[str] = []
    if voiceover_path:
        audio_inputs.extend(["-i", str(_inside(job_dir, voiceover_path))])
    if music_path:
        audio_inputs.extend(["-i", str(_inside(job_dir, music_path))])
    if audio_inputs:
        args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(silent), *audio_inputs]
        if voiceover_path and music_path:
            args += [
                "-filter_complex",
                "[1:a]aresample=48000,volume=1.0[vo];[2:a]aresample=48000,volume=0.16[music];[vo][music]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map", "0:v:0", "-map", "[a]",
            ]
        elif voiceover_path:
            args += ["-map", "0:v:0", "-map", "1:a:0"]
        else:
            args += ["-map", "0:v:0", "-map", "1:a:0", "-af", "volume=0.16"]
        args += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)]
        _run(args)
    else:
        shutil.copy2(silent, final)

    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height",
         "-of", "json", str(final)],
        capture_output=True, text=True, timeout=60,
    )
    if probe.returncode:
        raise RuntimeError("Final MP4 failed FFprobe validation.")
    media = json.loads(probe.stdout)
    video = next((s for s in media.get("streams", []) if s.get("codec_type") == "video"), {})
    if video.get("width") != 1080 or video.get("height") != 1920:
        raise RuntimeError("Final output is not 1080x1920 vertical video.")
    result = {
        "status": "rendered_picture_edit",
        "output_file": output_name,
        "duration_seconds": float(media.get("format", {}).get("duration") or 0),
        "size_bytes": int(media.get("format", {}).get("size") or 0),
        "resolution": "1080x1920",
        "fps": 30,
        "audio_present": bool(audio_inputs),
        "segments": manifest,
        "quality_gates": {
            "ffprobe_valid": True,
            "vertical_resolution_valid": True,
            "caption_timing_reviewed": False,
            "full_playback_reviewed": False,
            "rights_reviewed": False,
            "publishable": False,
        },
        "warning": "This renderer assembles supplied footage; it does not create missing product footage, verify claims, synthesize narration, or certify publication readiness.",
    }
    (job_dir / "render_manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
