from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.drive import download_public_drive_video
from app.research import discover_candidate_stores, public_http_url, is_product_candidate_url
from app.multimodal import analyse_video_semantics
from app.transcription import transcribe_audio
from app.production import build_production_package
from app.sound_design import build_sound_design_plan
from app.render import render_vertical_video
from app.creative_director import build_reference_driven_screenplay
from app.engines.pipeline_state import PipelineState
from app.engines.asset_matching import build_scene_asset_plan
from app.engines.quality import inspect_final_video

MAX_BYTES = 1024 * 1024 * 1024
MAX_REFERENCE_SECONDS = 7200
DEFAULT_OUTPUT_SECONDS = int(os.getenv("ECHO_TARGET_DURATION_SECONDS", "180"))
MIN_OUTPUT_SECONDS = max(30, DEFAULT_OUTPUT_SECONDS - 2)
MAX_OUTPUT_SECONDS = DEFAULT_OUTPUT_SECONDS + 2
CHECKPOINTS = [
    ("product_page", "Product page clarity"),
    ("cart_entry", "Cart entry and item summary"),
    ("shipping_visibility", "Shipping information visibility"),
    ("checkout_entry", "Checkout entry and next-step clarity"),
]


def command(args: list[str], timeout: int = 900) -> str:
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout or "Command failed")[-2500:])
    return p.stdout


def probe(path: Path) -> dict:
    data = json.loads(command(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], 90))
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video:
        raise ValueError("Reference file has no video stream.")
    duration = float(data.get("format", {}).get("duration") or 0)
    if not 0 < duration <= MAX_REFERENCE_SECONDS:
        raise ValueError("Reference duration is outside the configured limit.")
    return {"duration_seconds": duration, "width": video.get("width"), "height": video.get("height")}


def select_capture_candidates(candidates: list[dict], limit: int = 20) -> list[dict]:
    """Select up to the requested bounded candidate count; never silently cap at eight."""
    bounded_limit = max(1, min(int(limit), 20))
    return candidates[:bounded_limit]


def focus_visible_interface(page) -> None:
    """Record purposeful UI focus: outline key controls and hover them for legible holds."""
    page.add_style_tag(content="""
      button, [role='button'], input, select, a[href] {
        outline: 2px solid rgba(255,190,40,.72) !important;
        outline-offset: 2px !important;
      }
      [class*='price'], [data-testid*='price'] {
        background: rgba(255,220,80,.18) !important;
        box-shadow: 0 0 0 3px rgba(255,190,40,.85) !important;
      }
    """)
    selectors = ["button:visible", "[role='button']:visible", "a[href]:visible",
                 "[class*='price']:visible", "[data-testid*='price']:visible"]
    focused = 0
    for selector in selectors:
        locator = page.locator(selector)
        count = min(locator.count(), 2)
        for index in range(count):
            try:
                item = locator.nth(index)
                item.scroll_into_view_if_needed(timeout=2500)
                item.hover(timeout=2500)
                page.wait_for_timeout(650)
                focused += 1
                if focused >= 5:
                    break
            except Exception:
                continue
        if focused >= 5:
            break
    page.wait_for_timeout(1200)


def capture_sites(
    candidates: list[dict],
    job: Path,
    limit: int = 20,
    target_seconds: float = 180.0,
) -> list[dict]:
    from playwright.sync_api import sync_playwright
    results = []
    selected = select_capture_candidates(candidates, limit)
    captured_seconds = 0.0
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        for index, candidate in enumerate(selected, 1):
            start_url = candidate.get("url", "")
            if not public_http_url(start_url):
                continue
            domain_dir = job / "sites" / f"site_{index}"
            domain_dir.mkdir(parents=True, exist_ok=True)
            record = {
                "domain": candidate.get("domain"), "candidate_url": start_url,
                "captured_at_utc": datetime.now(timezone.utc).isoformat(),
                "pages": [], "evidence_level": "public_page_observation_only",
                "checkout_verified": False,
            }
            context = browser.new_context(
                viewport={"width": 390, "height": 844},
                record_video_dir=str(domain_dir / "recordings"),
                record_video_size={"width": 390, "height": 844},
                locale="en-US",
            )
            page = context.new_page()
            try:
                response = page.goto(start_url, wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(1800)
                focus_visible_interface(page)
                page.wait_for_timeout(2500)  # Hold on the actual homepage after focused UI inspection; no filler scrolling.
                final_url = page.url
                if not public_http_url(final_url) or urlparse(final_url).hostname != urlparse(start_url).hostname:
                    raise RuntimeError("Candidate redirected outside its original host; capture stopped.")
                if response is not None and response.status >= 400:
                    raise RuntimeError(f"Homepage returned HTTP {response.status}; refusing invalid page evidence.")
                home_text = " ".join(page.locator("body").inner_text(timeout=10000).split())[:5000]
                if len(home_text) < 100:
                    raise RuntimeError("Homepage did not expose enough visible content to count as page evidence.")
                page.screenshot(path=str(domain_dir / "home.png"), full_page=False)
                links = page.locator("a[href]").evaluate_all("""els => els.map(a => ({href:a.href,text:(a.innerText||a.getAttribute('aria-label')||'').trim().slice(0,120)}))""")
                product_links = []
                seen_product_urls = set()
                for link in links:
                    href = link.get("href", "")
                    if is_product_candidate_url(href, link.get("text", ""), urlparse(start_url).hostname):
                        canonical = href.split("#", 1)[0].rstrip("/")
                        if canonical not in seen_product_urls:
                            seen_product_urls.add(canonical)
                            product_links.append(link)
                product_links.sort(key=lambda item: (
                    0 if re.search(r"/(products?|product|p|item|dp)/", urlparse(item.get("href", "")).path, re.I) else 1,
                    0 if re.search(r"buy|shop|view product|add to cart", item.get("text", ""), re.I) else 1
                ))
                record["pages"].append({
                    "kind": "home", "url": final_url,
                    "http_status": response.status if response else None,
                    "title": (page.title() or "")[:250],
                    "visible_text": home_text,
                    "screenshot": str((domain_dir / "home.png").relative_to(job)),
                })
                for pidx, link in enumerate(product_links[:5], 1):
                    target = link["href"]
                    if not public_http_url(target) or urlparse(target).hostname != urlparse(start_url).hostname:
                        continue
                    try:
                        response = page.goto(target, wait_until="domcontentloaded", timeout=30000)
                        page.wait_for_timeout(1600)
                        focus_visible_interface(page)
                        page.wait_for_timeout(2500)  # Hold on the actual product page after focused UI inspection.
                        if (not public_http_url(page.url)
                                or urlparse(page.url).hostname != urlparse(start_url).hostname):
                            record.setdefault("capture_notes", []).append("Product candidate redirected outside the original public host.")
                            continue
                        if response is not None and response.status >= 400:
                            record.setdefault("capture_notes", []).append(
                                f"Product candidate returned HTTP {response.status}: {target[:180]}"
                            )
                            continue
                        body = " ".join(page.locator("body").inner_text(timeout=10000).split())[:6000]
                        if len(body) < 100:
                            record.setdefault("capture_notes", []).append(
                                f"Product candidate exposed insufficient visible content: {target[:180]}"
                            )
                            continue
                        shot = domain_dir / f"product_{pidx}.png"
                        page.screenshot(path=str(shot), full_page=False)
                        record["pages"].append({
                            "kind": "product", "url": page.url,
                            "http_status": response.status if response else None,
                            "title": (page.title() or "")[:250],
                            "visible_text": body,
                            "screenshot": str(shot.relative_to(job)),
                        })
                    except Exception as exc:
                        record.setdefault("capture_notes", []).append(str(exc)[:250])
            except Exception as exc:
                record["capture_error"] = str(exc)[:500]
            finally:
                page.close()
                context.close()
                videos = list((domain_dir / "recordings").glob("*.webm")) if (domain_dir / "recordings").exists() else []
                record["recordings"] = [str(v.relative_to(job)) for v in videos]
            results.append(record)
            # Measure finalized, purposeful browser footage and stop once the configured runtime is covered.
            for rel in record.get("recordings", []):
                recording = job / rel
                if recording.exists() and recording.stat().st_size > 50000:
                    try:
                        media = json.loads(command([
                            "ffprobe", "-v", "error", "-show_entries",
                            "format=duration", "-of", "json", str(recording)
                        ], 60))
                        captured_seconds += float(media.get("format", {}).get("duration") or 0)
                    except Exception as exc:
                        record.setdefault("capture_notes", []).append(
                            f"Recording duration could not be verified: {str(exc)[:180]}"
                        )
            qualified_store_count = sum(1 for item in results if len(item.get("pages", [])) >= 2)
            # Footage duration alone must not stop discovery before two distinct
            # stores have both yielded a real homepage and product detail page.
            if captured_seconds >= target_seconds and qualified_store_count >= 2:
                break
        browser.close()
    return results


def synth_sfx(job: Path) -> list[dict]:
    folder = job / "audio"
    folder.mkdir(exist_ok=True)
    specs = [
        ("impact.wav", 180, 0.22),
        ("tick.wav", 880, 0.08),
        ("whoosh.wav", 110, 0.35),
        ("payoff.wav", 260, 0.28),
    ]
    made = []
    for name, freq, duration in specs:
        target = folder / name
        command(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={duration}",
                 "-af", "afade=t=out:st=0.02:d=0.18,volume=0.18",
                 "-c:a", "pcm_s16le", str(target)], 60)
        made.append(target)
    return made


async def make_voice(text: str, target: Path) -> None:
    import edge_tts
    communicate = edge_tts.Communicate(text, voice="en-US-AriaNeural", rate="-4%", volume="+0%")
    await communicate.save(str(target))


def synth_music(job: Path, duration: float) -> Path:
    """Create an original, low-level instrumental bed; no third-party music asset."""
    folder = job / "audio"
    folder.mkdir(exist_ok=True)
    target = folder / "original_music_bed.wav"
    source = (
        "aevalsrc=0.012*sin(2*PI*110*t)+0.008*sin(2*PI*164.81*t)+"
        "0.006*sin(2*PI*220*t)+0.003*sin(2*PI*330*t):s=48000:d="
        + f"{duration:.3f}"
    )
    command(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
             "-i", source, "-af", "afade=t=in:d=2,afade=t=out:st="
             + f"{max(0.0, duration-4):.3f}:d=4,alimiter=limit=0.8",
             "-c:a", "pcm_s16le", str(target)], 180)
    return target


def build_script(title: str, captures: list[dict]) -> tuple[str, list[dict]]:
    lines = [
        "A checkout can look effortless on the product page. The real test starts when you try to move forward.",
        "We are comparing real public storefront experiences using the same checkpoints. We are observing the interface only, not placing orders or entering personal information.",
    ]
    evidence = []
    for index, site in enumerate(captures, 1):
        pages = site.get("pages", [])
        if not pages:
            continue
        home = pages[0]
        lines.append(f"Store example {index}. The public page is titled {home.get('title') or 'untitled'}. Here is the actual page, captured on screen.")
        evidence.append({
            "store": site.get("domain"), "url": home.get("url"),
            "captured_at_utc": site.get("captured_at_utc"),
            "finding": f"Public page title observed: {home.get('title') or 'untitled'}.",
            "verified": True, "scope": "visible page metadata only",
        })
        for product in pages[1:]:
            text = product.get("visible_text", "")
            price_match = re.search(r"[$£€] ?[0-9][0-9,.]*", text)
            observed = f"Product page title: {product.get('title') or 'untitled'}."
            if price_match:
                observed += f" Visible price text: {price_match.group(0)}."
            lines.append(observed + " This is a page observation, not a checkout or performance score.")
            evidence.append({
                "store": site.get("domain"), "url": product.get("url"),
                "captured_at_utc": site.get("captured_at_utc"),
                "finding": observed, "verified": True,
                "scope": "visible product page text only",
            })
    lines.append("A product page is only one checkpoint. We stop before payment, account creation or personal-data entry. These recordings show what was publicly visible—not conversion rates or a guaranteed winner.")
    return " ".join(lines), evidence


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-url", required=True)
    parser.add_argument("--reference-title", required=True)
    parser.add_argument("--new-title", required=True)
    args = parser.parse_args()
    out = Path(os.getenv("ECHO_OUTPUT_DIR", "output")).resolve()
    job = out / "first_video_job"
    job.mkdir(parents=True, exist_ok=True)
    report = {"reference_title": args.reference_title, "new_title": args.new_title, "status": "started", "target_duration_seconds": DEFAULT_OUTPUT_SECONDS}
    state = PipelineState(job)
    state.start("reference_download_and_probe", {"reference_title": args.reference_title})
    (job / "job.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    reference = job / "reference.mp4"
    report["drive_source"] = download_public_drive_video(args.reference_url, reference, MAX_BYTES)
    report["reference_media"] = probe(reference)
    state.complete("reference_download_and_probe", report["reference_media"])
    state.start("reference_intelligence")
    audio = job / "reference_audio.wav"
    command(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(reference),
             "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio)], 600)
    transcript = transcribe_audio(audio)
    report["transcription"] = {"status": transcript.get("status"), "segment_count": len(transcript.get("segments", []))}
    semantic = analyse_video_semantics(reference, [], [], transcript)
    report["reference_analysis"] = semantic
    if not semantic.get("semantic_understanding_complete"):
        reason = semantic.get("primary_provider_error") or semantic.get("message") or "No diagnostic returned."
        raise RuntimeError(f"STRICT QUALITY GATE: semantic reference analysis did not complete. Provider diagnostic: {str(reason)[:1400]}")
    if len(semantic.get("scene_analysis", [])) < 8 or len(semantic.get("escalation_analysis", {}).get("stages", [])) < 3:
        raise RuntimeError("STRICT QUALITY GATE: reference analysis is too shallow.")
    report["analysis_mode"] = "full_semantic"
    state.complete("reference_intelligence", {"scene_count": len(semantic.get("scene_analysis", [])), "escalation_stage_count": len(semantic.get("escalation_analysis", {}).get("stages", []))})
    state.start("research_and_capture")

    research = discover_candidate_stores(args.new_title, limit=20)
    # Always blend in vetted public retail seeds. Search providers can return
    # irrelevant domains (not merely zero results), so discovery results alone
    # must never crowd out known storefront candidates.
    fallback_stores = [
        ("allbirds.com", "https://www.allbirds.com/"),
        ("gymshark.com", "https://www.gymshark.com/"),
        ("lego.com", "https://www.lego.com/"),
        ("adidas.com", "https://www.adidas.com/"),
        ("patagonia.com", "https://www.patagonia.com/"),
        ("samsung.com", "https://www.samsung.com/"),
        ("ikea.com", "https://www.ikea.com/"),
        ("nike.com", "https://www.nike.com/"),
        ("asos.com", "https://www.asos.com/"),
        ("walmart.com", "https://www.walmart.com/"),
        ("target.com", "https://www.target.com/"),
        ("apple.com", "https://www.apple.com/"),
        ("amazon.com", "https://www.amazon.com/"),
        ("bestbuy.com", "https://www.bestbuy.com/"),
        ("wayfair.com", "https://www.wayfair.com/"),
        ("hoka.com", "https://www.hoka.com/"),
        ("underarmour.com", "https://www.underarmour.com/"),
        ("uniqlo.com", "https://www.uniqlo.com/"),
        ("sephora.com", "https://www.sephora.com/"),
        ("crateandbarrel.com", "https://www.crateandbarrel.com/"),
    ]
    discovered = research.get("candidates") or []
    fallback_candidates = [
        {
            "domain": domain, "url": url, "title": domain,
            "search_evidence": [], "evidence_level": "fallback_seed_unverified",
            "checkout_verified": False, "rank_score": 0,
            "rank_reason": "Fallback discovery seed only; live pages must be captured and reviewed.",
        }
        for domain, url in fallback_stores
    ]
    merged = {item.get("domain"): item for item in fallback_candidates}
    for item in discovered:
        merged.setdefault(item.get("domain"), item)
    research["fallback_used"] = True
    research["fallback_reason"] = (
        "Vetted storefront seeds are always blended with public search results; "
        "each selected site still requires live homepage and product-page capture."
    )
    research["discovered_candidate_count"] = len(discovered)
    research["candidates"] = list(merged.values())
    research["candidate_count"] = len(research["candidates"])
    report["store_discovery"] = research
    captures = capture_sites(research["candidates"], job, limit=20, target_seconds=float(DEFAULT_OUTPUT_SECONDS * 2))
    report["public_site_captures"] = captures
    qualified = [site for site in captures if len(site.get("pages", [])) >= 2]
    if len(qualified) < 2:
        diagnostics = [
            {
                "domain": site.get("domain"),
                "pages": [page.get("kind") for page in site.get("pages", [])],
                "error": site.get("capture_error"),
                "notes": site.get("capture_notes", [])[:3],
            }
            for site in captures
        ]
        raise RuntimeError(
            "Store capture gate failed: need 2 distinct stores with live home + product pages; "
            f"qualified={len(qualified)}, attempted={len(captures)}, diagnostics="
            + json.dumps(diagnostics[:20], ensure_ascii=True)
        )
    evidence = []
    for site in captures:
        for page_data in site.get("pages", []):
            evidence.append({"store": site.get("domain"), "url": page_data.get("url"),
                "finding": "Observed page title: " + str(page_data.get("title") or "untitled"),
                "scope": "visible public page only", "verified": True})
    report["verified_evidence"] = evidence
    state.complete("research_and_capture", {"captured_sites": len(captures), "evidence_items": len(evidence)})
    state.start("screenplay_and_visual_plan")

    screenplay = build_reference_driven_screenplay(
        semantic, transcript, args.new_title, evidence, target_duration_seconds=DEFAULT_OUTPUT_SECONDS
    )
    report["screenplay_validation"] = screenplay.get("validation")
    report["reference_mechanics_used"] = screenplay.get("reference_mechanics_used", [])
    (job / "screenplay.json").write_text(json.dumps(screenplay, indent=2), encoding="utf-8")
    scenes = screenplay["scenes"]
    state.complete("screenplay_and_visual_plan", {"scene_count": len(scenes), "spoken_words": screenplay.get("validation", {}).get("spoken_word_count")})
    state.start("audio_and_editing")
    script_parts = []
    for scene in scenes:
        if scene.get("host_dialogue"):
            script_parts.append(str(scene["host_dialogue"]).strip())
        if scene.get("narration"):
            script_parts.append(str(scene["narration"]).strip())
    script = "\n\n".join(script_parts)
    (job / "narration.txt").write_text(script, encoding="utf-8")
    voice = job / "narration.mp3"
    asyncio.run(make_voice(script, voice))

    def media_duration(asset: Path) -> float:
        media = json.loads(command(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(asset)], 60))
        return float(media.get("format", {}).get("duration") or 0)

    edl = build_scene_asset_plan(scenes, captures, evidence, job, media_duration)
    planned_duration = sum(float(item["duration_seconds"]) for item in edl)
    report["scene_asset_plan"] = [{"scene": i + 1, "asset": x["asset_path"], "evidence_domain": x.get("evidence_domain"), "evidence_match": x.get("evidence_match")} for i, x in enumerate(edl)]
    if not MIN_OUTPUT_SECONDS <= planned_duration <= MAX_OUTPUT_SECONDS:
        raise RuntimeError(f"Screenplay timeline is {planned_duration:.1f}s; expected {MIN_OUTPUT_SECONDS}–{MAX_OUTPUT_SECONDS}s.")
    sfx = synth_sfx(job)
    cues = []
    cue_cycle = {"impact":0, "whoosh":2, "tick":1, "riser":2, "comic":1, "payoff":3, "silence":None}
    cursor = 0.0
    for scene in scenes:
        sound_index = cue_cycle.get(scene.get("sfx", "whoosh"), 2)
        if sound_index is not None:
            cues.append({"asset_path": str(sfx[sound_index].relative_to(job)),
                "start_seconds": cursor + min(0.4, float(scene["duration_seconds"])/4),
                "gain": 0.10 if scene.get("sfx") in ("tick","comic") else 0.16})
        cursor += float(scene["duration_seconds"])
    voice_media = json.loads(command(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(voice)], 60))
    voice_seconds = float(voice_media.get("format", {}).get("duration") or 0)
    if voice_seconds < planned_duration * 0.65:
        raise RuntimeError(f"Voiceover is only {voice_seconds:.1f}s for a {planned_duration:.1f}s video; refusing to pad the rest with silence.")
    music = synth_music(job, planned_duration)
    render = render_vertical_video(job, edl, voiceover_path=str(voice.relative_to(job)),
        music_path=str(music.relative_to(job)), sound_effects=cues)
    report["render"] = render
    report["final_quality"] = inspect_final_video(job / render["output_file"], DEFAULT_OUTPUT_SECONDS)
    state.complete("audio_and_editing", {"output_file": render["output_file"], "duration_seconds": render.get("duration_seconds")})
    state.start("final_quality_review")
    state.complete("final_quality_review", report["final_quality"])
    if not MIN_OUTPUT_SECONDS <= float(render.get("duration_seconds") or 0) <= MAX_OUTPUT_SECONDS:
        raise RuntimeError(f"Rendered duration outside required 3-minute V2 range: {render.get('duration_seconds')}s.")
    report["status"] = "rendered"
    report["output_video"] = render["output_file"]
    report["publishable"] = False
    report["final_review_required"] = [
        "Review the complete MP4 and ensure all page recordings match the narration.",
        "Check brand/context accuracy and remove any irrelevant candidate.",
        "Review synthesized narration pronunciation and audio balance.",
        "No checkout submission, account access, payment or personal data entry was performed.",
    ]
    (job / "production_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"status": "rendered", "video": str(job / render["output_file"]), "report": str(job / "production_report.json")}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"PRODUCTION FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
