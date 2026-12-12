from __future__ import annotations
import json, os, re, time
from typing import Any

def _spoken_word_count(beats: list[dict[str, Any]]) -> int:
    """Count narration and host dialogue only; captions and directions do not count."""
    return sum(
        len(re.findall(r"\b[\w’'-]+\b", str(beat.get("narration", "")) + " " + str(beat.get("host_dialogue", ""))))
        for beat in beats
    )


def _normalise_scene_durations(beats: list[dict[str, Any]], target_seconds: int) -> float:
    """Fit model-proposed scene lengths to the requested runtime without violating per-scene limits."""
    if not beats:
        raise RuntimeError("Screenplay contains no scenes.")
    if target_seconds < 4 * len(beats) or target_seconds > 30 * len(beats):
        raise RuntimeError(
            f"Cannot fit {target_seconds}s across {len(beats)} scenes within 4–30s per scene."
        )
    weights = []
    for index, beat in enumerate(beats, 1):
        try:
            value = float(beat.get("duration_seconds", 0))
        except (TypeError, ValueError):
            value = 0.0
        if not value > 0:
            raise RuntimeError(f"Scene {index} has an invalid proposed duration.")
        weights.append(value)

    remaining = float(target_seconds)
    active = set(range(len(beats)))
    fitted = [0.0] * len(beats)
    while active:
        weight_total = sum(weights[i] for i in active)
        if weight_total <= 0:
            raise RuntimeError("Screenplay duration weights are invalid.")
        capped = []
        proposals = {i: remaining * weights[i] / weight_total for i in active}
        for i, proposed in proposals.items():
            if proposed < 4.0:
                fitted[i] = 4.0
                capped.append(i)
            elif proposed > 30.0:
                fitted[i] = 30.0
                capped.append(i)
        if not capped:
            for i, proposed in proposals.items():
                fitted[i] = proposed
            break
        for i in capped:
            remaining -= fitted[i]
            active.remove(i)

    rounded = [round(value, 2) for value in fitted]
    correction = round(float(target_seconds) - sum(rounded), 2)
    for i in range(len(rounded) - 1, -1, -1):
        candidate = round(rounded[i] + correction, 2)
        if 4.0 <= candidate <= 30.0:
            rounded[i] = candidate
            correction = 0.0
            break
    if correction:
        raise RuntimeError("Could not distribute screenplay duration within scene limits.")
    for beat, duration in zip(beats, rounded):
        beat["duration_seconds"] = duration
    return sum(rounded)


def build_reference_driven_screenplay(reference_analysis:dict[str,Any], transcript:dict[str,Any], recreated_title:str, evidence:list[dict[str,Any]], target_duration_seconds:int=180)->dict[str,Any]:
    if not reference_analysis.get("semantic_understanding_complete"):
        raise RuntimeError("Full semantic reference analysis is mandatory; degraded metadata cannot drive a screenplay.")
    scenes=reference_analysis.get("scene_analysis",[])
    escalation=reference_analysis.get("escalation_analysis",{})
    if isinstance(escalation,list):
        stages=[item for item in escalation if isinstance(item,dict)]
    elif isinstance(escalation,dict):
        raw_stages=escalation.get("stages",[])
        stages=[item for item in raw_stages if isinstance(item,dict)] if isinstance(raw_stages,list) else []
    else:
        stages=[]
    if len(scenes)<8 or len(stages)<3:
        raise RuntimeError("Reference analysis lacks enough semantic scenes or escalation stages.")
    key=os.getenv("ECHO_GEMINI_API_KEY","").strip()
    if not key: raise RuntimeError("Gemini key missing: refusing to make a generic, non-reference-driven video.")
    from google import genai
    from google.genai import types
    transcript_text=" ".join(str(x.get("text","")) for x in transcript.get("segments",[]) if isinstance(x,dict))[:25000]
    prompt=f"""Act as showrunner and screen director. Create an original vertical YouTube challenge/comparison titled: {recreated_title}.
REFERENCE SEMANTIC SCENES: {json.dumps(scenes[:140],ensure_ascii=False)[:26000]}
REFERENCE ESCALATION STAGES: {json.dumps(stages[:20],ensure_ascii=False)[:14000]}
REFERENCE TRANSCRIPT (meaning only; paraphrase, do not copy): {transcript_text}
VERIFIED STORE EVIDENCE: {json.dumps(evidence[:35],ensure_ascii=False)[:10000]}
STRICTLY adapt observed reference mechanics: hook, chronological escalation, relative pacing, stakes, conversational energy, joke placement, pauses, reveals, visual grammar and payoff. Do not merely narrate website pages.
For this checkout comparison, make a progressive ladder from simplest observed experience to most involved observed experience. This is a creative comparison, NOT a real $100m transaction or build-cost claim. No invented prices, tiers, metrics, rankings, reviews, testimonials or reactions. Every factual claim must be in evidence; otherwise phrase as a test/question.
Write lively original host narration and scripted host/co-host banter, humour, callbacks and reactions (never present as real customer quotes). Every beat must teach, demonstrate, reveal or resolve something concrete.
RUNTIME AND SPOKEN-LENGTH REQUIREMENT: The finished timeline is {target_duration_seconds} seconds. Write at a natural 125-165 spoken words per minute. For this {target_duration_seconds}-second video, provide at least {max(60, int(target_duration_seconds * 2.1))} spoken words across narration + host_dialogue (target approximately 390-450 words for 180 seconds). Distribute spoken words across ALL scenes in proportion to scene duration; do not leave scenes with only a short sentence. For an approximately 20-second scene, write about 42-52 spoken words. Captions are NOT counted as spoken words. Do not return an outline or compressed summary.
No logo intro. Title premise in first 3 seconds. Use real browser evidence, close-ups, purposeful cuts, punch-ins, pauses, freeze frames, cursor focus, visible UI highlights, progress counter, stage cards, comparison layouts, kinetic text and payoff replay. No continuous scrolling.
Specify timed captions, separate headline, highlight target (only exact text present in evidence), pauses, transitions, SFX and music intensity. Include deliberate near-silence before reveals.
Create enough scenes to cover the requested {target_duration_seconds}s. Use 8-12 scenes, scene durations of 4-30 seconds, with a meaningful visual or story change in each. Spoken content must fit natural narration pace; do not pad with repetitive filler.
JSON only keys: title, reference_mechanics_used, acts, scenes, music_direction, quality_notes.
Each scene MUST include scene_number, act, duration_seconds, source_reference_start, source_reference_end, source_mechanic, story_purpose, visual_sequence (2-5 shot/edit actions), browser_evidence_index (integer/null), host_dialogue, narration, caption_lines (2-5 short lines), headline, highlight_text, pause_seconds (0-3), transition, sfx (impact/whoosh/tick/riser/comic/silence/payoff), music_energy (low/medium/high/drop).
Never copy distinctive source dialogue, creator identity, exact shots, signature graphics or music. Transfer broad mechanics only. No unsupported factual claims.""" 
    client=genai.Client(api_key=key); model=os.getenv("ECHO_GEMINI_MODEL","gemini-3.5-flash-lite")
    minimum_words=max(60, int(target_duration_seconds * 1.9))
    response=None; last=None; data={}; beats=[]; words=0; total=0.0
    for attempt in range(3):
        attempt_prompt=prompt
        if attempt:
            prior=json.dumps(data,ensure_ascii=False)
            current_words=words
            attempt_prompt=f"""Revise this screenplay JSON to satisfy the spoken runtime requirement. The previous draft contains only {current_words} spoken words; at least {minimum_words} are required for {target_duration_seconds} seconds at natural narration speed. Expand ONLY host_dialogue and narration with original, specific, useful spoken material distributed across scenes in proportion to duration. Preserve its reference-derived structure, facts, scene purposes, evidence indexes, visual directions, captions, and exact scene count. Do not add unsupported claims or repetitive filler. Keep every scene duration within 4-30 seconds and ensure their total is {target_duration_seconds} seconds. Return the complete corrected JSON with the same required keys and scene fields. Previous JSON: {prior}"""
        try:
            response=client.models.generate_content(model=model,contents=attempt_prompt,config=types.GenerateContentConfig(response_mime_type="application/json",temperature=0.45 if attempt else 0.65))
        except Exception as exc:
            last=exc
            if not any(x in str(exc).lower() for x in ("429","500","502","503","504","unavailable","resource_exhausted")): raise
            continue
        raw=(response.text or "").strip()
        if raw.startswith("```"): raw=raw.split("\n",1)[-1].rsplit("```",1)[0].strip()
        try:
            data=json.loads(raw)
        except Exception as exc:
            last=exc
            continue
        beats=data.get("scenes",[]) if isinstance(data,dict) else []
        if len(beats)<6:
            last=RuntimeError("Screenplay gate: fewer than 6 scenes.")
            continue
        total=_normalise_scene_durations(beats,target_duration_seconds)
        words=_spoken_word_count(beats)
        if abs(total-target_duration_seconds)>0.01:
            last=RuntimeError(f"Screenplay duration gate failed after normalization: {total:.2f}s; expected {target_duration_seconds}s.")
            continue
        if words < minimum_words:
            last=RuntimeError(f"Screenplay is too short: {words} spoken words; at least {minimum_words} required.")
            continue
        break
    else:
        raise RuntimeError(f"Screenplay generation could not meet the spoken-length requirement after 3 attempts: {last}")
    for i,x in enumerate(beats,1):
        for field in ("visual_sequence","caption_lines","headline","transition","sfx","music_energy","story_purpose"):
            if field not in x: raise RuntimeError(f"Scene {i} missing required direction: {field}")
        if not (x.get("narration") or x.get("host_dialogue")): raise RuntimeError(f"Scene {i} has no spoken content.")
        if not isinstance(x["caption_lines"],list) or not x["caption_lines"]: raise RuntimeError(f"Scene {i} has no captions.")
    data["validation"]={"scene_count":len(beats),"duration_seconds":round(total,2),"spoken_word_count":words,"reference_semantics_required":True,"passed":True}
    return data
