"""Offline tests: slots, automatic fixes, and that nothing doubtful is released."""
import json, os, subprocess, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import autopilot as ap, pipeline, quality
import test_audit

OK = {"lines": [], "wrong": [], "facts_ok": True, "title_ok": True, "rights_ok": True, "looks_ok": True, "rights_reason": "", "looks_reason": "", "problems": []}
at = lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=pipeline.TZ)

class TestAutopilot(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.tmp = Path(t.name)
    def test_next_free_slot(self):
        with patch.object(ap, "QUEUE", self.tmp):
            with patch.object(ap.channel_status, "ACTIVE_SLOTS", ("2100",)):  # one Short a day
                self.assertEqual(ap.free_slot(None, at("2027-01-05 07:45")), "2027-01-05-2100"); self.assertEqual(ap.free_slot(None, at("2027-01-05 20:45")), "2027-01-06-2100")
                self.assertEqual([x[1] for x in ap.channel_status.expected(at("2027-01-05 09:00")) if x[0] == "daily"][-1:], ["2027-01-07-2100"])
        with patch.object(ap, "QUEUE", self.tmp), patch.object(ap.channel_status, "ACTIVE_SLOTS", ("0800", "1200", "2100")):
            self.assertEqual(ap.free_slot(None, at("2027-01-05 07:45")), "2027-01-05-1200")  # too late for 08:00
            (self.tmp / "2027-01-05-1200.json").write_text("{}")
            self.assertEqual(ap.free_slot("2027-01-05-1200", at("2027-01-05 09:00")), "2027-01-05-2100")
            self.assertEqual(ap.free_slot("2027-01-06-0800", at("2027-01-05 09:00")), "2027-01-06-0800")
            self.assertEqual(ap.free_slot("2027-01-01-0800", at("2027-01-05 09:00")), "2027-01-05-2100")
    def answer(self, verdicts, **kw):
        return {"lines": [{"line": i, "verdict": v, "why": "w", "fix": "Better line." if v == "wrong" else ""} for i, v in enumerate(verdicts)], "title_ok": True, "rights_ok": True, "rights_reason": "", "looks_ok": True, "looks_reason": "", **kw}
    def judge(self, reply, page="text"):
        d = {**test_audit.fixture(), "captions": [{"text": "One."}, {"text": "Two."}]}
        with patch.object(ap, "ask", lambda *a, **k: reply), patch.object(ap, "page_text", lambda u: page): return ap.review(d)
    def test_review_is_strict(self):
        self.assertEqual(self.judge(self.answer(["supported", "common"]))["problems"], [])
        for bad in (self.answer(["supported", "wrong"]), self.answer(["supported"]), self.answer(["common"] * 2, rights_ok=False), self.answer(["common"] * 2, looks_ok=False), self.answer(["common"] * 2, title_ok=False)):
            self.assertTrue(self.judge(bad)["problems"])
        with self.assertRaises(ap.Hold): self.judge(self.answer(["common"] * 2), page=None)
    def test_story_is_fixed_automatically(self):
        f = self.tmp / "s.json"; f.write_text(json.dumps({"lines": ["Bad.", "Good."], "clips": [1, 2]})); seen = []
        bad = {**OK, "facts_ok": False, "wrong": [{"line": 0, "fix": "Fixed.", "why": "w", "text": "Bad."}], "problems": ["x"]}
        def go(*replies):
            it = iter(replies); seen.clear(); work = self.tmp / "w"; (work / "qc").mkdir(parents=True, exist_ok=True)
            with patch.object(ap, "build", lambda s, w, fb: seen.append(s["lines"]) or {"title": "T"}), patch.object(ap, "measure", lambda d, w: d), patch.object(ap, "review", lambda d, i: next(it)): ap.make(f, work)
        go(bad, OK); self.assertEqual(seen, [["Bad.", "Good."], ["Fixed.", "Good."]])
        go(bad, bad, OK); self.assertEqual(len(seen), 3)
        for replies in ((bad, bad, bad), ({**OK, "rights_ok": False, "problems": ["r"]},)):
            with self.assertRaises(ap.Hold): go(*replies)
    def test_clips_never_overlap_or_run_past_the_picture(self):
        with patch.object(ap, "contact", lambda s, i, w: (None, 40, [10.0, 24.0], [2.0], (1280, 720))), patch.object(ap, "ask", lambda *a, **k: {"clips": [{"line": i, "source": 9, "second": 500, "center": 50, "fits": True} for i in range(5)], "spares": [{"source": 0, "second": t, "center": 50, "fits": True} for t in (12, 17, 22, 28)], "avoid": []}):
            shots = ap.choose_clips(list("abcde"), [4.0] * 5, [{}], None)
        spans = sorted((s["start"], s["start"] + 4) for s in shots); self.assertLessEqual(spans[-1][1], 40); self.assertGreater(spans[0][0], 2)
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])))
    def test_full_screen_follows_the_subject(self):
        hd = (1280, 720)
        self.assertEqual(ap.frame(50, hd), {"mode": "crop", "x": .5}); self.assertEqual(ap.frame(0, hd)["x"], 0); self.assertEqual(ap.frame(100, hd)["x"], 1)
        x = ap.frame(70, hd)["x"]; self.assertAlmostEqual(x * (1280 - 405) + 202.5, 896, delta=2)  # strip is centred on the subject
        self.assertEqual(ap.frame(50, (640, 360))["mode"], "wide"); self.assertEqual(ap.frame(50, (640, 480)), {"mode": "crop", "x": .5})
        picks = {"clips": [{"line": 0, "source": 0, "second": 12, "center": 30, "fits": False}, {"line": 1, "source": 0, "second": 30, "center": 30, "fits": False}, {"line": 2, "source": 0, "second": 12, "center": 30, "fits": True}], "spares": [], "avoid": []}
        with patch.object(ap, "contact", lambda s, i, w: (None, 60, [], [], hd)), patch.object(ap, "ask", lambda *a, **k: picks):
            self.assertEqual([s["mode"] for s in ap.choose_clips(list("abc"), [4.0] * 3, [{}], None)], ["crop", "wide", "crop"])
        # The chosen camera shot (10-15s) is used up: take the spare and its own position, not a random frame.
        picks = {"clips": [{"line": i, "source": 0, "second": 12, "center": 30, "fits": True} for i in range(3)], "spares": [{"source": 0, "second": 40, "center": 90, "fits": True}], "avoid": []}
        with patch.object(ap, "contact", lambda s, i, w: (None, 60, [10.0, 15.0], [], hd)), patch.object(ap, "ask", lambda *a, **k: picks): shots = ap.choose_clips(list("abc"), [4.0] * 3, [{}], None)
        self.assertEqual(shots[1], {"source": 0, "start": 38, "duration": 4.0, "mode": "crop", "x": ap.frame(90, hd)["x"]}); self.assertEqual(shots[2]["x"], shots[1]["x"])
        with patch.object(ap, "contact", lambda s, i, w: (None, 60, [10.0, 15.0], [], hd)), patch.object(ap, "ask", lambda *a, **k: {**picks, "spares": []}): shots = ap.choose_clips(list("abc"), [4.0] * 3, [{}], None)
        self.assertEqual(shots[0], shots[2])  # nothing good is left: repeat it instead of showing an unchosen frame
    def test_clips_keep_away_from_titles(self):
        picks = {"clips": [{"line": 0, "source": 0, "second": 12, "center": 50, "fits": True}], "spares": [], "avoid": [{"source": 0, "second": 10}, {"source": 7, "second": 3}]}
        with patch.object(ap, "contact", lambda s, i, w: (None, 60, [], [], (1280, 720))), patch.object(ap, "ask", lambda *a, **k: picks): shot = ap.choose_clips(["a"], [5.0], [{}], None)[0]
        self.assertGreater(shot["start"], 11.5); self.assertLessEqual(shot["start"], 16)
    def test_clip_stays_inside_one_shot(self):
        self.assertEqual(ap.fit(12, 4, 60, [10, 20]), 10.1); self.assertEqual(ap.fit(15, 4, 60, [10, 20]), 13); self.assertEqual(ap.fit(19, 4, 60, [10, 20]), 15.9); self.assertLessEqual(ap.fit(59, 4, 60, []), 56)
    def test_release_reserves_slot_even_when_someone_else_pushes(self):
        git = lambda d, *a: subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True)
        bare, repo, other = self.tmp / "bare", self.tmp / "repo", self.tmp / "other"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True); subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
        d = test_audit.fixture("2020-01-01-0800"); src = "episodes/daily/qc-requests/a.json"; test_audit.write(repo / src, d); (repo / "episodes/daily/queue").mkdir()
        for x in (["config", "user.email", "a@b"], ["config", "user.name", "t"], ["remote", "add", "origin", str(bare)], ["add", "."], ["commit", "-qm", "0"], ["push", "-q", "origin", "main"]): git(repo, *x)
        subprocess.run(["git", "clone", "-q", str(bare), str(other)], check=True); git(other, "config", "user.email", "a@b"); git(other, "config", "user.name", "t")
        work = self.tmp / "work"; upload = [75]; test_audit.write(work / "qc/draft.json", d); test_audit.write(work / "qc/review.json", {**OK, "model": "m"}); calls = []; real = ap.run
        def fake(*cmd, **kw):
            if "verify_short.py" in str(cmd[1]) and not calls:  # a rival takes the slot just before our push
                taken = Path(cmd[2]).name; calls.append(taken); test_audit.write(other / "episodes/daily/queue" / taken, {"id": taken[:-5]}); git(other, "add", "."); git(other, "commit", "-qm", "r"); git(other, "push", "-q", "origin", "main")
            elif str(cmd[0]) == sys.executable:
                calls.append(Path(str(cmd[2])).name); return subprocess.CompletedProcess(cmd, upload[0] if "schedule_existing" in str(cmd[1]) else 0)
            else: return real(*cmd, **kw)
        with patch.object(ap, "ROOT", repo), patch.object(ap, "QUEUE", repo / "episodes/daily/queue"), patch.object(ap, "run", fake), patch.object(ap.time, "sleep", lambda s: None), patch.dict(os.environ, {"GITHUB_RUN_ID": "5"}), \
             patch.object(ap.audit, "audit", lambda p, r, a: {"status": "APPROVED_GATE", "findings": []}):
            ap.release(repo / src, work)  # 75 = YouTube asked us to wait: still a success
            upload[0] = 1; self.assertRaises(ap.Hold, ap.release, repo / src, work); calls[:] = calls[:3]
        self.assertNotEqual(calls[0], calls[-1]); t = json.loads((repo / "episodes/daily/queue" / calls[-1]).read_text()); self.assertEqual(t["draft"], src); self.assertEqual(t["preview_run_id"], 5)
    def test_youtube_limit_waits_and_real_errors_do_not(self):
        import io, schedule_existing as se
        from urllib.error import HTTPError
        err = lambda body: HTTPError("u", 400, "x", {}, io.BytesIO(body))
        self.assertIn(se.reason(err(b'{"error":{"code":400,"errors":[{"reason":"uploadLimitExceeded"}]}}')), se.LATER)
        self.assertEqual(se.reason(err(b'{"error":"invalid_grant"}')), "invalid_grant"); self.assertEqual(se.reason(err(b"<html>")), "unknown")
        self.assertNotIn(se.reason(err(b'{"error":{"errors":[{"reason":"invalidTitle"}]}}')), se.LATER)
    def test_retry_only_old_unsent_future_tickets(self):
        import channel_status as cs
        now = at("2027-01-05 09:00"); s = lambda i, st, t, f="daily": {"id": i, "status": st, "format": f, "expected_at": at(t).isoformat()}
        slots = [s("a", "awaiting_upload", "2027-01-05 12:00"), s("b", "awaiting_upload", "2027-01-05 21:00"), s("c", "scheduled", "2027-01-06 08:00"), s("d", "awaiting_upload", "2027-01-05 09:10"), s("e", "awaiting_upload", "2027-01-06 19:00", "documentaries")]
        self.assertEqual(cs.to_retry(slots, now, lambda i: 60 if i == "b" else 9999), ["a"])
    def test_recover_one_recent_missed_approved_short(self):
        import channel_status as cs
        now = at("2027-01-05 09:00")
        def slot(eid,status,at_time,kind="daily"):
            return {"id":eid,"format":kind,"status":status,"expected_at":at(at_time).isoformat()}
        slots = [slot("2027-01-02-2100","missing_video","2027-01-02 21:00"),
                 slot("2027-01-03-2100","missing_video","2027-01-03 21:00"),
                 slot("2027-01-04-2100","no_queue","2027-01-04 21:00"),
                 slot("2027-01-04-1200","unexpected_visibility","2027-01-04 12:00"),
                 slot("2026-12-31-2100","missing_video","2026-12-31 21:00"),
                 slot("2027-01-05-2100","awaiting_upload","2027-01-05 21:00")]
        self.assertEqual(cs.to_retry(slots,now,lambda eid:9999),["2027-01-05-2100","2027-01-02-2100"])
    def test_caption_style(self):
        cues = [{"start": 0, "end": 4, "text": "In twenty seventeen, researchers explored a sunken merchant vessel."}, {"start": 4, "end": 5, "text": "Kept\nas is"}]
        out = list(pipeline.display_captions(cues)); self.assertTrue(all(t.count("\n") <= 1 for _, _, t in out)); self.assertEqual(out[-1][2], "Kept\nas is"); self.assertAlmostEqual(out[-2][1], 4)
        self.assertEqual(" ".join(t.replace("\n", " ") for _, _, t in out[:-1]), cues[0]["text"])

if __name__ == "__main__": unittest.main()
