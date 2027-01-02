"""Private, read-only YouTube performance feedback; no AI or upload calls."""
from __future__ import annotations
import datetime as dt,json,os,re,sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import HTTPError,URLError
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
PACIFIC=ZoneInfo("America/Los_Angeles")
ANALYTICS="https://youtubeanalytics.googleapis.com/v2/reports"
METRICS="views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,shares,comments,subscribersGained,subscribersLost"
CORE="views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage"
STALL_VIEWS=30  # Shorts shown in the feed got 270 or more; Shorts that were not got 13 or fewer
def rows(response):
    names=[x["name"] for x in response.get("columnHeaders",[])]
    return [dict(zip(names,v)) for v in response.get("rows",[])]
def report_error(error):
    # Never expose credentials/Google response text, which could contain account details.
    try:
        obj=json.loads(error.read()).get("error",{})
        codes=[x.get("reason","") for x in obj.get("errors",[])]+[x.get("reason","") for x in obj.get("details",[])]
    except Exception:codes=[]
    if any(c in ("accessNotConfigured","SERVICE_DISABLED","serviceDisabled") for c in codes):reason="api_not_enabled"
    elif any(c in ("insufficientPermissions","ACCESS_TOKEN_SCOPE_INSUFFICIENT") for c in codes):reason="analytics_scope_required"
    elif error.code in (401,403):reason="access_not_authorized"
    elif error.code==400:reason="unsupported_or_invalid_report"
    else:reason="api_error"
    return {"http":error.code,"reason":reason}
def query(call,token,start,end,**params):
    try:
        _,r=call(ANALYTICS+"?"+urlencode({"ids":"channel==MINE","startDate":str(start),"endDate":str(end),**params}),token)
        return {"status":"ok" if r.get("rows") else "no_rows","rows":rows(r)}
    except HTTPError as e:return {"status":"unavailable","error":report_error(e),"rows":[]}
    except URLError:return {"status":"unavailable","error":{"reason":"network_error"},"rows":[]}
def yt_duration(s):
    m=re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?",s or "")
    return sum(int(x or 0)*w for x,w in zip(m.groups(),(86400,3600,60,1))) if m else None
def public_inventory(call,token,api,channel):
    _,response=call(api+"youtube/v3/channels?"+urlencode({"part":"contentDetails,statistics","mine":"true"}),token)
    items=response["items"]
    if [v["id"] for v in items]!=[channel]:raise RuntimeError("Channel mismatch")
    playlist=items[0]["contentDetails"]["relatedPlaylists"]["uploads"];ids=[];page=""
    for _ in range(40):
        q={"part":"contentDetails","playlistId":playlist,"maxResults":50}
        if page:q["pageToken"]=page
        _,r=call(api+"youtube/v3/playlistItems?"+urlencode(q),token)
        ids.extend(v["contentDetails"]["videoId"] for v in r.get("items",[]))
        page=r.get("nextPageToken")
        if not page:break
    else:raise RuntimeError("Channel inventory truncated")
    result=[]
    for i in range(0,len(ids),50):
        _,data=call(api+"youtube/v3/videos?"+urlencode({"part":"snippet,status,statistics,contentDetails","id":",".join(ids[i:i+50])}),token)
        for v in data.get("items",[]):
            if v.get("status",{}).get("privacyStatus")!="public":continue
            s=v["snippet"];eid=None;fmt="unknown";editorial={}
            for line in s.get("description","").splitlines():
                m=re.fullmatch(r"One Bolt Later (episode|documentary) (\d{4}-\d{2}-\d{2}(?:-\d{4})?)",line)
                if m:
                    fmt="short" if m[1]=="episode" else "documentary";eid=m[2];break
            if eid:
                p=ROOT/"episodes"/("daily" if fmt=="short" else "documentaries")/"queue"/(eid+".json")
                if p.is_file():
                    manifest=json.loads(p.read_text());e=manifest.get("editorial",{})
                    editorial={k:e.get(k) for k in ("topic","hook_style","structure","visual_style","narrator_id","delivery") if e.get(k)}
                    if not editorial and manifest.get("topic"):editorial={"topic":manifest["topic"]}
            stats={k:int(x) for k,x in v.get("statistics",{}).items() if k in ("viewCount","likeCount","commentCount")}
            result.append({"video":v["id"],"title":s["title"],"publishedAt":s["publishedAt"],"duration_s":yt_duration(v.get("contentDetails",{}).get("duration")),"format":fmt,"episode_id":eid,"editorial":editorial,"public_lifetime":stats})
    return result,items[0].get("statistics",{})
def video_report(call,token,start,end):
    """Per-video report. Falls back to simpler requests when YouTube refuses the full one."""
    tried=[]
    for dims,metrics in (("video,creatorContentType",METRICS),("video",METRICS),("video",CORE),("video","views,estimatedMinutesWatched")):
        r=query(call,token,start,end,dimensions=dims,metrics=metrics,sort="-views",maxResults=200)
        tried.append({"dimensions":dims,"metrics":metrics,"status":r["status"],"error":r.get("error")})
        if r["status"]!="unavailable":break
    return {**r,"tried":tried}
def feed_check(inventory,now):
    """Is the Shorts feed showing new uploads? Uses public view counts, which have no reporting delay."""
    recent=[]
    for v in sorted(inventory,key=lambda x:x["publishedAt"],reverse=True):
        hours=(now-dt.datetime.fromisoformat(v["publishedAt"].replace("Z","+00:00"))).total_seconds()/3600
        if v["format"]!="documentary" and (v["duration_s"] or 999)<=180 and 6<=hours<=168:
            recent.append({"title":v["title"],"hours":round(hours),"views":v["public_lifetime"].get("viewCount",0)})
    recent=recent[:4];low=[v for v in recent if v["views"]<STALL_VIEWS]
    state="not_enough_shorts" if len(recent)<2 else "stalled" if len(low)==len(recent) else "partly" if low else "reaching_viewers"
    return {"state":state,"newest_shorts":recent}
def enrich(r,inventory):
    idx={v["video"]:v for v in inventory}
    result=[]
    for v in r["rows"]:
        m=idx.get(v.get("video"))
        if not m:continue
        row={**m,"analytics":v}
        ct=v.get("creatorContentType")
        if ct=="SHORTS":row["format"]="short"
        elif ct=="VIDEO_ON_DEMAND" and row["format"]=="unknown":row["format"]="long_form"
        result.append(row)
    return result
def main():
    from connect_youtube import CHANNEL, ROOT as API,call,verify,refresh_access_token,OAuthRefreshError
    secret_name="YOUTUBE_ANALYTICS_OAUTH" if os.environ.get("YOUTUBE_ANALYTICS_OAUTH") else "YOUTUBE_OAUTH"
    secret=os.environ.get(secret_name)
    mode="separate_readonly_analytics" if os.environ.get("YOUTUBE_ANALYTICS_OAUTH") else "existing_youtube_oauth"
    try:
        token=refresh_access_token(secret,secret_name)
    except OAuthRefreshError as err:
        out=Path(os.environ.get("RUNNER_TEMP","."))/"channel-analytics.json"
        out.write_text(json.dumps({"checked_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"analytics_access":"authentication_blocked","error":str(err)},indent=2))
        sys.exit("::error::"+str(err))
    verify(token)
    inventory,channel_stats=public_inventory(call,token,API,CHANNEL)
    today=dt.datetime.now(PACIFIC).date();end=today-dt.timedelta(days=1);start=end-dt.timedelta(days=27)
    result={"checked_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"channel_id":CHANNEL,"auth_mode":mode,"analytics_date_zone":"America/Los_Angeles","inventory":inventory,"channel_public_stats":channel_stats,"limitations":["Public lifetime views are not engaged views or retention.","YouTube Analytics may lag; empty rows are not zero and no report is no evidence.","Stayed-to-watch/swiped-away Studio metric is not inferred from engaged views / total views.","Compare same-format and duration videos at same age; avoid conclusions from one or two uploads."]}
    result["shorts_feed"]=feed_check(inventory,dt.datetime.now(dt.timezone.utc))
    daily=query(call,token,start,end,dimensions="day",metrics="views,estimatedMinutesWatched",sort="day")
    result["daily_availability"]=daily
    if daily["status"]!="unavailable":
        latest=max((x["day"] for x in daily["rows"]),default=None)
        result["latest_reported_day"]=latest
        for n in (7,28):
            r=video_report(call,token,end-dt.timedelta(days=n-1),end)
            result[f"last_{n}_days"]={"start":str(end-dt.timedelta(days=n-1)),"requested_end":str(end),"status":r["status"],"error":r.get("error"),"tried":r["tried"],"videos":enrich(r,inventory)}
        result["traffic_by_day"]=query(call,token,end-dt.timedelta(days=13),end,dimensions="day,insightTrafficSourceType",metrics="views",sort="day")
        # Same-age comparison: first 3 complete reporting days after publication;
        # avoid partial latest days and keep old/larger channels bounded.
        cohorts=[]
        if latest:
            mature=dt.date.fromisoformat(latest)
            for v in sorted(inventory,key=lambda x:x["publishedAt"],reverse=True)[:30]:
                pub=dt.datetime.fromisoformat(v["publishedAt"].replace("Z","+00:00")).astimezone(PACIFIC).date()
                a=pub+dt.timedelta(days=1);b=a+dt.timedelta(days=2)
                if b>mature:continue
                q=query(call,token,a,b,filters="video=="+v["video"],metrics=METRICS)
                if q["status"]=="ok":cohorts.append({**v,"start":str(a),"end":str(b),"analytics":q["rows"][0]})
        result["first_3_full_days"]=cohorts
        # A compact retention curve for a few best-viewed items, once weekly.
        if today.weekday()==6:
            curves=[]
            for v in result.get("last_28_days",{}).get("videos",[])[:5]:
                q=query(call,token,start,end,filters="video=="+v["video"],dimensions="elapsedVideoTimeRatio",metrics="audienceWatchRatio,relativeRetentionPerformance")
                if q["status"]=="ok":
                    points=q["rows"];sample=[min(points,key=lambda x:abs(x["elapsedVideoTimeRatio"]-t)) for t in (.1,.25,.5,.75,.95)]
                    curves.append({"video":v["video"],"samples":sample})
            result["retention_samples"]=curves
    result["analytics_access"]="unavailable" if daily["status"]=="unavailable" else "connected"
    out=Path(os.environ.get("RUNNER_TEMP","."))/"channel-analytics.json"
    out.write_text(json.dumps(result,indent=2))
    print("ANALYTICS:",result["analytics_access"],"public videos",len(inventory),"latest report day",result.get("latest_reported_day"),"error",daily.get("error"))
    feed=result["shorts_feed"];print("SHORTS FEED:",feed["state"])
    if feed["state"]=="stalled":print("::warning::The newest Shorts are getting almost no views. The Shorts feed is probably not showing them; check before changing the content.")
    detail=result.get("last_28_days",{});print("PER-VIDEO REPORT:",detail.get("status"),"rows",len(detail.get("videos",[])),"requests",[(t["dimensions"],t["status"],(t["error"] or {}).get("reason")) for t in detail.get("tried",[])])
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
            f.write("### YouTube performance feedback\n")
            f.write(f"- Access: {result['analytics_access']}\n- Public videos: {len(inventory)}\n- Latest reported day: {result.get('latest_reported_day')}\n")
            if daily.get("error"):f.write(f"- Reason: {daily['error']['reason']}\n")
            # This repository is public: the summary lists public view counts only.
            f.write(f"- Shorts feed: **{feed['state'].replace('_',' ')}**\n- Per-video report: {detail.get('status')}, {len(detail.get('videos',[]))} videos\n")
            for v in feed["newest_shorts"]:f.write(f"- {v['title']}: {v['views']} views after {v['hours']} h\n")
if __name__=="__main__":main()
