"""Prepare unreviewed batch narration and exact source inventory for Shorts or documentaries. Never upload."""
import json, sys, hashlib, subprocess
from pathlib import Path
from urllib.request import build_opener, Request
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"episodes/daily"))
import pipeline as daily
def main():
    request=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
    spec=json.loads(request.read_text())
    if not 1<=len(spec["chapters"])<=12 or not 1<=len(spec["sources"])<=20:raise ValueError("Invalid batch size")
    inventory=[]
    for i,source in enumerate(spec["sources"]):
        p=out/f"source-{i:02d}.mp4"
        h=hashlib.sha256();size=0
        with build_opener(daily.SourceRedirect()).open(Request(daily.ensure_url(source["url"]),headers={"User-Agent":"OneBoltLater editorial video research"}),timeout=45) as r,p.open("wb") as f:
            daily.ensure_url(r.geturl())
            while b:=r.read(1024*1024):
                size+=len(b)
                if size>daily.MAX_ASSET:raise ValueError("Source too large")
                h.update(b);f.write(b)
        meta=daily.probe(p)
        inventory.append({**source,"sha256":h.hexdigest(),"duration":float(meta["format"]["duration"]),"file":p.name})
        daily.ff("-i",p,"-vf","fps=1/5,scale=240:-1,tile=5x5","-frames:v",1,out/f"source-{i:02d}-contact.jpg")
        (out/"inventory.json").write_text(json.dumps(inventory,indent=2))
    for i,ch in enumerate(spec["chapters"],1):
        p=out/f"chapter-{i:02d}.txt";p.write_text("\n".join(ch["lines"])+"\n")
        subprocess.run([sys.executable,str(ROOT/"episodes/daily/narration_fallback.py"),"--voice",ch.get("voice",spec["voice"]),"--speed",str(ch.get("speed",1.0)),"--input",str(p),"--out",str(out/f"chapter-{i:02d}")],check=True)
    (out/"request.json").write_text(json.dumps(spec,indent=2))
if __name__=="__main__":main()
