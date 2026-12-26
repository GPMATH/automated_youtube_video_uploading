# Nine regular public-release audit — independent ledger

**Target:** nine distinct verified regular public YouTube Shorts after Dec 26 recovery. **Latest check:** 2026-12-26 23:11:39 Europe/Vilnius (UTC+02). **Progress: 0/9.** Count by distinct actual public video IDs, not upload attempts or private scheduled videos. From Dec 27: up to three releases per date (08:00/12:00/21:00); retain already scheduled prior slots if they become public. Exclude catch-ups 2026-12-26-0800/1200, Dec 25 baseline, and documentaries. Extend until nine qualifying public IDs; do not backfill, publish, or retry via this audit.

## Regular slot ledger (Europe/Vilnius)

| Expected slot / episode ID | State | Video ID | Actual public time | Root cause / repair |
|---|---|---|---|---|
| 2026-12-26 21:00 / 2026-12-26-2100 | CONFIRMED MISS (no_queue) | — | — | No approved queue file or matching video at 23:11. Earlier producer HOLD and independent review shortage documented; specific post-recovery cause not established, not an upload failure. Skip late backfill. Operations/producer to ensure earliest future eligible slot has approved candidate and verified receipt. |
| 2026-12-27 08:00 / 2026-12-27-0800 | Not prepared | — | — | Future; morning cadence restored, producer run pending. |
| 2026-12-27 12:00 / 2026-12-27-1200 | Not prepared | — | — | Future. |
| 2026-12-27 21:00 / 2026-12-27-2100 | Not prepared | — | — | Future. |
| 2026-12-28 08:00 / 2026-12-28-0800 | Not prepared | — | — | Future. |
| 2026-12-28 12:00 / 2026-12-28-1200 | Not prepared | — | — | Future. |
| 2026-12-28 21:00 / 2026-12-28-2100 | Not prepared | — | — | Future. |
| 2026-12-29 08:00 / 2026-12-29-0800 | Future; not checked | — | — | Outside latest report horizon. |
| 2026-12-29 12:00 / 2026-12-29-1200 | Future; not checked | — | — | Same. |
| 2026-12-29 21:00 / 2026-12-29-2100 | Future; not checked | — | — | Same. |

**Evidence:** latest successful [read-only Python channel-health run 52009285199](https://github.com/GPMATH/automated_youtube_video_uploading/actions/runs/52009285199), artifact 17935812960, checked at 23:11:39.913499+02, expected channel UCFl7kh850ws6CjGeU84ISdw. Its sole anomaly is 2026-12-26-2100 with queue_file=false, videos=[]; all six Dec 27–28 future Short slots are not_prepared. Health report alone is not proof of editorial or technical quality. No new public qualifying IDs or regular schedule receipts present in latest artifact inventory. No new technical/editorial review required by audit.

## Exclusions / verified recovery receipts

| Episode ID | Actual public time | Public YouTube ID | Receipt |
|---|---|---|---|
| 2026-12-26-0800 (catch-up) | Dec 26 12:22:52 | [prlwsoo6M2Q](https://youtube.com/shorts/prlwsoo6M2Q) | [51933990786](https://github.com/GPMATH/automated_youtube_video_uploading/actions/runs/51933990786), artifact 17906921000 (API-confirmed public at 12:22:24); reverified by latest health |
| 2026-12-26-1200 (catch-up) | Dec 26 12:19:54 | [a2hrbbDGJ98](https://youtube.com/shorts/a2hrbbDGJ98) | [51933677465](https://github.com/GPMATH/automated_youtube_video_uploading/actions/runs/51933677465), artifact 17906980286 (API-confirmed public at 12:19:29); reverified by latest health |

Baseline Dec 25 IDs PUT6nkF7_Z8 and B-Qly7vm5pI excluded. Documentary VzIsn0_sbhg public, excluded (not a Short). Prior detailed technical recovery evidence and checkpoint remain available in [previous ledger version](https://github.com/GPMATH/automated_youtube_video_uploading/blob/1a34b41b5f25bbf1dbe234c3e30498d6f25f232e/episodes/daily/logs/nine-release-audit.md); no duplicated review.

## Operations / producer handoff — Dec 26 23:15
- Confirmed Dec 26 21:00 missed; no late upload, no retry. Dec 27 cadence is restored in recent repository commits ([43e8872f](https://github.com/GPMATH/automated_youtube_video_uploading/commit/43e8872f0b1dc72bbde36755dd3275c50630e977) and preceding related commits). Restoration fixes cadence configuration, not today's missed release or future inventory.
- Read [producer Dec 26 log](https://github.com/GPMATH/automated_youtube_video_uploading/blob/main/episodes/daily/logs/2026-12-26.md), [operations Dec 26 log](https://github.com/GPMATH/automated_youtube_video_uploading/blob/main/episodes/daily/logs/manager-2026-12-26-1035.md), and latest health before work. Both producer and operations tasks are enabled. No newer dated log found. Dec 27 08:00 is at risk without approved reserve; pending production batch should prioritize earliest unoccupied future slot, then remaining qualified slots. Require separate technical and editorial approval and actual schedule receipts; no bypass, late posts, or duplicate catch-ups.
- Audit remains active, no paid API or publishing. Next check use latest health and verified receipts only; record any public IDs and actual/expected times, flag new confirmed anomalies, extend beyond Dec 29 if needed.
