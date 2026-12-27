# Fast review for Shorts (owner decision, 2026-12-27)

This is the only page needed to review and release a Short. For Shorts it replaces the two-reviewer process, the approval sidecar and the evidence write-ups in QUALITY.md, EDITORIAL.md and compliance/README.md. Documentaries keep their existing process.

## Steps
1. Push the draft to `episodes/daily/qc-requests/`. Actions renders it and checks audio, captions, loudness, clip lengths, sources and duplicates. No AI needed.
2. Open the `compact-editorial-review` artifact. Read `passed`, `transcript` and `flagged_cues` in `review-summary.json`, the `hold` findings in `editorial-report.json`, and look at one image, `quick-check.jpg`. Open other files only if something there looks wrong. Previews made before this change have no `quick-check.jpg`; use the timeline sheets.
3. Answer three questions honestly. One reviewer, one pass; the producer may do it.
   - `facts_ok`: the main claims match the cited sources.
   - `rights_ok`: the source page allows this use, and the credit is present.
   - `looks_ok`: the picture matches the story, text is readable, nothing graphic or misleading.
4. If all three are true, commit one small ticket as `episodes/daily/queue/YYYY-MM-DD-HHMM.json` before the slot:

```json
{"id":"2026-12-29-1200","draft":"episodes/daily/qc-requests/NAME.json","preview_run_id":123456789,"reviewer":"one-pass review","checks":{"facts_ok":true,"rights_ok":true,"looks_ok":true},"notes":"optional, one line"}
```

`preview_run_id` is the Actions run that rendered that exact draft. Do not copy the script, voice, hashes or transcript. The `id` may be any free 0800, 1200 or 2100 slot, so a finished draft can fill any gap without another render or review. Commit one ticket at a time.

## What blocks a release
- The automatic audio and caption check did not pass, or the preview does not match the draft.
- Missing source, rights evidence, credit or claim source; no explanatory graphic at all.
- Duplicate title or script, or 80% reused footage.
- Any of the three answers is not true.

Everything else (shot length, cuts, number of graphics, style labels) is advice. Do not re-render for advice.

## Keep it cheap
- One repair attempt. If it still fails, use another draft.
- Do not re-check anything Actions already checked, and do not read old logs or other docs.
- Log one line per video: slot, status, YouTube link.
- Keep three Shorts scheduled ahead.
- Operations: one check a day, using the free `channel-health` report. Act only if a slot in the next 24 hours is not scheduled.
- Never answer true for something that was not checked, and never retry an uncertain upload.
