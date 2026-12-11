# Echo Viral architecture

## Operator inputs
- Original reference video title.
- Recreated video title/concept.
- Reference video (public Google Drive link or direct upload).
- Store/product URLs are not operator inputs; the intended research stage discovers candidate stores automatically.

## Implemented pipeline
1. Media intake with file extension, size and duration checks.
2. Google Drive public-link validation and download (optional dependency).
3. FFprobe metadata: duration, dimensions, frame rate, codecs and audio presence.
4. FFmpeg scene-change candidate detection.
5. Timestamped frame sampling and audio extraction.
6. Optional local speech transcription with segment and word timestamps (faster-whisper).
7. Time-coded reference timeline joining scene boundaries, sampled frames and overlapping transcript segments.
8. Source-paced escalation scaffold that partitions the reference timeline into ordered stages; semantic meaning is deliberately left unverified.\n9. Six-beat starter storyboard with shot directions, asset requirements and fact/rights quality gates.\n9. Structured JSON report containing the reference timeline and storyboard.

## Google Drive intake
- Install `pip install -r requirements-drive.txt`.
- In Drive, set General access to **Anyone with the link — Viewer**.
- Paste a supported HTTPS Google Drive file-sharing link into the app.
- Only public link-shared files are supported. Private files, sign-in-required links, folders and access-control bypasses are not supported.
- The downloaded file is stored in the job's data directory and is subject to `MAX_UPLOAD_MB` and `MAX_VIDEO_SECONDS`.
- The server must have enough temporary disk space for the configured maximum file size. Use a trusted deployment and remove old job data according to a retention policy.

## Transcription configuration
- Default: `ECHO_TRANSCRIPTION=off`; no model is downloaded.
- Enable: set `ECHO_TRANSCRIPTION=local` and install `pip install -r requirements-transcription.txt`.
- Optional settings: `ECHO_WHISPER_MODEL=base`, `ECHO_WHISPER_DEVICE=cpu`, `ECHO_WHISPER_COMPUTE_TYPE=int8`.
- Model download, RAM and processing time depend on selected size.
- Transcript segments and word timestamps are machine-generated; inspect names, numbers, accents and uncertain words.

## Evidence and limitations
The reference timeline is a structured review aid, not full semantic video understanding. Scene boundaries are algorithmic visual-change candidates; sampled frames are not automatically interpreted. Dialogue is machine-transcribed only when enabled. Human review is still needed to label visible actions, overlays, music, sound effects, reactions and storytelling function.

Provenance labels: Observed = directly visible/audible; Transcribed = machine transcript, may be wrong; Inferred = interpretation; Proposed = creative recommendation; Unverified = needs human check.

Do not invent website costs, revenue, traffic, conversion rates, product claims or reactions. A product price is not a website development cost. Do not infer virality from editing patterns. If a reference beat has no honest e-commerce equivalent, redesign it rather than fabricate evidence.

## Next stages
- Multimodal frame/audio interpretation with an explicitly configured provider.
- Evidence-backed public store research.
- Multimodal frame/audio interpretation with an explicitly configured provider.\n- Evidence-backed public store research.\n- Shoot plan, footage/reaction intake with consent and provenance.\n- Edit decision list, render adapter and quality control.
- Footage/reaction intake with consent and provenance.
- Edit decision list, render adapter and quality control.

## Rights and responsible capture
Process only source media you have permission to use. Learn general narrative mechanics rather than copying distinctive dialogue or impersonating a creator. Respect website terms, access controls and privacy. No automated purchases, personal-data submissions, CAPTCHA/access-control bypasses or load testing.
