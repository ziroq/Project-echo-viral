from __future__ import annotations
import json, os, re, shutil, subprocess, uuid
from pathlib import Path
from typing import Any
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from app.transcription import transcribe_audio
from app.drive import download_public_drive_video
from app.blueprint import build_reference_timeline
from app.storyboard import build_adaptation_storyboard
from app.escalation import build_escalation_plan
from app.multimodal import analyse_video_semantics
from app.research import discover_candidate_stores
from app.production import build_production_package

DATA = Path(os.getenv("ECHO_DATA_DIR", "./data")).resolve()
JOBS = DATA / "jobs"
JOBS.mkdir(parents=True, exist_ok=True)
MAX_MB = int(os.getenv("MAX_UPLOAD_MB", "1024"))
MAX_SECONDS = int(os.getenv("MAX_VIDEO_SECONDS", "7200"))
FRAME_STEP = max(1.0, float(os.getenv("FRAME_SAMPLE_SECONDS", "3")))
SCENE_THRESHOLD = min(.95, max(.05, float(os.getenv("SCENE_THRESHOLD", ".32"))))
EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
app = FastAPI(title="Echo Viral", version="0.6.0")


def binary(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"{name} is required and must be installed on PATH.")
    return found


def run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout or "Media processing failed")[-2500:])
    return p


def probe(path: Path) -> dict[str, Any]:
    p = run([binary("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], 120)
    d = json.loads(p.stdout)
    streams = d.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v:
        raise ValueError("File has no video stream.")
    duration = float(d.get("format", {}).get("duration") or v.get("duration") or 0)
    if duration <= 0:
        raise ValueError("Could not determine video duration.")
    if duration > MAX_SECONDS:
        raise ValueError(f"Video exceeds configured {MAX_SECONDS}-second limit.")
    return {
        "duration_seconds": round(duration, 3), "width": v.get("width"), "height": v.get("height"),
        "frame_rate": v.get("avg_frame_rate"), "video_codec": v.get("codec_name"),
        "audio_present": bool(a), "audio_codec": a.get("codec_name") if a else None,
        "container": d.get("format", {}).get("format_name"),
    }


def detect_scenes(path: Path, duration: float) -> list[dict[str, Any]]:
    expr = f"select='gt(scene,{SCENE_THRESHOLD})',showinfo"
    p = subprocess.run(
        [binary("ffmpeg"), "-hide_banner", "-i", str(path), "-vf", expr, "-an", "-f", "null", "-"],
        capture_output=True, text=True, timeout=900,
    )
    if p.returncode:
        raise RuntimeError((p.stderr or "Scene detection failed")[-2500:])
    marks = [0.0]
    for m in re.finditer(r"pts_time:([0-9]+(?:\\.[0-9]+)?)", p.stderr):
        t = float(m.group(1))
        if 0 < t < duration:
            marks.append(t)
    marks = sorted(set(round(t, 3) for t in marks))
    scenes = []
    for i, start in enumerate(marks):
        end = marks[i + 1] if i + 1 < len(marks) else duration
        if end > start:
            scenes.append({
                "index": i + 1, "start_seconds": start, "end_seconds": round(end, 3),
                "duration_seconds": round(end - start, 3),
            })
    return scenes


def analyse(path: Path, job_dir: Path, job_id: str, ref_title: str, new_title: str) -> dict[str, Any]:
    media = probe(path)
    scenes = detect_scenes(path, media["duration_seconds"])
    frames_dir = job_dir / "frames"
    frames_dir.mkdir(exist_ok=True)
    frames = []
    t = 0.0
    n = 0
    while t < media["duration_seconds"] and n < 400:
        target = frames_dir / f"frame_{n:04d}.jpg"
        run([
            binary("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}",
            "-i", str(path), "-frames:v", "1", "-q:v", "4", str(target),
        ], 120)
        if target.exists() and target.stat().st_size:
            frames.append({"timestamp_seconds": round(t, 3), "file": str(target.relative_to(job_dir))})
        t += FRAME_STEP
        n += 1

    audio_file = None
    transcript = {
        "status": "no_audio_stream", "provider": None, "language": None, "segments": [],
        "message": "The reference video has no audio stream.",
    }
    if media["audio_present"]:
        audio = job_dir / "reference_audio.wav"
        run([
            binary("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio),
        ])
        audio_file = audio.name
        transcript = transcribe_audio(audio)

    lengths = [s["duration_seconds"] for s in scenes]
    timeline = build_reference_timeline(scenes, frames, transcript)
    storyboard = build_adaptation_storyboard(new_title, timeline, target_duration_seconds=30)
    escalation = build_escalation_plan(ref_title, new_title, timeline)
    semantic_analysis = analyse_video_semantics(path, scenes, frames, transcript)
    if semantic_analysis.get("status") == "completed":
        escalation = semantic_analysis.get("escalation_analysis", escalation)
    store_research = discover_candidate_stores(new_title, limit=12)
    production_package = build_production_package(
        new_title, semantic_analysis, escalation, store_research, target_duration=60
    )
    report = {
        "job_id": job_id, "status": "completed", "reference_title": ref_title, "new_title": new_title,
        "media": media, "scenes": scenes, "frames": frames, "audio_file": audio_file,
        "transcript": transcript, "reference_timeline": timeline,
        "semantic_analysis": semantic_analysis,
        "store_research": store_research,
        "production_package": production_package,
        "blueprint": {
            "duration_seconds": media["duration_seconds"], "scene_count_detected": len(scenes),
            "average_scene_seconds": round(sum(lengths) / len(lengths), 3) if lengths else None,
            "shortest_scene_seconds": min(lengths) if lengths else None,
            "longest_scene_seconds": max(lengths) if lengths else None,
            "scene_detection_note": "Algorithmic visual-change candidates; semantic meaning and transitions require review.",
        },
        "adaptation": {
            "new_title": new_title, "status": "draft_scaffold_requires_reference_review",
            "storyboard": storyboard,
            "escalation_plan": escalation,
            "rules": [
                "Use the reference video’s verified escalation order; do not invent or flatten its stakes progression.",
                "Never invent website build costs, revenue, traffic or conversion data.",
                "Capture genuine reactions; never script a reaction and label it real.",
                "Transfer high-level storytelling functions, not distinctive dialogue or signature phrasing.",
            ],
        },
        "limitations": [
            "Transcription is optional and disabled by default; when enabled, machine transcripts require human review.",
            "When multimodal analysis is disabled or fails, no semantic claims are inferred from scene cuts alone.",
            "Scene cuts do not prove retention or virality.",
            "Real websites and all claims require a separate evidence-backed research stage.",
            "The storyboard is a production draft, not a completed or fact-checked video script.",
        ],
    }
    (job_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Echo Viral</title><style>*{box-sizing:border-box}body{margin:0;background:#080d17;color:#edf4ff;font:16px system-ui}main{max-width:850px;margin:5vh auto;padding:20px}.panel{background:#111b2b;border:1px solid #293950;border-radius:18px;padding:26px}h1{font-size:40px;margin:0}p{color:#adbed3;line-height:1.55}label{display:block;margin:18px 0 7px}input{width:100%;padding:13px;border:1px solid #34465e;border-radius:9px;background:#091321;color:white}button{margin-top:22px;padding:14px 22px;border:0;border-radius:9px;background:#00d8e8;color:#06141a;font-weight:800}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#070c14;padding:14px;border-radius:9px;max-height:480px;overflow:auto}</style></head><body><main><section class="panel"><h1>ECHO VIRAL</h1><p>Analyse actual reference footage, then build a distinct, evidence-led e-commerce adaptation.</p><form id="f"><label>Google Drive video sharing link</label><input name="reference_url" type="url" placeholder="https://drive.google.com/file/d/..." required><label>Original video title</label><input name="reference_title" required maxlength="240" placeholder="$1 Car vs $100,000,000 Car"><label>Recreated video title</label><input name="new_title" required minlength="3" maxlength="240" value="One Dollar Battles $100,000,000 Checkout Experience"><button id="b">RUN MEDIA ANALYSIS</button></form><p>Set the Drive file General access to Anyone with the link — Viewer. Only use media you have permission to process.</p><pre id="o">Ready.</pre></section></main><script>const f=document.getElementById('f'),b=document.getElementById('b'),o=document.getElementById('o');f.onsubmit=async e=>{e.preventDefault();b.disabled=true;o.textContent='Uploading and analysing…';try{let r=await fetch('/api/jobs/analyse',{method:'POST',body:new FormData(f)}),d=await r.json();o.textContent=JSON.stringify(d,null,2);if(!r.ok)throw Error(d.detail||'Analysis failed')}catch(x){o.textContent='ERROR: '+x.message}finally{b.disabled=false}}</script></body></html>"""


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "echo-viral", "version": "0.6.0"}


@app.post("/api/jobs/analyse")
async def create_job(
    video: UploadFile | None = File(None), reference_url: str = Form(""),
    new_title: str = Form(...), reference_title: str = Form(""),
) -> dict:
    if not new_title.strip() or len(new_title) > 240:
        raise HTTPException(400, "Enter a recreated video title up to 240 characters.")
    if not reference_title.strip() or len(reference_title) > 240:
        raise HTTPException(400, "Enter the original reference video title up to 240 characters.")
    has_upload = video is not None and bool(video.filename)
    has_link = bool(reference_url.strip())
    if has_upload == has_link:
        raise HTTPException(400, "Provide exactly one source: a video file or a Google Drive sharing link.")
    job_id = uuid.uuid4().hex
    job_dir = JOBS / job_id
    job_dir.mkdir()
    target = job_dir / "reference.mp4"
    try:
        if has_link:
            try:
                source = download_public_drive_video(reference_url, target, MAX_MB * 1024 * 1024)
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
            except RuntimeError as exc:
                message = str(exc)
                code = 503 if "not installed" in message else 422
                raise HTTPException(code, message) from exc
        else:
            assert video is not None
            ext = Path(video.filename or "").suffix.lower()
            if ext not in EXTENSIONS:
                raise HTTPException(415, "Unsupported video file type.")
            target = job_dir / f"reference{ext}"
            total = 0
            with target.open("wb") as out:
                while chunk := await video.read(1024 * 1024):
                    total += len(chunk)
                    if total > MAX_MB * 1024 * 1024:
                        raise HTTPException(413, f"Upload exceeds {MAX_MB} MB.")
                    out.write(chunk)
            if not total:
                raise HTTPException(400, "Uploaded file is empty.")
            source = {"provider": "direct_upload", "file_size_bytes": total}
        report = analyse(target, job_dir, job_id, reference_title.strip(), new_title.strip())
        report["source"] = source
        (job_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report
    except HTTPException:
        raise
    except Exception as exc:
        (job_dir / "error.json").write_text(json.dumps({"error": str(exc)}), encoding="utf-8")
        raise HTTPException(422, f"Analysis failed: {exc}") from exc
    finally:
        if video is not None:
            await video.close()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise HTTPException(400, "Invalid job ID.")
    p = JOBS / job_id / "report.json"
    if not p.exists():
        raise HTTPException(404, "Job not found.")
    return json.loads(p.read_text(encoding="utf-8"))
