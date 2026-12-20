# `reel-cinema-plates` (`v5.0` — Living Brushstroke Cinema for Editorial Reels)

Decoupled, **100% commercial-clean** (`Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0`) **1080×1920 @ 30fps CFR BT.709** living-painting hero studio designed to drop cleanly into **`SufiSoulLabs/exhibit-b`**, **`SufiSoulLabs/editorial-dossier-studio`**, or any editorial Reel MP4 with zero repo coupling.

- **Single Aesthetic (`look="noir_painted"`):** Matte opaque gouache with dry oil on rough woven linen; visible hog-bristle texture; muted Edward Hopper nocturnal chiaroscuro moved by a real 3D camera through real light and depth (never photographic, never glossy/plastic CG, never studio animation).

## 4 Living-Painting Engines (One Warm Modal H100 Boot)
All weights cache on Modal Volume `blender-vace-model-cache` (memory-snapshotted `CinemaH100Worker`, optional `--warm-cache` CPU primer), and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | `noir_painted` Pipeline | License | Cost / Shot | Editorial Role |
| --- | --- | --- | ---: | --- |
| `vace_3d_project` *(Flagship)* | **Blender 4.0.2 Multi-Camera 3D Painting Projection** (`scripts/blender_projector.py`, Sticky-UV & Rest-Position deforming meshes, `BackdropVista` 0%-mask dome, `1.15×` overscan, EXR bleed guard) -> **Native-30fps Pixel-Space Blend-Back + OKLab seam lock** -> `Wan2.1-VACE-14B` (`cs=0.95`, `NAG=3.5`) + RIFE 30fps + `$0.00` `apply_painted_canvas_finish()` | `Apache-2.0` / `MIT` / `CC0-1.0` | `~$0.08–$0.11` *(or `$0.00` pure-Blender)* | Zero-drift living-painting impossible camera hero shots across 12 architectural worlds |
| `vace_matchcut` | **Paint-Locked Portal Match-Cut Bridge** (`reference_images=[img_a, img_b]`, `Wan2.1-VACE-14B` + `LightX2V` 6-step + `MIT NAG`) | `Apache-2.0` / `MIT` | `~$0.05` | Continuous-illusion fly-through portals (mirrors, windows, picture frames) linking two worlds |
| `vace_3d_photo` | **Single-Painting-to-3D Impossible Camera** (`5` curves incl. Vertigo warp, sky-aware Apache-2.0 `Depth-Anything-3 Mono Large` ONNX, native-30fps blend-back) -> `Wan2.1-VACE-14B` inpaint | `Apache-2.0` / `MIT` | `~$0.07` | Any non-Blender painted scene on Earth (ocean storm, rainy boulevard, alpine ridge) |
| `i2v_a14b` *(Default: `framed_plate`)* | `Wan2.2-I2V-A14B` (27B MoE) + `LightX2V` 4-step + `PainterI2V` motion boost + `MIT NAG` (`480p` framed default) | `Apache-2.0` / `MIT` | `~$0.03` | Cheap living painted B-roll inside editorial apertures |

## `$0.00` Local Blender Studio, Painted Canvas Finish & Host-Agnostic Bridge
- **[`scripts/blender_projector.py`](scripts/blender_projector.py):** True 3D Multi-Camera Painting Projection in headless Blender 4.0.2 with Native-30fps Pixel-Space Blend-Back + OKLab boundary seam lock, Sticky Object-Space & `rcp_rest_pos` deforming projection, `BackdropVista` curved horizon dome (`0%` sky mask), analytical `plan_projection_keyframes()`, `1.15×` overscan, Cascaded Project-Then-Paint, EXR silhouette bleed guard, 3D occlusion-aware `living_zones` & `volumetric_shafts`, 16-bit linear depth/normals, and `$0.00`-GPU `pure_blender_out`.
- **[`scripts/scene_composer.py`](scripts/scene_composer.py) + [`scripts/polyhaven_cache.py`](scripts/polyhaven_cache.py):** 12 architectural stages, 7 openers, 522+ live `CC0` Poly Haven photogrammetry GLTFs (auto `1k->2k->4k` fallback) + procedural `curtain` / `water_plane`, 8 physics (`cloth_breeze`, `water_ripple`, `sway_pendulum`, `float_drift`, `rigidbody_freeze`), 8 PACE cameras, 4 `camera_ease` profiles (`breach_settle`, `slow_surge`, `pendulum_breath`), `show_pedestal=False` 3-plane dressing, and 4 chiaroscuro moods.
- **[`scripts/cinema_optics.py`](scripts/cinema_optics.py):** `apply_painted_canvas_finish()` (`$0.00` CPU pure NumPy/PIL, multi-threaded LUT/sparse pipeline) — vectorized bright-outlier despeckling, Cody Gindy faceted brushstroke normals, signed `light_event` chiaroscuro sweeps + 3D occluded volumetric shafts, 16-bit silhouette edge breakup, 15fps on-twos tangent-aligned impasto + 3-band depth-occluded `dust_motes`/`rain_streaks`, surface-anchored Belgian-linen tooth, and cross-shot `OKLab` palette lock (`palette_ref_image`).
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py), [`scripts/depth_title.py`](scripts/depth_title.py) & [`scripts/editorial_bridge.py`](scripts/editorial_bridge.py):** Matte `apply_charcoal_wash_transition()`, universal `render_video_depth_title()` (`bokeh_radius=0.0`), Frame-0 muted hook overlays, and low-RAM streaming 1-command host-agnostic `--episode-dir` / `--host-video` compositing.
- **[`scripts/soundstage.py`](scripts/soundstage.py):** 100% commercial-clean `MIT ACE-Step-1.5` 48kHz stereo film score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48kHz diegetic Foley (`sfx_cues` with stereo pan, `lowpass_hz`, SHA-256 cache, concurrent Modal dispatch) + `-14.0 LUFS` two-pass loudnorm local mixer.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Generate 1080p@30fps 3D-projected living-painting hero shots & editorial plates (SHA-256 cached)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Composite hook + 3D breakout framed plates onto exhibit-b OR editorial-dossier-studio ($0.00 CPU)
.venv/bin/python scripts/editorial_bridge.py --episode-dir path/to/episodes/ep005 \
  --bridge-spec cinema_bridge.json --out-mp4 outputs/hybrid_master.mp4 --out-strip outputs/hybrid_strip.png
```

## 100% Commercial-Clean License Audit
Every single model, 3D asset API & inference algorithm in [`references/license_manifest.json`](references/license_manifest.json) is verified `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).
