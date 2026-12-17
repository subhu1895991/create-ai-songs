#!/usr/bin/env python3
"""Render SurNova's Adhoori Kahani with cinematic pans and an audio-reactive spectrum."""

import glob
import os
import subprocess
import sys

AUDIO = "Adhoori Kahani.mp3"
OUTPUT = "SurNova_Adhoori_Kahani.mp4"
THUMBNAIL = "SurNova_Adhoori_Kahani_Thumbnail.jpg"
TITLE = "ADHOORI KAHANI"
SUBTITLE = "A Hindi Love Story | SurNova"
ENDING = "कुछ कहानियाँ अधूरी रहकर भी दिल में बस जाती हैं..."
FPS = 24
WIDTH, HEIGHT = 1920, 1080
FADE = 1.0


def run(args):
    print("+", " ".join(str(x) for x in args), flush=True)
    subprocess.run(args, check=True)


def probe_duration(path):
    result = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", path
        ],
        text=True,
    ).strip()
    duration = float(result)
    if duration <= 10:
        raise SystemExit(f"Audio is unexpectedly short: {duration:.2f}s")
    return duration


images = sorted(glob.glob("[0-9][0-9].webp"))
if len(images) != 10:
    raise SystemExit(f"Expected 10 story images, found {len(images)}: {images}")
if not os.path.isfile(AUDIO):
    raise SystemExit(f"Missing source audio: {AUDIO}")

duration = probe_duration(AUDIO)
clip_duration = (duration + (len(images) - 1) * FADE) / len(images)

# Use a Devanagari-capable font for the closing line.
font = ""
try:
    font = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans Devanagari"],
        text=True,
    ).strip()
except Exception as exc:
    print(f"Font lookup warning: {exc}", flush=True)

safe_font = font.replace("\\", "\\\\").replace(":", "\\:") if font and os.path.exists(font) else ""


def title_chain(chain):
    if not safe_font:
        return chain + "[base]"
    return (
        chain
        + f",drawtext=fontfile='{safe_font}':text='{TITLE}':"
          "fontcolor=white:fontsize=92:borderw=3:bordercolor=black@0.5:"
          "shadowcolor=black@0.9:shadowx=4:shadowy=4:"
          "x=(w-text_w)/2:y=h*0.16:enable='between(t,0,9)'"
        + f",drawtext=fontfile='{safe_font}':text='{SUBTITLE}':"
          "fontcolor=white@0.96:fontsize=38:borderw=2:bordercolor=black@0.35:"
          "shadowcolor=black@0.85:shadowx=2:shadowy=2:"
          "x=(w-text_w)/2:y=h*0.27:enable='between(t,0,9)'"
        + f",drawtext=fontfile='{safe_font}':text='{ENDING}':"
          "fontcolor=white:fontsize=48:borderw=3:bordercolor=black@0.55:"
          "shadowcolor=black@0.9:shadowx=3:shadowy=3:"
          f"x=(w-text_w)/2:y=h*0.76:enable='gte(t,{max(0, duration - 8):.3f})'"
        + ",drawtext=fontfile='" + safe_font + "':text='S U R N O V A':"
          "fontcolor=white@0.78:fontsize=26:letter_spacing=7:"
          "x=(w-text_w)/2:y=h*0.09:enable='between(t,0,9)'"
        + "[base]"
    )


args = ["ffmpeg", "-y", "-hide_banner", "-filter_complex_threads", "2"]
for image in images:
    args += [
        "-loop", "1", "-framerate", str(FPS),
        "-t", f"{clip_duration:.5f}", "-i", image
    ]
args += ["-i", AUDIO]

filters = []
for i in range(len(images)):
    filters.append(
        f"[{i}:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={WIDTH}:{HEIGHT},"
        f"zoompan=z='min(zoom+0.00032,1.08)':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={WIDTH}x{HEIGHT}:fps={FPS},"
        f"trim=duration={clip_duration:.5f},setpts=PTS-STARTPTS,setsar=1,"
        f"format=yuv420p,settb=AVTB[v{i}]"
    )

# Smooth crossfades connect the 10 supplied story images in filename order.
current = "v0"
for i in range(1, len(images)):
    nxt = f"x{i}"
    offset = i * (clip_duration - FADE)
    filters.append(
        f"[{current}][v{i}]xfade=transition=fade:duration={FADE}:"
        f"offset={offset:.5f}[{nxt}]"
    )
    current = nxt

base_chain = f"[{current}]fade=t=out:st={max(0, duration - 5):.3f}:d=5"
filters.append(title_chain(base_chain))

# Keep the song clean and create a separate FFT feed for the on-screen spectrum.
filters.append(
    f"[{len(images)}:a]asplit=2[audmain][audfft];"
    f"[audmain]afade=t=in:st=0:d=2,"
    f"afade=t=out:st={max(0, duration - 6):.3f}:d=6[aout]"
)
filters.append(
    "[audfft]showfreqs=s=1640x190:mode=bar:ascale=sqrt:fscale=log:"
    "win_size=2048:rate=24:colors=0x55D6FF|0xB38BFF|0xFFD166,"
    "format=rgba,colorkey=black:0.10:0.08[vis]"
)
filters.append(
    "[base][vis]overlay=x=(W-w)/2:y=H-h-55:format=auto:shortest=1[vout]"
)

args += [
    "-filter_complex", ";".join(filters),
    "-map", "[vout]", "-map", "[aout]",
    "-t", f"{duration:.3f}",
    "-c:v", "libx264", "-preset", "medium", "-crf", "19",
    "-pix_fmt", "yuv420p", "-r", str(FPS),
    "-c:a", "aac", "-b:a", "192k",
    "-movflags", "+faststart",
    OUTPUT,
]
print(
    f"Rendering {duration:.2f}s from {len(images)} story images and {AUDIO} "
    "with a live audio spectrum visualiser.",
    flush=True,
)
run(args)
print(f"Created {OUTPUT} ({os.path.getsize(OUTPUT)} bytes)", flush=True)

# Create a matching 16:9 thumbnail from the first story image.
thumbnail_filter = (
    f"scale=1280:720:force_original_aspect_ratio=increase,"
    "crop=1280:720,drawbox=x=0:y=445:w=1280:h=275:color=black@0.56:t=fill"
)
if safe_font:
    thumbnail_filter += (
        f",drawtext=fontfile='{safe_font}':text='{TITLE}':"
        "fontcolor=white:fontsize=78:borderw=3:bordercolor=black@0.55:"
        "shadowcolor=black@0.9:shadowx=4:shadowy=4:x=(w-text_w)/2:y=490"
        f",drawtext=fontfile='{safe_font}':text='{SUBTITLE}':"
        "fontcolor=0xFFD166:fontsize=30:borderw=1:bordercolor=black@0.4:"
        "x=(w-text_w)/2:y=600"
    )
run([
    "ffmpeg", "-y", "-hide_banner", "-i", images[0],
    "-frames:v", "1", "-vf", thumbnail_filter,
    "-q:v", "2", THUMBNAIL
])
print(f"Created {THUMBNAIL} ({os.path.getsize(THUMBNAIL)} bytes)", flush=True)
