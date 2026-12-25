"""One-time owner-requested public upload of the two reviewed ocean cuts."""
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from connect_youtube import CHANNEL, ROOT, call, verify, tls_hint
from validate import validate

def upload(episode):
    validate(episode)
    notes = Path("UploadNotes.txt").read_text(encoding="utf-8")
    block = notes.split(episode+".mp4\n", 1)[1].split("\n\nPerseveranceClean.mp4",1)[0].split("\n\nCalamari.mp4",1)[0]
    title, description = block.strip().split("\n", 1)
    cfg = json.loads(os.environ["YOUTUBE_OAUTH"])
    _, auth = call("https://oauth2.googleapis.com/token", data=urlencode({**cfg, "grant_type":"refresh_token"}).encode(), mime="application/x-www-form-urlencoded")
    token = auth["access_token"]
    verify(token)
    # Check the owner's uploads playlist before sending a new video.
    _, channel = call(ROOT+"youtube/v3/channels?part=contentDetails&mine=true", token)
    playlist = channel["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    page = ""
    while True:
        params = {"part":"snippet,contentDetails","playlistId":playlist,"maxResults":50}
        if page:
            params["pageToken"] = page
        _, existing = call(ROOT+"youtube/v3/playlistItems?"+urlencode(params), token)
        for item in existing.get("items", []):
            if item["snippet"]["title"] == title:
                vid = item["contentDetails"]["videoId"]
                _, found = call(ROOT+"youtube/v3/videos?"+urlencode({"part":"status,snippet","id":vid}), token)
                status = found["items"][0]["status"]["privacyStatus"] if found.get("items") else "unknown"
                print("Existing matching upload; skipping duplicate:", vid, "visibility:", status)
                return
        page = existing.get("nextPageToken")
        if not page:
            break
    meta = {"snippet":{"title":title,"description":description.strip(),"categoryId":"28"},
            "status":{"privacyStatus":"public","selfDeclaredMadeForKids":False}}
    headers,_ = call(ROOT+"upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=false", token, json.dumps(meta).encode())
    location = headers["Location"]
    parsed = urlsplit(location)
    if parsed.scheme != "https" or parsed.hostname not in ("www.googleapis.com","youtube.googleapis.com"):
        raise ValueError("Unexpected upload host")
    _, result = call(location, token, Path(episode+".mp4").read_bytes(), "video/mp4","PUT")
    if result["snippet"]["channelId"]!=CHANNEL:
        raise SystemExit("Check upload in Studio immediately.")
    print("Video ID:",result["id"], "Visibility:",result["status"]["privacyStatus"], flush=True)
    print("Watch: https://youtube.com/shorts/"+result["id"], flush=True)

if __name__ == "__main__":
    try:
        upload(sys.argv[1])
    except HTTPError as err:
        sys.exit(f"Google HTTP {err.code}. Check Studio before retrying.")
    except URLError as err:
        sys.exit("Google connection failed: "+tls_hint(err.reason))
    except Exception as err:
        sys.exit(type(err).__name__+": release upload failed. Check Studio before retrying.")
