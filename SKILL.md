---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Living Brushstroke Cinema studio (v5.0) for SufiSoulLabs/exhibit-b and editorial-dossier-studio Reels. Pure look='noir_painted' turns hand-painted matte opaque gouache & dry oil keyframes on rough linen into gallery-grade 3D cinema via Native-30fps Pixel-Space Blend-Back + OKLab boundary color-lock (zero VAE blur/shimmer on 92%+ locked pixels), 3-plane dressed CC0 tableaux + Curved Painted Horizon Vista Domes, Rest-Position living world physics (cloth_breeze, water_ripple, volumetric_shafts), surface-anchored canvas grain + cross-shot OKLab palette lock, sky-aware Apache-2.0 Depth-Anything-3 Mono Large, paint-locked portal match-cuts, and commercial-clean MIT ACE-Step-1.5 score + Apache-2.0 MOSS-SoundEffect-v2.0 48kHz diegetic Foley."
---
# `reel-cinema-plates` (`v5.0`) — Living Brushstroke Cinema for Editorial Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep strictly decoupled from both `exhibit-b` and `editorial-dossier-studio`; sync `SKILL.md`, `scripts/`, and `references/` via `update_skill` whenever evolving the repo).

## Primary Mission (Single Job Only — Host-Agnostic)
Produce scroll-stopping **1080×1920 @ 30fps CFR BT.709** living-painting hero shots, continuous-illusion portal shorts, and framed painted B-roll (`look="noir_painted"`) across wildly different noir/bohemian worlds that drop cleanly into **either** `SufiSoulLabs/exhibit-b` (`build/reel.mp4`), `SufiSoulLabs/editorial-dossier-studio` (`4_video.mp4`), or any editorial Reel MP4 — **never** modify host repos, and strictly obey **no hands, no cute props**.

### Visual Direction (`look="noir_painted"`)
- **The Look:** Painted, NOT photographed. Matte opaque gouache with touches of dry oil on rough woven linen; visible flat hog-bristle texture; severely muted nocturnal palette (quiet Edward Hopper chiaroscuro solitude — **never** studio animation, **never** glossy/plastic CG, **never** photographic). Moved by a real 3D camera through real light and depth.
- **4 High-ROI Painted Cinema Modes:**
  - **`vace_3d_project` (Flagship Hero Living Painting, `scripts/blender_projector.py`, `~$0.08–$0.11/shot` or `$0.00` GPU pure-Blender):**
    1. **Native-30fps Pixel-Space Blend-Back + Local OKLab Seam Lock (`blendback=True` default, `v5.0`):** Renders Blender's 1-sample Emission projection at exact RIFE 30fps sub-frame timestamps (native shot res `720×1280` hero / `480×832` framed -> Lanczos `1080×1920`, `$0.00` CPU) and stitches Modal VACE's OKLab-matched inpainted holes & 3D `living_zones` through a feathered alpha mask — preserving **100% gallery-grade original brushwork with zero Wan VAE blur or RIFE shimmer** across `90–95%` of every pixel!
    2. **3-Plane Dressed Noir Tableaux + Painted Horizon Vista Domes (`show_pedestal=False` + `backdrop_image`):** Real `CC0` Poly Haven photogrammetry furniture backed by an 18m curved `BackdropVista` emission dome (`0%` sky disocclusion mask, real 3D parallax behind piers/windows).
    3. **Living Painted World Physics (`cloth_breeze`, `water_ripple`, `volumetric_shafts`, `sway_pendulum`, `float_drift`, `rigidbody_freeze`):** Rest-Position (`rcp_rest_pos`) projection locks gouache brushwork onto billowing curtains and rippling puddles with zero texture sliding, while 3D `volumetric_shafts` emit depth-occluded light cones that break physically behind chairs and columns.
    4. **Non-Linear Camera Velocity (`camera_ease`) + Analytical Keyframe Planner (`plan_projection_keyframes`) + `1.15×` VFX Overscan + Cascaded Project-Then-Paint + EXR Bleed Guard + 3D `LivingMask`.**
  - **`vace_matchcut` (Paint-Locked Portal Match-Cut Bridges, `reference_images=[img_a, img_b]`):** Fly straight *through* a painted mirror, picture frame, or window from World A into World B with zero cut jump and locked gouache brushwork.
  - **`vace_3d_photo` (Single-Painting-to-3D Impossible Camera, `scripts/photo_3d_cam.py`):** Lifts any single painting into metric 3D parallax via **`Apache-2.0` `Depth-Anything-3 Mono Large` ONNX (baked sky-segmentation head clamping skies to `z_far` with zero sky tearing)** + Pixel-Space Blend-Back + VACE disocclusion inpaint.
  - **`i2v_a14b` (Cheap Framed Painted B-Roll, `~$0.03/shot` at `480p`):** `Wan2.2-I2V-A14B` + `LightX2V` 4-step + `PainterI2V` motion boost + `MIT NAG` for atmospheric painted inset plates without building a Blender set.

## 1. Blender Living-Painting Scene Studio (`scripts/scene_composer.py` — `$0.00` CPU)
Compose ANY 3D world from **`12` architectural worlds** (`chamber`, `corridor`, `colonnade`, `vertical_shaft`, `tabletop_macro`, `open_terrace`, `void_pedestal`, `rain_alley`, `spiral_stairwell`, `attic_skylight`, `night_train_car`, `observatory_dome`) × `7` Start-Covered openers × **`522+` Poly Haven `CC0-1.0` photogrammetry GLTF props** (`scripts/polyhaven_cache.py`, auto `1k->2k->4k` GLTF fallback) + procedural `curtain` / `water_plane` primitives × **`8` physics** (`static`, `rotate`, `rigidbody_freeze`, `orbit_ring`, `sway_pendulum`, `float_drift`, `cloth_breeze`, `water_ripple`) × `8` PACE auto-aiming cameras × `4` `camera_ease` profiles × `4` chiaroscuro lighting moods × `3` kinetic accents × `show_pedestal` toggle × 3D `living_zones` & `volumetric_shafts` + organic painterly geometry breakup + **16-bit linear `Raw` depth & normal passes**.

## 2. Automatic `$0.00` Living Brushstroke Finish, Snapshotted Modal Worker & Soundstage
- **Automatic Painted Canvas Finish (`scripts/cinema_optics.py` -> `apply_painted_canvas_finish`):** Runs automatically on every rendered clip using lossless 16-bit Blender depth, normals, and 3D `shaft_maps` (with `_raw:{key}` local resume cache):
  1. **Cody Gindy Faceted Brushstroke Normals (`facet_normals=True`) + Signed Light-Event Sweeps (`passing_lantern`, `lighthouse_sweep`, `storm_flash`, `venetian_drift`, `hearth_breath`) + 3D Occluded Volumetric Shafts.**
  2. **16-Bit Depth-Silhouette Edge Breakup (`edge_breakup=0.26`) + Tangent-Aligned Impasto Ridges (on-twos `15fps` inside silky `30fps` camera) + 3-Band Depth-Occluded Atmosphere (`dust_motes` / `rain_streaks`).**
  3. **Surface-Anchored Belgian-Linen Canvas Tooth (`surface_locked_linen=True`, zero 2D "shower-door" drag) + Cross-Shot `OKLab` Pigment Board Lock (`palette_ref_image` / `match_shot_palette()`).**
- **CUDA-Safe Snapshotted Modal H100 Class (`CinemaH100Worker`):** Deployed with `@modal.enter(snap=True)` + `@modal.enter(snap=False)`, MIT `RIFEv4.26` 30fps + crisp antialias bicubic `1080×1920`, and `scaledown_window=2` (`$0.00` idle cost).
- **100% Commercial-Clean Cinema Soundstage (`scripts/soundstage.py`):** Combines **`MIT ACE-Step-1.5`** stereo film score + **`Apache-2.0 MOSS-SoundEffect-v2.0`** 48 kHz batched diegetic Foley (`sfx_cues` with exact `start_s`, stereo `pan`, optional `lowpass_hz`, SHA-256 WAV cached on L40S) + two-pass EBU R128 mastering (`-14.0 LUFS / -1.2 dBTP`).

## Mandatory Gates
1. **Approve Lit Clay + Painted Keyframes + Projection Mask Before GPU:** Inspect overscan clay, cascaded keyframes (`plan_projection_keyframes()`), and `vace_rgb`/`vace_mask` (`mean_mask < 0.10` target) before calling `cinema_worker.py`. Strictly **no hands, no cute props**.
2. **Default `role: "framed_plate"`:** Never burn `720p` H100 seconds on small framed inset plates.
3. **Visual & GPU Hygiene Gate:** Visually inspect `extract_contact_strip()` + 1:1 full-res still and verify `modal app list` reports `0` active `reel-cinema-*` tasks.
4. **100% Commercial SPDX Lock:** Every entry in `references/license_manifest.json` MUST have `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Bundled Resources
- `scripts/blender_projector.py` — `$0.00` CPU Blender 4.0.2 Multi-Camera 3D Painting Projector (`blend_vace_over_projection()` Pixel-Space Blend-Back + OKLab boundary lock, native-30fps sub-frame emission pass, Sticky Object-Space & `rcp_rest_pos` deforming projection, `BackdropVista` 0%-mask dome, 3D `LivingMask` & `shaft_*` passes, 16-bit depth/normals, pure-Blender `$0.00`-GPU path).
- `scripts/scene_composer.py` & `scripts/polyhaven_cache.py` — 12 architectural worlds × 7 openers × 522+ `CC0` Poly Haven GLTFs + `curtain`/`water_plane` × 8 physics (`cloth_breeze`, `water_ripple`, `sway_pendulum`, `float_drift`, `rigidbody_freeze`) × 8 PACE cameras × 4 `camera_ease` profiles × `volumetric_shafts` & `living_zones`.
- `scripts/cinema_worker.py` — Deployed CUDA-safe snapshotted Modal H100 `CinemaH100Worker` (`vace_3d_project`, `vace_matchcut`, `vace_3d_photo`, `i2v_a14b`; automatic Pixel-Space Blend-Back + `finish_noir_painted_plate()` + `_raw:{key}` resume).
- `scripts/cinema_optics.py`, `scripts/photo_3d_cam.py`, `scripts/video_depth.py` (`Apache-2.0 DA3MONO-LARGE` + `V2-Small`), `scripts/soundstage.py` (`MIT ACE-Step-1.5` + `Apache-2.0 MOSS-SoundEffect-v2.0`), `scripts/composite_helpers.py`, `scripts/depth_title.py`, `scripts/editorial_bridge.py`.
- `references/shot_recipes.md`, `references/license_manifest.json`.
