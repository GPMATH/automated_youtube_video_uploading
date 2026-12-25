"""Schedule the just-validated render from the same runner."""
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from pipeline import upload

if __name__=="__main__":
    try:
        path=Path(sys.argv[1])
        manifest=json.loads(path.read_text())
        if path.stem!=manifest["id"]:
            raise ValueError("Queue filename mismatch")
        upload(manifest,Path(sys.argv[2]))
    except HTTPError as e:
        sys.exit(f"HTTP {e.code}. Inspect Studio before retrying.")
    except URLError:
        sys.exit("Network failure. Inspect Studio before retrying.")
    except Exception as e:
        sys.exit(type(e).__name__+": Scheduling failed; inspect Studio before retrying.")
