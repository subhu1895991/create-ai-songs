#!/usr/bin/env python3
"""Render AI Roasting using only the ten AI Mehfil images in the branch."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, ImageFilter

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "release"
AUDIO = ROOT / "ai roasting.mp3"
VIDEO = OUT / "AI_Roasting_Cinematic_SurNova_1080p.mp4"
THUMB = OUT / "AI_Roasting_Cinematic_Thumbnail.jpg"
DESCRIPTION = OUT / "AI_Roasting_Cinematic_YouTube_Description.txt"
CONTACT = OUT / "AI_Roasting_Image_Contact_Sheet.jpg"

IMAGE_PREFIX = "spoken-intro-namaste-dosto-aaj-ki-mehfil-mein-insa"
IMAGE_PATHS = [ROOT / f"{IMAGE_PREFIX}.webp"] + [
    ROOT / f"{IMAGE_PREFIX} ({i}).webp" for i in range(1, 10)
]

FPS = 30
SAMPLE_RATE = 48000
FFT_SIZE = 4096
BANDS = 64
W, H = 1280, 720
TRANSITION = 1.05
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run(command: list[str]) -> str:
    result = subprocess.run(command, check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout.strip()


def font(path: str, size: int):
    p = Path(path)
    if not p.exists():
        p = Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf")
    return ImageFont.truetype(str(p), size)


def decode_audio() -> np.ndarray:
    if not AUDIO.exists():
        raise FileNotFoundError(f"Missing song: {AUDIO.name}")
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(AUDIO), "-vn", "-ac", "1",
         "-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1"],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    audio = np.frombuffer(p.stdout, dtype=np.float32)
    if len(audio) < SAMPLE_RATE * 10:
        raise RuntimeError("Audio is missing or too short.")
    return audio


def analyse(audio: np.ndarray):
    hop = SAMPLE_RATE // FPS
    count = math.ceil(len(audio) / hop)
    win = np.hanning(FFT_SIZE).astype(np.float32)
    freqs = np.fft.rfftfreq(FFT_SIZE, 1 / SAMPLE_RATE)
    edges = np.geomspace(38, SAMPLE_RATE / 2, BANDS + 1)
    masks = [(freqs >= edges[i]) & (freqs < edges[i + 1]) for i in range(BANDS)]
    spectrum = np.zeros((count, BANDS), dtype=np.float32)
    energy = np.zeros(count, dtype=np.float32)
    for frame in range(count):
        mid = frame * hop
        start = mid - FFT_SIZE // 2
        seg = np.zeros(FFT_SIZE, dtype=np.float32)
        a, b = max(0, start), min(len(audio), start + FFT_SIZE)
        if b > a:
            seg[a - start:a - start + b - a] = audio[a:b]
        energy[frame] = np.sqrt(np.mean(seg * seg) + 1e-12)
        fft = np.abs(np.fft.rfft(seg * win))
        for j, mask in enumerate(masks):
            spectrum[frame, j] = np.max(fft[mask]) if mask.any() else 0
    lo = np.percentile(spectrum, 18, axis=0, keepdims=True)
    hi = np.percentile(spectrum, 98, axis=0, keepdims=True) + 1e-6
    spectrum = np.clip((spectrum - lo) / (hi - lo), 0, 1)
    elo, ehi = np.percentile(energy, [15, 98])
    energy = np.clip((energy - elo) / (ehi - elo + 1e-6), 0, 1)
    return spectrum, energy, count


def load_images():
    images = []
    for path in IMAGE_PATHS:
        if not path.exists():
            raise FileNotFoundError(f"Missing branch artwork: {path.name}")
        original = Image.open(path).convert("RGB")
        # Crop all source art consistently to 16:9 without stretching it.
        images.append(ImageOps.fit(original, (1560, 878),
                                   method=Image.Resampling.LANCZOS,
                                   centering=(0.5, 0.5)))
    return images


def create_contact_sheet(images):
    sheet = Image.new("RGB", (1600, 660), (8, 12, 23))
    draw = ImageDraw.Draw(sheet)
    label_font = font(FONT_BOLD, 16)
    for i, (img, path) in enumerate(zip(images, IMAGE_PATHS)):
        col, row = i % 4, i // 4
        x, y = 20 + col * 395, 18 + row * 205
        tile = img.resize((375, 178), Image.Resampling.LANCZOS)
        sheet.paste(tile, (x, y))
        draw.text((x + 4, y + 181), f"AI MEHFIL  /  {i + 1:02d}",
                  font=label_font, fill=(210, 220, 240))
    sheet.save(CONTACT, quality=90)


def make_base(images):
    # Cinematic dark matte, behind a subtle soft-focus image fill.
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - W * .5) / 530) ** 2 + ((yy - H * .48) / 420) ** 2))
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    arr[:, :, 0] = np.clip(5 + glow * 10, 0, 255)
    arr[:, :, 1] = np.clip(8 + glow * 12, 0, 255)
    arr[:, :, 2] = np.clip(17 + glow * 24, 0, 255)
    base = Image.fromarray(arr, "RGB").convert("RGBA")
    # Fixed vignette mask, applied consistently throughout the cut.
    vignette = np.clip(1.0 - 0.27 * (((xx - W/2)/(W*.72))**2 +
                                    ((yy - H/2)/(H*.72))**2), 0.60, 1.0)
    return base, vignette


def crop_motion(img: Image.Image, progress: float, scene_index: int) -> Image.Image:
    # Slow, alternating Ken Burns drift with a gentle zoom; no static slides.
    z = 1.025 + 0.075 * (0.5 - 0.5 * math.cos(math.pi * progress))
    cw, ch = int(W / z), int(H / z)
    direction = -1 if scene_index % 2 else 1
    drift = (progress - .5) * .055 * direction
    cx = .5 + drift + (0.018 if scene_index % 3 == 0 else -0.012)
    cy = .5 + (progress - .5) * .022 * (-1 if scene_index % 2 else 1)
    left = int(max(0, min(img.width - cw, cx * img.width - cw / 2)))
    top = int(max(0, min(img.height - ch, cy * img.height - ch / 2)))
    return img.crop((left, top, left + cw, top + ch)).resize(
        (W, H), Image.Resampling.LANCZOS)


def draw_audio_graphics(image: Image.Image, bands: np.ndarray, energy: float,
                        frame_no: int, duration: float, scene_no: int):
    draw = ImageDraw.Draw(image, "RGBA")
    # Slim sound-reactive spectrum line at the very bottom: supporting detail,
    # never a replacement for the supplied images.
    base_y = H - 34
    draw.line((66, base_y + 5, W - 66, base_y + 5),
              fill=(205, 221, 245, 48), width=1)
    usable = W - 132
    bar_w = usable / BANDS
    for i, value in enumerate(bands):
        bh = 3 + float(value) * (17 + energy * 15)
        x = 66 + i * bar_w
        alpha = int(90 + 120 * float(value))
        if i < BANDS * .36:
            color = (63, 213, 255, alpha)
        elif i < BANDS * .72:
            color = (131, 148, 255, alpha)
        else:
            color = (219, 112, 226, alpha)
        draw.rounded_rectangle((x, base_y - bh, x + max(2, bar_w - 3), base_y + 2),
                               radius=2, fill=color)

    small = font(FONT_BOLD, 12)
    tiny = font(FONT_REGULAR, 10)
    draw.text((68, 40), "SURNOVA  /  ORIGINAL MUSIC VIDEO",
              font=small, fill=(237, 242, 250, 220))
    draw.text((W - 68, 41), f"SHOT  {scene_no:02d} / 20",
              font=tiny, fill=(199, 211, 232, 165), anchor="ra")
    # Fine corner marks and a quiet, cinematic frame.
    accent = (119, 194, 255, 105)
    for x, dx in ((34, 1), (W - 34, -1)):
        for y, dy in ((32, 1), (H - 32, -1)):
            draw.line((x, y, x + dx * 25, y), fill=accent, width=2)
            draw.line((x, y, x, y + dy * 25), fill=accent, width=2)
    # A controlled peak shimmer at strong moments, not a strobe.
    if energy > .86:
        alpha = int(min(52, (energy - .86) * 240))
        draw.rectangle((0, 0, W, H), fill=(170, 211, 255, alpha))
    return image


def main():
    OUT.mkdir(exist_ok=True)
    audio = decode_audio()
    duration = len(audio) / SAMPLE_RATE
    features, energy, frames = analyse(audio)
    source_images = load_images()
    create_contact_sheet(source_images)
    # Use two distinct camera framings per illustration to create 20 edited
    # shots from the 10 on-theme source images without importing unrelated art.
    images = [img for img in source_images for _ in range(2)]
    base, vignette = make_base(images)
    count = len(images)
    hold = (duration + TRANSITION * (count - 1)) / count
    stride = hold - TRANSITION
    smooth = np.zeros(BANDS, dtype=np.float32)

    # Streaming to FFmpeg avoids writing thousands of intermediate frame files.
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
        "-framerate", str(FPS), "-i", "pipe:0", "-i", str(AUDIO),
        "-filter_complex",
        (f"[1:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,"
         "afade=t=in:st=0:d=1.1,"
         f"afade=t=out:st={max(0, duration-3):.3f}:d=3,"
         "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"),
        "-map", "0:v", "-map", "[aout]",
        "-vf", "scale=1920:1080:flags=lanczos,format=yuv420p",
        "-t", f"{duration:.3f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "24",
        "-profile:v", "high", "-level", "4.1",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-metadata", "title=AI Roasting - SurNova",
        "-metadata", "artist=SurNova",
        "-metadata", "comment=Cinematic image-led music video with audio-reactive effects",
        str(VIDEO),
    ]
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for frame_no in range(frames):
            t = frame_no / FPS
            scene_index = min(count - 1, int(t / stride))
            scene_start = scene_index * stride
            progress = min(1.0, max(0.0, (t - scene_start) / hold))
            current = crop_motion(images[scene_index], progress, scene_index)
            # Elegant cross-dissolve into the next supplied scene image.
            local = t - scene_start
            if scene_index < count - 1 and local > stride - TRANSITION:
                mix = min(1.0, max(0.0, (local - (stride - TRANSITION)) / TRANSITION))
                next_progress = min(1.0, max(0.0, (t - ((scene_index + 1) * stride - TRANSITION)) / hold))
                nxt = crop_motion(images[scene_index + 1], next_progress, scene_index + 1)
                current = Image.blend(current, nxt, mix)

            # Soft contrast/saturation, gentle vignette and cinematic bars.
            current = ImageEnhance.Color(current).enhance(1.10)
            current = ImageEnhance.Contrast(current).enhance(1.045)
            arr = np.asarray(current, dtype=np.float32)
            arr *= vignette[:, :, None]
            current = Image.fromarray(np.uint8(np.clip(arr, 0, 255)), "RGB").convert("RGBA")

            smooth = smooth * .62 + features[frame_no] * .38
            draw = ImageDraw.Draw(current, "RGBA")
            # Intro/outro title treatments sit over the actual image footage.
            if t < 4.8:
                alpha = int(255 * min(1.0, t / 1.0) * min(1.0, (4.8 - t) / 1.0))
                title = font(FONT_BOLD, 57)
                sub = font(FONT_REGULAR, 17)
                draw.rounded_rectangle((W//2 - 275, H//2 - 72, W//2 + 275, H//2 + 82),
                                       radius=18, fill=(4, 9, 22, int(alpha * .50)),
                                       outline=(151, 197, 255, int(alpha * .40)), width=1)
                draw.text((W//2, H//2 - 13), "AI ROASTING", font=title,
                          fill=(255, 255, 255, alpha), anchor="mm",
                          stroke_width=2, stroke_fill=(22, 34, 67, alpha))
                draw.text((W//2, H//2 + 42), "SURNOVA ORIGINAL", font=sub,
                          fill=(176, 221, 255, alpha), anchor="mm")
            elif t > duration - 5.2:
                alpha = int(230 * min(1.0, (t - (duration - 5.2)) / .9))
                draw.text((W//2, H//2), "SURNOVA", font=font(FONT_BOLD, 54),
                          fill=(255, 255, 255, alpha), anchor="mm",
                          stroke_width=2, stroke_fill=(18, 27, 52, alpha))

            current = draw_audio_graphics(current, smooth, float(energy[frame_no]),
                                          frame_no, duration, scene_index + 1)
            # Widescreen matte; keeps the composition polished on TV and desktop.
            d = ImageDraw.Draw(current, "RGBA")
            d.rectangle((0, 0, W, 17), fill=(0, 0, 0, 155))
            d.rectangle((0, H - 17, W, H), fill=(0, 0, 0, 155))
            proc.stdin.write(current.convert("RGB").tobytes())
            if frame_no % (FPS * 10) == 0:
                print(f"Rendered {t:.0f}s / {duration:.0f}s", flush=True)
    except BrokenPipeError as exc:
        error = proc.stderr.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"FFmpeg closed its input early: {error}") from exc
    finally:
        if not proc.stdin.closed:
            proc.stdin.close()
    error = proc.stderr.read().decode("utf-8", errors="replace")
    code = proc.wait()
    if code:
        raise RuntimeError(f"FFmpeg render failed ({code}): {error}")
    if not VIDEO.exists():
        raise RuntimeError("Rendered video file was not created.")
    # Keep the GitHub commit under the 100 MB single-file limit. The first
    # encode is high-quality CRF 24; only re-encode if the output is still too
    # large, preserving the audio stream and full 1080p picture.
    for crf in (26, 28):
        if VIDEO.stat().st_size <= 99_000_000:
            break
        compressed = OUT / f"AI_Roasting_Cinematic_SurNova_1080p_crf{crf}.mp4"
        run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(VIDEO), "-map", "0:v:0", "-map", "0:a:0",
            "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
            "-c:a", "copy", "-movflags", "+faststart", str(compressed),
        ])
        compressed.replace(VIDEO)
    if VIDEO.stat().st_size > 99_000_000:
        raise RuntimeError(
            f"Rendered MP4 is still too large for GitHub: {VIDEO.stat().st_size / 1048576:.1f} MB"
        )

    # Thumbnail using the first supplied hero image, with a clean readable title card.
    thumb = images[0].resize((1280, 720), Image.Resampling.LANCZOS).convert("RGBA")
    shade = Image.new("RGBA", thumb.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade, "RGBA")
    sd.rectangle((0, 455, 1280, 720), fill=(3, 7, 18, 118))
    sd.rounded_rectangle((55, 495, 1225, 672), radius=22,
                         fill=(4, 9, 20, 145), outline=(135, 195, 255, 130), width=2)
    sd.text((640, 558), "AI ROASTING", font=font(FONT_BOLD, 82),
            fill=(255, 255, 255, 255), anchor="mm",
            stroke_width=2, stroke_fill=(25, 40, 78, 210))
    sd.text((640, 627), "A SURNOVA ORIGINAL  •  AUDIO-REACTIVE CINEMATIC VIDEO",
            font=font(FONT_BOLD, 19), fill=(178, 222, 255, 255), anchor="mm")
    Image.alpha_composite(thumb, shade).convert("RGB").save(THUMB, quality=94, subsampling=0)

    DESCRIPTION.write_text(
        "AI Roasting 🔥 | AI Roast Song & Cinematic Music Video | SurNova\n\n"
        "AI Roasting by SurNova — a full-length original track paired with a cinematic "
        "music video built from the 10 AI Mehfil illustrations in the project. "
        "Each illustration gets two different camera framings, with smooth scene "
        "transitions and subtle audio-reactive spectrum accents synced to the music.\n\n"
        "🎧 Headphones recommended.\n"
        "💬 Which visual or moment stood out to you? Let us know in the comments.\n"
        "👍 Like, share with a friend and subscribe to SurNova for more original music.\n\n"
        "🎵 Track: AI Roasting\n🎬 Visuals & edit: SurNova\n\n"
        "#AIRoasting #SurNova #AIMusic #MusicVideo #MusicVisualizer #AudioReactive\n",
        encoding="utf-8")
    print(f"Created {VIDEO} ({VIDEO.stat().st_size / 1048576:.1f} MB)")
    print(f"Created thumbnail: {THUMB}")
    print(f"Created contact sheet: {CONTACT}")


if __name__ == "__main__":
    main()
