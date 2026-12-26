"""Propose source-timed caption boundaries from verified ASR; no approval/upload."""
import argparse,copy,difflib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"episodes/daily"))
from audio_qc import normal
from quality import manifest_digest
def propose(m,q):
    if q.get("manifest_sha256")!=manifest_digest(m):raise ValueError("QC report not bound to this manifest")
    if q.get("passed") or q.get("max_caption_offset_seconds",0)<=.8:return None
    s=q["signal"]
    if not (q.get("caption_text_matches_script") is True and q["script_wer"]<=.12 and q["caption_match_fraction"]>=.90 and q["min_cue_match_fraction"]>=.50 and -20<=s["lufs"]<=-12 and s["true_peak_dbfs"]<=-.5 and s["longest_silence_s"]<=1.7):return None
    expected=normal(m["script"]);actual=[];times=[]
    for seg in q["segments"]:
        for w in seg["words"]:
            tokens=normal(w["word"]);actual.extend(tokens);times.extend([(w["start"],w["end"])]*len(tokens))
    matches={}
    for b in difflib.SequenceMatcher(a=expected,b=actual,autojunk=False).get_matching_blocks():
        for j in range(b.size):matches[b.a+j]=b.b+j
    cues=copy.deepcopy(m["captions"]);cursor=0
    bounds=[]
    for c in cues:
        n=len(normal(c["text"]));words=[times[matches[k]] for k in range(cursor,cursor+n) if k in matches];cursor+=n
        bounds.append((min(w[0] for w in words),max(w[1] for w in words)) if words else None)
    if any(not x for x in bounds):return None
    total=sum(x["duration"] for x in m["shots"])
    # Correct only problematic starts/ends. If one word starts in the prior gap,
    # use a shared boundary at its measured start; preserve transcript.
    for i,c in enumerate(cues):
        a,b=bounds[i]
        if c["start"]-a>.6:
            c["start"]=max(0,round(a,3))
            if i:cues[i-1]["end"]=min(cues[i-1]["end"],c["start"])
        if b-c["end"]>.6:
            c["end"]=min(total,round(b,3))
            if i+1<len(cues):cues[i+1]["start"]=max(cues[i+1]["start"],c["end"])
    end=0.
    if cues==m["captions"]:return None
    for c in cues:
        if c["start"]<end-.001 or c["end"]<=c["start"] or c["end"]-c["start"]>6:return None
        end=c["end"]
    return {"manifest_sha256":q["manifest_sha256"],"preview_sha256":q["preview_sha256"],"captions":cues,"note":"Timing-only suggestion; commit as revised draft with new hash and rerender/review. No approval."}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--qc",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=propose(json.loads(a.manifest.read_text()),json.loads(a.qc.read_text()))
    if r:a.out.write_text(json.dumps(r,indent=2));print("Caption correction proposed")
if __name__=="__main__":main()
