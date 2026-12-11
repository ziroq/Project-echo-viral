# Project Echo Viral

Reference-video intelligence → original e-commerce video production.

## First working build
- FastAPI web interface and JSON API.
- Upload a reference video and enter the new video title.
- FFprobe metadata inspection.
- FFmpeg scene-change candidate detection.
- Timestamped frame sampling and audio extraction.
- Structured JSON report and per-job artifacts.
- Dynamic adaptation scaffold with evidence and honesty rules.

## Run
Requires Python 3.11+, FFmpeg and FFprobe on PATH.
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Open http://localhost:8000.

## API
- `GET /health`
- `POST /api/jobs/analyse` multipart fields: `video`, `new_title`, optional `reference_title`
- `GET /api/jobs/{job_id}`

A title alone cannot reveal dialogue, editing, scenes or reactions. This build performs measurable media forensics; semantic video understanding, transcript alignment, real-store research and rendering are explicit next stages. It never invents website facts, prices, metrics or genuine reactions.

Only process source media you have permission to use. Learn general storytelling mechanics, not distinctive dialogue or creator identity. Respect website terms and privacy; no automated purchases, personal-data submissions or access-control bypass.

See docs/ARCHITECTURE.md.