"""Decode the entire selected export and check its delivery format."""
import json
import subprocess
import sys
from pathlib import Path

EXPECTED = {"WrongFish": 34, "Calamari": 32}

def validate(episode):
    duration = EXPECTED[episode]
    video = Path(episode + ".mp4")
    metadata = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(video)
    ]))
    streams = metadata["streams"]
    v = [s for s in streams if s["codec_type"] == "video"]
    a = [s for s in streams if s["codec_type"] == "audio"]
    if len(v) != 1 or len(a) != 1:
        raise ValueError("Expected one video and one audio stream")
    v, a = v[0], a[0]
    if (v["codec_name"], v["width"], v["height"], v["pix_fmt"]) != ("h264", 720, 1280, "yuv420p"):
        raise ValueError("Unexpected video format")
    if a["codec_name"] != "aac" or any(abs(float(s["duration"])-duration) > 0.15 for s in (v,a)):
        raise ValueError("Unexpected audio or duration")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-"], check=True)
    print(f"PASS {video}: {duration}s, 720x1280 H.264 + AAC. Human editorial review still required.")

if __name__ == "__main__":
    validate(sys.argv[1])
