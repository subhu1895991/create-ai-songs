#!/usr/bin/env python3
"""Assemble numbered scene MP4s into the Last Screening feature master.

Input: film/assets/segments/001.mp4 ... 037.mp4
Output: release/Last_Screening_Bengali_Feature.mp4

The script refuses to label a short render as a feature. It requires at least
7,200 seconds of assembled footage (two hours). All source segments should
already have final picture and production audio.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

MIN_RUNTIME_SECONDS = 7200
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v"}
NUMBERED = re.compile(r"^(\d+)")


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, text=True, capture_output=True)
    return result.stdout.strip()


def probe_duration(path: Path) -> float:
    raw = run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json", str(path),
    ])
    value = json.loads(raw)["format"]["duration"]
    return float(value)


def sort_key(path: Path) -> tuple[int, str]:
    match = NUMBERED.match(path.stem)
    return (int(match.group(1)) if match else 10**9, path.name.lower())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default="film/assets/segments")
    parser.add_argument("--output", default="release/Last_Screening_Bengali_Feature.mp4")
    parser.add_argument("--minimum-runtime", type=float, default=MIN_RUNTIME_SECONDS)
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output = Path(args.output)
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("ERROR: ffmpeg and ffprobe are required.", file=sys.stderr)
        return 2
    if not input_dir.exists():
        print(f"ERROR: missing {input_dir}. Add the rendered scene MP4s first.", file=sys.stderr)
        return 2

    clips = sorted(
        (p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS),
        key=sort_key,
    )
    if not clips:
        print(f"ERROR: no MP4/MOV scene files found in {input_dir}.", file=sys.stderr)
        return 2

    durations: list[float] = []
    for clip in clips:
        duration = probe_duration(clip)
        if duration <= 0:
            print(f"ERROR: invalid duration for {clip}", file=sys.stderr)
            return 2
        durations.append(duration)

    total = sum(durations)
    print(f"Found {len(clips)} scene files; total runtime {total / 60:.2f} minutes.")
    if total < args.minimum_runtime:
        print(
            f"ERROR: runtime is {total / 60:.2f} minutes; "
            f"at least {args.minimum_runtime / 60:.0f} minutes are required. "
            "This is not yet a full feature film.",
            file=sys.stderr,
        )
        return 2

    output.parent.mkdir(parents=True, exist_ok=True)
    concat_file = output.parent / "feature_concat_list.txt"
    with concat_file.open("w", encoding="utf-8") as handle:
        for clip in clips:
            escaped = str(clip.resolve()).replace("'", "'\\''")
            handle.write(f"file '{escaped}'\n")

    command = [
        "ffmpeg", "-y", "-hide_banner",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-r", "24",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(output),
    ]
    print("Rendering feature master...")
    subprocess.run(command, check=True)
    final_duration = probe_duration(output)
    if final_duration < args.minimum_runtime:
        print("ERROR: final file failed the two-hour duration check.", file=sys.stderr)
        return 3

    print(f"SUCCESS: {output} — {final_duration / 60:.2f} minutes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
