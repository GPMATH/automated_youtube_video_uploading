"""Offline tests for the read-only performance report."""
import datetime as dt,io,json,unittest
from urllib.error import HTTPError
import channel_analytics as c
NOW=dt.datetime(2026,12,28,19,tzinfo=dt.timezone.utc)
def short(views,hours,fmt="short",seconds=40):
    return {"title":"T","publishedAt":(NOW-dt.timedelta(hours=hours)).isoformat().replace("+00:00","Z"),"duration_s":seconds,"format":fmt,"public_lifetime":{"viewCount":views}}
class TestAnalytics(unittest.TestCase):
    def test_feed_state(self):
        state=lambda *v:c.feed_check(list(v),NOW)["state"]
        self.assertEqual(state(short(3,9),short(5,13),short(5,24),short(13,33),short(594,37)),"stalled")
        self.assertEqual(state(short(594,8),short(980,20)),"reaching_viewers");self.assertEqual(state(short(3,8),short(980,20)),"partly")
        self.assertEqual(state(short(0,1),short(3,9),short(1,9,"documentary",290)),"not_enough_shorts")
    def test_refused_report_falls_back(self):
        asked=[]
        def call(url,token):
            asked.append(url)
            if "creatorContentType" in url:raise HTTPError(url,400,"x",{},io.BytesIO(b'{"error":{}}'))
            return {},{"columnHeaders":[{"name":"video"},{"name":"views"}],"rows":[["a",5]]}
        r=c.video_report(call,"t","2026-12-01","2026-12-28")
        self.assertEqual((r["status"],r["rows"],len(asked)),("ok",[{"video":"a","views":5}],2));self.assertEqual(r["tried"][0]["error"]["reason"],"unsupported_or_invalid_report")
    def test_oauth_errors_sanitized(self):
        import sys
        from pathlib import Path
        from unittest.mock import patch
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
        import connect_youtube as auth
        secret=json.dumps({"client_id":"hidden-id","client_secret":"hidden-secret","refresh_token":"hidden-token"})
        error=HTTPError("https://oauth2.googleapis.com/token",400,"bad",{},io.BytesIO(b'{"error":"invalid_grant","error_description":"hidden-token"}'))
        with patch.object(auth,"call",side_effect=error):
            with self.assertRaisesRegex(auth.OAuthRefreshError,"HTTP 400, invalid_grant") as cm:
                auth.refresh_access_token(secret)
            self.assertNotIn("hidden",str(cm.exception))
        with patch.object(auth,"call",return_value=({},{"access_token":"ok"})):
            self.assertEqual(auth.refresh_access_token(secret),"ok")
        with self.assertRaisesRegex(auth.OAuthRefreshError,"malformed"):
            auth.refresh_access_token("{}")
if __name__=="__main__":unittest.main()
