# Echo Viral architecture

## Operator intake
Exactly three operator inputs:
1. Original reference video title.
2. Recreated video title.
3. Reference video by public Google Drive link or direct upload.

No store/product URL fields. Store candidates are discovered from the recreated title.

## Pipeline
1. Validate and ingest the reference media.
2. Probe media metadata and enforce duration limits.
3. Detect candidate visual cuts, sample frames and extract audio.
4. Optionally transcribe speech locally.
5. Optionally send the full reference video to Gemini for timestamped multimodal scene analysis.
6. Build a reference timeline and evidence-labelled scene analysis.
7. Classify the actual video format and extract its objective, method, constraints, central question, resolution and audience-value moments.
8. Build escalation stages from Gemini's observed escalation count and sequence; do not force six beats.
8. Discover candidate e-commerce domains from public search results.
9. Build an EDL aligned to source escalation stages and target video duration.
10. Supply reviewed, permission-cleared product/store footage, voiceover and licensed/original music.
11. Render 1080x1920 MP4 through the FFmpeg adapter.
12. Generate a story spine that preserves the source format and requires each beat to deliver information, demonstration, progress or a meaningful reveal.
13. Perform caption timing, factual, rights and full-playback quality checks before publication.

## Current implementation status
- Media intake, FFprobe/FFmpeg analysis, Drive download, optional transcription, Gemini integration, source timeline, heuristic store discovery, source-paced EDL generation, retention script, story-aware SFX cue sheet, universal format routing and a gated vertical render adapter exist.
- Store discovery returns search-result leads only. It does not prove a store is reputable, its checkout is usable, or its prices/shipping/discounts are accurate.
- The renderer assembles supplied video assets. It does not autonomously film stores/products, create authentic reactions, synthesize voiceover, burn timed captions, or certify that an export is publishable.
- A complete post-ready video therefore requires real approved footage/assets and review. No fake checkout metrics, testimonials, customer reactions, prices or development costs are generated.

## Optional dependencies
- Drive: `pip install -r requirements-drive.txt`
- Local transcription: `pip install -r requirements-transcription.txt`
- Gemini video understanding: `pip install -r requirements-multimodal.txt`
- Public store search: `pip install -r requirements-research.txt`
- Media tools: FFmpeg and FFprobe must be installed on the server.

## Gemini
Set `ECHO_GEMINI_API_KEY` as a private server environment variable. Never commit it or paste it into chat. Gemini receives the full reference video when enabled. Only process media you are authorized to upload. The uploaded provider file is deleted after processing where possible.

## Store research
The search adapter derives queries from the recreated title and collects candidate domains, result titles, snippets and source URLs. Scores are heuristic relevance scores, not store quality or checkout scores. The system does not submit forms, make purchases, bypass CAPTCHA, or access private areas.

## Edit decision list and rendering
`app/production.py` builds the EDL using the source's actual analyzed escalation-stage count and order. Each segment requires a reviewed asset path and factual evidence. `app/render.py` creates a vertical 1080x1920, 30fps MP4 from supplied assets, with optional narration and background music. It rejects paths outside the job directory and validates the resulting MP4 with FFprobe.

The renderer burns supplied timed captions and can mix narration, licensed background music and individually timed SFX. It does not generate those media assets. The sound-design module produces an editable cue sheet, not audio files. Full playback, rights and claim checks are still required.

## Evidence and rights
Observed means directly visible/audible; transcribed means machine-generated and reviewable; inferred means interpretation; proposed means new creative direction; unverified means not publishable as fact. Transfer general pacing and escalation principles, not MrBeast's identity, distinctive dialogue, exact shots, signature graphics or music. Use only footage, audio and images with permission.


## Universal format routing and viewer value
The semantic analyzer classifies supported formats such as challenge, documentary, tutorial, review, comparison, experiment, story, explainer, interview, product demo, investigation, travel and reaction. Classification comes from analyzed content, not the title. `app/universal_story.py` preserves the detected format and source stage order. Every adaptation beat must teach, demonstrate, reveal or resolve something concrete; the system must not force every source into a challenge or ecommerce template.

## Sound design
`app/sound_design.py` creates a timed cue sheet for hook impacts, motivated transitions, progress ticks, tension pulses, comic stings and payoff hits. The cues require original or licensed sound files before rendering. Silence is used intentionally; sound effects are not placed continuously or randomly. The renderer mixes only supplied audio assets.

## Real websites and sandbox testing
Public websites are used for genuine audience value and factual demonstrations. Public observation is limited to ordinary low-rate page visits and visible evidence; no automated stress testing, form submission, purchases, account access or CAPTCHA bypass against third-party sites. Load and stress tests belong only on infrastructure the operator owns or has explicit written authorization to test, preferably a separate staging/sandbox deployment with controlled test data and strict rate/concurrency limits.
