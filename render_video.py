#!/usr/bin/env python3
import glob, json, math, os, subprocess, sys

AUDIO = "dd.mp3"
OUTPUT = "SurNova_Last_Train_Waiting.mp4"
IMAGES = sorted(glob.glob("[0-9][0-9].webp"))
if len(IMAGES) != 10:
    raise SystemExit(f"Expected 10 story images, found {len(IMAGES)}")
if not os.path.exists(AUDIO):
    raise SystemExit(f"Missing source audio: {AUDIO}")

def run(args):
    subprocess.run(args, check=True)

probe = subprocess.check_output([
    "ffprobe", "-v", "error", "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1", AUDIO
], text=True).strip()
duration = float(probe)
fps = 24
fade = 0.9
clip_duration = (duration + (len(IMAGES)-1)*fade) / len(IMAGES)

args = ["ffmpeg", "-y", "-hide_banner"]
for image in IMAGES:
    args += ["-loop", "1", "-framerate", str(fps), "-t", f"{clip_duration:.5f}", "-i", image]
args += ["-i", AUDIO]

filters = []
for i in range(len(IMAGES)):
    filters.append(
        f"[{i}:v]scale=1280:720:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop=1280:720,zoompan=z='min(zoom+0.00045,1.07)':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1280x720:fps={fps},"
        f"trim=duration={clip_duration:.5f},setpts=PTS-STARTPTS,setsar=1,"
        f"format=yuv420p,settb=AVTB[v{i}]"
    )

current = "v0"
for i in range(1, len(IMAGES)):
    nxt = f"x{i}"
    offset = i * (clip_duration - fade)
    filters.append(
        f"[{current}][v{i}]xfade=transition=fade:duration={fade}:offset={offset:.5f}[{nxt}]"
    )
    current = nxt

# Use a Bengali-capable font when present; keep the visuals clean if not.
font = ""
try:
    font = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans Bengali"], text=True
    ).strip()
except Exception:
    pass

video_expr = f"[{current}]fade=t=out:st={max(0,duration-5):.3f}:d=5"
if font and os.path.exists(font):
    safe_font = font.replace("\\", "\\\\").replace(":", "\\:")
    video_expr += (
        f",drawtext=fontfile='{safe_font}':text='শেষ ট্রেনের অপেক্ষা':"
        f"fontcolor=white:fontsize=54:shadowcolor=black@0.85:shadowx=3:shadowy=3:"
        f"x=(w-text_w)/2:y=h*0.73:enable='between(t,0,7)'"
        f",drawtext=fontfile='{safe_font}':text='SurNova | Official Music Video':"
        f"fontcolor=white@0.92:fontsize=25:shadowcolor=black@0.8:shadowx=2:shadowy=2:"
        f"x=(w-text_w)/2:y=h*0.84:enable='between(t,0,7)'"
    )
video_expr += "[vout]"
filters.append(video_expr)
filters.append(f"[{len(IMAGES)}:a]afade=t=in:st=0:d=2,afade=t=out:st={max(0,duration-6):.3f}:d=6[aout]")

args += [
    "-filter_complex", ";".join(filters),
    "-map", "[vout]", "-map", "[aout]",
    "-t", f"{duration:.3f}",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
    "-pix_fmt", "yuv420p", "-r", str(fps),
    "-c:a", "aac", "-b:a", "192k",
    "-movflags", "+faststart",
    OUTPUT
]
print(f"Rendering {duration:.2f}s video from {len(IMAGES)} images and {AUDIO}")
run(args)
size = os.path.getsize(OUTPUT)
print(f"Created {OUTPUT} ({size} bytes)")
