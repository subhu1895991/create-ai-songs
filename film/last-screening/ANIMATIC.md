# Illustrated scene clip generation

This project now has a no-credit CPU rendering path based on Python Pillow and FFmpeg.

- Renderer: `tools/render_cinematic_animatic.py`
- GitHub workflow: `.github/workflows/render-feature-animatic.yml`
- Output: one MP4 per scene, a combined preview MP4, a ZIP of all individual clips, and a JSON manifest.
- Default: 40 scenes × 8 seconds = 320 seconds (5 minutes 20 seconds), 1280×720, 24 fps.

These are illustrated motion-storyboard clips with restrained camera movement, Bengali titles and scene-specific visual layouts. They are **not** photoreal AI video footage, live-action performance, dialogue or the finished 140-minute feature.

Run locally after installing FFmpeg and Pillow:

```bash
python -m pip install pillow
python tools/render_cinematic_animatic.py --output release/animatic --seconds-per-scene 8 --limit 40
```

Or open GitHub Actions → Render Last Screening Scene Clips → Run workflow.

For photoreal generative video, use a GPU/cloud inference service or a compatible local GPU. Wan2.1's smaller 1.3B model lists about 8.19 GB of VRAM; that is beyond the practical capability of the user's previously described integrated Radeon laptop graphics. Do not treat CPU storyboard output as a completed feature film.
