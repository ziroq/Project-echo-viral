from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable


def build_scene_asset_plan(
    scenes: list[dict[str, Any]],
    captures: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    job_dir: Path,
    probe_duration: Callable[[Path], float],
) -> list[dict[str, Any]]:
    """Match screenplay scenes to the captured site named by their evidence index.

    A recording is only used for a scene when it belongs to the same evidence
    source. Scenes without a valid evidence index receive an explicitly marked
    fallback source rather than a falsely asserted match.
    """
    root = Path(job_dir).resolve()
    sites: dict[str, dict[str, Any]] = {}
    for site in captures:
        domain = str(site.get("domain") or "").lower()
        if domain and site.get("recordings"):
            candidates = []
            for rel in site["recordings"]:
                path = (root / str(rel)).resolve()
                if root not in path.parents or not path.is_file() or path.stat().st_size < 50000:
                    continue
                candidates.append({"path": str(rel), "duration": max(0.0, float(probe_duration(path)))})
            if candidates:
                sites[domain] = {"assets": candidates, "used": {x["path"]: 0.0 for x in candidates}}

    if not sites:
        raise RuntimeError("No valid captured website recordings are available for scene matching.")

    evidence_by_index = {i: item for i, item in enumerate(evidence)}
    plan: list[dict[str, Any]] = []
    domains = list(sites)
    for index, scene in enumerate(scenes, 1):
        duration = float(scene.get("duration_seconds") or 0)
        evidence_index = scene.get("browser_evidence_index")
        source = evidence_by_index.get(evidence_index) if isinstance(evidence_index, int) else None
        requested_domain = str((source or {}).get("store") or "").lower()
        matched = requested_domain in sites
        domain = requested_domain if matched else domains[(index - 1) % len(domains)]
        site = sites[domain]
        selected = None
        for asset in site["assets"]:
            offset = site["used"][asset["path"]]
            if offset + duration <= asset["duration"] + 0.05:
                selected = (asset, offset)
                break
        if selected is None:
            # Do not recycle footage from the beginning. Search other captured
            # sources, and fail clearly if no unused duration remains.
            for alternative in domains:
                alt = sites[alternative]
                for asset in alt["assets"]:
                    offset = alt["used"][asset["path"]]
                    if offset + duration <= asset["duration"] + 0.05:
                        domain, site, selected = alternative, alt, (asset, offset)
                        matched = False
                        break
                if selected:
                    break
        if selected is None:
            raise RuntimeError(
                f"Scene {index} needs {duration:.1f}s of unused relevant footage; "
                "capture more distinct evidence footage instead of looping or padding."
            )
        asset, offset = selected
        site["used"][asset["path"]] = offset + duration
        caption_lines = [str(scene.get("headline") or "").strip()]
        caption_lines.extend(str(x).strip() for x in scene.get("caption_lines", []) if str(x).strip())
        highlight = str(scene.get("highlight_text") or "").strip()
        if highlight:
            caption_lines.append("LOOK HERE: " + highlight)
        plan.append({
            "asset_path": asset["path"],
            "source_start_seconds": offset,
            "duration_seconds": duration,
            "caption_lines": [x for x in caption_lines if x],
            "caption_start_seconds": 0.0,
            "caption_end_seconds": duration,
            "pause_seconds": scene.get("pause_seconds", 0),
            "source_mechanic": scene.get("source_mechanic"),
            "visual_sequence": scene.get("visual_sequence"),
            "evidence_domain": domain,
            "evidence_match": matched,
            "evidence_index": evidence_index,
            "transition": scene.get("transition"),
            "sfx": scene.get("sfx"),
            "music_energy": scene.get("music_energy"),
        })
    return plan
