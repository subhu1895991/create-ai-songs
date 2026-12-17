#!/usr/bin/env python3
"""Render the SurNova Bengali school-love story video with a live audio spectrum."""

import glob
import os
import subprocess
import sys

AUDIO = "ses.mp3"
OUTPUT = "SurNova_Khatar_Shesh_Patay_Tumi.mp4"
THUMBNAIL = "SurNova_Khatar_Shesh_Patay_Tumi_Thumbnail.jpg"
TITLE = "খাতার শেষ পাতায় তুমি"
SUBTITLE = "A Bengali School Life Love Story | SurNova"
FPS = 24
WIDTH, HEIGHT = 1280, 720
FADE = 0.9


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

# Find a Bengali-capable font. The video remains renderable even if font lookup fails.
font = ""
try:
    font = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans Bengali"],
        text=True,
    ).strip()
except Exception as exc:
    print(f"Font lookup warning: {exc}", flush=True)

safe_font = font.replace("\\", "\\\\").replace(":", "\\:") if font and os.path.exists(font) else ""


def draw_title_chain(chain):
    if not safe_font:
        return chain + "[base]"
    return (
        chain
        + f",drawtext=fontfile='{safe_font}':text='{TITLE}':"
          "fontcolor=white:fontsize=58:borderw=2:bordercolor=black@0.45:"
          "shadowcolor=black@0.9:shadowx=3:shadowy=3:"
          "x=(w-text_w)/2:y=h*0.15:enable='between(t,0,8)'"
        + f",drawtext=fontfile='{safe_font}':text='{SUBTITLE}':"
          "fontcolor=white@0.96:fontsize=25:borderw=1:bordercolor=black@0.3:"
          "shadowcolor=black@0.8:shadowx=2:shadowy=2:"
          "x=(w-text_w)/2:y=h*0.25:enable='between(t,0,8)'"
        + f",drawtext=fontfile='{safe_font}':text='কিছু নাম শেষ পাতাতেও মুছে যায় না...':"
          "fontcolor=white:fontsize=34:borderw=2:bordercolor=black@0.4:"
          "shadowcolor=black@0.9:shadowx=2:shadowy=2:"
          f"x=(w-text_w)/2:y=h*0.79:enable='gte(t,{max(0, duration - 7):.3f})'"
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
        f"zoompan=z='min(zoom+0.00042,1.075)':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={WIDTH}x{HEIGHT}:fps={FPS},"
        f"trim=duration={clip_duration:.5f},setpts=PTS-STARTPTS,setsar=1,"
        f"format=yuv420p,settb=AVTB[v{i}]"
    )

# Gentle crossfades join the 10 story frames into one continuous film.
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
base_chain = draw_title_chain(base_chain)
filters.append(base_chain)

# Split the original song: one clean audio track and one FFT feed.
# showfreqs produces moving frequency bars which react to the actual soundtrack.
filters.append(
    f"[{len(images)}:a]asplit=2[audmain][audfft];"
    f"[audmain]afade=t=in:st=0:d=2,"
    f"afade=t=out:st={max(0, duration - 6):.3f}:d=6[aout]"
)
filters.append(
    "[audfft]showfreqs=s=1120x132:mode=bar:ascale=sqrt:fscale=log:"
    "win_size=2048:rate=24:colors=0x52D9FF|0xFFD166,"
    "format=rgba,colorkey=black:0.12:0.08[vis]"
)
filters.append(
    "[base][vis]overlay=x=(W-w)/2:y=H-h-34:format=auto:shortest=1[vout]"
)

args += [
    "-filter_complex", ";".join(filters),
    "-map", "[vout]", "-map", "[aout]",
    "-t", f"{duration:.3f}",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
    "-pix_fmt", "yuv420p", "-r", str(FPS),
    "-c:a", "aac", "-b:a", "192k",
    "-movflags", "+faststart",
    OUTPUT,
]
print(
    f"Rendering {duration:.2f}s video from {len(images)} images and {AUDIO} "
    "with an FFT spectrum visualiser",
    flush=True,
)
run(args)
print(f"Created {OUTPUT} ({os.path.getsize(OUTPUT)} bytes)", flush=True)

# Build a matching 16:9 thumbnail from the first supplied story image.
thumb_args = [
    "ffmpeg", "-y", "-hide_banner", "-i", images[0],
    "-frames:v", "1",
    "-vf",
    (
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        "drawbox=x=0:y=465:w=1280:h=255:color=black@0.56:t=fill"
        + (
            f",drawtext=fontfile='{safe_font}':text='{TITLE}':"
            "fontcolor=white:fontsize=66:borderw=2:bordercolor=black@0.5:"
            "shadowcolor=black@0.9:shadowx=3:shadowy=3:"
            "x=(w-text_w)/2:y=515"
            f",drawtext=fontfile='{safe_font}':text='BENGALI SCHOOL LOVE STORY':"
            "fontcolor=0xFFD166:fontsize=27:borderw=1:bordercolor=black@0.4:"
            "x=(w-text_w)/2:y=610"
            if safe_font else ""
        )
    ),
    "-q:v", "2", THUMBNAIL,
]
run(thumb_args)
print(f"Created {THUMBNAIL} ({os.path.getsize(THUMBNAIL)} bytes)", flush=True)
