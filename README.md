# Project Echo Viral

Reference-video intelligence → original e-commerce video production.

## Implemented foundation
- FastAPI web interface and JSON API.
- Reference-video upload and new-title input.
- FFprobe metadata inspection.
- FFmpeg scene-change candidate detection.
- Timestamped frame sampling and audio extraction.
- Optional local speech-to-text with timestamped segments and words.
- Structured JSON report and dynamic e-commerce adaptation scaffold.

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

## Optional speech transcription
The default is OFF so the basic app does not download a large speech model.
```bash
pip install -r requirements-transcription.txt
```
Set `ECHO_TRANSCRIPTION=local` in the environment before starting the server. Optional settings: `ECHO_WHISPER_MODEL=base`, `ECHO_WHISPER_DEVICE=cpu`, `ECHO_WHISPER_COMPUTE_TYPE=int8`. The first run downloads the model. CPU/RAM use and processing time depend on model size. Transcripts are machine-generated and must be reviewed.

## API
- `GET /health`
- `POST /api/jobs/analyse` multipart fields: `video`, `new_title`, optional `reference_title`
- `GET /api/jobs/{job_id}`

A title alone cannot reveal dialogue, editing, scenes or reactions. This build performs measurable media forensics and optional speech transcription; semantic video understanding, real-store research, full storyboard and rendering are later stages. It never invents website facts, prices, metrics or genuine reactions.

Only process source media you have permission to use. Learn general storytelling mechanics, not distinctive dialogue or creator identity. Respect website terms and privacy; no automated purchases, personal-data submissions or access-control bypass.

See docs/ARCHITECTURE.md.
