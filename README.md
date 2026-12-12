# Project Echo Viral

Reference-video intelligence → original e-commerce video production.

## Implemented
- FastAPI web interface and JSON API.
- Reference-video intake by direct upload or public Google Drive sharing link.
- FFprobe metadata and FFmpeg scene-change candidate detection.
- Timestamped frame sampling and audio extraction.
- Optional local speech-to-text with segment and word timestamps.
- Optional full-video multimodal analysis (scene-by-scene actions, camera framing, on-screen text, dialogue summaries, sound design, pacing and escalation) using Gemini.
- Time-coded reference timeline aligning scenes, frames and dialogue.
- Structured JSON report, source-paced escalation map, and timed e-commerce storyboard with shot directions and evidence gates.
- Optional DuckDuckGo-based public store discovery from the recreated title; candidates are leads, not verified checkout rankings.
- Source-escalation-driven edit decision list (EDL) that follows Gemini's actual stage count rather than forcing six beats.
- Retention-first script engine: original hook options, open-loop setup, checkpoint-by-checkpoint stakes progression, visual instructions, on-screen text, payoff, and explicit evidence gates.
- Expanded reference analysis for hook mechanics, curiosity gaps and payoffs, full stakes ladder, pattern interrupts, caption functions, pacing and low-energy intervals. Dialogue is paraphrased, never copied.
- Gated 9:16 FFmpeg render adapter for supplied, permission-cleared footage, optional voiceover and optional music.
- Manual GitHub Actions workflow to verify the Gemini API key without printing or exposing it.

## Run
Requires Python 3.11+, FFmpeg and FFprobe.
```bash
python -m venv .venv
pip install -r requirements.txt
pip install -r requirements-drive.txt
pip install -r requirements-research.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Open http://localhost:8000.

## Use a Google Drive video link
1. Upload the reference video to Google Drive.
2. Open Share → General access → Anyone with the link → Viewer.
3. Copy the link and paste it into Echo Viral's Google Drive link field.
4. Enter the original title and recreated title, then run analysis. Store/product URLs are not operator inputs; automatic store discovery is a later production stage.

Only public Drive file links are supported. Private links and folders are not. The server downloads the file into its job storage and enforces configured size and duration limits. Ensure adequate server disk space.

## Optional full-video semantic analysis
Install the optional SDK:
```bash
pip install -r requirements-multimodal.txt
```
Set `ECHO_GEMINI_API_KEY` as a server environment variable. Never commit the key or paste it into chat. Optional model setting: `ECHO_GEMINI_MODEL=gemini-2.5-flash`. When configured, Echo Viral uploads the reference video to Gemini, waits for processing, requests timestamped scene-by-scene visual/audio analysis and deletes the temporary provider file afterward. This sends the reference video to Google's Gemini service; use only video you are authorized to process. If the key is absent, the system reports semantic analysis as disabled rather than pretending it understood the footage.

### Verify the GitHub secret
The repository includes a manual workflow named **Gemini Key Verification**. In GitHub, open Actions → Gemini Key Verification → Run workflow. It uses the repository secret named `ECHO_GEMINI_API_KEY` to make a small text request to the configured Gemini model. The key is never printed. A successful run verifies that GitHub Actions can authenticate with Gemini; it does not configure a separately hosted web server. For a deployed server, add the same secret through that host's private environment-variable settings.

## Optional speech transcription
```bash
pip install -r requirements-transcription.txt
```
Set `ECHO_TRANSCRIPTION=local` before starting the server. Optional settings: `ECHO_WHISPER_MODEL=base`, `ECHO_WHISPER_DEVICE=cpu`, and `ECHO_WHISPER_COMPUTE_TYPE=int8`. The first run downloads the model. Transcripts are machine-generated and require review.

## API
- `GET /health`
- `POST /api/jobs/analyse` multipart fields: `reference_url` OR `video`, plus `new_title` and `reference_title`
- `GET /api/jobs/{job_id}`

The timeline aligns measurable scene candidates, sampled frames and overlapping transcript segments. The escalation mapper uses detected source chronology; Gemini can add semantic interpretation when enabled. Review confidence and uncertainties before production. Store discovery is implemented as a search-lead generator, not a checkout audit. The retention plan is returned under `production_package.retention_script`. Its narration lines are proposed original voiceover, not source quotes or real-person testimonials. It follows the analyzed reference's actual escalation stage count and leaves the result unresolved until verified checkout evidence exists. Hook options are framing devices, not proof of a result. The expanded Gemini analysis asks for timestamped curiosity gaps, payoffs, pattern interrupts, stakes changes and low-energy intervals. It does not estimate or guarantee audience retention.

The render adapter is available in `app/render.py` but requires reviewed EDL segments with real `asset_path` values. It assembles picture and optional audio; captions, factual verification, rights review and full-playback QC remain mandatory before publication. The system must not invent website facts, prices, metrics or genuine reactions.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).


## Echo Viral V2 production branch

The `echo-viral-v2` branch contains the first V2 production upgrades:
- Configurable short-form test runtime via `ECHO_TARGET_DURATION_SECONDS` (workflow currently tests 180 seconds).
- Reference-driven screenplay validation scaled to the requested runtime instead of a hard-coded 10–15-minute word-count gate.
- Focused homepage/product-page captures without dozens of repetitive scroll actions.
- Scene-to-recording assignment using the screenplay's `browser_evidence_index` and captured store domain where available.
- Durable stage ledger in `pipeline_state.json`.
- Final MP4 gate that requires an actual video stream, audio stream, vertical resolution and expected duration.
- Workflow preflight compilation and pytest checks before production.

Run **Build First Echo Viral Video** from Actions on branch `echo-viral-v2`, or push changes to that branch. The current automated test target is three minutes; longer formats should be enabled only after this first end-to-end test is reviewed. The final artifact is uploaded as `echo-viral-final-video`. Human review of the complete output, factual claims, captions and media rights is still required.
