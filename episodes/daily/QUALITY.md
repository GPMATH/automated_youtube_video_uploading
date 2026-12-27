> **Shorts from 2026-12-27: use [fast review](FAST_REVIEW.md) instead of the review, sidecar, repair, buffer and operations-check rules on this page.** Documentaries are unchanged.

# One Bolt Later editorial review protocol

The production agent prepares an original factual story with real, commercially usable footage. A separate reviewer independently evaluates the final rendered candidate before a public or scheduled upload. The publisher releases only an approved candidate. Do not treat the producer's self-check as independent approval.

## Review checklist

Review the complete candidate video (continuous playback or all frames and audio with an equivalent verified inspection), not only the script or a single thumbnail. Use the actual public title, description, captions, source footage, and inventory. Use primary sources where available.

| Key | Required evidence |
| --- | --- |
| `watched_full_preview` | Inspect the entire final rendered candidate, including opening, each transition, reveal, captions and end. Confirm the reviewed manifest describes the footage and exact edit. Hold if actual preview cannot be inspected. |
| `listened_full_audio` | Listen to the complete final audio. Verify it matches the intended narration and final cut. Reject clipping, unwanted audio, misread words, silence, or missing sections. |
| `facts_and_context` | Check material claims against independent reliable sources. Verify dates, numbers, species, location, causality and sequence. A visual must show what the narration claims or be clearly labeled illustrative. No misleading hooks, fabricated quotes or uncertain facts presented as settled. |
| `commercial_rights_and_attribution` | Document source page, actual asset URL, rights holder, applicable license or usage policy, commercial/derivative permissions, and required credit for each asset. Inspect for third-party elements, restricted logos, releases, privacy and trademarks. Check narration and any audio as well. If rights cannot be established, hold. |
| `captions_and_timing` | Check that captions match what is spoken, spelling and names are correct, timing and readability are good, and captions are not covered by the Shorts interface or clipped. |
| `visual_quality` | Check portrait composition, real source footage, relevant subject framing, contrast and clean transitions. Do not strip third-party watermarks or required attribution. No platform UI overlays or misleading reconstruction. Avoid added AI branding. |
| `audio_quality` | Narration sounds clear and natural, with sensible pacing and intelligible levels. No copyrighted music or third-party source audio unless specifically authorized. |
| `title_description_and_disclosure` | Check the title, description, required attribution, source links, disclosure that narration is AI-generated when applicable, and any required platform altered/synthetic-content setting. No misleading hashtags, metadata or unsupported claims. |
| `originality_and_inventory` | Compare prior published, queued and reserved episodes for repeated story, reveal, footage sections, and near-identical script. Each episode has an identifiable original explanation or insight and substantively different material. Respect the approved science, natural-world discovery, engineering and history coverage. |
| `advertiser_safety` | No graphic injuries or gore, gratuitous cruelty, disturbing thumbnails, profanity, unsafe instructions or harmful misinformation. Check current YouTube Community Guidelines and ad-friendly rules where relevant. Avoid sensationalizing distress. |

Do not pass a check unless its evidence has been examined. Missing access, missing rights evidence, conflicting sources, failed rendering or unclear inventory requires a hold. Approval does not guarantee monetization or compliance determinations by a platform.

## Workflow and redo

1. Producer reserves a distinctive episode and includes every footage source, source credit, rights evidence, factual citation, narrated script, caption timeline, title, description, and all render inputs in an individual manifest. Render a candidate with these inputs.
2. Independent reviewer checks the final candidate and compares against the manifest and inventory. Record issues with the specific time range, source or metadata field, why it fails, and exactly how to fix it.
3. Return `REDO` for fixable mistakes or `HOLD` for unverified rights, unreliable facts or missing evidence. The producer revises the candidate and regenerates the manifest digest, renders again and submits for a fresh independent review.
4. Only issue `APPROVED` when every required check is true and there are zero outstanding issues. Do not publish a rejected episode to fill a posting slot. Record a skipped slot if necessary instead.
5. The release system checks the review and manifest digest, revalidates the render, checks inventory for duplicates and schedules only the approved episode. Store the resulting YouTube ID, slot, approval and manifest in the release log. Any manifest change invalidates approval.

## Machine-readable approval

The individual episode's `review` object is embedded beside its approved content fields. Required check keys are exact, and values must be JSON booleans. The reviewer field must identify the separate reviewer. Use `manifest_digest(episode)` from `quality.py`, or SHA-256 of UTF-8 bytes from `json.dumps(episode_without_review, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)`. The lowercase hex digest binds all manifest fields, except the review object itself.

```json
{
  "reviewer": "independent-editorial-reviewer",
  "verdict": "APPROVED",
  "manifest_sha256": "<computed digest of this actual individual episode manifest>",
  "checks": {
    "watched_full_preview": true,
    "listened_full_audio": true,
    "facts_and_context": true,
    "commercial_rights_and_attribution": true,
    "captions_and_timing": true,
    "visual_quality": true,
    "audio_quality": true,
    "title_description_and_disclosure": true,
    "originality_and_inventory": true,
    "advertiser_safety": true
  },
  "issues": []
}
```

For a rejected video, use `REDO` or `HOLD`, set the failed checks false and include a nonempty issues list. Each issue should contain a check name, time range when applicable, factual or visual evidence, reason for rejection, and actionable correction. Keep that report for the producer. Do not pass it to the publisher.

The validator checks the approval structure and manifest fingerprint only. It cannot itself watch or listen, establish intellectual-property rights, prove reviewer independence, or verify factual claims. These tasks must actually be performed by an independent review agent before the approval is created. If the scheduling environment cannot perform that review, do not manufacture approval or publish.

## Owner-authorized fallback and one-time recovery — 2026-12-26
The owner authorizes objective measured QC when direct audio/video playback is unavailable. Do not claim listening or continuous playback. Direct review remains preferred. An independent reviewer must still verify sources, footage rights, title, inventory, frame composition, ad safety and factual claims, and inspect actual measurements. Use audio_qc.py against the exact final rendered preview and final manifest: local small.en faster-whisper (CPU, actual word timestamps, no script prompt), all spoken/caption words aligned, FFmpeg loudness/silence/peak/decode. If local ASR install/model unavailable, create one unique unapproved draft JSON under episodes/daily/qc-requests/ on main; audio-qc.yml renders and returns a report and preview, never publishes. Inspect the returned full transcript and all differences, terms, captions, and thresholds; objectively measured audio cannot prove naturalness or perfect pronunciation. Fail closed if significant terms are incorrect, evidence is missing, or thresholds fail. Revise and re-render/re-measure. The validated alternative review adds audio_mode=measured_asr_signal and audio_evidence (actual report), with listened_full_audio=false, plus the normal true checks except watched_full_preview can be false when visual_mode=timeline_frames and visual_evidence records actual per-shot/per-cue timeline frame inspection, at least one frame per second, full decode, and preview hash. Preserve actual independently checked evidence and reviewer identity; producer cannot approve own episode. All other checks still required. Objective QC is explicitly not human listening.
The owner additionally authorizes exactly two immediate catch-up releases for missed Dec 26 08:00 and 12:00 local slots, even after their scheduled times. Set release_mode=catchup on their manifests only, with IDs 2026-12-26-0800 and 2026-12-26-1200; same-day only, no duplicate, still require complete independent approval. Normal no-late-upload rule remains for all other dates/slots. Verify public state via YouTube receipt; if uncertain do not retry. Keep normal 21:00 slot and future schedule unchanged.
