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


def _srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def _subtitle_filter(path: Path) -> str:
    # FFmpeg filter option escaping for POSIX paths.
    value = str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return (
        f"subtitles='{value}':force_style="
        "'FontName=Arial,FontSize=18,Bold=1,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00101010,BorderStyle=1,Outline=3,Shadow=0,"
        "Alignment=2,MarginV=260,MarginL=90,MarginR=90'"
    )


def render_vertical_video(
    job_dir: Path,
    edit_decision_list: list[dict[str, Any]],
    output_name: str = "echo_viral_final.mp4",
    voiceover_path: str | None = None,
    music_path: str | None = None,
    sound_effects: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Render approved footage with timed captions, narration, music and timed SFX."""
    if not edit_decision_list:
        raise ValueError("No edit decision list segments were supplied.")
    if Path(output_name).name != output_name or not output_name.lower().endswith(".mp4"):
        raise ValueError("Output name must be a simple MP4 filename.")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("FFmpeg and FFprobe are required.")

    work = job_dir / "render_work"
    work.mkdir(parents=True, exist_ok=True)
    rendered_parts: list[Path] = []
    manifest: list[dict[str, Any]] = []
    subtitles: list[str] = []
    elapsed = 0.0

    for index, shot in enumerate(edit_decision_list, start=1):
        asset_value = shot.get("asset_path")
        if not asset_value:
            raise ValueError(f"Segment {index} has no approved video asset_path.")
        source = _inside(job_dir, str(asset_value))
        duration = float(shot.get("duration_seconds") or 0)
        if not 0.25 <= duration <= 600:
            raise ValueError(f"Segment {index} duration must be between 0.25 and 600 seconds.")
        output = work / f"part_{index:03d}.mp4"
        source_start = max(0.0, float(shot.get("source_start_seconds") or 0))
        pause = max(0.0, min(3.0, float(shot.get("pause_seconds") or 0)))
        active_duration = max(0.25, duration - pause)
        filters = []
        if pause > 0:
            filters.append(f"tpad=stop_mode=clone:stop_duration={pause:.3f}")
        filters.append("scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,fps=30,setsar=1,format=yuv420p")
        if duration >= 1.0:
            filters.append("fade=t=in:st=0:d=0.16,fade=t=out:st=" + f"{max(0.0, duration-0.16):.3f}" + ":d=0.16")
        _run([
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{source_start:.3f}", "-i", str(source),
            "-t", f"{duration:.3f}", "-an", "-vf", ",".join(filters),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-movflags", "+faststart", str(output),
        ])
        rendered_parts.append(output)
        caption = str(shot.get("caption") or "").strip()
        cap_start = max(0.0, min(duration, float(shot.get("caption_start_seconds") or 0)))
        cap_end = max(cap_start, min(duration, float(shot.get("caption_end_seconds") or duration)))
        timed_lines = shot.get("caption_lines") if isinstance(shot.get("caption_lines"), list) else []
        if timed_lines:
            # Animate concise phrase captions across the scene instead of leaving one block on screen.
            line_span = max(1.0, duration / len(timed_lines))
            for line_index, line in enumerate(timed_lines):
                phrase = str(line).strip().replace("-->", "—>").replace("\\", "")
                if not phrase:
                    continue
                line_start = min(duration, line_index * line_span)
                line_end = min(duration, (line_index + 1) * line_span)
                if line_end > line_start:
                    subtitles.append(
                        f"{len(subtitles)+1}\n{_srt_time(elapsed+line_start)} --> "
                        f"{_srt_time(elapsed+line_end)}\n{phrase}\n"
                    )
        elif caption and cap_end > cap_start:
            safe_caption = caption.replace("-->", "—>").replace("\\", "")
            subtitles.append(
                f"{len(subtitles)+1}\n{_srt_time(elapsed+cap_start)} --> "
                f"{_srt_time(elapsed+cap_end)}\n{safe_caption}\n"
            )
        manifest.append({
            "segment": index, "source": str(source.relative_to(job_dir)),
            "duration_seconds": duration, "source_start_seconds": source_start,
            "pause_seconds": pause, "caption": caption,
            "caption_start_seconds": cap_start, "caption_end_seconds": cap_end,
            "caption_status": "queued_for_burn_in" if caption else "none",
        })
        elapsed += duration

    concat_file = work / "concat.txt"
    concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in rendered_parts), encoding="utf-8")
    silent = work / "picture_only.mp4"
    _run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat",
          "-safe", "0", "-i", str(concat_file), "-c", "copy", str(silent)])

    caption_file = None
    picture = silent
    if subtitles:
        caption_file = work / "captions.srt"
        caption_file.write_text("\n".join(subtitles), encoding="utf-8")
        picture = work / "captioned.mp4"
        _run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(silent),
              "-vf", _subtitle_filter(caption_file), "-c:v", "libx264", "-preset", "medium",
              "-crf", "20", "-pix_fmt", "yuv420p", "-an", str(picture)])

    inputs: list[Path] = []
    labels: list[tuple[str, float, float]] = []
    if voiceover_path:
        inputs.append(_inside(job_dir, voiceover_path))
    if music_path:
        inputs.append(_inside(job_dir, music_path))
    for cue in sound_effects or []:
        asset = cue.get("asset_path")
        if not asset:
            continue
        start = max(0.0, float(cue.get("start_seconds") or 0))
        gain = max(0.0, min(0.8, float(cue.get("gain") or 0.15)))
        inputs.append(_inside(job_dir, str(asset)))
        labels.append((f"sfx{len(labels)}", start, gain))

    final = job_dir / output_name
    if inputs:
        args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(picture)]
        for p in inputs:
            args += ["-i", str(p)]
        filters = []
        mix_labels = []
        input_index = 1
        if voiceover_path:
            filters.append(f"[{input_index}:a]aresample=48000,volume=1.0,apad[vo]")
            mix_labels.append("[vo]")
            input_index += 1
        if music_path:
            filters.append(f"[{input_index}:a]aresample=48000,volume=0.12,apad[music]")
            mix_labels.append("[music]")
            input_index += 1
        for label, start, gain in labels:
            delay = int(start * 1000)
            filters.append(f"[{input_index}:a]aresample=48000,volume={gain:.3f},adelay={delay}|{delay}[{label}]")
            mix_labels.append(f"[{label}]")
            input_index += 1
        if len(mix_labels) == 1:
            filters.append(f"{mix_labels[0]}anull[aout]")
        else:
            joined = "".join(mix_labels)
            filters.append(f"{joined}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]")
        args += ["-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]",
                 "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{elapsed:.3f}",
                 "-movflags", "+faststart", str(final)]
        _run(args)
    else:
        shutil.copy2(picture, final)

    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height",
         "-of", "json", str(final)], capture_output=True, text=True, timeout=60,
    )
    if probe.returncode:
        raise RuntimeError("Final MP4 failed FFprobe validation.")
    media = json.loads(probe.stdout)
    streams = media.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video.get("width") != 1080 or video.get("height") != 1920:
        raise RuntimeError("Final output is not 1080x1920 vertical video.")
    if not audio:
        raise RuntimeError("Final output has no audio stream; refusing to report a successful render.")
    result = {
        "status": "rendered_picture_edit",
        "output_file": output_name,
        "duration_seconds": float(media.get("format", {}).get("duration") or 0),
        "size_bytes": int(media.get("format", {}).get("size") or 0),
        "resolution": "1080x1920",
        "fps": 30,
        "audio_present": bool(audio),
        "sound_effect_count": len(labels),
        "captions_burned_in": bool(subtitles),
        "segments": manifest,
        "quality_gates": {
            "ffprobe_valid": True, "vertical_resolution_valid": True,
            "caption_timing_reviewed": False, "full_playback_reviewed": False,
            "rights_reviewed": False, "publishable": False,
        },
        "warning": "Rendering only assembles supplied, permission-cleared footage and licensed audio. Human playback and rights review are still required.",
    }
    (job_dir / "render_manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
