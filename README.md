# `reel-cinema-plates` (`v4.0` — True 3D Projected Living Paintings for Editorial Reels)

Decoupled, **100% commercial-clean** (`Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0`) **1080×1920 @ 30fps CFR BT.709** living-painting hero studio designed to drop cleanly into **`SufiSoulLabs/exhibit-b`**, **`SufiSoulLabs/editorial-dossier-studio`**, or any editorial Reel MP4 with zero repo coupling.

- **Default Look (`look="noir_painted"`):** Matte opaque gouache with dry oil on rough woven linen; visible hog-bristle texture; muted Edward Hopper nocturnal chiaroscuro moved by a real 3D camera through real light and depth (never photographic, never glossy/plastic CG, never studio animation).
- **Optional Legacy Look (`look="cinema_35mm"`):** Available anytime via explicit `"look": "cinema_35mm"` flag.

## Universal Hero & Living-Painting Engines (`0.00 GB` New Modal Weights)
All weights cache on Modal Volume `blender-vace-model-cache` (`warm_model_cache_cpu` + `enable_memory_snapshot=True`), and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Default `noir_painted` Pipeline | License | Cost / Shot | Editorial Role |
| --- | --- | --- | ---: | --- |
| `vace_3d_project` *(Flagship `v4.0`)* | **Blender 4.0.2 Multi-Camera 3D Painting Projection** (`scripts/blender_projector.py`, float32 EXR occlusion mask) -> **80–92% literal museum painting pixels locked in 3D (`mask=0`)** -> `Wan2.1-VACE-14B` inpaint-only (`cs=0.95`, `NAG=3.5`, `bicubic`) + `$0.00` `apply_painted_canvas_finish()` | `Apache-2.0` / `MIT` / `CC0-1.0` | `~$0.05–$0.07` *(or `$0.00` pure-Blender)* | Zero-drift living-painting impossible camera hero shots across 12 architectural worlds |
| `vace_depth` + `keyframes` | **12 Noir/Bohemian Blender Worlds × 7 Openers × 522+ CC0 Props × 4 Chiaroscuro Moods × 8 PACE Cameras** -> Multi-keyframe pixel-locked `Wan2.1-VACE-14B` (`mask=0` at start & end, painterly depth between) | `Apache-2.0` / `MIT` / `CC0-1.0` | `~$0.07` | Massive 180° sweeps, Bullet rigid-body shatters, and kinetic door breaches |
| `vace_3d_photo` | **Single-Painting-to-3D Impossible Camera** (`5` curves incl. Vertigo warp, anti-smear discontinuity filter) -> `Wan2.1-VACE-14B` inpaint (`bicubic`) | `Apache-2.0` / `MIT` | `~$0.07` | Literally ANY non-Blender painted scene on Earth (ocean storm, rainy boulevard, alpine ridge) |
| `i2v_a14b` *(Default: `framed_plate`)* | `Wan2.2-I2V-A14B` (27B MoE) + `LightX2V` + `PainterI2V` motion boost + `MIT NAG` (`bicubic`) | `Apache-2.0` / `MIT` | `~$0.03` | Living painted plates inside editorial apertures |

## `$0.00` Local Blender Studio, Painted Canvas Finish & Host-Agnostic Bridge
- **[`scripts/blender_projector.py`](scripts/blender_projector.py):** True 3D Multi-Camera Painting Projection in headless Blender 4.0.2 with float32 OpenEXR visibility/occlusion masking, optional `living_mask_boxes` (e.g. lantern flame), and a `$0.00`-GPU `pure_blender_out` fast path for low-disocclusion atmospheric plates.
- **[`scripts/scene_composer.py`](scripts/scene_composer.py) + [`scripts/polyhaven_cache.py`](scripts/polyhaven_cache.py):** 12 architectural stages (incl. `rain_alley`, `spiral_stairwell`, `attic_skylight`, `night_train_car`, `observatory_dome`), 7 openers, 522+ live `CC0` Poly Haven photogrammetry GLTFs, 4 chiaroscuro lighting moods (`hopper_moonlight_slash`, `noir_venetian_slats`, `candle_chiaroscuro_pool`, `studio_clay`), 4 kinetic accents, organic `DISPLACE` geometry breakup, and Blender 4.0 Kuwahara clay stills.
- **[`scripts/cinema_optics.py`](scripts/cinema_optics.py):** `apply_painted_canvas_finish()` (`$0.00` CPU pure NumPy/PIL) — bright-outlier despeckling, `O(N)` Kuwahara flat-bristle gouache pass, breathing matte Lambertian (`specular=0.0`) 3D chiaroscuro on exact Blender normals, 3D-surface-locked impasto micro-relief, Prussian-slate blue restraint, deep noir matte curve, aerial depth veil, and whispering Belgian-linen tooth.
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py), [`scripts/depth_title.py`](scripts/depth_title.py) & [`scripts/editorial_bridge.py`](scripts/editorial_bridge.py):** Matte `apply_charcoal_wash_transition()`, crisp non-bokeh 3D depth-occluded typography, Frame-0 muted hook overlays, 3D subject break-out, and 1-command host-agnostic `--episode-dir` / `--host-video` compositing.
- **[`scripts/soundstage.py`](scripts/soundstage.py):** 100% commercial-clean `MIT ACE-Step-1.5` 48kHz stereo film score (`~$0.01/run` on L40S) + `-14.0 LUFS` local mixer (non-commercial `MMAudio` removed completely).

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
Every single model, 3D asset API, LUT & inference algorithm in [`references/license_manifest.json`](references/license_manifest.json) is verified `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).


