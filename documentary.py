"""One Bolt Later review-only documentary pipeline. No publishing credentials."""
import base64, datetime, hashlib, json, os, re, subprocess, sys, textwrap, wave
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlsplit

SOURCE = "https://discovery.larc.nasa.gov/PDF_FILES/MCO_report_2.pdf"
LICENSE = "https://www.pexels.com/license/"
OUT = Path("review")
FACTS = """In 1999 NASA lost Mars Climate Orbiter. A ground program recorded
thruster impulse in pound-force seconds. Navigation software expected newton-seconds.
1 pound-force second is about 4.45 newton-seconds. The underestimated impulses
accumulated and the approach was too low. A useful engineering lesson is to
test interfaces with a known input and explicitly declare units."""
QUERIES = ["night sky stars", "electronics circuit board", "calculator", "telescope"]

def api(path=None, body=None):
    if path:
        url = "https://api.pexels.com/v1/videos/" + path
        key = os.environ["PEXELS_API_KEY"]
    else:
        url = "https://api.openai.com/v1/responses"
        key = "Bearer " + os.environ["OPENAI_API_KEY"]
    data = json.dumps(body).encode() if body else None
    with urlopen(Request(url, data, {"Authorization":key,"Content-Type":"application/json"}),timeout=65) as r:
        return json.load(r)

def media(v):
    files = [f for f in v["video_files"] if f["file_type"]=="video/mp4"
             and 720 <= (f.get("width") or 0) <= 1440 and f["height"]>f["width"]
             and urlsplit(f["link"]).scheme=="https"
             and urlsplit(f["link"]).hostname in ("videos.pexels.com","www.pexels.com","player.vimeo.com")]
    if not files or v["duration"]<6 or not v["user"]["name"].strip() or not v["url"].startswith("https://www.pexels.com/video/"):
        raise ValueError("Missing video, source or creator")
    return min(files,key=lambda f:abs(f["width"]-1080))

NASA_RULES = "https://www.nasa.gov/nasa-brand-center/images-and-media/"

def nasa(endpoint):
    with urlopen("https://images-api.nasa.gov/"+endpoint,timeout=25) as r:
        return json.load(r)["collection"]["items"]

def nasa_item(item):
    from urllib.parse import quote
    m=item["data"][0]
    key=m["nasa_id"]
    if m.get("media_type")!="video" or not re.fullmatch(r"[a-zA-Z0-9_.-]+",key) or key in (".",".."):
        raise ValueError("Invalid NASA ID")
    files=[f["href"].replace("http://","https://",1) for f in nasa("asset/"+quote(key))
           if f["href"].replace("http://","https://",1).startswith("https://images-assets.nasa.gov/video/"+key+"/") and
           f["href"].lower().endswith(("~small.mp4","~medium.mp4","~mobile.mp4","~low.mp4"))]
    if not files: raise ValueError("No NASA MP4")
    link=min(files,key=lambda x: 0 if x.endswith("~small.mp4") else 1)
    return dict(id=key,url="https://images.nasa.gov/details/"+key,creator=m.get("photographer") or m.get("center") or "NASA",
                title=m["title"],credit="",file=link)

def nasa_draft():
    clips=[]
    for q in ["Mars", "mission control", "spacecraft", "Mars orbit"]:
        for item in nasa("search?"+urlencode(dict(q=q,media_type="video")))[:10]:
            if item["data"][0]["nasa_id"] in [c["id"] for c in clips]: continue
            try: clip=nasa_item(item)
            except ValueError: continue
            clips.append(clip)
            break
        else: raise ValueError("No NASA candidate for "+q)
    return clips

def nasa_check(c):
    key=c["id"]
    rows=nasa("search?"+urlencode(dict(nasa_id=key,media_type="video")))
    item=next((x for x in rows if x["data"][0]["nasa_id"]==key),None)
    if not item: raise ValueError("Unknown NASA ID")
    source=nasa_item(item)
    if any(c.get(k)!=source[k] for k in ("id","url","creator","title","file")) or not c.get("credit","").strip():
        raise ValueError("NASA source mismatch or missing verified credit")
    return dict(link=source["file"],id=source["file"])

def parse_script(res):
    parts=[c for o in res.get("output",[]) for c in o.get("content",[])]
    if any(c.get("type")=="refusal" for c in parts):
        raise ValueError("Script request refused. Review the prompt before retrying.")
    raw=next((c.get("text") for c in parts if c.get("type")=="output_text"),"")
    try:
        obj=json.loads(raw)
    except (TypeError,ValueError):
        obj={}
    lines=obj.get("lines") if isinstance(obj,dict) else None
    if res.get("status")=="completed" and isinstance(lines,list) and len(lines)==4 and all(
            isinstance(s,str) and 4<=len(s.split())<=25 and len(s)<=165 and
            re.fullmatch(r"[\w .,?!’'–-]+",s) for s in lines):
        return lines,"OpenAI draft. Verify all four lines and footage rights."
    return [
        "How did a unit conversion help send NASA’s Mars Climate Orbiter too low in 1999?",
        "One ground program reported thruster impulses in pound-force seconds. Navigation software expected newton-seconds.",
        "One pound-force second equals about 4.45 newton-seconds. The software underestimated each of those small pushes.",
        "How would you catch that? Send one known impulse through both programs and compare the results."
    ],"Fallback Mars draft. AI output incomplete or invalid. Review all facts and footage rights."

def draft():
    use_nasa=os.getenv("SOURCE_MODE")=="NASA" or not os.getenv("PEXELS_API_KEY")
    clips=nasa_draft() if use_nasa else []
    for q in ([] if use_nasa else QUERIES):
        results=api("search?"+urlencode(dict(query=q,orientation="portrait",per_page=20)))
        for v in results["videos"]:
            try: media(v)
            except ValueError: continue
            if v["id"] not in [c["id"] for c in clips]:
                clips.append(dict(id=v["id"],creator=v["user"]["name"],url=v["url"]))
                break
        else: raise ValueError("No suitable clip for "+q)
    res=api(body=dict(model="gpt-5.4-mini",store=False,max_output_tokens=1300,
        input="Write a short engineering documentary from these facts only. Return JSON with key lines, an array of four plain English narration strings of 12 to 19 words each. Start with a hook, explain the unit mismatch, show the conversion, end with a concrete testing lesson. No markup. "+FACTS,
        text={"format":{"type":"json_schema","name":"mars_narration","strict":True,
            "schema":{"type":"object","properties":{"lines":{"type":"array",
                "items":{"type":"string"},"minItems":4,"maxItems":4}},
                "required":["lines"],"additionalProperties":False}}}))
    lines,origin=parse_script(res)
    (OUT/"script-source.txt").write_text(origin)
    print(origin)
    for clip,line in zip(clips,lines):
        clip.update(line=line,approved_id=0)
    (OUT/"plan.json").write_text(json.dumps(clips,ensure_ascii=False),encoding="utf8")
    (OUT/"READ-ME.txt").write_text("Review every line against "+SOURCE+" and watch each linked clip. Check "+LICENSE+" and third-party rights. Reject uncertain items. For each cleared scene replace approved_id 0 with its numeric id. Paste compact array into reviewed_plan. Never paste secrets.")

    if use_nasa:
        (OUT/"READ-ME.txt").write_text("Check facts against "+SOURCE+". Watch each file and inspect the NASA source. Check "+NASA_RULES+" and retain dated evidence of commercial clearance. Reject uncertain rights, third party content, misleading illustrations, visible logos, endorsement risks and uncleared identifiable people. Fill credit with the verified full attribution, then copy each quoted id into approved_id only after approval. Keep the JSON on one line. No public upload.")

def validate(plan):
    if not isinstance(plan,list) or len(plan)!=4: raise ValueError("Need four scenes")
    use_nasa=isinstance(plan[0]["id"],str)
    for c in plan:
        valid=isinstance(c["id"],str) and bool(c["id"].strip()) if use_nasa else type(c["id"])==int and c["id"]>0
        if not valid or c.get("approved_id")!=c["id"]:
            raise ValueError("Missing per-clip approval")
        if not 4<=len(c["line"].split())<=25 or len(c["line"])>165 or not re.fullmatch(r"[\w .,?!’'–-]+",c["line"]):
            raise ValueError("Use short plain narration lines")
    if len({c["id"] for c in plan})!=4: raise ValueError("Duplicate footage")
    if use_nasa: return [nasa_check(c) for c in plan]
    verified=[]
    for c in plan:
        v=api("videos/"+str(c["id"]))
        if (v["id"],v["url"],v["user"]["name"])!=(c["id"],c["url"],c["creator"]):
            raise ValueError("Source or credit mismatch")
        verified.append(media(v))
    return verified

def speak(line):
    import websocket
    ws=websocket.create_connection("wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini",
        header=["Authorization: Bearer "+os.environ["OPENAI_API_KEY"]],timeout=45)
    try:
        ws.send(json.dumps({"type":"conversation.item.create","item":{"type":"message","role":"user",
            "content":[{"type":"input_text","text":line}]}}))
        ws.send(json.dumps({"type":"response.create","response":{"output_modalities":["audio"],
            "audio":{"output":{"voice":"marin","format":{"type":"audio/pcm","rate":24000}}},
            "instructions":"Read the user text exactly once as written, in a clear, measured English documentary voice. No introductions or additions."}}))
        pcm=bytearray()
        while True:
            e=json.loads(ws.recv())
            if e["type"]=="error": raise ValueError("Realtime error: "+str(e["error"].get("code")))
            if e["type"]=="response.output_audio.delta": pcm.extend(base64.b64decode(e["delta"]))
            if e["type"]=="response.done":
                if e["response"]["status"]!="completed" or not 48000<len(pcm)<720000: raise ValueError("Check narration")
                return pcm
    finally: ws.close()

def ff(*args):
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-y",*args],check=True)

def render(plan):
    files=validate(plan)
    credits=["Mars Climate Orbiter | The missing conversion","AI-generated narration. Illustrative stock footage, not mission footage.",SOURCE,"Footage via Pexels https://www.pexels.com/",LICENSE]
    use_nasa=isinstance(plan[0]["id"],str)
    if use_nasa:
        credits=credits[:3]+["Illustrative NASA library footage. No endorsement implied.",NASA_RULES]
    audit=[]
    for i,(c,f) in enumerate(zip(plan,files)):
        with urlopen(f["link"],timeout=60) as r:
            data=r.read(80000001)
        if not 0<len(data)<=80000000: raise ValueError("Clip exceeds size limit")
        Path(str(i)+".mp4").write_bytes(data)
        credits.append((c["credit"] if use_nasa else c["creator"])+" — "+c["url"])
        audit.append(dict(id=c["id"],file_id=f["id"],sha256=hashlib.sha256(data).hexdigest(),
            creator=c["creator"],source=c["url"],license=NASA_RULES if use_nasa else LICENSE,credit=c["credit"] if use_nasa else c["creator"],line=c["line"],approved_id=c["approved_id"],
            reviewer=os.environ["GITHUB_ACTOR"],run=os.environ["GITHUB_RUN_ID"],checked=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    for i,c in enumerate(plan):
        pcm=speak(c["line"])
        with wave.open("audio.wav","wb") as w:
            w.setparams((1,2,24000,0,"NONE","")); w.writeframes(pcm)
        seconds=len(pcm)/48000
        captions=textwrap.wrap(c["line"],23)
        filters=["scale=720:1280:force_original_aspect_ratio=increase","crop=720:1280","fps=30",
            "drawtext=text='ONE BOLT LATER   /   AI NARRATION':fontsize=23:x=50:y=110:fontcolor=yellow:box=1:boxcolor=black@0.8:boxborderw=9"]
        for j,s in enumerate(captions):
            Path(f"cap{j}.txt").write_text(s,encoding="utf8")
            filters.append(f"drawtext=textfile=cap{j}.txt:fontsize=39:fontcolor=white:x=(w-text_w)/2-24:y=910:box=1:boxcolor=black@0.8:boxborderw=12:enable='between(t,{seconds*j/len(captions)},{seconds*(j+1)/len(captions)})'")
        ff("-stream_loop","-1","-i",f"{i}.mp4","-i","audio.wav","-map","0:v:0","-map","1:a:0","-vf",",".join(filters),"-t",str(seconds),"-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","pcm_s16le",f"part{i}.mkv")
    Path("parts.txt").write_text("".join(f"file part{i}.mkv\n" for i in range(4)))
    video=str(OUT/"preview.mp4")
    ff("-f","concat","-i","parts.txt","-c:v","copy","-c:a","aac",video)
    ff("-i",video,"-f","null","-")
    (OUT/"credits.txt").write_text("\n".join(credits),encoding="utf8")
    (OUT/"rights.json").write_text(json.dumps(audit,indent=2))

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    for k in ("OPENAI_API_KEY",):
        if not os.getenv(k): sys.exit("Missing "+k)
    raw=os.getenv("PLAN","").strip()
    if raw: render(json.loads(raw))
    else: draft()

