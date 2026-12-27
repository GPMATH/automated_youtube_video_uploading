"""One-pass release tickets: what passes and what still blocks. Offline."""
import copy, hashlib, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import quality as q
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"episodes/compliance"))
import audit, test_audit, verify_short

DRAFT="episodes/daily/qc-requests/draft-a.json"
def ticket(**kw):
    return {"id":"2026-12-29-1200","draft":DRAFT,"preview_run_id":123,"reviewer":"one-pass","checks":dict.fromkeys(q.FAST_CHECKS,True),**kw}

class TestFast(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.draft=test_audit.fixture("2026-12-29-0800");test_audit.write(self.root/DRAFT,self.draft)
    def put(self,t):return test_audit.write(self.root/f"episodes/daily/queue/{t['id']}.json",t)
    def gate(self,t):return audit.audit(self.put(t),self.root,True)
    def codes(self,r):return [f["code"] for f in r["findings"] if f["level"]=="hold"]
    def test_ticket_passes_and_can_change_slot(self):
        r=self.gate(ticket());self.assertEqual(r["status"],"APPROVED_GATE",r["findings"]);self.assertEqual(r["episode_id"],"2026-12-29-1200")
    def test_each_check_is_required(self):
        for k in q.FAST_CHECKS:
            t=ticket();t["checks"][k]=False;self.assertEqual(self.gate(t)["status"],"HOLD")
        for bad in ({"checks":{}},{"reviewer":""},{"preview_run_id":None}):self.assertEqual(self.gate(ticket(**bad))["status"],"HOLD")
    def test_bad_ticket_paths(self):
        for bad in ({"draft":"../secret.json"},{"draft":"episodes/daily/drafts/x.json"},{"title":"override"}):
            with self.assertRaises(q.ReviewRejected):q.load_episode(self.put(ticket(**bad)),self.root)
    def test_same_draft_cannot_be_used_twice(self):
        self.gate(ticket());self.assertIn("duplicate_title",self.codes(self.gate(ticket(id="2026-12-29-2100"))))
    def test_missing_rights_or_claims_still_block(self):
        self.draft["sources"][0]["rights_evidence"]="";self.draft["editorial"]["claims"]=[];test_audit.write(self.root/DRAFT,self.draft)
        c=self.codes(self.gate(ticket()));self.assertIn("source_trace",c);self.assertIn("claim_trace",c)
    def verify(self,**change):
        path=self.put(ticket());video=self.root/"preview.mp4";video.write_bytes(b"video")
        qc={"passed":True,"manifest_sha256":q.manifest_digest(self.draft),"preview_sha256":hashlib.sha256(b"video").hexdigest(),**change}
        test_audit.write(self.root/"audio-qc.json",qc)
        probe={"streams":[{"codec_name":"h264","width":720,"height":1280},{"codec_name":"aac"}],"format":{"duration":"30"}}
        load=lambda p:q.load_episode(p,self.root)
        with patch.object(verify_short,"load_episode",load),patch.object(verify_short,"validate",lambda m,require_review:(q.validate_review(m["review"],{k:v for k,v in m.items() if k!="review"}),30,None)),patch.object(verify_short,"probe",lambda v:probe),patch.object(verify_short,"ff",lambda *a:None),patch.object(sys,"argv",["x",str(path),str(video)]):verify_short.main()
    def test_machine_report_must_match(self):
        self.verify()
        for bad in ({"passed":False},{"manifest_sha256":"0"*64},{"preview_sha256":"0"*64}):
            with self.assertRaises(ValueError):self.verify(**bad)
if __name__=="__main__":unittest.main()
