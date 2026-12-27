"""Schedule the just-validated render from the same runner."""
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from pipeline import upload
from quality import load_episode

if __name__=="__main__":
    try:
        path=Path(sys.argv[1])
        manifest=load_episode(path)
        if path.stem!=manifest["id"]:
            raise ValueError("Queue filename mismatch")
        upload(manifest,Path(sys.argv[2]))
    except HTTPError as e:
        sys.exit(f"HTTP {e.code}. Inspect Studio before retrying.")
    except URLError:
        sys.exit("Network failure. Inspect Studio before retrying.")
    except Exception as e:
        sys.exit(type(e).__name__+": Scheduling failed; inspect Studio before retrying.")
