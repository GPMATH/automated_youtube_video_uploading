"""Objective fallback review of the EXACT rendered video. No upload or approval."""
import argparse, array, base64, difflib, hashlib, json, math, re, subprocess, sys
from pathlib import Path
from statistics import median
from quality import manifest_digest

def normal(s):
    s=s.lower().replace("’","'")
    s=re.sub(r"\bn[. ]?o[. ]?a[. ]?a\b|\bnoah\b","noaa",s)
    s=re.sub(r"\bn[. ]?w\b|\bnorthwest\b|\bnorth west\b","nw",s)
    s=re.sub(r"\b(rota)[ -]?(one|1)\b",r"\1 1",s)
    s=re.sub(r"\btwo thousand (and )?six\b","2006",s)
    s=re.sub(r"\beleven\b","11",s)
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?",s)

def wer(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nextrow=[i]
        for j,y in enumerate(b,1):
            nextrow.append(min(row[j]+1,nextrow[-1]+1,row[j-1]+(x!=y)))
        row=nextrow
    return row[-1]/max(1,len(a))

def signal(video):
    p=subprocess.run(["ffmpeg","-hide_banner","-i",str(video),"-vn","-af","loudnorm=I=-16:LRA=8:TP=-1.5:print_format=json","-f","null","-"],capture_output=True,text=True,check=True)
    obj=json.loads(re.findall(r"\{\s*\"input_i\".*?\}",p.stderr,re.S)[-1])
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-vn","-ac","1","-ar","16000","-f","s16le","-"])
    a=array.array("h",raw)
    if sys.byteorder!="little": a.byteswap()
    blocks=[a[i:i+800] for i in range(0,len(a),800)]
    silence=longest=0
    for b in blocks:
        rms=math.sqrt(sum(x*x for x in b)/max(1,len(b)))/32768
        silence=silence+1 if rms < 10**(-45/20) else 0
        longest=max(longest,silence)
    return {"lufs":float(obj["input_i"]),"true_peak_dbfs":float(obj["input_tp"]),"longest_silence_s":round(longest*.05,3),"duration_s":len(a)/16000}

def evaluate(ep,video,segments):
    expected=normal(ep["script"])
    actual=[]; times=[]
    for seg in segments:
        for w in seg["words"]:
            tokens=normal(w["word"])
            actual.extend(tokens)
            times.extend([(w["start"],w["end"])]*len(tokens))
    # Align exact tokens; preserve actual ASR timestamps, no forced script prompting.
    # Normalize across multiword aliases by using token stream from timestamps; proper
    # names that are unrecognized still count as errors and must be inspected.
    matches={}
    for m in difflib.SequenceMatcher(a=expected,b=actual,autojunk=False).get_matching_blocks():
        for j in range(m.size): matches[m.a+j]=m.b+j
    cues=[]; pos=0
    for c in ep["captions"]:
        words=normal(c["text"])
        ix=list(range(pos,pos+len(words))); pos+=len(words)
        matched=[times[matches[k]] for k in ix if k in matches]
        frac=len(matched)/max(1,len(words))
        offset=max([max(0,c["start"]-a,b-c["end"]) for a,b in matched],default=99)
        cues.append({"text":c["text"],"match_fraction":round(frac,4),"max_offset_s":round(offset,3)})
    error=wer(expected,actual)
    coverage=len(matches)/max(1,len(expected))
    maxoff=max((c["max_offset_s"] for c in cues),default=99)
    mincue=min((c["match_fraction"] for c in cues),default=0)
    sig=signal(video)
    out={"method":"whisper_word_timestamps_ffmpeg_signal_v1","manifest_sha256":manifest_digest(ep),
         "preview_sha256":hashlib.sha256(Path(video).read_bytes()).hexdigest(),
         "voice_sha256":hashlib.sha256(base64.b64decode(ep["voice_ogg_b64"])).hexdigest(),
         "script_wer":round(error,4),"caption_match_fraction":round(coverage,4),
         "max_caption_offset_seconds":maxoff,"min_cue_match_fraction":mincue,"signal":sig,
         "transcript":" ".join(s["text"].strip() for s in segments),"segments":segments,"cues":cues,
         "caption_text_matches_script":normal(" ".join(c["text"] for c in ep["captions"]))==expected}
    out["passed"]=bool(out["caption_text_matches_script"] and error<=.12 and coverage>=.90 and maxoff<=.80 and mincue>=.50
                       and -20<=sig["lufs"]<=-12 and sig["true_peak_dbfs"]<=-.5 and sig["longest_silence_s"]<=1.7)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("manifest",type=Path);p.add_argument("video",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--asr-json",type=Path)
    a=p.parse_args();ep=json.loads(a.manifest.read_text())
    if a.asr_json: segments=json.loads(a.asr_json.read_text())
    else:
        from faster_whisper import WhisperModel
        model=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=4)
        import numpy as np
        pcm=subprocess.check_output(["ffmpeg","-v","error","-i",str(a.video),"-vn","-ac","1","-ar","16000","-f","f32le","-"])
        segs,_=model.transcribe(np.frombuffer(pcm,dtype="<f4"),beam_size=5,word_timestamps=True,vad_filter=False)
        segments=[{"text":s.text,"start":s.start,"end":s.end,"avg_logprob":s.avg_logprob,
                   "words":[{"word":w.word,"start":w.start,"end":w.end,"probability":w.probability} for w in s.words]} for s in segs]
    r=evaluate(ep,a.video,segments);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k not in ("segments","cues")},indent=2))
    if not r["passed"]: print("HOLD: inspect report and revise; no approval")
if __name__=="__main__": main()
