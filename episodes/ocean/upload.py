"""Private upload for a reviewed ocean episode; never changes visibility."""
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
    meta = {"snippet":{"title":title,"description":description.strip(),"categoryId":"28"},
            "status":{"privacyStatus":"private"}}
    headers,_ = call(ROOT+"upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=false", token, json.dumps(meta).encode())
    location = headers["Location"]
    parsed = urlsplit(location)
    if parsed.scheme != "https" or parsed.hostname not in ("www.googleapis.com","youtube.googleapis.com"):
        raise ValueError("Unexpected upload host")
    _, result = call(location, token, Path(episode+".mp4").read_bytes(), "video/mp4","PUT")
    if result["status"]["privacyStatus"]!="private" or result["snippet"]["channelId"]!=CHANNEL:
        raise SystemExit("Check upload in Studio immediately.")
    print("Private upload verified. Video ID:",result["id"])

if __name__ == "__main__":
    try:
        upload(sys.argv[1])
    except HTTPError as err:
        sys.exit(f"Google HTTP {err.code}. Check Studio before retrying.")
    except URLError as err:
        sys.exit("Google connection failed: "+tls_hint(err.reason))
    except Exception as err:
        sys.exit(type(err).__name__+": private upload failed. Check Studio before retrying.")
