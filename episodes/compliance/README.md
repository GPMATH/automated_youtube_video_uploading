> **Shorts from 2026-12-27: use [fast review](../daily/FAST_REVIEW.md) instead of the review, sidecar, repair, buffer and operations-check rules on this page.** Documentaries are unchanged.

# Independent editorial compliance (One Bolt Later)

Internal quality controls, **not legal advice, legal clearance, or a monetization guarantee**. Official policy: https://support.google.com/youtube/answer/1311392 (original/authentic, varied substance, meaningful commentary or editing). YouTube does not mandate our shot lengths, graphics count, narrator rotation or upload frequency. Review the substance, not superficial novelty.

## Run the Python preflight

```sh
python episodes/compliance/audit.py --manifest PATH --out editorial-report.json
python episodes/compliance/audit.py --manifest PATH --require-approval --out editorial-release-report.json
python episodes/compliance/test_audit.py -v
```

Report-only always exits zero and writes `HOLD` or `PREFLIGHT_OK` as appropriate; fix every hold before release. Release mode exits nonzero on any unresolved hold. New requirements apply to episode IDs dated **2026-12-27 onward**; older immutable queue entries receive advisory reports only. `--root` supports local fixtures. Nothing in this script uploads content, calls an AI API, or certifies copyright rights. Reports exclude long narration bytes and actual scripts. Full technical evidence stays in the normal private preview/QC artifact.

## Manifest fields

Add to the parent manifest (Short or documentary):

```json
{
  "editorial": {
    "topic": "Specific scientific subject",
    "hook_style": "prediction challenge",
    "structure": "hypothesis, measurement, conclusion",
    "visual_style": "data_story",
    "narrator_id": "identified authorized preset",
    "delivery": "curious, restrained, deliberate emphasis",
    "thesis": "Specific original educational interpretation or creative contribution",
    "claims": [{"claim":"A factual statement", "source_refs":["https://example.org/study"]}]
  }
}
```

Every claim's evidence URL and every asset source page and precise credit must appear in the public description; SHA, direct media URL, and specific rights evidence remain required. Avoid generic metadata. Cite independent evidence where appropriate; a URL alone doesn't prove accuracy, authority or permission.

Add `graphics` to each Short manifest or each documentary chapter, local shot-relative time in seconds (within chapter timeline):

```json
{"graphics":[
  {"start":1,"end":4,"kind":"context","heading":"Test site","lines":["Measured depth: 100 m"],"source_ref":"https://example.org/study"},
  {"start":10,"end":14,"kind":"comparison","heading":"Measured travel","lines":["Trial A","Trial B"],"values":[10,20],"unit":"m","source_ref":"https://example.org/study"}
]}
```

Kinds: `context`, `comparison` (2 nonnegative finite values, 2 labels and unit), `mechanism` (2–3 short stage labels), `callout` (normalized `point:[x,y]` pointing to an actual feature; actual renderer requires .03–.97 x and .26–.68 y). Each requires heading, 1–3 labels, evidence URL and ≥1.5 seconds; use up to 15 seconds and nonoverlapping timelines. Require ≥2 distinct explanatory moments in Shorts / ≥6 across documentary chapters, each with ≥2 kinds. Relabeling the same graphic and adding mere captions/credits/promotions don't count. The renderer must actually show graphics and the independent reviewer must verify content and placement on the approved preview.

Default uninterrupted source shot cap: 5 seconds (Shorts), 8 seconds (documentary). Continuous same-SHA adjacent source-time intervals are treated as one shot unless the framing genuinely changes or an explanatory graphic changes at the boundary, including across chapters. A useful longer individual take may be exceptionable only if the graphic materially changes *within* it. No arbitrary splitting, cosmetic transformations, unnecessary zoom/cropping or disguising source credits.

## Exact-preview compliance sidecar

Before committing the release queue, save `episodes/compliance/approvals/<episode-id>.json` with:

```json
{
  "reviewer":"Independent editorial compliance reviewer",
  "verdict":"APPROVED",
  "issues":[],
  "manifest_sha256":"canonical quality.manifest_digest(manifest)",
  "preview_sha256":"exact SHA-256 from the independent technical quality review",
  "preview_run_id":123456789,
  "checks":{
    "original_research_and_commentary":true,
    "rights_and_traceability":true,
    "meaningful_visual_transformation":true,
    "channel_variation_and_inventory":true,
    "narration_and_delivery":true
  },
  "evidence":{
    "original_research_and_commentary":"Specific thesis and claim/source observations from this episode",
    "rights_and_traceability":"Specific documented source rights and credit inspection findings",
    "meaningful_visual_transformation":"Actual preview observations with times for useful visual explanations",
    "channel_variation_and_inventory":"Specific comparison with prior content and preflight findings",
    "narration_and_delivery":"Actual review mode, checked pronunciation, pacing and delivery evidence"
  },
  "exceptions":[]
}
```

Use a reviewer distinct from producer and independent technical quality reviewer. The quality review itself must explicitly approve the same canonical manifest and contain a positive `preview_run_id`, and matching exact `preview_sha256` (direct or measured evidence; all available hashes must agree). Do not fake direct listening, continuous playback, or legal certainty. The sidecar hash and Actions run prove linkage, not truth of a claim or independence of a named reviewer. The agent/human must actually perform and document the review.

`exceptions` can resolve only currently exceptionable hold findings (`finding_id` exact as in report, specific `reason` describing genuine editorial value). For example a documented long-form expansion may use an overlapping clip for a new explanation. Duplicate scripts/titles, missing research/graphics/rights fields, arbitrary split footage, wrong hashes or fabricated/absent approvals cannot be waived. Warnings must be assessed, not mechanically "fixed" by changing names/voices.

## Inventory methods and limits

Compare up to 30 recent approved queue entries (both formats; includes queued future episodes); exclude only the same episode ID. Read and verify documentary chapter hashes, and approved manifest digests. Detect exact normalized title or script and high script-trigram similarity, warn on similar title/hook text and recurring rhetorical patterns, compare declared style fields against recent same-format episodes. Quantify exact source SHA and source-time interval overlap (individual and aggregate; 80% internal hold on cross-episode overlap, reviewable exception for substantive expansion, 35% warning; these are not platform rules). Warn on source concentration and limited research sources. These deterministic checks cannot detect a re-encoded duplicate source, paraphrase with low lexical similarity, copied facts, untrue licenses, audio quality or actual graphic usefulness. Independent technical and editorial reviews remain necessary. Use the compact report to direct retrieval/inspection to flagged material rather than consuming model tokens on repetitive file transfers.


## Python production and review shortcuts

- `episodes/compliance/graphics.py` actually renders panels, proportional comparison bars, mechanism steps and callout brackets using FFmpeg ASS. Supported visual_style palettes: field_notes, investigation, data_story, contrast, mechanism, cinematic. Choose content-relevant layouts; avoid covering source logos, relevant subjects or captions. Landscape panels default to upper right to preserve common upper-left source marks; set optional graphic anchor left/right when the actual source requires a different placement. Review must explicitly verify that marks and subjects remain visible. The graphic labels are original factual explanations, not generated scenery.
- Batch fallback preparation: push **one** JSON request under `episodes/daily/preproduction-requests/` or `episodes/documentaries/preproduction-requests/`; shape follows documentary preproduction request: `{voice:"am_michael",sources:[{url,page,credit,rights_evidence}],chapters:[{chapter_title,lines:[...],voice:"af_bella",speed:1.0}]}`. Each source is fetched/hash-probed once and each chapter receives actual narration+draft timings and a receipt. No upload. Use only authorized narrator presets and rights-checked source URLs. Sound remains preferred where reliably available; do not bypass blocks.
- The Shorts objective QC and documentary preview workflows now generate a separate **compact-editorial-review** artifact (editorial-report.json, review-summary.json, timeline and graphic contact sheets, exact ASR reports, optional timing-repair suggestions). Download this compact evidence first, not voice base64 or hundreds of individual frames. Inspect all relevant contact sheets and evidence; fetch full MP4 when needed or if direct playback is possible. Technical hashes and frame sampling are automated, review remains actual human/agent judgment. Do not claim direct playback when unavailable.
- `caption_repair.py` proposes timing-only fixes when ASR is otherwise passing but cue timing is not. Apply proposal to a fresh draft, rehash exact chapter files/manifest, rerender and rerun QC; no automatic clearance. Never change spoken content from ASR alone.
- Release workflows for new IDs require distinct technical and editorial approval, exact preview artifact run ID and file SHA, no credentialed upload before verification. Shorts use `objective-qc-unapproved`, documentaries use `documentary-unapproved-preview` from approved run. Never edit/retry an uncertain publishing queue.
- `channel-health.yml` runs read-only twice daily and submits **channel-health** JSON artifact. It verifies actual channel visibility/schedules and reports anomalies; no paid AI calls, upload, deletion or engagement. Operations manager should consume the report (and existing release logs/artifacts only where needed), not redo every API check.
- Internal target starting Dec 27: up to three Shorts (08:00/12:00/21:00; count previously scheduled releases), documentaries unchanged at every other day 19:00. If quality is insufficient, skip. Weekly channel compliance reviewer should use a small rotating sample and flagged reports; separate per-release compliance reviewer remains mandatory (batch across candidates where possible).
