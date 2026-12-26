# Nine regular public-release audit — independent ledger

**Audit start:** 2026-12-26 12:11 Europe/Vilnius (UTC+02). **Latest check:** 2026-12-26 12:14. Target = nine distinct, verified *regular* public YouTube IDs after the owner's Dec 26 recovery request, not merely nine scheduled attempts; extend the slot table as necessary until nine IDs are verified. Two one-time catch-ups are recorded separately and excluded. Prior baseline ocean videos also excluded. No upload or retry is authorized by this ledger.

## Summary
- Regular verified public: **0/9**; confirmed scheduled: 0; regular duplicate/failed publishing attempts observed: 0. No daily release Actions runs and queue directory returned 404 twice. This is not proof of no independently/manually scheduled private videos.
- Dec 26 08:00 and 12:00 were missed according to producer/manager HOLD and fresh channel/Actions checks. Treat them as pre-audit incident/baseline until exact recovery ordering is reconciled; first still-future regular slot at start is Dec 26 21:00. Do not silently backfill regular slots.
- Producer and operations tasks both enabled; latest producer run completed 02:03 local with HOLD; operations run completed 10:36 local with fixed narration, real preview v2 still HOLD. No apparent ordinary producer in progress. A concurrent foreground recovery effort has fresh commits; do not race or submit duplicate narration/queue files.
- Public evidence at 12:12: direct HTTP 200 on channel Shorts page and on both watch pages, player status OK, correct channel ID, isPrivate=false, isUnlisted=false. Latest visible IDs are only the baseline listed below. No new public release present. Actual streaming playback not performed (page metadata/playability only); no Studio analytics access.

## Regular slot ledger (Europe/Vilnius)
No actual time, delay, approval method, QC or video ID can be attributed to an unpublished slot. Upcoming statuses HOLD/UNCONFIRMED are distinct from a YouTube-confirmed schedule. A past HOLD without public receipt is a MISS, not a workflow publishing failure. Preserve evidence and extend as needed.

| Planned local slot | State | Video ID | Actual public time | Delay | Approval method / QC | Root cause / correction |
|---|---|---|---|---|---|---|
| 2026-12-26 08:00 | MISSED (pre-audit) | — | — | — | HOLD | Sound unavailable, no independent complete preview; backup narration restored later. |
| 2026-12-26 12:00 | MISSED (at audit start) | — | — | — | HOLD | No compliant approved/scheduled candidate; objective fallback under development. |
| 2026-12-26 21:00 | HOLD/unconfirmed future | — | — | — | Not approved | Resolve exact-cut objective QC and remaining editorial checks; coordinate catch-ups, reconcile slot/cap. |
| 2026-12-27 08:00 | HOLD/unconfirmed future | — | — | — | Not approved | Pillow-lava draft provisionally date-bound, not reservation; never publish without complete review and schedule reconciliation. |
| 2026-12-27 12:00 | Unconfirmed future | — | — | — | — | Verify inventory and schedule receipt. |
| 2026-12-27 21:00 | Unconfirmed future | — | — | — | — | Same. |
| 2026-12-28 08:00 | Unconfirmed future | — | — | — | — | Same. |
| 2026-12-28 12:00 | Unconfirmed future | — | — | — | — | Same. |
| 2026-12-28 21:00 | Unconfirmed future | — | — | — | — | Same. |
| 2026-12-29 08:00 | Unconfirmed future | — | — | — | — | Same. |
| 2026-12-29 12:00 | Unconfirmed future | — | — | — | — | Same. |

### Two recovery releases (not part of 9)
| Recovery item | Public ID | State | Evidence |
|---|---|---|---|
| Catch-up 1 | — | HOLD/unverified | Pillow-lava candidate exists, no approved queue/receipt/public ID. Exact mapping not yet established. |
| Catch-up 2 | — | HOLD/unverified | Octopus candidate exists, no approved queue/receipt/public ID. Exact mapping not yet established. |

Do not confuse the two **Dec 25** previously public ocean Shorts with the newly requested Dec 26 catch-ups:
| Baseline ID | Title | Public time Europe/Vilnius | Views at 12:12 Dec 26 | Duration |
|---|---|---|---:|---:|
| [PUT6nkF7_Z8](https://www.youtube.com/watch?v=PUT6nkF7_Z8) | Which Fish Is Hunting the Sharks? #Shorts | Dec 25 17:53:23 | 1,552 | 34s |
| [B-Qly7vm5pI](https://www.youtube.com/watch?v=B-Qly7vm5pI) | How Did This Lobster Catch a Squid? #Shorts | Dec 25 17:53:25 | 2,728 | 32s |

Watch metadata includes NOAA credits, linked sources and AI-generated narration disclosure. Counts are page snapshots, not retention or analytics. [Channel](https://www.youtube.com/channel/UCFl7kh850ws6CjGeU84ISdw/shorts); [Dec 25 one-time workflow](https://github.com/GPMATH/automated_youtube_video_uploading/actions/runs/51810076394).

## Objective technical preflight / handoff to producer and operations manager
Owner expressly permits independent objective ASR/timing/signal QC where direct listening is unavailable; this is not a waiver of all other editorial/rights checks. At 12:13 the foreground recovery effort added audio_qc.py (bd0441ea) and fixed FFmpeg PCM input (73d70f3f). Audit independently reproduced the PyAV metadata_errors mismatch, then bypassed it safely by decoding exact audio to mono 16 kHz PCM with FFmpeg and feeding an ndarray to local faster-whisper small.en (CPU int8, no paid API). This proves objective transcription works. Do not claim direct listening or turn `listened_full_audio` true when no listening occurred; make the fallback method explicit in approval protocol and ensure validation binds evidence to exact final audio/video manifest and independent reviewer. Existing QUALITY.md still required listening at read time; foreground work may update it. Do not overwrite that concurrent work.

**Pillow-lava exact draft narration only**, not final rendered MP4: Ogg SHA256 5d48e9d0a87d3ef70b79ec053d378e56923b896025c648f14e79bc939196a19a agrees with recovery log. FFmpeg full decode 35.995s, -25.96 LUFS integrated, -6.55 dBTP, -26.71 dBFS RMS, longest silence at -40 dB approximately .927s, no NaNs/Infs. Unprompted local ASR word timing (beam 5, previous-text conditioning off): normalized 80 words, 1 substitution, WER 1.25%, coverage 98.75%, minimum cue match 88.89%, estimated worst caption boundary discrepancy .835 s (word 'More' alignment around 28.18–29.50; check actual signal onset ~29.34). Scientific term 'crust' decoded as 'crest' at 25.20–25.40 with .93 probability: investigate pronunciation and rerender/recheck if needed; do not ignore just because WER low. Final mix may be normalized differently; measure on EXACT rendered video, not this source. No independent complete final-media approval issued by audit. Prior reviewer fixed two clipped captions in V2 but HOLD remained for audio/full review.

Octopus request non-publishing [run 51932861802](https://github.com/GPMATH/automated_youtube_video_uploading/actions/runs/51932861802) rechecked from in progress to success at 12:13; it is narration only, not a release. Use its existing artifact, do not request duplicate. Pillow-lava [run 51911146975](https://github.com/GPMATH/automated_youtube_video_uploading/actions/runs/51911146975) success; smoke test [51910918413](https://github.com/GPMATH/automated_youtube_video_uploading/actions/runs/51910918413) success. Existing draft inventory: pillow-lava and octopus nursery; source and factual review remains required for both.

### Coordination and next action
Foreground recovery is actively implementing objective gate and preparing two distinct catch-ups. Producer/manager: read this ledger and foreground logs before work; reconcile public IDs, receipts and private scheduled slots, and use only future regular slots; count daily cap and keep catch-ups explicitly tagged separately. If catch-up upload might have completed, STOP before retry. Use a separate independent reviewer to check exact preview with authorized fallback, full visual inspection and rights/facts/metadata/inventory checklist, recording QC evidence hashes and method. Recheck queue and latest Actions after any fixes. No paid service, no live queue write or upload by audit; €0. Next audit: verify foreground recovery outcomes, check fresh public watch metadata and receipts, update persistent ledger (same path) without adding duplicate IDs.

Evidence: [producer log](https://github.com/GPMATH/automated_youtube_video_uploading/blob/main/episodes/daily/logs/2026-12-26.md), [operations log](https://github.com/GPMATH/automated_youtube_video_uploading/blob/main/episodes/daily/logs/manager-2026-12-26-1035.md), [narration recovery](https://github.com/GPMATH/automated_youtube_video_uploading/blob/main/episodes/daily/logs/recovery-2026-12-26-narration.md), [objective QC code](https://github.com/GPMATH/automated_youtube_video_uploading/blob/73d70f3fb67180737252540bd6c2a2fe80081bb6/episodes/daily/audio_qc.py), [all Actions](https://github.com/GPMATH/automated_youtube_video_uploading/actions).
