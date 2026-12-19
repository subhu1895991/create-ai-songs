#!/usr/bin/env python3
"""Create a polished, audio-reactive 1080p visualizer for ai roasting.mp3.

The branch has no matching storyboard images, so this renderer builds the
visual language from the track itself: spectrum bars, a pulsing audio ring,
waveform, glow, beat flashes, HUD details and an animated title treatment.
"""
from __future__ import annotations

import colorsys
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent
RELEASE = ROOT / "release"
AUDIO = ROOT / "ai roasting.mp3"
VIDEO = RELEASE / "AI_Roasting_SurNova_1080p.mp4"
THUMBNAIL = RELEASE / "AI_Roasting_YouTube_Thumbnail.jpg"
DESCRIPTION = RELEASE / "AI_Roasting_YouTube_Description.txt"

WIDTH, HEIGHT = 1280, 720
OUTPUT_WIDTH, OUTPUT_HEIGHT = 1920, 1080
FPS = 30
SAMPLE_RATE = 48000
FFT_SIZE = 4096
BANDS = 112
CENTER = (WIDTH // 2, 365)
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run_checked(command: list[str]) -> str:
    result = subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    return result.stdout.strip()


def load_font(path: str, size: int):
    candidate = Path(path)
    if not candidate.exists():
        candidate = Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf")
    return ImageFont.truetype(str(candidate), size)


def decode_audio() -> np.ndarray:
    if not AUDIO.exists():
        raise FileNotFoundError(f"Required audio file not found: {AUDIO.name}")
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(AUDIO), "-vn", "-ac", "1",
         "-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1"],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    samples = np.frombuffer(result.stdout, dtype=np.float32)
    if samples.size < SAMPLE_RATE * 5:
        raise RuntimeError("The audio track is too short or could not be decoded.")
    return samples


def analyse_audio(samples: np.ndarray):
    hop = SAMPLE_RATE // FPS
    frame_count = math.ceil(len(samples) / hop)
    window = np.hanning(FFT_SIZE).astype(np.float32)
    frequencies = np.fft.rfftfreq(FFT_SIZE, 1 / SAMPLE_RATE)
    edges = np.geomspace(35, SAMPLE_RATE / 2, BANDS + 1)
    features = np.zeros((frame_count, BANDS), dtype=np.float32)
    energy = np.zeros(frame_count, dtype=np.float32)

    masks = []
    for band in range(BANDS):
        mask = (frequencies >= edges[band]) & (frequencies < edges[band + 1])
        if not np.any(mask):
            mask[np.argmin(np.abs(frequencies - math.sqrt(edges[band] * edges[band + 1])))] = True
        masks.append(mask)

    for frame in range(frame_count):
        middle = frame * hop
        start = middle - FFT_SIZE // 2
        segment = np.zeros(FFT_SIZE, dtype=np.float32)
        src_start = max(0, start)
        src_end = min(len(samples), start + FFT_SIZE)
        if src_end > src_start:
            dst_start = src_start - start
            segment[dst_start:dst_start + (src_end - src_start)] = samples[src_start:src_end]
        energy[frame] = float(np.sqrt(np.mean(segment * segment) + 1e-12))
        spectrum = np.abs(np.fft.rfft(segment * window))
        for band, mask in enumerate(masks):
            features[frame, band] = float(np.max(spectrum[mask]))

    # Robust per-track normalization keeps quiet passages visible without
    # allowing one loud transient to flatten the entire animation.
    floor = np.percentile(features, 18, axis=0, keepdims=True)
    ceiling = np.percentile(features, 98, axis=0, keepdims=True) + 1e-6
    features = np.clip((features - floor) / (ceiling - floor), 0, 1)
    e_floor, e_ceiling = np.percentile(energy, [15, 98])
    energy = np.clip((energy - e_floor) / (e_ceiling - e_floor + 1e-6), 0, 1)
    return features, energy, frame_count


def make_background() -> Image.Image:
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH]
    x = xx / WIDTH
    y = yy / HEIGHT
    glow_a = np.exp(-(((xx - WIDTH * .50) / 430) ** 2 + ((yy - 355) / 330) ** 2))
    glow_b = np.exp(-(((xx - WIDTH * .13) / 280) ** 2 + ((yy - 140) / 300) ** 2))
    glow_c = np.exp(-(((xx - WIDTH * .88) / 300) ** 2 + ((yy - 600) / 260) ** 2))
    base = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    base[:, :, 0] = 5 + glow_a * 15 + glow_b * 10 + glow_c * 9 + y * 3
    base[:, :, 1] = 8 + glow_a * 12 + glow_b * 8 + glow_c * 5 + x * 2
    base[:, :, 2] = 20 + glow_a * 34 + glow_b * 26 + glow_c * 27
    return Image.fromarray(np.uint8(np.clip(base, 0, 255)), "RGB").convert("RGBA")


def draw_static_hud(image: Image.Image):
    draw = ImageDraw.Draw(image, "RGBA")
    grid = (94, 129, 184, 20)
    for x in range(0, WIDTH, 80):
        draw.line((x, 0, x, HEIGHT), fill=grid, width=1)
    for y in range(0, HEIGHT, 80):
        draw.line((0, y, WIDTH, y), fill=grid, width=1)
    # Fine frame corners and side readouts.
    accent = (76, 225, 255, 150)
    for x, direction in ((42, 1), (WIDTH - 42, -1)):
        for y, dy in ((42, 1), (HEIGHT - 42, -1)):
            draw.line((x, y, x + direction * 42, y), fill=accent, width=2)
            draw.line((x, y, x, y + dy * 42), fill=accent, width=2)
    draw.line((72, 112, 350, 112), fill=(95, 145, 200, 55), width=1)
    draw.line((WIDTH - 350, 112, WIDTH - 72, 112), fill=(95, 145, 200, 55), width=1)
    small = load_font(FONT_REGULAR, 11)
    draw.text((76, 123), "AUDIO REACTIVE SYSTEM  /  LIVE SIGNAL", font=small,
              fill=(145, 175, 215, 145))
    draw.text((WIDTH - 76, 123), "SPECTRUM  •  30 FPS", font=small,
              fill=(145, 175, 215, 145), anchor="ra")


def hsv_color(position: float, brightness: float = 1.0):
    # A restrained cyan-to-violet-to-magenta-to-amber palette.
    hue = (0.54 + 0.82 * position) % 1.0
    r, g, b = colorsys.hsv_to_rgb(hue, 0.72, min(1.0, brightness))
    return (int(r * 255), int(g * 255), int(b * 255))


def make_frame(base: Image.Image, bands: np.ndarray, energy: float, frame_index: int,
               samples: np.ndarray) -> Image.Image:
    frame = base.copy()
    cx, cy = CENTER
    t = frame_index / FPS
    pulse = 0.5 + 0.5 * math.sin(t * 2.0)
    radius = 178 + energy * 12 + pulse * 2

    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    # Outer spectral halo and inner energy ring.
    gd.ellipse((cx - radius - 35, cy - radius - 35, cx + radius + 35, cy + radius + 35),
               outline=(77, 123, 255, int(28 + energy * 45)), width=10)
    gd.ellipse((cx - 116, cy - 116, cx + 116, cy + 116),
               outline=(55, 213, 255, int(22 + energy * 40)), width=12)

    # Radial equalizer: each bar represents a logarithmic frequency band.
    for i, value in enumerate(bands):
        angle = (2 * math.pi * i / BANDS) - math.pi / 2
        inner = radius + 12
        outer = inner + 12 + float(value) * (72 + energy * 25)
        x1 = cx + math.cos(angle) * inner
        y1 = cy + math.sin(angle) * inner
        x2 = cx + math.cos(angle) * outer
        y2 = cy + math.sin(angle) * outer
        color = hsv_color(i / BANDS, 0.75 + float(value) * 0.25)
        gd.line((x1, y1, x2, y2), fill=(*color, 205), width=3 if i % 3 else 4)
        if value > 0.58:
            gd.ellipse((x2 - 2, y2 - 2, x2 + 2, y2 + 2), fill=(*color, 230))

    blurred = glow.filter(ImageFilter.GaussianBlur(13))
    frame = Image.alpha_composite(frame, blurred)
    frame = Image.alpha_composite(frame, glow)
    draw = ImageDraw.Draw(frame, "RGBA")

    # Precision tick marks around the ring.
    for i in range(120):
        angle = 2 * math.pi * i / 120 - math.pi / 2
        inner = radius - (9 if i % 5 == 0 else 4)
        outer = radius + (8 if i % 5 == 0 else 3)
        p1 = (cx + math.cos(angle) * inner, cy + math.sin(angle) * inner)
        p2 = (cx + math.cos(angle) * outer, cy + math.sin(angle) * outer)
        draw.line((p1, p2), fill=(130, 182, 230, 95 if i % 5 == 0 else 45),
                  width=2 if i % 5 == 0 else 1)

    # Central glass-like core.
    core_r = 105 + energy * 5
    draw.ellipse((cx - core_r, cy - core_r, cx + core_r, cy + core_r),
                 fill=(5, 12, 31, 205), outline=(107, 206, 255, 145), width=2)
    draw.ellipse((cx - 91, cy - 91, cx + 91, cy + 91),
                 outline=(141, 115, 255, 100), width=1)
    ai_font = load_font(FONT_BOLD, 66)
    draw.text((cx, cy - 16), "AI", font=ai_font, fill=(244, 250, 255, 255),
              anchor="mm", stroke_width=2, stroke_fill=(71, 157, 255, 180))
    core_font = load_font(FONT_BOLD, 12)
    draw.text((cx, cy + 42), "ROAST MODE", font=core_font,
              fill=(130, 221, 255, 230), anchor="mm")

    # Audio waveform on the lower rail.
    hop = SAMPLE_RATE // FPS
    end = min(len(samples), (frame_index + 1) * hop)
    start = max(0, end - 1050)
    chunk = samples[start:end]
    if chunk.size > 1:
        indices = np.linspace(0, chunk.size - 1, 720).astype(int)
        wave = chunk[indices]
        points = []
        for j, sample in enumerate(wave):
            x = 280 + j * 720 / 719
            y = 624 - float(sample) * 42
            points.append((x, y))
        draw.line(points, fill=(81, 214, 255, 165), width=2)
        for j in range(0, len(points), 60):
            px, py = points[j]
            draw.ellipse((px - 2, py - 2, px + 2, py + 2),
                         fill=(173, 119, 255, 210))

    # Floating particles and tiny moving data points.
    for i in range(48):
        x = (i * 137.0 + t * (10 + (i % 5) * 3)) % WIDTH
        y = (i * 83.0 + math.sin(t * .65 + i) * 24) % HEIGHT
        alpha = int(30 + 90 * (0.5 + 0.5 * math.sin(t * 1.4 + i * .7)))
        draw.ellipse((x, y, x + 2, y + 2), fill=(115, 191, 255, alpha))

    # Peak-triggered flash: quick and controlled, not a constant strobe.
    if energy > 0.82:
        flash_alpha = int(min(48, (energy - 0.82) * 210))
        draw.ellipse((cx - 302, cy - 302, cx + 302, cy + 302),
                     outline=(101, 218, 255, flash_alpha), width=5)

    # Title and branding.
    title_font = load_font(FONT_BOLD, 47)
    brand_font = load_font(FONT_BOLD, 14)
    meta_font = load_font(FONT_REGULAR, 11)
    intro = min(1.0, t / 1.15)
    title_y = 58 + int((1 - intro) * 16)
    title_color = (int(238 * intro), int(247 * intro), 255, int(255 * intro))
    draw.text((WIDTH // 2, title_y), "AI ROASTING", font=title_font,
              fill=title_color, anchor="ma", stroke_width=2,
              stroke_fill=(74, 118, 255, int(130 * intro)))
    draw.text((WIDTH // 2, 105), "SURNOVA  /  ORIGINAL AUDIO VISUALIZER",
              font=brand_font, fill=(128, 200, 238, 210), anchor="ma")
    draw.text((76, HEIGHT - 70), "NO FILTER  •  PURE FREQUENCY",
              font=meta_font, fill=(136, 166, 205, 170))
    draw.text((WIDTH - 76, HEIGHT - 70), f"POWER  {int(energy * 100):02d}%",
              font=meta_font, fill=(136, 166, 205, 190), anchor="ra")

    # Restrained opening/closing fade.
    fade_in = min(1.0, t / 1.0)
    remaining = (len(samples) / SAMPLE_RATE) - t
    fade_out = min(1.0, max(0.0, remaining / 2.2))
    opacity = min(fade_in, fade_out)
    if opacity < 1:
        shade = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, int(255 * (1 - opacity))))
        frame = Image.alpha_composite(frame, shade)

    return frame.convert("RGB")


def render_video(samples: np.ndarray, features: np.ndarray, energy: np.ndarray,
                 frame_count: int, duration: float):
    RELEASE.mkdir(parents=True, exist_ok=True)
    base = make_background()
    draw_static_hud(base)
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size",
        f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", "pipe:0",
        "-i", str(AUDIO),
        "-filter_complex",
        (f"[1:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,"
         f"afade=t=in:st=0:d=1.2,afade=t=out:st={max(0, duration - 3):.3f}:d=3,"
         "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"),
        "-map", "0:v", "-map", "[aout]",
        "-vf", f"scale={OUTPUT_WIDTH}:{OUTPUT_HEIGHT}:flags=lanczos,format=yuv420p",
        "-t", f"{duration:.3f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-profile:v", "high", "-level", "4.1",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-metadata", "title=AI Roasting", "-metadata", "artist=SurNova",
        "-metadata", "comment=Audio-reactive music visualizer",
        str(VIDEO),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdin is not None
    try:
        smooth = np.zeros(BANDS, dtype=np.float32)
        for index in range(frame_count):
            smooth = smooth * 0.58 + features[index] * 0.42
            frame = make_frame(base, smooth, float(energy[index]), index, samples)
            process.stdin.write(frame.tobytes())
            if index % (FPS * 10) == 0:
                print(f"Rendered {index / FPS:.0f}s / {duration:.0f}s", flush=True)
    except BrokenPipeError as exc:
        process.stdin.close()
        error = process.stderr.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"FFmpeg stopped while receiving frames: {error}") from exc
    finally:
        if not process.stdin.closed:
            process.stdin.close()
    error = process.stderr.read().decode("utf-8", errors="replace")
    code = process.wait()
    if code != 0:
        raise RuntimeError(f"FFmpeg render failed ({code}): {error}")
    if not VIDEO.exists() or VIDEO.stat().st_size < 1_000_000:
        raise RuntimeError("The rendered MP4 is missing or unexpectedly small.")


def create_thumbnail():
    base = make_background().convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    base = base.convert("RGBA")
    draw = ImageDraw.Draw(base, "RGBA")
    cx, cy = 640, 370
    draw.ellipse((cx - 225, cy - 225, cx + 225, cy + 225),
                 fill=(5, 11, 28, 210), outline=(84, 202, 255, 190), width=5)
    for i in range(96):
        angle = 2 * math.pi * i / 96 - math.pi / 2
        length = 26 + (i % 9) * 5
        x1, y1 = cx + math.cos(angle) * 237, cy + math.sin(angle) * 237
        x2, y2 = cx + math.cos(angle) * (237 + length), cy + math.sin(angle) * (237 + length)
        color = hsv_color(i / 96)
        draw.line((x1, y1, x2, y2), fill=(*color, 225), width=5)
    title = load_font(FONT_BOLD, 88)
    sub = load_font(FONT_BOLD, 24)
    draw.text((640, 335), "AI", font=load_font(FONT_BOLD, 116),
              fill=(248, 252, 255, 255), anchor="mm",
              stroke_width=3, stroke_fill=(72, 147, 255, 210))
    draw.rounded_rectangle((90, 535, 1190, 682), radius=28,
                           fill=(4, 8, 22, 220), outline=(83, 190, 255, 100), width=2)
    draw.text((640, 584), "AI ROASTING", font=title,
              fill=(246, 250, 255, 255), anchor="mm",
              stroke_width=2, stroke_fill=(67, 113, 255, 170))
    draw.text((640, 644), "SURNOVA  •  ORIGINAL AUDIO VISUALIZER",
              font=sub, fill=(133, 220, 255, 255), anchor="mm")
    base.convert("RGB").save(THUMBNAIL, quality=94, subsampling=0)


def main():
    RELEASE.mkdir(parents=True, exist_ok=True)
    samples = decode_audio()
    duration = len(samples) / SAMPLE_RATE
    print(f"Audio duration: {duration:.2f}s", flush=True)
    features, energy, frame_count = analyse_audio(samples)
    print(f"Rendering {frame_count} frames at {FPS} fps...", flush=True)
    render_video(samples, features, energy, frame_count, duration)
    create_thumbnail()
    DESCRIPTION.write_text(
        "AI Roasting | SurNova Original Audio Visualizer\n\n"
        "Turn up the volume and enter roast mode. A dark, cinematic, "
        "audio-reactive visual experience with a live spectrum, pulsing "
        "frequency ring, waveform motion and beat-synced effects.\n\n"
        "🎵 Track: AI Roasting\n"
        "🎬 Visualizer: SurNova\n"
        "📺 Channel: SurNova\n\n"
        "#AIRoasting #SurNova #AIMusic #MusicVisualizer #AudioReactive #NewMusic\n",
        encoding="utf-8",
    )
    print(f"Created video: {VIDEO} ({VIDEO.stat().st_size / 1048576:.1f} MB)")
    print(f"Created thumbnail: {THUMBNAIL}")
    print(f"Created description: {DESCRIPTION}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
