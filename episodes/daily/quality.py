"""Fail-closed approval gate for One Bolt Later.

A separate editorial reviewer supplies an approval for one immutable episode
manifest. Passing this validator verifies the attestation structure and binds it
to the manifest. It does not independently establish the truth of an attestation.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from pathlib import Path


REQUIRED_CHECKS = (
    "watched_full_preview",
    "listened_full_audio",
    "facts_and_context",
    "commercial_rights_and_attribution",
    "captions_and_timing",
    "visual_quality",
    "audio_quality",
    "title_description_and_disclosure",
    "originality_and_inventory",
    "advertiser_safety",
)


class ReviewRejected(ValueError):
    """The episode is not ready for public release."""


def manifest_digest(manifest: Mapping) -> str:
    """Canonical JSON SHA-256 with the review field excluded."""
    if not isinstance(manifest, Mapping):
        raise ReviewRejected("Episode manifest must be an object.")
    payload = {key: value for key, value in manifest.items() if key != "review"}
    return hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def validate_review(review: Mapping, manifest: Mapping) -> bool:
    """Return True only for a complete, matching, issue-free APPROVED review."""
    if not isinstance(review, Mapping):
        raise ReviewRejected("Missing independent review object.")
    reviewer = review.get("reviewer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ReviewRejected("Reviewer identity is required.")
    if not isinstance(manifest, Mapping):
        raise ReviewRejected("Episode manifest must be an object.")
    producer = manifest.get("producer")
    if isinstance(producer, str) and producer.strip().casefold() == reviewer.strip().casefold():
        raise ReviewRejected("Producer cannot approve their own episode.")
    if review.get("verdict") != "APPROVED":
        raise ReviewRejected("Reviewer did not approve this episode.")
    checks = review.get("checks")
    if not isinstance(checks, Mapping):
        raise ReviewRejected("Review checklist is missing.")
    # Owner-authorized measured fallback; never claim direct listening/playback.
    mode = review.get("audio_mode", "direct_listen")
    visual_mode = review.get("visual_mode", "direct_preview")
    exceptions = set()
    if mode == "measured_asr_signal":
        e = review.get("audio_evidence")
        if not isinstance(e, Mapping) or e.get("method") != "whisper_word_timestamps_ffmpeg_signal_v1" or e.get("passed") is not True or checks.get("listened_full_audio") is not False:
            raise ReviewRejected("Measured audio evidence must pass; direct listening must be recorded false.")
        if e.get("manifest_sha256") != manifest_digest(manifest) or e.get("voice_sha256") != hashlib.sha256(base64.b64decode(manifest["voice_ogg_b64"], validate=True)).hexdigest():
            raise ReviewRejected("Audio evidence does not bind to manifest and exact voice.")
        if not re.fullmatch(r"[a-f0-9]{64}", str(e.get("preview_sha256", ""))) or not str(e.get("transcript","")).strip():
            raise ReviewRejected("Missing measured preview identity or transcript.")
        sig = e.get("signal", {})
        try:
            if not (e["caption_text_matches_script"] is True and 0 <= e["script_wer"] <= .12 and .90 <= e["caption_match_fraction"] <= 1 and 0 <= e["max_caption_offset_seconds"] <= .8 and .50 <= e["min_cue_match_fraction"] <= 1 and -20 <= sig["lufs"] <= -12 and sig["true_peak_dbfs"] <= -.5 and 0 <= sig["longest_silence_s"] <= 1.7):
                raise ReviewRejected("Measured audio thresholds not met.")
        except (TypeError, KeyError) as err:
            raise ReviewRejected("Incomplete audio evidence") from err
        exceptions.add("listened_full_audio")
    elif mode != "direct_listen":
        raise ReviewRejected("Unknown audio review mode")
    if visual_mode == "timeline_frames":
        v = review.get("visual_evidence")
        if not isinstance(v, Mapping) or checks.get("watched_full_preview") is not False or v.get("full_decode") is not True or v.get("all_shots_and_cues_inspected") is not True or v.get("frames_inspected",0) < int(sum(x["duration"] for x in manifest["shots"])) or not re.fullmatch(r"[a-f0-9]{64}", str(v.get("preview_sha256",""))):
            raise ReviewRejected("Timeline inspection evidence insufficient.")
        if mode == "measured_asr_signal" and v["preview_sha256"] != e["preview_sha256"]:
            raise ReviewRejected("Visual and audio evidence must refer to same preview.")
        exceptions.add("watched_full_preview")
    elif visual_mode != "direct_preview":
        raise ReviewRejected("Unknown visual review mode")
    missing = [key for key in REQUIRED_CHECKS if key not in exceptions and checks.get(key) is not True]
    if missing:
        raise ReviewRejected("Missing or failed review checks: " + ", ".join(missing))
    unsupported = set(checks) - set(REQUIRED_CHECKS)
    if unsupported:
        raise ReviewRejected("Unrecognized review checks: " + ", ".join(sorted(unsupported)))
    if not isinstance(review.get("issues"), list) or review["issues"]:
        raise ReviewRejected("Review must have an explicit empty issues list.")
    digest = review.get("manifest_sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ReviewRejected("Review must contain a lowercase manifest SHA-256.")
    if not hmac.compare_digest(digest, manifest_digest(manifest)):
        raise ReviewRejected("Manifest changed after approval. Re-review the revised episode.")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Individual episode JSON with embedded review")
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ReviewRejected("Manifest root must be a JSON object.")
        validate_review(manifest.get("review"), manifest)
    except (OSError, ValueError, TypeError) as err:
        parser.exit(1, f"HELD: {err}\n")
    print("APPROVED: review structure and manifest binding verified.")


if __name__ == "__main__":
    main()
