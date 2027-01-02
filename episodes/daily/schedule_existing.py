"""Schedule the just-validated render from the same runner."""
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from pipeline import upload
from quality import load_episode
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from connect_youtube import OAuthRefreshError

# YouTube refused before any video data was sent. The slot stays reserved and channel-health retries it.
LATER={"uploadLimitExceeded","quotaExceeded","rateLimitExceeded","userRateLimitExceeded"}
RETRY=75

def reason(e):
    """YouTube's own short reason code, never the full response."""
    try: err=json.loads(e.read())["error"]
    except Exception: return "unknown"
    code=err if isinstance(err,str) else (err.get("errors") or [{}])[0].get("reason") or err.get("status")
    return code if isinstance(code,str) and code.replace("_","").isalnum() else "unknown"

if __name__=="__main__":
    try:
        path=Path(sys.argv[1])
        manifest=load_episode(path)
        if path.stem!=manifest["id"]:
            raise ValueError("Queue filename mismatch")
        upload(manifest,Path(sys.argv[2]),recover_late=os.getenv('RECOVER_MISSED_SHORT')=='1')
    except OAuthRefreshError as e:
        sys.exit('::error::'+str(e)+' Approved ticket preserved for automatic recovery after reconnecting.')
    except HTTPError as e:
        why=reason(e)
        if why in LATER:
            print(f"::warning::YouTube's upload limit is reached for now ({why}). The video is approved, its slot is kept, and the upload is retried automatically. Do not rewrite this story.")
            sys.exit(RETRY)
        if why=="invalid_grant":
            sys.exit("::error::The YouTube login has expired. The owner must run ConnectYouTube.cmd once to log in again.")
        sys.exit(f"HTTP {e.code} ({why}). Inspect Studio before retrying.")
    except URLError:
        sys.exit("Network failure. Inspect Studio before retrying.")
    except Exception as e:
        sys.exit(type(e).__name__+": Scheduling failed; inspect Studio before retrying.")
