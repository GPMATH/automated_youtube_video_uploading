# Shorts review

Shorts are now made, checked and scheduled automatically. Follow [CHATGPT.md](../../CHATGPT.md); nothing on this page needs to be done by hand.

What `autopilot.py` requires before it schedules a Short:
- voice, captions and loudness pass the measured check (caption timing is repaired once automatically);
- the AI reviewer finds every line supported by the source pages, no third-party rights notice, and pictures that match (wrong lines or clips are corrected once automatically);
- no duplicate title, script or footage; source, credit and fact links present.

If a check still fails, nothing is uploaded and the run says why. The reviewer model can be changed with the repository variable `REVIEW_MODEL`.

**Manual fallback** if the OpenAI credit runs out: a person checks the preview in the run's artifacts and commits `episodes/daily/queue/YYYY-MM-DD-HHMM.json`:
```json
{"id":"2026-12-29-1200","draft":"episodes/daily/qc-requests/NAME.json","preview_run_id":123456789,"reviewer":"name","checks":{"facts_ok":true,"rights_ok":true,"looks_ok":true}}
```
