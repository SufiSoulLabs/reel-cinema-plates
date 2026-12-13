# `reel-cinema-plates`

Standalone, commercial-clean (`Apache-2.0` / `MIT` / `BSD-3-Clause`) **1080×1920 @ 30fps CFR BT.709** cinema plate studio for short-form Reels, Shorts, and TikToks.

Plug its MP4 outputs into any Reel workflow (`editorial-dossier-studio`, `social-media-video-agent`, DaVinci/Premiere, or standalone 20–30s cinema Reels) with zero repo coupling.

## Three Verified Shot Engines (1 Warm Modal H100 Boot)
All weights cache once on persistent Modal Volume `blender-vace-model-cache` and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Pipeline | Measured H100 Gen | Batched Cost / Shot | Best For |
| --- | --- | ---: | ---: | --- |
| `vace_depth` | Headless Blender 4.0.2 camera rig (`$0.00` CPU) + Dual Hero Refs -> `Wan2.1-VACE-14B` + `LightX2V` 6-step LoRA | `38.8s` (480p) | `~$0.05` (`~$0.16` `native_720p`) | Impossible camera hooks (window dives, 180° orbits, god's-eye pullbacks) |
| `i2v` | Palette-locked Hero Frame -> `Wan2.2-TI2V-5B` (20 steps, native `704×1280 @ 24fps`) | `57.6s` | `~$0.07` | Tactile 35mm B-roll (macro pours, human hands, rain, steam, signage) |
| `vace_matchcut` | First+Last frame locked `Wan2.1-VACE-14B` + `LightX2V` 6-step (33f -> 41f eased swoop) | `15.5s` | `~$0.07` | Seamless single-take camera swoops bridging two shots |

Every generated clip finishes inside the same H100 container through **MIT RIFE v4.26** (arbitrary-timestep `30fps`) + **BSD-3-Clause RealESRGAN_x2plus** (`1080×1920` supersampled) -> `yuv420p` BT.709 MP4.

## `$0.00` Local Craft Upgrades
- **[`scripts/depth_title.py`](scripts/depth_title.py):** Projects 3D typography physically inside any Blender camera rig using exact camera projection + linear Mist Z-depth pixel occlusion + shallow-DOF optical bokeh softening as the lens flies past the title.
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py):** Frame-accurate full-bleed intercuts, framed `3px` archival plates with soft contact drop-shadows, live full-bleed-to-framed-plate morphs, and contact-strip verification.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# Render a manifest of cinema plates (SHA-256 cached in outputs/cinema_manifest.json)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# Add a $0.00 3D depth-occluded bokeh title onto any Blender-rigged plate
.venv/bin/python scripts/depth_title.py \
  --plate outputs/hook.mp4 --depth-dir outputs/_rig_hook --rig window_dive \
  --eyebrow "EXHIBIT B · DOSSIER 07" --line1 "The $6.50" --line2 "Illusion" \
  --out-mp4 outputs/hook_3d_title.mp4
```

## Commercial-Clean License Guarantee
Every model is audited in [`references/license_manifest.json`](references/license_manifest.json) (`Apache-2.0`, `MIT`, `BSD-3-Clause`). Non-permissive weights (e.g., custom community licenses) are strictly excluded.
