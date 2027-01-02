"""Read-only publication check: no upload, no deletion, no AI calls."""
from __future__ import annotations
import json,os,subprocess,sys,datetime as dt
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
TZ=ZoneInfo("Europe/Vilnius")
UTC=dt.timezone.utc
# One Short a day while YouTube's Shorts feed is stalled (owner, 2026-12-28).
# To go back to three a day, change this line to ("0800","1200","2100").
ACTIVE_SLOTS=("2100",)
ONE_A_DAY_FROM=dt.date(2026,12,29)
def expected(now):
    today=now.date()
    for i in range(-4,3):
        d=today+dt.timedelta(days=i)
        if d<dt.date(2026,12,26):continue
        for slot in (ACTIVE_SLOTS if d>=ONE_A_DAY_FROM else ("0800","1200","2100")):
            yield "daily",f"{d}-{slot}",dt.datetime.combine(d,dt.time(int(slot[:2])),TZ)
        if d==dt.date(2026,12,26):yield "documentaries",str(d),None
        elif (d-dt.date(2026,12,28)).days>=0 and (d-dt.date(2026,12,28)).days%2==0:
            yield "documentaries",str(d),dt.datetime.combine(d,dt.time(19),TZ)
def state(expected_at,now,manifest,items):
    if len(items)>1:return "duplicate_tag"
    if not items:
        if not manifest:return "no_queue" if expected_at is None or expected_at<=now else "not_prepared"
        return "missing_video" if expected_at is None or expected_at+dt.timedelta(minutes=30)<=now else "awaiting_upload"
    s=items[0]["status"];vis=s.get("privacyStatus")
    if vis=="public":return "public"
    if expected_at and expected_at+dt.timedelta(minutes=30)<now:return "not_public_after_slot"
    if vis=="private" and s.get("publishAt"):
        a=dt.datetime.fromisoformat(s["publishAt"].replace("Z","+00:00"))
        return "scheduled" if expected_at==a else "wrong_schedule"
    return "unexpected_visibility"
def publication_readiness(slots,now):
    # Every slot of the next two days, at most six.
    future=sorted((x for x in slots if x["format"]=="daily" and x["expected_at"] and dt.datetime.fromisoformat(x["expected_at"])>now),key=lambda x:x["expected_at"])[:6]
    scheduled=[x["id"] for x in future if x["status"]=="scheduled"]
    buffer={"target":len(future),"confirmed_scheduled":len(scheduled),"scheduled_ids":scheduled,"gaps":[x["id"] for x in future if x["status"]!="scheduled"]}
    risks=[{"id":x["id"],"format":x["format"],"expected_at":x["expected_at"],"status":x["status"]} for x in slots if x["expected_at"] and now<dt.datetime.fromisoformat(x["expected_at"])<=now+dt.timedelta(hours=16) and x["status"]!="scheduled"]
    return buffer,risks
def to_retry(slots,now,age):
    """Approved Shorts that never reached YouTube. Fresh tickets may still be uploading, so they wait."""
    future=[x["id"] for x in slots if x["format"]=="daily" and x["status"]=="awaiting_upload"
            and dt.datetime.fromisoformat(x["expected_at"])>now+dt.timedelta(minutes=25) and age(x["id"])>1800][:3]
    # One missed, approved ticket per health run. Never recover legacy slots or
    # uncertain visibility; the release validates the original preview and checks duplicates again.
    overdue=[x["id"] for x in slots if x["format"]=="daily" and x["status"]=="missing_video"
             and x["id"][:10]>="2027-01-01"
             and now-dt.timedelta(days=4)<=dt.datetime.fromisoformat(x["expected_at"])<=now-dt.timedelta(minutes=30)
             and age(x["id"])>1800]
    return future+sorted(overdue)[:1]
def ticket_age(eid):
    p=subprocess.run(["git","-C",str(ROOT),"log","-1","--format=%ct","--",f"episodes/daily/queue/{eid}.json"],capture_output=True,text=True)
    return dt.datetime.now().timestamp()-float(p.stdout.strip() or "inf")
def main():
    from connect_youtube import CHANNEL, ROOT as API,call,verify,refresh_access_token,OAuthRefreshError
    now=dt.datetime.now(TZ)
    try:
        token=refresh_access_token(os.environ.get("YOUTUBE_OAUTH"), "YOUTUBE_OAUTH")
    except OAuthRefreshError as err:
        out=Path(os.environ.get("RUNNER_TEMP","."))/"channel-status.json"
        out.write_text(json.dumps({"checked_at":now.isoformat(),"status":"authentication_blocked","error":str(err),"inventory_verified":False},indent=2))
        sys.exit("::error::"+str(err))
    verify(token)
    _,channels=call(API+"youtube/v3/channels?part=contentDetails&mine=true",token)
    pl=channels["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"];page="";ids=[]
    # This channel is new; examine all pages, with bounded safety cap.
    for _ in range(40):
        params={"part":"contentDetails","playlistId":pl,"maxResults":50}
        if page:params["pageToken"]=page
        _,result=call(API+"youtube/v3/playlistItems?"+urlencode(params),token)
        ids.extend(i["contentDetails"]["videoId"] for i in result.get("items",[]))
        page=result.get("nextPageToken")
        if not page:break
    else:raise RuntimeError("Inventory page limit reached")
    videos=[]
    for i in range(0,len(ids),50):
        _,data=call(API+"youtube/v3/videos?"+urlencode({"part":"status,snippet,statistics,contentDetails","id":",".join(ids[i:i+50])}),token)
        videos.extend(data.get("items",[]))
    report={"checked_at":now.isoformat(),"channel_id":CHANNEL,"slots":[],"anomalies":[]}
    for kind,eid,at in expected(now):
        manifest=(ROOT/"episodes"/kind/"queue"/(eid+".json")).is_file()
        tag="One Bolt Later "+("episode " if kind=="daily" else "documentary ")+eid
        items=[v for v in videos if tag in v["snippet"].get("description","").splitlines()]
        status=state(at,now,manifest,items)
        item={"format":kind,"id":eid,"expected_at":at.isoformat() if at else None,"queue_file":manifest,"status":status,"videos":[{"id":v["id"],"privacy":v["status"].get("privacyStatus"),"publishAt":v["status"].get("publishAt"),"api_publishedAt":v["snippet"].get("publishedAt"),"title":v["snippet"].get("title"),"views":v.get("statistics",{}).get("viewCount"),"duration":v.get("contentDetails",{}).get("duration")} for v in items]}
        report["slots"].append(item)
        if status in {"duplicate_tag","missing_video","not_public_after_slot","wrong_schedule","unexpected_visibility"} or (status=="no_queue" and at and at+dt.timedelta(minutes=30)<now and at.date()>=now.date()-dt.timedelta(days=1)):report["anomalies"].append(item)
    report["shorts_buffer"],report["pre_deadline_risks"]=publication_readiness(report["slots"],now)
    out=Path(os.environ.get("RUNNER_TEMP","."))/"channel-status.json";out.write_text(json.dumps(report,indent=2))
    print("READ-ONLY CHECK:", len(report["slots"]),"slots;",len(report["anomalies"]),"anomalies")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
            f.write(f"### Read-only channel audit: {len(report['anomalies'])} anomalies\n")
            f.write(f"Future Shorts buffer: {report['shorts_buffer']['confirmed_scheduled']}/{report['shorts_buffer']['target']} scheduled\n")
            for x in report["pre_deadline_risks"]:f.write(f"- Upcoming risk: {x['id']}: {x['status']}\n")
            for x in report["anomalies"]:f.write(f"- {x['id']}: {x['status']}\n")
    retry=to_retry(report["slots"],now,ticket_age)
    if retry:print("Approved but not on YouTube yet, retrying:",", ".join(retry))
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("retry="+" ".join(retry)+"\n")
    # A red run (GitHub emails the owner) means a Shorts slot is really about to be empty.
    empty=[x["id"] for x in report["pre_deadline_risks"] if x["format"]=="daily" and x["id"] not in retry]
    if empty:
        print("::error::No video is scheduled for: "+", ".join(empty)+". Add stories to episodes/daily/stories/.")
        sys.exit(1)
if __name__=="__main__":main()
