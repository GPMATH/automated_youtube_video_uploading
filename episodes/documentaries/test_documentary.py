"""Offline structural tests. Fake media metadata only; never upload."""
import base64, copy, hashlib, json, tempfile, unittest
from pathlib import Path
import documentary as d
from quality import manifest_digest
class TestDocumentary(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=d.ROOT;d.ROOT=Path(self.tmp.name)
        self.m={"id":"2026-12-28","producer":"producer","title":"Test documentary","description":"AI-generated narration. NASA https://www.nasa.gov/test",
                "original_contribution":"Original explanation", "narrative_arc":"Question, evidence, reveal","chapters":[]}
        for i in range(1,6):
            c={"chapter_title":f"Chapter {i}","script":"This is a test chapter.","sources":[{"url":"https://www.nasa.gov/example.mp4",
              "page":"https://www.nasa.gov/test","credit":"NASA","rights_evidence":"Synthetic structural test, not publishable","sha256":"0"*64}],
               "shots":[{"source":0,"start":k*10,"duration":10,"mode":"wide"} for k in range(5)],
               "captions":[{"start":k*5,"end":(k+1)*5,"text":"Test"} for k in range(10)],
               "voice_ogg_b64":base64.b64encode(b"OggS"+"test".encode()).decode()}
            path=f"episodes/documentaries/chapters/2026-12-28/{i:02d}.json";p=d.ROOT/path;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(json.dumps(c));self.m["chapters"].append({"path":path,"sha256":d.sha(p)})
        self.path=d.ROOT/"manifest.json"
    def tearDown(self):
        d.ROOT=self.old;self.tmp.cleanup()
    def save(self,m):self.path.write_text(json.dumps(m))
    def approve(self,m):
        m["review"]={"reviewer":"separate reviewer","verdict":"APPROVED","issues":[],"manifest_sha256":manifest_digest(m),
                     "preview_sha256":"a"*64,"review_mode":"direct","checks":dict.fromkeys(d.CHECKS,True)}
        return m
    def test_schedule(self):
        self.assertIsNone(d.scheduled_date("2026-12-26"))
        with self.assertRaises(ValueError):d.scheduled_date("2026-12-27")
        self.assertEqual(d.scheduled_date("2026-12-28").hour,19)
        self.assertEqual(d.scheduled_date("2026-12-30").hour,19)
        with self.assertRaises(ValueError):d.scheduled_date("2026-12-29")
    def test_draft_only(self):
        self.save(self.m)
        self.assertEqual(d.load_manifest(self.path,False)[3],250)
        with self.assertRaises(ValueError):d.load_manifest(self.path,True)
    def test_matching_review(self):
        self.save(self.approve(self.m));self.assertEqual(d.load_manifest(self.path,True)[3],250)
        self.m["title"]="Changed";self.save(self.m)
        with self.assertRaises(ValueError):d.load_manifest(self.path,True)
    def test_chapter_integrity(self):
        (d.ROOT/self.m["chapters"][0]["path"]).write_text("{}")
        self.save(self.m)
        with self.assertRaises(ValueError):d.load_manifest(self.path,False)
    def test_distinct_path_and_no_shorts_tag(self):
        self.m["chapters"][0]["path"]="../episode.json";self.save(self.m)
        with self.assertRaises(ValueError):d.load_manifest(self.path,False)
        self.m["title"]="A title #Shorts";self.save(self.m)
        with self.assertRaises(ValueError):d.load_manifest(self.path,False)
    def test_measured_requires_real_evidence(self):
        m=self.approve(self.m);m["review"]["review_mode"]="measured";m["review"]["checks"]["watched_full_preview"]=False;m["review"]["checks"]["listened_full_audio"]=False
        self.save(m)
        with self.assertRaises(ValueError):d.load_manifest(self.path,True)
if __name__=="__main__":unittest.main()
