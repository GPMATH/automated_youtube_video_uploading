"""One reviewed, source-locked short per scheduled YouTube slot."""
import argparse
import base64
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

from quality import validate_review
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"compliance"))
import graphics as editorial_graphics  # used by documentaries; Shorts show footage only
TZ = ZoneInfo("Europe/Vilnius")
SLOTS = {"0800", "1200", "2100"}
TOPICS = {"science", "nature", "engineering", "history"}
HOSTS = {"oceanexplorer.noaa.gov", "www.noaa.gov", "science.nasa.gov", "images-assets.nasa.gov",
         "svs.gsfc.nasa.gov", "nssdc.gsfc.nasa.gov", "www.nasa.gov", "www.jpl.nasa.gov"}
MAX_ASSET = 300 * 1024**2
SHA = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"\d{4}-\d{2}-\d{2}-(0800|1200|2100)")

def ensure_url(url):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname not in HOSTS or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Source must be a permitted official HTTPS media endpoint")
    return url

class SourceRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, ensure_url(newurl))

def fetch(src, path):
    opener = build_opener(SourceRedirect())
    h = hashlib.sha256()
    size = 0
    with opener.open(Request(ensure_url(src["url"]), headers={"User-Agent":"OneBoltLater editorial video research"}), timeout=45) as r, path.open("wb") as f:
        ensure_url(r.geturl())
        while b := r.read(1024*1024):
            size += len(b)
            if size > MAX_ASSET: raise ValueError("Source too large")
            h.update(b)
            f.write(b)
    if h.hexdigest() != src["sha256"]: raise ValueError("Source bytes changed: re-review required")

def ff(*args):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-y",*map(str,args)], check=True)

def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))

def number(n):
    if isinstance(n,bool) or not isinstance(n,(int,float)) or not math.isfinite(n):
        raise ValueError("Non-numeric time")
    return float(n)

def clean(text,limit):
    if not isinstance(text,str) or not text.strip() or len(text)>limit or any(ord(c)<32 and c!="\n" for c in text):
        raise ValueError("Invalid text")
    return text

def validate(ep, require_review=True):
    clean(ep["producer"],100)
    clean(ep["script"],4000)
    clean(ep["original_contribution"],1000)
    eid=ep["id"]
    if not ID.fullmatch(eid): raise ValueError("Invalid episode ID")
    dt=datetime.strptime(eid,"%Y-%m-%d-%H%M").replace(tzinfo=TZ)
    if ep.get("release_mode","scheduled") not in ("scheduled","catchup"): raise ValueError("Invalid release mode")
    if ep.get("release_mode")=="catchup" and eid not in {"2026-12-26-0800","2026-12-26-1200"}: raise ValueError("Catch-up not authorized for slot")
    if ep["topic"] not in TOPICS: raise ValueError("Invalid topic")
    title=clean(ep["title"],100)
    desc=clean(ep["description"],4500)
    if "AI-generated narration" not in desc: raise ValueError("Missing voice disclosure")
    sources=ep["sources"]
    if not isinstance(sources,list) or not 1<=len(sources)<=6: raise ValueError("Source count")
    for s in sources:
        ensure_url(s["url"])
        clean(s["page"],500)
        clean(s["rights_evidence"],2000)
        clean(s["credit"],200)
        if s["page"] not in desc or s["credit"] not in desc: raise ValueError("Description missing credit or source")
        if not SHA.fullmatch(s["sha256"]): raise ValueError("Source SHA")
    shots=ep["shots"]
    if not 4<=len(shots)<=25: raise ValueError("Shot count")
    total=0
    for shot in shots:
        idx=shot["source"]
        if type(idx)!=int or not 0<=idx<len(sources): raise ValueError("Source index")
        begin=number(shot["start"])
        dur=number(shot["duration"])
        if begin<0 or not 0.6<=dur<=12: raise ValueError("Shot bounds")
        if shot["mode"] not in ("wide","crop"): raise ValueError("Framing")
        x=number(shot.get("x",0.5))
        if not 0<=x<=1: raise ValueError("Center position")
        total+=dur
    if not 20<=total<=58: raise ValueError("Duration must be 20–58s")
    cues=ep["captions"]
    end=0
    for c in cues:
        a,b=number(c["start"]),number(c["end"])
        if a<end-0.001 or b<=a or b>total+0.01 or b-a>6: raise ValueError("Caption timing")
        clean(c["text"],100)
        end=b
    if not cues or end<total-5: raise ValueError("Incomplete captions")
    voice=base64.b64decode(ep["voice_ogg_b64"],validate=True)
    if len(voice)>1_000_000 or not voice.startswith(b"OggS"): raise ValueError("Narration must be Ogg under 1 MB")
    if require_review:
        validate_review(ep["review"],{k:v for k,v in ep.items() if k!="review"})
    return dt,total,voice

ASS_HEADER="""[Script Info]
PlayResX: 720
PlayResY: 1280
ScaledBorderAndShadow: yes
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Liberation Sans,56,&H00FFFFFF,&H00FFFFFF,&H00181716,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,5,0,0,0,1
Style: Credit,Liberation Sans,22,&H00FFFFFF,&H00FFFFFF,&H00181716,&H90000000,-1,0,0,0,100,100,0,0,1,2,1,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
HIGHLIGHT=r"\N{\c&H0052DEFF&}"  # second caption line in yellow, as in the first two Shorts
def stamp(t):
    t=round(t*100)
    return f"{t//360000}:{t//6000%60:02d}:{t//100%60:02d}.{t%100:02d}"
def ass_text(t):
    return t.replace("\\","／").replace("{","(").replace("}",")").replace("\n",r"\N")
def event(a,b,sty,x,y,t):
    return f"Dialogue: 0,{stamp(a)},{stamp(b)},{sty},,0,0,0,,{{\\pos({x},{y})}}{ass_text(t)}\n"

def display_captions(cues):
    """Show captions in the channel's style: large text, at most two short lines at a time."""
    for c in cues:
        lines=c["text"].split("\n") if "\n" in c["text"] else textwrap.wrap(c["text"],21,break_on_hyphens=False)
        if len(lines)==3:
            # Rebalance instead of leaving one word alone on screen.
            words=c["text"].split();half=min(range(1,len(words)),key=lambda i:abs(len(" ".join(words[:i]))-len(" ".join(words[i:]))))
            groups=[textwrap.wrap(" ".join(w),21,break_on_hyphens=False) for w in (words[:half],words[half:])]
        else: groups=[lines[i:i+2] for i in range(0,len(lines),2)]
        sizes=[sum(map(len,g)) for g in groups];at=c["start"]
        for g,n in zip(groups,sizes):
            end=at+(c["end"]-c["start"])*n/sum(sizes)
            yield at,end,"\n".join(g)
            at=end

def render(ep, out, *, approved=True, media_dir=None):
    _,total,voice=validate(ep,approved)
    out=Path(out).resolve()
    old=Path.cwd()
    with tempfile.TemporaryDirectory(prefix="obl-") as tmp:
        os.chdir(tmp)
        try:
            for i,s in enumerate(ep["sources"]):
                dest=Path(f"src{i}.mp4")
                cached=Path(media_dir)/f"src{i}.mp4" if media_dir else None
                if cached and cached.is_file():
                    import shutil
                    shutil.copyfile(cached,dest)
                    if hashlib.sha256(dest.read_bytes()).hexdigest()!=s["sha256"]: raise ValueError("Cached source SHA")
                else: fetch(s,dest)
                if not any(x["codec_type"]=="video" for x in probe(dest)["streams"]): raise ValueError("No video")
            files=[];bad=[]
            captions=ASS_HEADER
            for a,b,text in display_captions(ep["captions"]): captions+=event(a,b,"Sub",338,920,text).replace(r"\N",HIGHLIGHT)
            time=0
            for i,s in enumerate(ep["shots"]):
                n=round((time+s["duration"])*30)-round(time*30)
                source=f"src{s['source']}.mp4"
                output=f"shot{i}.mp4"
                if s["mode"]=="crop":
                    x=float(s.get("x",0.5))
                    vf=f"crop=w='min(iw,trunc(ih*9/16/2)*2)':h='min(ih,trunc(iw*16/9/2)*2)':x='(iw-ow)*{x:.5f}':y='(ih-oh)/2',scale=720:1280"
                else:
                    vf="split[b][f];[b]scale=240:426:force_original_aspect_ratio=increase,crop=240:426,boxblur=10,eq=brightness=-0.16,scale=720:1280[bg];[f]scale=720:1280:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
                vf+=",fps=30,setsar=1"
                ff("-ss",s["start"],"-threads",2,"-i",source,"-an","-vf",vf,"-frames:v",n,"-c:v","libx264","-preset","ultrafast","-threads",3,"-crf",16,"-pix_fmt","yuv420p",output)
                streams=probe(output)["streams"]
                frames=int(streams[0].get("nb_frames",0)) if streams else 0
                if frames!=n:
                    bad.append(f"shot {i} (source {s['source']} at {s['start']}s) has {frames} of {n} frames")
                    time+=s["duration"]
                    continue
                files.append(f"file '{output}'")
                credit=ep["sources"][s["source"]]["credit"]
                captions+=event(time,time+s["duration"],"Credit",340,1080,"\n".join(textwrap.wrap(credit,48)))
                time+=s["duration"]
            if bad: raise ValueError("Source has no picture for: "+"; ".join(bad))
            Path("shots.txt").write_text("\n".join(files))
            Path("captions.ass").write_text(captions,encoding="utf-8")
            Path("voice.ogg").write_bytes(voice)
            vd=float(probe("voice.ogg")["format"]["duration"])
            if abs(vd-total)>0.8: raise ValueError("Voice duration does not match shots")
            ff("-f","concat","-safe",0,"-i","shots.txt","-i","voice.ogg","-map","0:v","-map","1:a","-vf","ass=captions.ass","-af","loudnorm=I=-16:LRA=8:TP=-1.5,apad","-t",round(total*30)/30,"-ar",48000,"-c:a","aac","-b:a","144k","-c:v","libx264","-preset","veryfast","-crf",18,"-threads",4,"-pix_fmt","yuv420p",out)
            result=probe(out)
            v,a=result["streams"]
            if (v["codec_name"],v["width"],v["height"],a["codec_name"])!=("h264",720,1280,"aac"): raise ValueError("Output format")
            if any(abs(float(s["duration"])-total)>0.15 for s in (v,a)): raise ValueError("Output duration")
            ff("-xerror","-i",out,"-f","null","-")
        finally: os.chdir(old)
    return out

def upload(ep, movie, recover_late=False):
    dt,_,_=validate(ep)
    catchup=ep.get("release_mode")=="catchup"
    now=datetime.now(TZ)
    if catchup:
        if now.date()!=dt.date() or dt>now: raise ValueError("Catch-up only for today's two missed slots")
    elif dt<=now:
        if not recover_late or dt.date().isoformat()<"2027-01-01" or (now-dt).total_seconds()>4*86400:
            raise ValueError("Missed scheduled slot; recovery requires an eligible approved ticket")
        catchup=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from connect_youtube import CHANNEL, ROOT, call, verify, refresh_access_token
    token=refresh_access_token(os.environ.get("YOUTUBE_OAUTH"), "YOUTUBE_OAUTH")
    verify(token)
    _,channels=call(ROOT+"youtube/v3/channels?part=contentDetails&mine=true",token)
    playlist=channels["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    tag=f"One Bolt Later episode {ep['id']}"
    page=""
    while True:
        params={"part":"snippet,contentDetails","playlistId":playlist,"maxResults":50}
        if page: params["pageToken"]=page
        _,data=call(ROOT+"youtube/v3/playlistItems?"+urlencode(params),token)
        for item in data.get("items",[]):
            sn=item["snippet"]
            if sn["title"]==ep["title"] or tag in sn.get("description",""):
                print("Duplicate detected, skipping",item["contentDetails"]["videoId"],flush=True)
                return
        page=data.get("nextPageToken")
        if not page: break
    when=dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    metadata={"snippet":{"title":ep["title"],"description":ep["description"]+"\n\n"+tag,"categoryId":"28"},
              "status":({"privacyStatus":"public","selfDeclaredMadeForKids":False} if catchup else {"privacyStatus":"private","publishAt":when,"selfDeclaredMadeForKids":False})}
    headers,_=call(ROOT+"upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=false",token,json.dumps(metadata).encode())
    location=headers["Location"]
    p=urlsplit(location)
    if p.scheme!="https" or p.hostname not in ("www.googleapis.com","youtube.googleapis.com"): raise ValueError("Upload destination")
    _,result=call(location,token,Path(movie).read_bytes(),"video/mp4","PUT")
    vid=result["id"]
    print(f"Video ID: {vid} https://youtube.com/shorts/{vid}",flush=True)
    _,check=call(ROOT+"youtube/v3/videos?"+urlencode({"part":"status,snippet","id":vid}),token)
    item=check["items"][0]
    state=item["status"]
    if item["snippet"]["channelId"]!=CHANNEL or (state["privacyStatus"]!="public" if catchup else (state["privacyStatus"]!="private" or datetime.fromisoformat(state["publishAt"].replace("Z","+00:00"))!=dt)):
        raise ValueError("YouTube returned unexpected visibility or publishAt. Inspect Studio; do not retry.")
    actual= datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z") if catchup else when
    print("PUBLIC" if catchup else "SCHEDULED",ep["id"],actual,vid,flush=True)
    receipt={"episode":ep["id"],"video_id":vid,"publish_at":actual,"watch_url":"https://youtube.com/shorts/"+vid,"state":"public" if catchup else "scheduled"}
    if os.getenv("RUNNER_TEMP"):
        Path(os.environ["RUNNER_TEMP"],"receipt.json").write_text(json.dumps(receipt))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as summary:
            summary.write(f"### {receipt['state']} {ep['id']}\n{actual} — [Watch]({receipt['watch_url']})\n")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--out",type=Path,default=Path("preview.mp4"))
    parser.add_argument("--preview",action="store_true",help="Render draft without approval; never upload")
    parser.add_argument("--media-dir",type=Path,help="Local hashed source cache")
    parser.add_argument("--upload",action="store_true")
    args=parser.parse_args()
    ep=json.loads(args.manifest.read_text())
    if args.preview and args.upload: raise ValueError("No draft uploads")
    if args.upload and args.manifest.stem!=ep["id"]: raise ValueError("Queue filename mismatch")
    if args.upload and ep.get("release_mode")!="catchup" and validate(ep)[0]<=datetime.now(TZ): raise ValueError("Missed scheduled slot")
    result=render(ep,args.out,approved=not args.preview,media_dir=args.media_dir.resolve() if args.media_dir else None)
    if args.upload: upload(ep,result)

if __name__=="__main__":
    try: main()
    except HTTPError as e: sys.exit(f"HTTP {e.code}. Inspect Studio before retrying.")
    except URLError as e: sys.exit("Network failure. Inspect Studio before retrying.")
