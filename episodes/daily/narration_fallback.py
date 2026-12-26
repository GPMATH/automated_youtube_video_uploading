#!/usr/bin/env python3
"""Offline, non-publishing Kokoro narration fallback for One Bolt Later."""
import argparse
import base64
import hashlib
import json
import subprocess
from pathlib import Path

REPO = "hexgrad/Kokoro-82M"
MODEL_SHA = "496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4"
VOICES = {"af_heart": "0ab5709b", "am_michael": "9a443b79", "af_bella": "8cb64e02"}
SAMPLE_RATE = 24000

def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="UTF-8 narration; one short caption phrase per line")
    source.add_argument("--smoke", action="store_true", help="Non-episode diagnostic sample")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--voice", choices=VOICES, default="af_heart")
    parser.add_argument("--speed", type=float, default=1.0)
    args = parser.parse_args()
    if not 0.85 <= args.speed <= 1.15:
        parser.error("speed must be 0.85–1.15")
    lines = ["This is a test of the offline narration backup."] if args.smoke else [
        line.strip() for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    if not lines or len(" ".join(lines)) > 1100 or any(len(line) > 180 for line in lines):
        parser.error("Use a short script, one caption phrase per line")
    import numpy as np
    import soundfile as sf
    import torch
    from huggingface_hub import hf_hub_download
    from kokoro import KModel, KPipeline

    torch.set_num_threads(min(4, torch.get_num_threads()))
    torch.manual_seed(0)
    # First download comes from official model repository; inference is local.
    config = hf_hub_download(REPO, "config.json")
    weights = hf_hub_download(REPO, "kokoro-v1_0.pth")
    voice = hf_hub_download(REPO, f"voices/{args.voice}.pt")
    if sha(weights) != MODEL_SHA or not sha(voice).startswith(VOICES[args.voice]):
        raise RuntimeError("Unexpected model or voice hash; do not synthesize")
    model = KModel(repo_id=REPO, config=config, model=weights).to("cpu").eval()
    pipeline = KPipeline(lang_code="a", repo_id=REPO, model=model, device="cpu")
    pack = torch.load(voice, weights_only=True, map_location="cpu")
    pieces, cues, cursor = [], [], 0
    gap = np.zeros(int(0.08 * SAMPLE_RATE), dtype=np.float32)
    for i, line in enumerate(lines):
        segments = []
        for _, _, audio in pipeline(line, voice=pack, speed=args.speed):
            if audio is None:
                raise RuntimeError("Missing synthesized audio")
            samples = np.asarray(audio.detach().cpu(), dtype=np.float32).reshape(-1)
            if not len(samples) or not np.isfinite(samples).all():
                raise RuntimeError("Invalid synthesized audio")
            segments.append(samples)
        if not segments:
            raise RuntimeError("No audio returned")
        samples = np.concatenate(segments)
        if np.max(np.abs(samples)) < .001:
            raise RuntimeError("Silent phrase")
        start = cursor
        cursor += len(samples)
        pieces.append(samples)
        cues.append({"start": round(start/SAMPLE_RATE, 3), "end": round(cursor/SAMPLE_RATE, 3), "text": line})
        if i < len(lines)-1:
            pieces.append(gap)
            cursor += len(gap)
    audio = np.concatenate(pieces)
    peak = float(np.max(np.abs(audio)))
    if peak > 0.95:
        audio *= 0.95 / peak
    seconds = len(audio) / SAMPLE_RATE
    if not args.smoke and not 20 <= seconds <= 58:
        raise RuntimeError(f"Duration {seconds:.2f}s outside 20–58 s; revise script or speed")
    args.out.mkdir(parents=True, exist_ok=True)
    wav = args.out / "narration.wav"
    ogg = args.out / "narration.ogg"
    sf.write(wav, audio, SAMPLE_RATE, subtype="PCM_16")
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(wav),"-c:a","libopus","-b:a","48k",str(ogg)], check=True)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(ogg),"-f","null","-"], check=True)
    (args.out / "narration.ogg.b64").write_text(base64.b64encode(ogg.read_bytes()).decode("ascii"), encoding="ascii")
    receipt = {"engine":"Kokoro-82M v1.0","package":"kokoro==0.9.4","model_repo":REPO,
        "license":"Apache-2.0","voice":args.voice,"speed":args.speed,"weights_sha256":sha(weights),
        "voice_sha256":sha(voice),"config_sha256":sha(config),"wav_sha256":sha(wav),"ogg_sha256":sha(ogg),
        "duration_seconds":seconds,"script":" ".join(lines),"caption_cues_draft":cues,
        "status":"UNREVIEWED — no publication or approval"}
    (args.out / "narration.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+"\n", encoding="utf-8")
    print(f"Rendered {seconds:.2f}s of unreviewed narration; manual/independent audio review required.")

if __name__ == "__main__":
    main()
