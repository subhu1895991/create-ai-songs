#!/usr/bin/env python3
"""Render the full Anadi Prem Shiva-Parvati love song as a 1080p audio-reactive visualizer."""
import json, pathlib, subprocess, tempfile
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
AUDIO_FILES = sorted(ROOT.glob("*.mp3"))
AUDIO = AUDIO_FILES[0] if AUDIO_FILES else ROOT / "__missing_audio__.mp3"
OUT = ROOT / "release" / "Anadi_Prem_Uma_Maheshwaram_Full_Visualizer_1080p.mp4"
W, H, FPS, TRANSITION = 1920, 1080, 30, 1.15

def run(args):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), check=True)

def duration_of(path):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "json", str(path)], text=True)
    return float(json.loads(raw)["format"]["duration"])

def strong_hits(audio, duration):
    with tempfile.TemporaryDirectory() as td:
        wav = pathlib.Path(td) / "mono.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", audio, "-vn", "-ac", "1",
             "-ar", "8000", "-c:a", "pcm_s16le", wav])
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", wav,
            "-f", "s16le", "-acodec", "pcm_s16le", "-"])
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    block = 400  # 50 ms energy windows
    n = len(samples) // block
    if n < 5:
        return []
    rms = np.sqrt(np.mean(samples[:n*block].reshape(n, block)**2, axis=1) + 1.0)
    smooth = np.convolve(rms, np.ones(3)/3.0, mode="same")
    threshold = float(np.quantile(smooth, 0.82))
    events, last = [], -999
    for i, value in enumerate(smooth):
        if value >= threshold and i-last >= 9 and i/20.0 < duration-0.2:
            events.append(i/20.0)
            last = i
    if len(events) > 130:
        indices = np.linspace(0, len(events)-1, 130).astype(int)
        events = [events[j] for j in indices]
    return events

def main():
    if not AUDIO.exists():
        raise FileNotFoundError("No MP3 song was found in the branch root.")
    images = sorted(ROOT.glob("*.webp"))
    if not images:
        raise FileNotFoundError("No WebP Shiva artwork found.")
    duration = duration_of(AUDIO)
    if duration < 15:
        raise RuntimeError(f"Audio is unexpectedly short: {duration:.2f}s")
    OUT.parent.mkdir(parents=True, exist_ok=True)

    scene_len = (duration + TRANSITION*(len(images)-1)) / len(images)
    args = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-i", AUDIO]
    for img in images:
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{scene_len:.4f}", "-i", img]

    filters = []
    for i in range(len(images)):
        filters.append(
            f"[{i+1}:v]scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H},"
            "zoompan=z='min(zoom+0.00042,1.14)':x='iw/2-(iw/zoom/2)':"
            f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
            f"trim=duration={scene_len:.4f},setpts=PTS-STARTPTS,"
            "eq=contrast=1.07:saturation=1.13:brightness=-0.012,"
            "vignette=PI/5,format=yuv420p,settb=AVTB"
            f"[v{i}]"
        )
    current = "[v0]"
    for i in range(1, len(images)):
        out = f"[xf{i}]"
        filters.append(
            f"{current}[v{i}]xfade=transition=fade:duration={TRANSITION}:"
            f"offset={i*(scene_len-TRANSITION):.4f}{out}"
        )
        current = out

    events = strong_hits(AUDIO, duration)
    x_terms, y_terms = [], []
    for j, hit in enumerate(events):
        start, length = max(0.0, hit-0.035), 0.15
        amp = 5.5 + (j % 3)*1.25
        x_terms.append(f"if(between(t,{start:.3f},{start+length:.3f}),"
                       f"{amp:.2f}*sin(PI*(t-{start:.3f})/{length:.3f}),0)")
        y_terms.append(f"if(between(t,{start:.3f},{start+length:.3f}),"
                       f"{amp*0.72:.2f}*cos(PI*(t-{start:.3f})/{length:.3f}),0)")
    shake_x, shake_y = "+".join(x_terms) or "0", "+".join(y_terms) or "0"
    font = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans Devanagari"], text=True
    ).strip() or "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font = font.replace("\\", "\\\\").replace(":", "\\:")
    filters.append(
        f"{current}scale=1944:1094:flags=lanczos,"
        f"crop={W}:{H}:x='(iw-ow)/2+({shake_x})':y='(ih-oh)/2+({shake_y})'[bg]"
    )
    filters.append(
        "[0:a]asplit=2[freqsrc][wavesrc];"
        "[freqsrc]showfreqs=s=1500x190:mode=bar:fscale=log:ascale=sqrt:"
        "win_size=2048:rate=30:colors=0xEAC66F|0x78D8FF|0xB78BFF,"
        "format=rgba,colorkey=0x000000:0.12:0.04[freq];"
        "[wavesrc]showwaves=s=1500x58:mode=cline:scale=sqrt:rate=30:"
        "colors=0xF7E7BC,format=rgba,colorkey=0x000000:0.10:0.04[wave];"
        "[bg][freq]overlay=x=(W-w)/2:y=H-h-110:format=auto:shortest=1[tmp1];"
        "[tmp1][wave]overlay=x=(W-w)/2:y=H-h-72:format=auto:shortest=1,"
        "drawbox=x=0:y=0:w=iw:h=250:color=black@0.13:t=fill,"
        f"drawtext=fontfile='{font}':text='अनादि प्रेम':fontcolor=0xF5D98D:"
        "fontsize=68:borderw=2:bordercolor=black@0.55:shadowcolor=black@0.6:"
        "shadowx=2:shadowy=3:x=(w-text_w)/2:y=58:"
        "enable='between(t,0,13)':text_shaping=1,"
        f"drawtext=fontfile='{font}':text='हर हर महादेव':fontcolor=white:"
        "fontsize=43:borderw=2:bordercolor=black@0.45:"
        "x=(w-text_w)/2:y=148:enable='between(t,0,13)':text_shaping=1,"
        "drawtext=font='DejaVu Sans':text='SHIVA & PARVATI  •  DIVINE LOVE  •  SANSKRIT DEVOTIONAL':"
        "fontcolor=0xF4E6C8:fontsize=22:borderw=1:bordercolor=black@0.5:"
        "x=(w-text_w)/2:y=h-44,"
        "drawtext=font='DejaVu Sans':text='SURNOVA':fontcolor=0xEAC66F:"
        "fontsize=26:borderw=1:bordercolor=black@0.5:x=w-text_w-56:y=48,"
        f"drawtext=fontfile='{font}':text='उमा-महेश्वरम्':fontcolor=0xF5D98D:"
        "fontsize=54:borderw=2:bordercolor=black@0.5:"
        f"x=(w-text_w)/2:y=(h-text_h)/2:enable='gte(t,{max(0,duration-11):.3f})':"
        "text_shaping=1,format=yuv420p[vout]"
    )
    args += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-map", "0:a:0",
        "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-maxrate", "2200k", "-bufsize", "4400k", "-profile:v", "high",
        "-level", "4.1", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
        "-metadata", "title=Anadi Prem - Uma Maheshwaram",
        "-metadata", "artist=SurNova",
        "-metadata", "comment=Original Sanskrit Shiva-Parvati devotional love visualizer",
        "-t", f"{duration:.3f}", OUT]
    run(args)
    size = OUT.stat().st_size
    print(json.dumps({"output": str(OUT.relative_to(ROOT)),
        "audio_seconds": round(duration,2), "images_used": len(images),
        "beat_shakes": len(events), "resolution": "1920x1080",
        "fps": FPS, "size_mb": round(size/1024/1024,2)}, ensure_ascii=False))
    if size > 95*1024*1024:
        raise RuntimeError("MP4 exceeds safe GitHub file size (95 MB).")

if __name__ == "__main__":
    main()

# Render workflow retrigger: full audio-reactive visualizer output.
