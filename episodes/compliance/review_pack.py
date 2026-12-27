"""Generate compact, exact-preview review evidence; never issue approval."""
from __future__ import annotations
import argparse,hashlib,json,math,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2]
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(cmd):return subprocess.check_output(cmd)
def info(p):
    return json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(p)]))
def get_points(m,root,frames,landscape):
    chosen={}
    def add(t,kind):
        i=max(0,min(frames-1,round(t*30)))
        chosen.setdefault(i,set()).add(kind)
    step=2 if landscape else 1
    for i in range(0,frames,step*30):chosen.setdefault(i,set()).add("grid")
    chosen.setdefault(frames-1,set()).add("end")
    parts=[]
    if landscape:
        for ref in m["chapters"]:
            p=root/ref["path"]
            if sha(p)!=ref["sha256"]:raise ValueError("Chapter identity mismatch")
            parts.append(json.loads(p.read_text()))
    else:parts=[m]
    offset=0
    for k,c in enumerate(parts,1):
        local=0
        for j,s in enumerate(c["shots"],1):
            t=offset+local;d=s["duration"]
            add(t,f"shot {k}.{j} in");add(t+d/2,f"shot {k}.{j} mid");add(t+d-.10,f"shot {k}.{j} out");local+=d
        for j,q in enumerate(c["captions"],1):
            add(offset+(q["start"]+q["end"])/2,f"cue {k}.{j}")
        for j,g in enumerate(c.get("graphics",[]),1):
            add(offset+(g["start"]+g["end"])/2,f"graphic {k}.{j}")
        if k<len(parts):
            add(offset+local-.1,f"chapter {k} end");add(offset+local+.1,f"chapter {k+1} start")
        offset+=local
    return sorted(chosen.items()),offset
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--manifest",type=Path,required=True);a.add_argument("--video",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--qc-dir",type=Path,required=True);a.add_argument("--root",type=Path,default=ROOT);p=a.parse_args()
    m=json.loads(p.manifest.read_text());meta=info(p.video);v=next(s for s in meta["streams"] if s["codec_type"]=="video")
    landscape="chapters" in m
    if v["avg_frame_rate"]!="30/1":raise ValueError("Expected 30 FPS constant-rate reviewed preview")
    frames=int(v.get("nb_frames") or round(float(meta["format"]["duration"])*30))
    points,duration=get_points(m,p.root,frames,landscape)
    p.out.mkdir(parents=True,exist_ok=True)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        temp=Path(td)
        terms=[f"eq(n\\,{i})" for i,_ in points]
        while len(terms)>1:terms=["("+terms[j]+"+"+terms[j+1]+")" if j+1<len(terms) else terms[j] for j in range(0,len(terms),2)]
        expr=terms[0]
        width=480 if landscape else 300
        subprocess.run(["ffmpeg","-v","error","-y","-reinit_filter","0","-i",str(p.video),"-an","-vf",f"select={expr},setpts=N/30/TB,scale={width}:-1","-vsync","0","-start_number","0","-q:v","3",str(temp/"%05d.jpg")],check=True)
        images=sorted(temp.glob("*.jpg"))
        if len(images)!=len(points):raise ValueError(f"Expected {len(points)} exact frames, got {len(images)}")
        font=ImageFont.truetype("DejaVuSans.ttf",15)
        cols=4;rows=4 if landscape else 3;cell=rows*cols
        def sheets(indices,name):
            for start in range(0,len(indices),cell):
                batch=indices[start:start+cell]
                with Image.open(images[batch[0]]) as im:iw,ih=im.size
                used_cols=min(cols,len(batch));used_rows=math.ceil(len(batch)/cols)
                sheet=Image.new("RGB",(used_cols*iw,used_rows*(ih+38)),(22,29,39));draw=ImageDraw.Draw(sheet)
                for k,idx in enumerate(batch):
                    frame,kinds=points[idx];x=(k%cols)*iw;y=(k//cols)*(ih+38)
                    with Image.open(images[idx]) as im:sheet.paste(im,(x,y))
                    label=f"{frame/30:06.2f}s  "+", ".join(sorted(kinds))
                    draw.text((x+4,y+ih+4),label[:65],font=font,fill="white")
                sheet.save(p.out/f"{name}-{start//cell+1:02d}.jpg",quality=86)
        sheets(list(range(len(points))),"timeline")
        graphics=[idx for idx,(_,kinds) in enumerate(points) if any(k.startswith("graphic") for k in kinds)]
        if graphics:sheets(graphics,"editorial-graphics")
        if not landscape:
            # One image for the one-pass review: middle of every shot and graphic.
            quick=[idx for idx,(_,kinds) in enumerate(points) if any(k.endswith(" mid") or k.startswith("graphic") for k in kinds)]
            cols=6;rows=math.ceil(len(quick)/cols);tw=200;th=356
            sheet=Image.new("RGB",(cols*tw,rows*(th+20)),(22,29,39));draw=ImageDraw.Draw(sheet);small=ImageFont.truetype("DejaVuSans.ttf",12)
            for k,idx in enumerate(quick):
                x=(k%cols)*tw;y=(k//cols)*(th+20)
                with Image.open(images[idx]) as im:sheet.paste(im.resize((tw,th)),(x,y))
                draw.text((x+4,y+th+3),f"{points[idx][0]/30:.1f}s",font=small,fill="white")
            sheet.save(p.out/"quick-check.jpg",quality=88)
    reports=[]
    for f in sorted(p.qc_dir.glob("*qc.json")):
        q=json.loads(f.read_text())
        if "script_wer" in q:
            reports.append({"file":f.name,**{k:q[k] for k in ("passed","script_wer","caption_match_fraction","max_caption_offset_seconds","min_cue_match_fraction","signal","transcript","preview_sha256") if k in q},"flagged_cues":[x for x in q.get("cues",[]) if x.get("max_offset_s",0)>.6 or x.get("match_fraction",1)<.9]})
    sections=[]
    for c in ([json.loads((p.root/ref["path"]).read_text()) for ref in m["chapters"]] if landscape else [m]):
        sections.append({"title":c.get("chapter_title",m["title"]),"script":c["script"],"graphics":c.get("graphics",[]),"sources":[{k:z.get(k) for k in ("page","credit","sha256","rights_evidence")} for z in c["sources"]]})
    summary={"title":m["title"],"editorial":m.get("editorial",{}),"sections":sections,"preview_sha256":sha(p.video),"duration_s":duration,"frames":len(points),"grid_interval_s":2 if landscape else 1,"samples":[{"frame":i,"t":round(i/30,3),"reasons":sorted(k)} for i,k in points],"audio":reports,"note":"Technical evidence only; reviewer must actually assess images, sources, script and audio evidence. No approval."}
    (p.out/"review-summary.json").write_text(json.dumps(summary,indent=2))
    print("Review pack:",len(points),"frames,",len(reports),"audio reports, exact SHA",summary["preview_sha256"])
if __name__=="__main__":main()
