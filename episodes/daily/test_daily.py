"""Offline gate/scheduling tests. No network or credentials."""
import base64, json, os, sys, tempfile, types, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from quality import REQUIRED_CHECKS, manifest_digest, validate_review
import pipeline as p

def fixture():
    day=(datetime.now(p.TZ)+timedelta(days=1)).date().isoformat()
    m={"id":day+"-0800","producer":"producer","script":"Example","original_contribution":"Original insight",
       "topic":"science","title":"Test only","description":"Credit https://science.nasa.gov/test AI-generated narration",
       "sources":[{"url":"https://science.nasa.gov/test.mp4","page":"https://science.nasa.gov/test","sha256":"a"*64,"credit":"Credit","rights_evidence":"Synthetic fixture"}],
       "shots":[{"source":0,"start":i*5,"duration":5,"mode":"wide"} for i in range(4)],
       "captions":[{"start":i*5,"end":(i+1)*5,"text":"fixture"} for i in range(4)],
       "voice_ogg_b64":base64.b64encode(b"OggSfixture").decode()}
    m["review"]={"reviewer":"editor","verdict":"APPROVED","issues":[],"checks":dict.fromkeys(REQUIRED_CHECKS,True),"manifest_sha256":manifest_digest(m)}
    return m

class TestDaily(unittest.TestCase):
    def test_digest(self):
        m=fixture();p.validate(m);m["title"]="Changed"
        with self.assertRaises(ValueError):p.validate(m)

    def test_reject_same_reviewer(self):
        m=fixture();m["review"]["reviewer"]="producer"
        with self.assertRaises(ValueError):p.validate(m)

    def test_missing_rights(self):
        m=fixture();m["sources"][0]["rights_evidence"]="";m["review"]["manifest_sha256"]=manifest_digest(m)
        with self.assertRaises(ValueError):p.validate(m)

    def test_timezone(self):
        m=fixture();m["id"]="2027-07-01-0800";m["review"]["manifest_sha256"]=manifest_digest(m)
        self.assertEqual(p.validate(m)[0].astimezone(timezone.utc).hour,5)
        m["id"]="2027-01-01-0800";m["review"]["manifest_sha256"]=manifest_digest(m)
        self.assertEqual(p.validate(m)[0].astimezone(timezone.utc).hour,6)

    def test_scheduled_upload(self):
        m=fixture();calls=[]
        dt=p.validate(m)[0]
        when=dt.astimezone(timezone.utc).isoformat().replace("+00:00","Z")
        root="https://www.googleapis.com/"
        channel="fixture-channel"
        def call(url,token=None,data=None,mime=None,method=None):
            calls.append(url)
            if url.endswith("/token"):return {},{"access_token":"fake"}
            if "channels?" in url:return {},{"items":[{"contentDetails":{"relatedPlaylists":{"uploads":"fixture"}}}]}
            if "playlistItems?" in url:return {},{"items":[]}
            if "uploadType=resumable" in url:
                meta=json.loads(data)
                self.assertEqual(meta["status"]["privacyStatus"],"private")
                self.assertEqual(meta["status"]["publishAt"],when)
                self.assertIn("AI-generated narration",meta["snippet"]["description"])
                return {"Location":root+"upload/fixture"},{}
            if method=="PUT":return {},{"id":"fixture-id"}
            if "videos?" in url:return {},{"items":[{"snippet":{"channelId":channel},"status":{"privacyStatus":"private","publishAt":when}}]}
            raise AssertionError(url)
        module=types.SimpleNamespace(CHANNEL=channel,ROOT=root,call=call,verify=lambda token:None,refresh_access_token=lambda *args:"fake")
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,{"connect_youtube":module}),patch.dict(os.environ,{"YOUTUBE_OAUTH":"{}","RUNNER_TEMP":d}):
            f=Path(d)/"test.mp4";f.write_bytes(b"fixture")
            p.upload(m,f)
            self.assertEqual(json.loads((Path(d)/"receipt.json").read_text())["video_id"],"fixture-id")

if __name__=="__main__":unittest.main()
