---
name: reel-cinema-plates
description: Standalone, commercial-clean (Apache-2.0/MIT/BSD-3-Clause) 1080x1920 @ 30fps CFR BT.709 35mm cinema plate studio for Instagram Reels, YouTube Shorts, and TikTok. Generates impossible Blender camera rigs (Wan2.1-VACE-14B + LightX2V 6-step, ~$0.05/shot), tactile 35mm B-roll (Wan2.2-TI2V-5B 20-step, ~$0.07/shot), spatially aligned first+last frame VACE match-cut bridges (~$0.07/shot), MIT RIFE v4.26 30fps + BSD RealESRGAN_x2plus 1080p polish, and $0.00 local 3D depth-occluded optical-bokeh title fly-throughs. Plug its MP4 plates into any Reel workflow (editorial-dossier-studio, social-media-video-agent, or standalone cinema Reels).
---
# `reel-cinema-plates` — Standalone 35mm Cinema Plate Studio for Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep `SKILL.md`, `scripts/`, and `references/` in sync via `update_skill` whenever you evolve the repo).

## What This Skill Produces
Drop-in **`1080×1920 @ 30fps CFR BT.709`** H.264 MP4 cinema plates that plug into any Reel pipeline (`editorial-dossier-studio`, `social-media-video-agent`, or standalone short films) with zero repo coupling.

## Three Verified Shot Engines (1 Warm Modal H100 Boot)
All weights cache once on persistent Modal Volume `blender-vace-model-cache` (`$0.001192/s` H100 SXM5 on `$30/mo` Modal free credits; SHA-256 cached locally in `<out_dir>/cinema_manifest.json` so re-runs cost `$0.00`):

1. **`mode: "vace_depth"` — Impossible Camera Rigs (`~$0.05/shot` batched at 480p; `~$0.16` if `native_720p: true`):**
   - Headless Blender 4.0.2 rig (`scripts/blender_rigs.py`: `window_dive | bullet_orbit_180 | subtle_dolly_push | gods_eye_pullback`) + temporally smoothed MiDaS-range depth pass (`$0.00` CPU) + Dual 35mm Hero References -> `Wan2.1-VACE-14B` (`Apache-2.0`) + `LightX2V` 6-step CFG-free LoRA (`Apache-2.0`, `38.8s` gen).
2. **`mode: "i2v"` — Tactile 35mm Live-Action B-Roll (`~$0.07/shot` batched):**
   - Palette-locked Hero Keyframe -> `Wan2.2-TI2V-5B` (`Apache-2.0`, 20 steps, native `704×1280 @ 24fps`, `57.6s` gen) for human hands, macro pours, steam, rain, and signage.
3. **`mode: "vace_matchcut"` — Seamless First+Last Frame Match-Cut Bridge (`~$0.07/shot`):**
   - Locks Frame 0 (Shot A exit) and Frame N-1 (Shot B start) via `Wan2.1-VACE-14B` + `LightX2V` 6-step (`15.5s` gen, 33f -> 41f S-curve eased `1.35s` swoop).
   - **Mandatory 1-to-1 Spatial Alignment Rule:** Extract `frame_start` from Shot A at the exact timestamp where left/center/right hero landmarks match `frame_end` (Shot B Frame 0). Never bridge mirrored/180°-rotated frames or VACE will hallucinate a duplicate foreground object.
4. **In-Container Broadcast Polish (automatic on every mode):** `MIT RIFE v4.26` arbitrary-timestep `30fps` + `BSD-3-Clause RealESRGAN_x2plus` (`spandrel`) supersampled `1080×1920` BT.709 encode.

## `$0.00` Local Craft Upgrades
- **3D Depth-Occluded + Optical-Bokeh Title Fly-Through (`scripts/depth_title.py`):** Projects high-res typography physically inside any Blender camera rig using `eval_rig_camera()` + exact linear Mist Z-depth occlusion + shallow-DOF bokeh blur (`min_z < 1.25m`) as the camera flies past the title.
- **Zero-Hard-Cut Reel Compositing (`scripts/composite_helpers.py`):**
  - `render_fullbleed_to_frame_morph()`: Smoothly shrinks a live full-bleed cinema shot straight into a framed safe-zone aperture (`AP1`) on paper/editorial layouts.
  - `make_paper_aperture_overlay()`: Punches clean alpha aperture + soft tactile contact drop-shadow + `3px` archival border.
  - `extract_contact_strip()` + `probe_reel_mp4()`: Visual inspection strip + `1080×1920 @ 30/1 BT.709` verification.

## Mandatory Quality & Cost Gates
1. **Approve Hero Keyframes Before GPU:** Always visually inspect every hero frame (`Kodak Vision3 500T` warm amber highlights + deep Prussian-slate shadows, zero neon-plastic AI look) before calling `scripts/cinema_worker.py`.
2. **Batch All Shots in One `shots.json`:** Avoid cold-boot tax (`~42s` H100 load) by passing all shots (`vace_depth`, `vace_matchcut`, `i2v`) in one manifest.
3. **Visual Inspection Gate:** After rendering, always extract and inspect a 6–8 frame contact strip (`extract_contact_strip()`) and verify `modal app list` reports `0` active GPU tasks.
4. **Commercial-Clean SPDX Lock:** Only use models registered in `references/license_manifest.json` (`Apache-2.0`, `MIT`, `BSD-3-Clause`). Never add non-permissive community-license weights.

## CLI Quickstart
```bash
# 1. Generate/polish all cinema plates in one warm Modal H100 boot (SHA-256 cached)
python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Add a $0.00 3D depth-occluded optical-bokeh title onto a Blender-rigged plate
python scripts/depth_title.py \
  --plate outputs/hook.mp4 --depth-dir outputs/_rig_hook --rig window_dive \
  --eyebrow "EXHIBIT B · DOSSIER 07" --line1 "The $6.50" --line2 "Illusion" \
  --out-mp4 outputs/hook_3d_title.mp4 --out-strip outputs/hook_3d_strip.png
```

## Bundled Resources
- `scripts/blender_rigs.py` — 4 headless Blender camera rigs + analytical camera evaluator + MiDaS-range temporal depth normalizer.
- `scripts/cinema_worker.py` — Unified Modal H100 worker (`vace_depth`, `vace_matchcut`, `i2v`, `RIFE v4.26`, `RealESRGAN_x2plus`, SHA-256 cache).
- `scripts/depth_title.py` — `$0.00` local 3D depth-occluded + optical-bokeh title fly-through CLI.
- `scripts/composite_helpers.py` — Live full-bleed-to-framed-plate morph, contact shadows, contact-strip extractor, and `ffprobe` verifier.
- `references/shot_recipes.md` — Living catalog of proven Reel hooks, match-cut alignment rules, and film-stock suffixes.
- `references/license_manifest.json` — SPDX commercial-clean audit manifest.
