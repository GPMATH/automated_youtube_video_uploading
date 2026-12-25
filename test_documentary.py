import os, tempfile, unittest, io, subprocess, json
from pathlib import Path
from unittest.mock import patch
import documentary as d

class Review(unittest.TestCase):
    def test_pipeline(self):
        plan=[dict(id=i,approved_id=i,line="Check the units before launch.",url=f"https://www.pexels.com/video/{i}/",creator="Tester") for i in range(1,5)]
        def api(path):
            c=plan[int(path.split("/")[-1])-1]
            return dict(id=c["id"],url=c["url"],user={"name":"Tester"},duration=9,video_files=[dict(id=10,width=720,height=1280,file_type="video/mp4",link="https://videos.pexels.com/test.mp4")])
        with patch.object(d,"api",api):
            for change in ({"approved_id":0},{"creator":"Wrong"},{"url":"https://example.com"}):
                with self.assertRaises(ValueError):
                    d.validate([{**plan[0],**change}]+plan[1:])
            with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,GITHUB_ACTOR="test",GITHUB_RUN_ID="1"):
                pwd=os.getcwd()
                try:
                    os.chdir(tmp)
                    d.OUT.mkdir()
                    d.ff("-f","lavfi","-i","color=blue:s=360x640:d=2","stock.mp4")
                    with patch.object(d,"urlopen",lambda *a,**kw:io.BytesIO(Path("stock.mp4").read_bytes())),patch.object(d,"speak",lambda s:bytes(96000)):
                        d.render(plan)
                    self.assertEqual(len(json.loads((d.OUT/"rights.json").read_text())),4)
                    self.assertIn("Tester",(d.OUT/"credits.txt").read_text())
                finally: os.chdir(pwd)

    def test_nasa(self):
        def fixture(path):
            if path.startswith("asset/"):
                key=path.split("/")[-1]
                return [{"href":f"https://images-assets.nasa.gov/video/{key}/{key}~small.mp4"}]
            return [{"data":[{"nasa_id":str(i),"media_type":"video","title":"Test","center":"JPL"}]} for i in range(4)]
        with patch.object(d,"nasa",fixture):
            plan=d.nasa_draft()
            for c in plan: c.update(line="A line of test narration.",approved_id=c["id"])
            with self.assertRaises(ValueError): d.validate(plan)
            for c in plan: c["credit"]="NASA/JPL"
            self.assertEqual(len(d.validate(plan)),4)
            plan[0]["file"]="https://example.com/other"
            with self.assertRaises(ValueError): d.validate(plan)


    def test_draft_schema_and_missing_lines(self):
        def response(payload):
            return {"status":"completed","output":[{"content":[{"type":"output_text","text":json.dumps(payload)}]}]}
        lines=["One known input can reveal a unit mismatch."]*4
        self.assertEqual(d.parse_script(response({"lines":lines}))[0],lines)
        for payload in ({"scenes":[]},{"lines":[1]*4},{"lines":lines[:3]},{}):
            self.assertIn("Fallback",d.parse_script(response(payload))[1])
        with self.assertRaises(ValueError):
            d.parse_script({"output":[{"content":[{"type":"refusal"}]}]})
        with tempfile.TemporaryDirectory() as tmp, patch.object(d,"OUT",Path(tmp)), patch("builtins.print"), patch.dict(os.environ,SOURCE_MODE="NASA"), patch.object(d,"nasa_draft",return_value=[{"id":str(i)} for i in range(4)]), patch.object(d,"api",return_value=response({})) as request:
            d.draft()
            self.assertTrue(request.call_args.kwargs["body"]["text"]["format"]["strict"])
            plan=json.loads((d.OUT/"plan.json").read_text())
            self.assertEqual(len(plan),4)
            self.assertTrue(all(c["approved_id"]==0 for c in plan))
            with self.assertRaises(ValueError): d.validate(plan)
