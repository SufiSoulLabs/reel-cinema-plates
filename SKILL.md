---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Living Brushstroke Cinema studio (v4.4) for SufiSoulLabs/exhibit-b and editorial-dossier-studio Reels. Pure look='noir_painted' turns hand-painted matte opaque gouache & dry oil keyframes on rough linen into continuous-illusion 3D cinema with 3-plane dressed CC0 tableaux (show_pedestal=False), Curved Painted Horizon Vista Domes (backdrop_image, 0% sky mask), non-linear cinema camera velocity (camera_ease: breach_settle/slow_surge/pendulum_breath), Sticky-UV kinetic props (sway_pendulum/float_drift), analytical keyframe planning (plan_projection_keyframes), paint-locked portal match-cuts (vace_matchcut), Cody Gindy faceted normals, signed light-event sweeps, and 15fps on-twos depth-occluded atmosphere — never photographic, never glossy CG, never studio animation. Streamlined 4-mode Modal H100 worker (vace_3d_project, vace_matchcut, vace_3d_photo, i2v_a14b) and MIT ACE-Step-1.5 audio."
---
# `reel-cinema-plates` (`v4.4`) — Living Brushstroke Cinema for Editorial Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep strictly decoupled from both `exhibit-b` and `editorial-dossier-studio`; sync `SKILL.md`, `scripts/`, and `references/` via `update_skill` whenever evolving the repo).

## Primary Mission (Single Job Only — Host-Agnostic)
Produce scroll-stopping **1080×1920 @ 30fps CFR BT.709** living-painting hero shots, continuous-illusion portal shorts, and framed painted B-roll (`look="noir_painted"`) across wildly different noir/bohemian worlds that drop cleanly into **either** `SufiSoulLabs/exhibit-b` (`build/reel.mp4`), `SufiSoulLabs/editorial-dossier-studio` (`4_video.mp4`), or any editorial Reel MP4 — **never** modify host repos, and strictly obey **no hands, no cute props**.

### Visual Direction (`look="noir_painted"`)
- **The Look:** Painted, NOT photographed. Matte opaque gouache with touches of dry oil on rough woven linen; visible flat hog-bristle texture; severely muted nocturnal palette (quiet Edward Hopper chiaroscuro solitude — **never** studio animation, **never** glossy/plastic CG, **never** photographic). Moved by a real 3D camera through real light and depth.
- **4 High-ROI Painted Cinema Modes:**
  - **`vace_3d_project` (Flagship Hero Living Painting, `scripts/blender_projector.py`, `~$0.08–$0.11/shot` or `$0.00` GPU pure-Blender):**
    1. **3-Plane Dressed Noir Tableaux + Painted Horizon Vista Domes (`show_pedestal=False` + `backdrop_image`):** Real `CC0` Poly Haven photogrammetry furniture (`Chandelier_01`, `street_lamp_01`, `wooden_table_02`, `round_wooden_table_01`, `ornate_mirror_01`, `brass_candleholders`, `book_encyclopedia_set_01`, `GreenChair_01`, `wooden_bookshelf_worn`, `vintage_grandfather_clock_01`, `Lantern_01`, `vintage_suitcase`, `wine_barrel_01`), backed by an 18m curved `BackdropVista` emission dome (`0%` sky disocclusion mask, real 3D parallax behind piers/windows).
    2. **Non-Linear Camera Velocity (`camera_ease`) + Analytical Keyframe Planner (`plan_projection_keyframes`):** `breach_settle`, `slow_surge`, and `pendulum_breath` replace robotic constant-speed splines, while `plan_projection_keyframes()` picks minimal 1-based keyframes (`<1ms` CPU) so even wide sweeps stay `>92%` pixel-locked.
    3. **Sticky Object-Space Projection for Openers & Living World Props (`sway_pendulum`, `float_drift`, `rigidbody_freeze`):** Locks hand-painted gouache brushwork onto swinging doors, dilating brass irises, swaying chandeliers, drifting props, and Bullet-time shards with zero texture sliding.
    4. **`1.15×` VFX Overscan + Cascaded Project-Then-Paint + EXR Bleed Guard + 3D `LivingMask` + Pure-Blender `$0.00`-GPU Path:** Paints Frame 1 at `lens / 1.15`, projects it onto planned mid/end frames before painting them, masks silhouette bleed cleanly, and locks flames/rain/smoke to depth-occluded `living_zones`.
  - **`vace_matchcut` (Paint-Locked Portal Match-Cut Bridges, `reference_images=[img_a, img_b]`):** Fly straight *through* a painted mirror, picture frame, or window from World A into World B with zero cut jump and locked gouache brushwork.
  - **`vace_3d_photo` (Single-Painting-to-3D Impossible Camera, `scripts/photo_3d_cam.py`):** Lift any single painting (ocean storm, rainy boulevard, alpine ridge) into metric 3D parallax via Apache-2.0 `Depth-Anything-V2-Small` ONNX + VACE disocclusion inpaint.
  - **`i2v_a14b` (Cheap Framed Painted B-Roll, `~$0.03/shot` at `480p`):** `Wan2.2-I2V-A14B` + `LightX2V` 4-step + `PainterI2V` motion boost + `MIT NAG` for atmospheric painted inset plates without building a Blender set.

## 1. Blender Living-Painting Scene Studio (`scripts/scene_composer.py` — `$0.00` CPU)
Compose ANY 3D world from **`12` architectural worlds** (`chamber`, `corridor`, `colonnade`, `vertical_shaft`, `tabletop_macro`, `open_terrace`, `void_pedestal`, `rain_alley`, `spiral_stairwell`, `attic_skylight`, `night_train_car`, `observatory_dome`) × `7` Start-Covered openers × **`522+` Poly Haven `CC0-1.0` photogrammetry GLTF props** (`scripts/polyhaven_cache.py`, auto `1k->2k->4k` GLTF fallback) × `6` physics (`static`, `rotate`, `rigidbody_freeze`, `orbit_ring`, `sway_pendulum`, `float_drift`) × `8` PACE auto-aiming cameras × `4` `camera_ease` profiles × `4` chiaroscuro lighting moods × `3` kinetic accents × `show_pedestal` toggle × 3D `living_zones` + organic painterly geometry breakup + **16-bit linear `Raw` depth & normal passes**.

## 2. Automatic `$0.00` Living Brushstroke Finish, Snapshotted Modal Worker & Bridge
- **Automatic Painted Canvas Finish (`scripts/cinema_optics.py` -> `apply_painted_canvas_finish`):** Runs automatically on every rendered clip using lossless 16-bit Blender depth & normals (with 50× faster vectorized despeckle & `_raw:{key}` local resume cache):
  1. **Cody Gindy Faceted Brushstroke Normals (`facet_normals=True`):** Quantizes smooth 16-bit CG normals into flat bristle planes so moving light hits individual paint strokes.
  2. **Signed Light-Event Sweeps (`light_event`: `passing_lantern`, `lighthouse_sweep`, `storm_flash`, `venetian_drift`, `hearth_breath`):** Signed `+warm ochre / -cool Prussian` color difference across faceted normals.
  3. **16-Bit Depth-Silhouette Edge Breakup (`edge_breakup=0.26`):** Breaks hard 3D mesh edges via subtle `±1.5px` bristle warp + whispering raw-umber dry-brush contact marks (zero cartoon outlines).
  4. **Split Cadence (`step_cadence=2` = `15fps` on-twos boil inside silky `30fps` 3D camera) + 3-Band Depth-Occluded Atmosphere (`dust_motes` / `rain_streaks`):** Near/mid/far painted motes or rain streaks strictly occluded behind foreground 3D geometry.
- **CUDA-Safe Snapshotted Modal H100 Class (`CinemaH100Worker`):** Deployed with `@modal.enter(snap=True)` + `@modal.enter(snap=False)`, MIT `RIFEv4.26` 30fps + crisp antialias bicubic `1080×1920`, and `scaledown_window=2` (`$0.00` idle cost).
- **Painterly Transitions, Non-Bokeh 3D Titles & Audio:** `apply_charcoal_wash_transition()`, universal `render_video_depth_title()` (`bokeh_radius=0.0` default), host-agnostic `editorial_bridge.py`, and 100% commercial-clean silent / host / **`MIT ACE-Step-1.5`** audio (`loudnorm_two_pass`, `-14.0 LUFS`).

## Mandatory Gates
1. **Approve Lit Clay + Painted Keyframes + Projection Mask Before GPU:** Inspect overscan clay, cascaded keyframes (`plan_projection_keyframes()`), and `vace_rgb`/`vace_mask` (`mean_mask < 0.10` target) before calling `cinema_worker.py`. Strictly **no hands, no cute props**.
2. **Default `role: "framed_plate"`:** Never burn `720p` H100 seconds on small framed inset plates.
3. **Visual & GPU Hygiene Gate:** Visually inspect `extract_contact_strip()` + 1:1 full-res still and verify `modal app list` reports `0` active `reel-cinema-*` tasks.
4. **100% Commercial SPDX Lock:** Every entry in `references/license_manifest.json` MUST have `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Bundled Resources
- `scripts/blender_projector.py` — `$0.00` CPU Blender 4.0.2 Multi-Camera 3D Painting Projector (Sticky Object-Space moving-mesh projection, `BackdropVista` 0%-mask horizon dome, `plan_projection_keyframes()`, `1.15×` overscan, Cascaded Project-Then-Paint, EXR Silhouette Bleed Guard, 3D `LivingMask`, feathered VACE masks, 16-bit depth/normals, `$0.00`-GPU pure-Blender fast path).
- `scripts/scene_composer.py` & `scripts/polyhaven_cache.py` — 12 noir/bohemian architectural worlds × 7 openers × 522+ `CC0` Poly Haven GLTFs × 6 physics (`sway_pendulum`, `float_drift`, `rigidbody_freeze`) × 8 PACE cameras × 4 `camera_ease` profiles × `show_pedestal` toggle × 4 chiaroscuro moods × `living_zones`.
- `scripts/cinema_worker.py` — Deployed CUDA-safe snapshotted Modal H100 `CinemaH100Worker` (`vace_3d_project`, `vace_matchcut`, `vace_3d_photo`, `i2v_a14b`; MIT `RIFEv4.26` + antialias bicubic 1080p; automatic `finish_noir_painted_plate()` + `_raw:{key}` resume).
- `scripts/cinema_optics.py`, `scripts/photo_3d_cam.py`, `scripts/composite_helpers.py`, `scripts/depth_title.py`, `scripts/editorial_bridge.py`, `scripts/video_depth.py`, `scripts/soundstage.py`.
- `references/shot_recipes.md`, `references/license_manifest.json`.
