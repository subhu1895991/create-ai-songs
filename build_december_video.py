#!/usr/bin/env python3
"""Render a cinematic 16:9 Bengali music video from the December story assets."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "release"
OUT.mkdir(exist_ok=True)

AUDIO = ROOT / "ডিসেম্বরের গল্প.mp3"
IMAGE_PREFIX = "spoken-intro---intimate-like-telling-a-memory-vers"
IMAGE_PATHS = [ROOT / f"{IMAGE_PREFIX}.webp"] + [
    ROOT / f"{IMAGE_PREFIX} ({i}).webp" for i in range(1, 10)
]

CAPTIONS = [
    "শোনো, ডিসেম্বর বললেই একটা দিনের কথা মনে পড়ে…",
    "সেদিন ভোরে জানলার কাঁচে কুয়াশা লেগে ছিল",
    "দিদা বলল—ফিরে এসে পিঠে খেতে ভুলিস না",
    "কুয়াশা ভেজা সকাল থেকে… ছোটবেলার দিন",
    "মাঠের ধারে খেলা, ঘুড়ি আর বন্ধুদের হাসি",
    "পিকনিকের দুপুরে গান, গল্প আর খিচুড়ির গন্ধ",
    "কেকের দোকান, চার্চের ঘণ্টা—আলোর শহর",
    "বাইরে ঠান্ডা, ঘরের ভেতর আপনজনের ভিড়",
    "ক্যালেন্ডারের শেষ পাতায় জমে থাকা স্মৃতি",
    "কিছু ডিসেম্বর কখনও পুরোনো হয় না",
]

# The order follows the lyric's story. Longer holds are given to the family,
# games and picnic scenes; transitions overlap so the final cut matches the song.
WEIGHTS = [0.78, 1.12, 0.94, 0.78, 1.02, 1.08, 0.98, 1.00, 0.90, 0.82]
FPS = 24
WIDTH, HEIGHT = 1920, 1080
TRANSITION = 1.15


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.stdout.strip()


def find_bengali_font() -> str:
    try:
        found = run(["fc-match", "-f", "%{file}", "Noto Sans Bengali"])
        if found and Path(found).exists():
            return found
    except Exception:
        pass
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansBengali[wght].ttf",
        "/usr/share/fonts/truetype/noto/NotoSansBengaliUI-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Noto Sans Bengali font was not found. Install fonts-noto-core.")


def load_font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    except Exception:
        return ImageFont.truetype(path, size)


def fit_caption(draw: ImageDraw.ImageDraw, text: str, font_path: str, max_width: int):
    size = 54
    while size >= 34:
        font = load_font(font_path, size)
        box = draw.textbbox((0, 0), text, font=font, stroke_width=1)
        if box[2] - box[0] <= max_width:
            return font
        size -= 2
    return load_font(font_path, 34)


def make_scene_images(font_path: str):
    stills, overlays = [], []
    latin_font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    latin_font = ImageFont.truetype(latin_font_path, 23) if Path(latin_font_path).exists() else None

    for i, (source_path, caption) in enumerate(zip(IMAGE_PATHS, CAPTIONS), start=1):
        if not source_path.exists():
            raise FileNotFoundError(f"Missing required image: {source_path.name}")

        source = Image.open(source_path).convert("RGB")
        # Keep the full 16:9 composition and upscale with a high-quality filter.
        base = ImageOps.fit(
            source, (2200, 1238), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5)
        )
        still_path = OUT / f"scene_{i:02d}.jpg"
        base.save(still_path, quality=95, subsampling=0)
        stills.append(still_path)

        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Subtle dark fade at the bottom for readable Bengali captions.
        for y in range(830, HEIGHT):
            alpha = int(18 + 150 * ((y - 830) / (HEIGHT - 830)) ** 1.35)
            draw.line((0, y, WIDTH, y), fill=(5, 12, 20, alpha))

        # Small brand stamp, intentionally unobtrusive.
        draw.rounded_rectangle((92, 72, 330, 126), radius=18, fill=(5, 12, 20, 138),
                               outline=(236, 210, 160, 110), width=1)
        if latin_font:
            draw.text((116, 86), "SURNOVA", font=latin_font, fill=(255, 247, 228, 242))

        # Scene number at the upper-right corner.
        number_font = load_font(font_path, 27)
        number = f"{i:02d} / 10"
        draw.text((WIDTH - 104, 82), number, font=number_font, fill=(255, 248, 232, 210),
                  anchor="ra", stroke_width=1, stroke_fill=(0, 0, 0, 110))

        # Caption panel and a fine warm accent line.
        draw.rounded_rectangle((108, 914, WIDTH - 108, 1038), radius=22,
                               fill=(5, 12, 20, 74), outline=(245, 220, 175, 65), width=1)
        draw.rounded_rectangle((140, 947, 147, 1005), radius=3, fill=(226, 188, 126, 240))
        cap_font = fit_caption(draw, caption, font_path, WIDTH - 360)
        draw.text((WIDTH // 2 + 10, 978), caption, font=cap_font,
                  fill=(255, 250, 240, 255), anchor="mm",
                  stroke_width=2, stroke_fill=(0, 0, 0, 160))

        overlay_path = OUT / f"overlay_{i:02d}.png"
        overlay.save(overlay_path)
        overlays.append(overlay_path)

    return stills, overlays


def make_thumbnail(font_path: str):
    source = Image.open(IMAGE_PATHS[0]).convert("RGB")
    thumb = ImageOps.fit(source, (1280, 720), method=Image.Resampling.LANCZOS)
    # A subtle dark panel keeps the title legible without obscuring the scene.
    shade = Image.new("RGBA", thumb.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(shade)
    for y in range(390, 720):
        alpha = int(15 + 165 * ((y - 390) / 330) ** 1.15)
        d.line((0, y, 1280, y), fill=(3, 9, 17, alpha))
    d.rounded_rectangle((62, 495, 1218, 658), radius=24,
                        fill=(3, 9, 17, 88), outline=(231, 199, 145, 105), width=2)
    title_font = load_font(font_path, 78)
    sub_font = load_font(font_path, 32)
    d.text((640, 554), "ডিসেম্বরের গল্প", font=title_font,
           fill=(255, 249, 233, 255), anchor="mm",
           stroke_width=2, stroke_fill=(0, 0, 0, 180))
    d.text((640, 621), "একটি শীতের স্মৃতি  •  SurNova Original", font=sub_font,
           fill=(240, 219, 183, 255), anchor="mm",
           stroke_width=1, stroke_fill=(0, 0, 0, 150))
    thumb = Image.alpha_composite(thumb.convert("RGBA"), shade).convert("RGB")
    path = OUT / "Decemberer_Golpo_YouTube_Thumbnail.jpg"
    thumb.save(path, quality=94, subsampling=0)
    return path


def fmt_srt(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def main():
    if not AUDIO.exists():
        raise FileNotFoundError(f"Missing audio file: {AUDIO.name}")
    for p in IMAGE_PATHS:
        if not p.exists():
            raise FileNotFoundError(f"Missing image: {p.name}")

    duration = float(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(AUDIO)
    ]))
    if duration < 30:
        raise RuntimeError(f"Audio file looks too short ({duration:.2f}s).")

    font_path = find_bengali_font()
    stills, overlays = make_scene_images(font_path)
    make_thumbnail(font_path)

    count = len(stills)
    total_holds = duration + TRANSITION * (count - 1)
    weight_sum = sum(WEIGHTS)
    holds = [w / weight_sum * total_holds for w in WEIGHTS]
    frame_counts = [max(2, round(s * FPS)) for s in holds]

    # Build an external SRT file using the same scene sequence as the burned-in captions.
    srt_lines = []
    elapsed = 0.0
    for index, (hold, caption) in enumerate(zip(holds, CAPTIONS), start=1):
        start = max(0.0, elapsed - TRANSITION * (index - 1))
        end = min(duration, start + hold)
        srt_lines.extend([str(index), f"{fmt_srt(start)} --> {fmt_srt(end)}", caption, ""])
        elapsed += hold
    (OUT / "Decemberer_Golpo_Bengali_Captions.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning"]
    for path, hold in zip(stills, holds):
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{hold:.4f}", "-i", str(path)]
    for path, hold in zip(overlays, holds):
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{hold:.4f}", "-i", str(path)]
    audio_index = count * 2
    cmd += ["-i", str(AUDIO)]

    filters = []
    scene_labels = []
    for i in range(count):
        frames = frame_counts[i]
        if i % 4 == 0:
            x_expr = f"(iw-iw/zoom)*on/{max(1, frames - 1)}"
            y_expr = "(ih-ih/zoom)/2"
        elif i % 4 == 1:
            x_expr = f"(iw-iw/zoom)*(1-on/{max(1, frames - 1)})"
            y_expr = "(ih-ih/zoom)/2"
        elif i % 4 == 2:
            x_expr = "(iw-iw/zoom)/2"
            y_expr = f"(ih-ih/zoom)*on/{max(1, frames - 1)}"
        else:
            x_expr = "(iw-iw/zoom)/2"
            y_expr = f"(ih-ih/zoom)*(1-on/{max(1, frames - 1)})"

        bg = f"bg{i}"
        ov = f"ov{i}"
        scene = f"scene{i}"
        filters.append(
            f"[{i}:v]scale=2200:1238:flags=lanczos,"
            f"zoompan=z='min(zoom+0.00014,1.065)':x='{x_expr}':y='{y_expr}':"
            f"d=1:s={WIDTH}x{HEIGHT}:fps={FPS},"
            f"eq=contrast=1.035:saturation=1.045,"
            f"vignette=PI/6,setsar=1,format=yuv420p,"
            f"settb=AVTB,setpts=PTS-STARTPTS[{bg}]"
        )
        overlay_index = count + i
        filters.append(
            f"[{overlay_index}:v]format=rgba,settb=AVTB,setpts=PTS-STARTPTS[{ov}]"
        )
        filters.append(
            f"[{bg}][{ov}]overlay=0:0:shortest=1:format=auto,"
            f"format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[{scene}]"
        )
        scene_labels.append(scene)

    previous = scene_labels[0]
    accumulated = holds[0]
    for i in range(1, count):
        next_label = f"mix{i}"
        offset = accumulated - TRANSITION * i
        filters.append(
            f"[{previous}][{scene_labels[i]}]xfade=transition=fade:"
            f"duration={TRANSITION}:offset={offset:.4f}[{next_label}]"
        )
        previous = next_label
        accumulated += holds[i]

    fade_out_start = max(0.0, duration - 2.2)
    filters.append(
        f"[{previous}]fade=t=in:st=0:d=1.0,fade=t=out:st={fade_out_start:.3f}:d=2.0,"
        f"format=yuv420p[vout]"
    )
    filters.append(
        f"[{audio_index}:a]afade=t=in:st=0:d=1.5,"
        f"afade=t=out:st={max(0.0, duration - 3.0):.3f}:d=3.0,"
        f"loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
    )

    output = OUT / "Decemberer_Golpo_SurNova_1080p.mp4"
    cmd += [
        "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-map", "[aout]",
        "-t", f"{duration:.3f}",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "21",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-metadata", "title=ডিসেম্বরের গল্প",
        "-metadata", "artist=SurNova",
        "-metadata", "album=SurNova Bengali Originals",
        str(output),
    ]

    print(f"Audio duration: {duration:.2f}s")
    print(f"Rendering {count} scenes at {WIDTH}x{HEIGHT}, {FPS} fps...")
    run(cmd)

    description = """ডিসেম্বরের গল্প | Bengali Winter Story Song | SurNova

কুয়াশা-ঢাকা সকাল, নলেন গুড়ের গন্ধ, স্কুলের ছুটি, বন্ধুদের মাঠের আড্ডা, পিকনিক, বড়দিনের আলো আর বছরের শেষ পাতায় জমে থাকা স্মৃতি—একটি ডিসেম্বরের গল্প।

শুনুন, দেখুন, আর নিজের ছোটবেলার ডিসেম্বরকে একবার মনে করুন।

🎵 Song: ডিসেম্বরের গল্প
🎬 Visual story: SurNova
📺 Channel: SurNova

#ডিসেম্বরেরগল্প #BengaliSong #BengaliMusic #WinterSong #December #SurNova
"""
    (OUT / "Decemberer_Golpo_YouTube_Description.txt").write_text(description, encoding="utf-8")

    print(f"Created: {output}")
    print(f"Size: {output.stat().st_size / (1024 * 1024):.1f} MB")


if __name__ == "__main__":
    main()
