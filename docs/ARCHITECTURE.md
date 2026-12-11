# Echo Viral architecture

## Inputs
- The actual reference video file (required for timeline, visual and audio analysis).
- The new video title/concept (dynamic; no fixed template).

## Implemented stages
1. Media intake, file-extension and size checks.
2. FFprobe metadata: duration, dimensions, frame rate, codecs and audio presence.
3. FFmpeg scene-change candidate detection.
4. Timestamped frame sampling and audio extraction.
5. Optional local speech transcription with segment and word timestamps (faster-whisper).
6. Structured JSON report and e-commerce adaptation scaffold.

## Transcription configuration
- Default: `ECHO_TRANSCRIPTION=off`; no model is downloaded and core installation stays lightweight.
- Enable: set `ECHO_TRANSCRIPTION=local` and install `pip install -r requirements-transcription.txt`.
- Optional settings: `ECHO_WHISPER_MODEL=base`, `ECHO_WHISPER_DEVICE=cpu`, `ECHO_WHISPER_COMPUTE_TYPE=int8`.
- The selected model is downloaded on first use and cached in process memory. Model size affects download, RAM and processing time.
- Transcript segments and word timestamps are machine-generated; inspect names, numbers, accents and uncertain words.

## Next stages
- Multimodal review of sampled frames, dialogue, sound, overlays and scene meaning.
- Beat-by-beat reference blueprint with observed facts separated from inference.
- Real website discovery and evidence ledger (URL, timestamp, observed claim, source).
- Dynamic storyboard and shoot plan.
- Human reaction/footage intake, consent and provenance.
- Edit decision list, render adapter and QC.

## Provenance labels
Observed = directly visible/audible. Transcribed = machine transcript, may be wrong. Inferred = interpretation. Proposed = creative recommendation. Unverified = needs a human check.

## Non-negotiable accuracy
Do not invent website costs, revenue, traffic, conversion rates, product claims or reactions. A website's product price is not its development cost. Do not infer virality from editing patterns. If a reference beat has no honest e-commerce equivalent, redesign it rather than fabricate evidence.

## Rights and responsible capture
Process only media the operator has permission to use. Learn general narrative mechanics rather than copying distinctive dialogue or impersonating a creator. Respect site terms, access controls and privacy. No automated purchases, personal-data submissions, CAPTCHAs/access-control bypasses or load testing.
