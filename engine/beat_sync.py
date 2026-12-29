"""Media Desk V3 — Lightweight Audio Beat & Speech-Pause Sync Engine.

Zero extra dependencies (FFmpeg + NumPy only):
- Extracts mono 16kHz PCM envelope from any voiceover/BGM file.
- Detects energy onsets (drum beats / speech emphasis) and silence pauses.
- Snaps visual beat boundaries in editorial_timeline.json to the nearest
  natural audio cue within `max_snap_sec` so cuts & SFX feel locked to rhythm.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np


def extract_rms_envelope(audio_path: Path, hop_ms: int = 20, sr: int = 16000) -> tuple[np.ndarray, float]:
    cmd = [
        "ffmpeg", "-y", "-i", str(audio_path),
        "-ac", "1", "-ar", str(sr), "-f", "f32le", "-",
    ]
    raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
    samples = np.frombuffer(raw, dtype=np.float32)
    hop = max(1, int(sr * hop_ms / 1000))
    n_frames = len(samples) // hop
    if n_frames == 0:
        return np.zeros(1, dtype=np.float32), hop_ms / 1000.0
    frames = samples[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-10)
    return rms, hop_ms / 1000.0


def detect_audio_cues(audio_path: Path, min_gap_sec: float = 0.35) -> dict[str, list[float]]:
    rms, hop_sec = extract_rms_envelope(audio_path)
    # Onset flux (positive energy jump)
    diff = np.maximum(0.0, np.diff(rms, prepend=rms[0]))
    thresh = float(np.mean(diff) + 1.6 * np.std(diff))
    onsets: list[float] = []
    last_t = -min_gap_sec
    for idx, val in enumerate(diff):
        t = idx * hop_sec
        if val >= thresh and (t - last_t) >= min_gap_sec:
            onsets.append(round(t, 3))
            last_t = t

    # Speech pauses (contiguous low-energy regions >= 0.18s)
    sil_thresh = float(np.percentile(rms, 22))
    pauses: list[float] = []
    in_sil = False
    sil_start = 0.0
    for idx, val in enumerate(rms):
        t = idx * hop_sec
        if val <= sil_thresh and not in_sil:
            in_sil = True
            sil_start = t
        elif val > sil_thresh and in_sil:
            in_sil = False
            if (t - sil_start) >= 0.18:
                pauses.append(round((sil_start + t) * 0.5, 3))

    return {"onsets": onsets, "pauses": pauses}


def snap_beats_to_cues(beats: list[dict[str, Any]], cues: list[float], max_snap_sec: float = 0.25) -> list[dict[str, Any]]:
    if not cues or len(beats) <= 1:
        return beats
    snapped = [dict(b) for b in beats]
    for i in range(1, len(snapped)):
        orig = float(snapped[i]["start"])
        nearest = min(cues, key=lambda c: abs(c - orig))
        if abs(nearest - orig) <= max_snap_sec:
            snapped[i]["start"] = nearest
            snapped[i - 1]["end"] = nearest
    return snapped


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect audio onsets & pauses for Media Desk V3")
    parser.add_argument("--audio", type=str, required=True, help="Path to audio/video file")
    parser.add_argument("--out", type=str, default="", help="Optional JSON output path")
    args = parser.parse_args()

    res = detect_audio_cues(Path(args.audio))
    text = json.dumps(res, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"[OK] Saved audio cues ({len(res['onsets'])} onsets, {len(res['pauses'])} pauses) -> {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
