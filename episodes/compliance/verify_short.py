"""Verify the exact approved Shorts preview artifact, with no upload credentials."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"episodes/daily"))
from pipeline import validate,probe,ff
from quality import load_episode
def main():
    p=Path(sys.argv[1]);video=Path(sys.argv[2]);m=load_episode(p)
    _,total,_=validate(m,require_review=True)
    if p.stem!=m["id"]:raise ValueError("Queue filename mismatch")
    with open(video,"rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
    if m["review"].get("mode")=="fast":
        # The machine report made with this preview replaces copied evidence.
        qc=json.loads(video.with_name("audio-qc.json").read_text())
        if qc.get("passed") is not True:raise ValueError("Automatic audio and caption check did not pass")
        if qc.get("manifest_sha256")!=m["review"]["draft_sha256"]:raise ValueError("Preview was rendered from a different draft")
        if qc.get("preview_sha256")!=h:raise ValueError("Preview file hash mismatch")
    else:
        side=json.loads((ROOT/"episodes/compliance/approvals"/(m["id"]+".json")).read_text())
        if h!=side["preview_sha256"]:raise ValueError("Approved preview file hash mismatch")
    data=probe(video);v,a=data["streams"]
    if (v["codec_name"],v["width"],v["height"],a["codec_name"])!=("h264",720,1280,"aac"):raise ValueError("Output format")
    if abs(float(data["format"]["duration"])-total)>.3:raise ValueError("Output duration")
    ff("-xerror","-i",video,"-f","null","-")
    print("Exact independent review preview verified",h)
if __name__=="__main__":main()
