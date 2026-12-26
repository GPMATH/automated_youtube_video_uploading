"""One Bolt Later landscape documentaries: independent approval, dated queue, no Shorts changes."""
from __future__ import annotations
import argparse, base64, hashlib, json, os, re, subprocess, sys
from datetime import date, datetime, time, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"episodes/daily"))
import pipeline as daily
from quality import manifest_digest
TZ=ZoneInfo("Europe/Vilnius")
ANCHOR=date(2026,12,28)
LAUNCH_ID="2026-12-26"
SHA=re.compile(r"[a-f0-9]{64}")
CHECKS=("facts_and_context","commercial_rights_and_attribution","original_story_and_pacing",
        "caption_and_visual_quality","audio_quality","title_description_and_disclosure",
        "originality_and_inventory","advertiser_safety","chapter_transitions",
        "watched_full_preview","listened_full_audio")
def sha(p):
    with open(p,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def fail(msg): raise ValueError(msg)
def scheduled_date(s):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",s): fail("Invalid documentary date")
    d=date.fromisoformat(s)
    if s==LAUNCH_ID: return None  # one owner-authorized immediate launch
    if d<ANCHOR or (d-ANCHOR).days%2: fail("Documentary slots every second day, starting 2026-12-28")
    return datetime.combine(d,time(19),TZ)
def chapter_validate(c,description):
    daily.clean(c["script"],4000)
    daily.clean(c["chapter_title"],100)
    sources=c["sources"]
    if not isinstance(sources,list) or not 1<=len(sources)<=8: fail("Chapter sources")
    for s in sources:
        daily.ensure_url(s["url"])
        if not SHA.fullmatch(s["sha256"]): fail("Source hash")
        for key,n in (("page",500),("credit",200),("rights_evidence",2000)):
            daily.clean(s[key],n)
        if s["page"] not in description or s["credit"] not in description: fail("Description lacks source or credit")
    shots=c["shots"]
    if not 3<=len(shots)<=25: fail("Chapter shot count")
    total=0.
    for s in shots:
        if type(s["source"])!=int or not 0<=s["source"]<len(sources): fail("Shot source")
        if daily.number(s["start"])<0 or not 0.6<=daily.number(s["duration"])<=18: fail("Shot timing")
        if s.get("mode","wide")!="wide": fail("Landscape uses aspect-preserving framing; no cropping credits")
        total+=s["duration"]
    if not 20<=total<=58: fail("Chapter length: 20–58 seconds")
    daily.editorial_graphics.validate_graphics(c.get("graphics",[]),total,description)
    end=0.
    for cue in c["captions"]:
        a,b=daily.number(cue["start"]),daily.number(cue["end"])
        if a<end-.001 or b<=a or b>total+.01 or b-a>6: fail("Caption timing")
        text=daily.clean(cue["text"],100)
        if len(text.splitlines())>2 or max(map(len,text.splitlines()))>46: fail("Caption too wide")
        end=b
    if not c["captions"] or end<total-5: fail("Incomplete captions")
    voice=base64.b64decode(c["voice_ogg_b64"],validate=True)
    if not voice.startswith(b"OggS") or len(voice)>1_000_000: fail("Chapter voice must be Ogg under 1MB")
    return total,voice
def load_manifest(p,approved=True):
    m=json.loads(Path(p).read_text(encoding="utf-8"))
    d=scheduled_date(m["id"])
    title=daily.clean(m["title"],100)
    if "#shorts" in title.lower(): fail("Documentary cannot be labeled Shorts")
    desc=daily.clean(m["description"],4500)
    if "AI-generated narration" not in desc: fail("Missing narration disclosure")
    daily.clean(m["producer"],100)
    daily.clean(m["original_contribution"],2000)
    daily.clean(m["narrative_arc"],2000)
    chapters=m["chapters"]
    if not 5<=len(chapters)<=24: fail("Chapter count")
    seen=set();loaded=[];total=0.
    for i,ref in enumerate(chapters,1):
        path=ref["path"]
        if path!=f"episodes/documentaries/chapters/{m['id']}/{i:02d}.json" or path in seen: fail("Chapter path/order")
        seen.add(path);p=ROOT/path
        if not SHA.fullmatch(ref["sha256"]) or sha(p)!=ref["sha256"]: fail("Chapter file changed")
        c=json.loads(p.read_text(encoding="utf-8"))
        t,v=chapter_validate(c,desc)
        loaded.append((c,t,v));total+=t
    if not 240<=total<=480: fail("Documentary duration must be 4–8 minutes")
    if approved: validate_review(m,loaded,total)
    return m,loaded,d,total
def validate_review(m,loaded,total):
    r=m.get("review",{})
    if r.get("verdict")!="APPROVED" or not r.get("reviewer","").strip() or r["reviewer"].strip().casefold()==m["producer"].strip().casefold() or r.get("issues")!=[]: fail("Independent approval missing")
    if r.get("manifest_sha256")!=manifest_digest(m): fail("Manifest changed after review")
    if not SHA.fullmatch(str(r.get("preview_sha256",""))): fail("Exact preview identity required")
    checks=r.get("checks",{})
    if set(checks)!=set(CHECKS): fail("Review checklist mismatch")
    mode=r.get("review_mode")
    if mode=="direct":
        if any(checks[k] is not True for k in CHECKS): fail("Incomplete direct review")
    elif mode=="measured":
        if checks["watched_full_preview"] is not False or checks["listened_full_audio"] is not False: fail("Never claim direct playback in measured mode")
        if any(checks[k] is not True for k in CHECKS if k not in ("watched_full_preview","listened_full_audio")): fail("Editorial review incomplete")
        v=r.get("visual_evidence",{})
        if v.get("full_decode") is not True or v.get("all_shots_cues_and_transitions_inspected") is not True or v.get("frames_inspected",0)<int(total/2) or v.get("preview_sha256")!=r["preview_sha256"]: fail("Insufficient full-timeline inspection")
        reports=r.get("chapter_audio_evidence",[])
        if len(reports)!=len(loaded): fail("All chapter reports required")
        for e,(c,t,voice) in zip(reports,loaded):
            s=e.get("signal",{})
            if not (e.get("method")=="whisper_word_timestamps_ffmpeg_signal_v1" and e.get("passed") is True
                and e.get("manifest_sha256")==manifest_digest(c) and e.get("voice_sha256")==hashlib.sha256(voice).hexdigest()
                and SHA.fullmatch(str(e.get("preview_sha256",""))) and e.get("transcript","").strip()
                and e.get("caption_text_matches_script") is True and 0<=e["script_wer"]<=.12 and .90<=e["caption_match_fraction"]<=1
                and 0<=e["max_caption_offset_seconds"]<=.8 and .50<=e["min_cue_match_fraction"]<=1
                and -20<=s["lufs"]<=-12 and s["true_peak_dbfs"]<=-.5 and 0<=s["longest_silence_s"]<=1.7):
                fail("Chapter audio evidence invalid")
        s=r.get("final_signal",{})
        if not (-20<=s["lufs"]<=-12 and s["true_peak_dbfs"]<=-.5 and 0<=s["longest_silence_s"]<=1.7 and abs(s["duration_s"]-total)<1): fail("Final audio signal failed")
    else: fail("Unknown review mode")
def ass_header():
    s=daily.ASS_HEADER.replace("PlayResX: 720","PlayResX: 1920").replace("PlayResY: 1280","PlayResY: 1080")
    return s.replace("Style: Credit,Liberation Sans,22","Style: Credit,Liberation Sans,30")
def render_chapter(c,t,voice,out,cache,style="field_notes"):
    import tempfile
    out=out.resolve();old=Path.cwd()
    with tempfile.TemporaryDirectory(prefix="obl-doc-") as tmp:
        os.chdir(tmp)
        try:
            src=[]
            for s in c["sources"]:
                p=cache/(s["sha256"]+".mp4")
                if not p.exists(): daily.fetch(s,p)
                if sha(p)!=s["sha256"]: fail("Source cache hash")
                src.append(p)
            enhanced=bool(c.get("graphics"))
            caption=daily.editorial_graphics.add_style(ass_header()) if enhanced else ass_header()
            for cue in c["captions"]:caption+=daily.event(cue["start"],cue["end"],"Sub",960,925,daily.editorial_graphics.wrap_caption(cue["text"],1920) if enhanced else cue["text"])
            if enhanced:caption+=daily.editorial_graphics.render_events(c["graphics"],1920,1080,style)
            time=0.;files=[]
            for i,s in enumerate(c["shots"]):
                n=round((time+s["duration"])*30)-round(time*30);name=f"shot{i:02d}.mp4"
                daily.ff("-ss",s["start"],"-threads",2,"-i",src[s["source"]],"-an","-vf","scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30","-frames:v",n,"-c:v","libx264","-preset","ultrafast","-threads",3,"-crf",20,"-pix_fmt","yuv420p",name)
                if int(daily.probe(name)["streams"][0].get("nb_frames",0))!=n: fail("Source shot too short")
                files.append(f"file '{name}'")
                credit=c["sources"][s["source"]]["credit"]
                caption+=daily.event(time,time+s["duration"],"Credit",960,1010,daily.editorial_graphics.wrap_credit(credit,1920) if enhanced else credit)
                time+=s["duration"]
            Path("shots.txt").write_text("\n".join(files));Path("captions.ass").write_text(caption,encoding="utf-8")
            Path("voice.ogg").write_bytes(voice)
            vd=float(daily.probe("voice.ogg")["format"]["duration"])
            if abs(vd-t)>.8: fail("Narration duration mismatch")
            daily.ff("-f","concat","-safe",0,"-i","shots.txt","-i","voice.ogg","-map","0:v","-map","1:a","-vf","ass=captions.ass","-af","loudnorm=I=-16:LRA=8:TP=-1.5,apad","-t",round(t*30)/30,"-ar",48000,"-ac",1,"-c:a","aac","-b:a","128k","-c:v","libx264","-preset","veryfast","-crf",21,"-threads",4,"-pix_fmt","yuv420p",out)
            result=daily.probe(out)["streams"]
            if len(result)!=2 or (result[0]["width"],result[0]["height"],result[0]["codec_name"],result[1]["codec_name"])!=(1920,1080,"h264","aac"): fail("Chapter output format")
            daily.ff("-xerror","-i",out,"-f","null","-")
        finally:os.chdir(old)
def render(m,loaded,total,out,work,qc=False):
    out=out.resolve();work=work.resolve();work.mkdir(parents=True,exist_ok=True)
    cache=work/"sources";cache.mkdir(exist_ok=True)
    parts=[]
    for i,(c,t,voice) in enumerate(loaded,1):
        part=work/f"chapter-{i:02d}.mp4"
        render_chapter(c,t,voice,part,cache,m.get("editorial",{}).get("visual_style","field_notes"));parts.append(part)
        if qc:
            draft=work/f"chapter-{i:02d}.json";draft.write_text(json.dumps(c,ensure_ascii=False),encoding="utf-8")
            subprocess.run([sys.executable,str(ROOT/"episodes/daily/audio_qc.py"),str(draft),str(part),"--out",str(work/f"chapter-{i:02d}-qc.json")],check=True)
    # Safe generated relative names; concat without re-encoding preserves chapter analysis.
    listing=work/"chapters.txt";listing.write_text("\n".join(f"file '{p.name}'" for p in parts))
    daily.ff("-f","concat","-safe",0,"-i",listing,"-c","copy","-movflags","+faststart",out)
    daily.ff("-xerror","-i",out,"-f","null","-")
    p=daily.probe(out);duration=float(p["format"]["duration"])
    if abs(duration-total)>1 or not 240<=duration<=481: fail("Final documentary duration mismatch")
    if qc:
        from audio_qc import signal
        evidence={"manifest_sha256":manifest_digest(m),"preview_sha256":sha(out),"duration":duration,"full_decode":True,"final_signal":signal(out),
                  "chapters":[{"file":p.name,"sha256":sha(p)} for p in parts]}
        (work/"final-qc.json").write_text(json.dumps(evidence,indent=2))
    (work/"render-receipt.json").write_text(json.dumps({"manifest_sha256":manifest_digest(m),"video_sha256":sha(out),"duration":duration}))
    print("Validated documentary preview",duration,sha(out))
def upload(m,movie,when):
    immediate=m["id"]==LAUNCH_ID and when is None
    if immediate and datetime.now(TZ)>=datetime.combine(ANCHOR,time(19),TZ): fail("Immediate launch window closed; use regular slots")
    if not immediate and (when is None or when<=datetime.now(TZ)): fail("Missed documentary slot, never publish late")
    sys.path.insert(0,str(ROOT))
    from connect_youtube import CHANNEL, ROOT as API, call, verify
    cfg=json.loads(os.environ["YOUTUBE_OAUTH"])
    _,auth=call("https://oauth2.googleapis.com/token",data=urlencode({**cfg,"grant_type":"refresh_token"}).encode(),mime="application/x-www-form-urlencoded")
    token=auth["access_token"];verify(token)
    _,channels=call(API+"youtube/v3/channels?part=contentDetails&mine=true",token)
    pl=channels["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"];page=""
    tag=f"One Bolt Later documentary {m['id']}"
    while True:
        params={"part":"snippet,contentDetails","playlistId":pl,"maxResults":50}
        if page:params["pageToken"]=page
        _,data=call(API+"youtube/v3/playlistItems?"+urlencode(params),token)
        for it in data.get("items",[]):
            if it["snippet"]["title"]==m["title"] or tag in it["snippet"].get("description",""):
                print("Duplicate detected, skipping",it["contentDetails"]["videoId"]);return
        page=data.get("nextPageToken")
        if not page:break
    at=None if immediate else when.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    metadata={"snippet":{"title":m["title"],"description":m["description"]+"\n\n"+tag,"categoryId":"28"},
              "status":{"privacyStatus":"public" if immediate else "private","selfDeclaredMadeForKids":False}}
    if not immediate: metadata["status"]["publishAt"]=at
    if Path(movie).stat().st_size>500*1024**2:fail("Output over conservative 500 MB limit; re-review a smaller render")
    headers,_=call(API+"upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=false",token,json.dumps(metadata).encode())
    location=headers["Location"];p=urlsplit(location)
    if p.scheme!="https" or p.hostname not in ("www.googleapis.com","youtube.googleapis.com"):fail("Unexpected upload host")
    _,result=call(location,token,Path(movie).read_bytes(),"video/mp4","PUT")
    vid=result["id"]
    print("Video ID",vid,flush=True)
    _,check=call(API+"youtube/v3/videos?"+urlencode({"part":"status,snippet","id":vid}),token)
    item=check["items"][0];st=item["status"]
    if item["snippet"]["channelId"]!=CHANNEL:fail("Unexpected channel; inspect Studio, do not retry")
    if immediate:
        if st["privacyStatus"]!="public":fail("Immediate launch not public; inspect Studio, do not retry")
    elif st["privacyStatus"]!="private" or datetime.fromisoformat(st["publishAt"].replace("Z","+00:00"))!=when:fail("Unexpected YouTube status; inspect Studio, do not retry")
    receipt={"documentary":m["id"],"video_id":vid,"publish_at":at,"watch_url":"https://www.youtube.com/watch?v="+vid,"state":"public" if immediate else "scheduled"}
    Path(os.environ.get("RUNNER_TEMP","."),"documentary-receipt.json").write_text(json.dumps(receipt))
    print("PUBLIC" if immediate else "SCHEDULED",receipt,flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("manifest",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--work",type=Path,required=True);p.add_argument("--preview",action="store_true");p.add_argument("--qc",action="store_true");p.add_argument("--upload-existing",action="store_true");p.add_argument("--verify-reviewed-preview",action="store_true");a=p.parse_args()
    if a.preview and (a.upload_existing or a.verify_reviewed_preview):fail("Draft cannot publish")
    if a.upload_existing and a.verify_reviewed_preview:fail("Separate offline verification from credentialed upload")
    if a.qc and not a.preview:fail("QC belongs to draft review")
    m,loaded,when,total=load_manifest(a.manifest,approved=not a.preview)
    if a.verify_reviewed_preview:
        if a.manifest.stem!=m["id"] or not a.out.is_file() or sha(a.out)!=m["review"]["preview_sha256"]:fail("Reviewed video SHA mismatch")
        a.work.mkdir(parents=True,exist_ok=True)
        q=daily.probe(a.out);v=q["streams"];duration=float(q["format"]["duration"])
        if len(v)!=2 or (v[0]["width"],v[0]["height"],v[0]["codec_name"],v[1]["codec_name"])!=(1920,1080,"h264","aac") or abs(duration-total)>1:fail("Reviewed video format mismatch")
        daily.ff("-xerror","-i",a.out,"-f","null","-")
        (a.work/"render-receipt.json").write_text(json.dumps({"manifest_sha256":manifest_digest(m),"video_sha256":sha(a.out),"duration":duration}))
    elif a.upload_existing:
        if a.manifest.stem!=m["id"]:fail("Queue filename mismatch")
        if not a.out.is_file():fail("Missing validated same-run output")
        receipt=json.loads((a.work/"render-receipt.json").read_text())
        if receipt.get("manifest_sha256")!=manifest_digest(m) or receipt.get("video_sha256")!=sha(a.out) or sha(a.out)!=m["review"]["preview_sha256"]:fail("Same-run render receipt mismatch")
        upload(m,a.out,when)
    else:
        render(m,loaded,total,a.out,a.work,a.qc)
if __name__=="__main__":
    try:main()
    except Exception as e:
        print(type(e).__name__+": Documentary step failed; no blind upload retry.",file=sys.stderr)
        if isinstance(e,ValueError): print(str(e),file=sys.stderr)
        sys.exit(1)
