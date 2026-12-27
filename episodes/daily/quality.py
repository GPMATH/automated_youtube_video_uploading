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


FAST_CHECKS = ("facts_ok", "rights_ok", "looks_ok")
ROOT = Path(__file__).resolve().parents[2]
DRAFT = re.compile(r"episodes/daily/qc-requests/[A-Za-z0-9_-]+\.json")
TICKET_KEYS = {"id", "draft", "preview_run_id", "reviewer", "checks", "notes"}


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


def load_episode(path, root=ROOT) -> dict:
    """Read a queue file: either a full manifest or a small one-pass release ticket.

    A ticket names an already rendered draft, so the script, shots and voice are
    never copied again, and a finished draft can be used for any free slot.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ReviewRejected("Queue file must be a JSON object.")
    if "draft" not in data:
        return data
    if set(data) - TICKET_KEYS:
        raise ReviewRejected("Unknown ticket fields: " + ", ".join(sorted(set(data) - TICKET_KEYS)))
    if not isinstance(data["draft"], str) or not DRAFT.fullmatch(data["draft"]):
        raise ReviewRejected("Ticket draft must be a file in episodes/daily/qc-requests/.")
    if not isinstance(data.get("id"), str):
        raise ReviewRejected("Ticket needs the slot id.")
    draft = json.loads((Path(root) / data["draft"]).read_text(encoding="utf-8"))
    draft.pop("review", None)
    episode = {**draft, "id": data["id"]}
    checks = data.get("checks")
    approved = isinstance(checks, Mapping) and set(checks) == set(FAST_CHECKS) and all(v is True for v in checks.values())
    episode["review"] = {
        "mode": "fast", "reviewer": data.get("reviewer"), "verdict": "APPROVED" if approved else "HOLD",
        "issues": [], "checks": checks, "preview_run_id": data.get("preview_run_id"),
        "draft_sha256": manifest_digest(draft), "manifest_sha256": manifest_digest(episode),
    }
    return episode


def validate_fast(review: Mapping, manifest: Mapping) -> bool:
    """One pass, three judgements. Audio, captions and hashes are verified by the workflow."""
    if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
        raise ReviewRejected("Reviewer name is required.")
    checks = review.get("checks")
    if review.get("verdict") != "APPROVED" or not isinstance(checks, Mapping) or set(checks) != set(FAST_CHECKS) or any(checks[k] is not True for k in FAST_CHECKS):
        raise ReviewRejected("One-pass review needs true: " + ", ".join(FAST_CHECKS))
    if type(review.get("preview_run_id")) is not int or review["preview_run_id"] <= 0:
        raise ReviewRejected("One-pass review needs the preview run ID.")
    if review.get("manifest_sha256") != manifest_digest(manifest):
        raise ReviewRejected("Episode changed after review.")
    return True


def validate_review(review: Mapping, manifest: Mapping) -> bool:
    """Return True only for a complete, matching, issue-free APPROVED review."""
    if not isinstance(review, Mapping):
        raise ReviewRejected("Missing independent review object.")
    if review.get("mode") == "fast":
        return validate_fast(review, manifest)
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
        manifest = load_episode(args.manifest)
        if not isinstance(manifest, dict):
            raise ReviewRejected("Manifest root must be a JSON object.")
        validate_review(manifest.get("review"), manifest)
    except (OSError, ValueError, TypeError) as err:
        parser.exit(1, f"HELD: {err}\n")
    print("APPROVED: review structure and manifest binding verified.")


if __name__ == "__main__":
    main()
