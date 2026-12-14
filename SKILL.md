---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Living Brushstroke Cinema companion (v4.2) for SufiSoulLabs/exhibit-b and editorial-dossier-studio Reels. Default look='noir_painted' turns hand-painted matte opaque gouache & dry oil keyframes on rough linen into living 3D shots with Sticky-UV animated openers/debris, Cody Gindy faceted brushstroke normals, signed moving light events, 3-band depth-occluded on-twos atmosphere, and Edward Hopper nocturnal chiaroscuro — never photographic, never glossy CG, never studio animation. Zero new Modal weights (0.00 GB): (1) Blender 4.0.2 Multi-Camera 3D Painting Projection (scripts/blender_projector.py — Sticky Object-Space Projection for moving openers/Bullet shards + 1.15x VFX Overscan + Cascaded Project-Then-Paint + EXR Silhouette Bleed Guard + 3D-tracked LivingMask + optional Shadow-Only Gobo + 16-bit linear depth/normal passes), (2) Deployed CUDA-safe snapshotted Modal H100 CinemaH100Worker running Wan2.1-VACE Inpaint-Only (mode='vace_3d_project', cs=0.95) & Multi-Keyframe Pixel-Locked Depth (mode='vace_depth'), (3) 12 Composable Blender Noir/Bohemian Worlds x 7 Openers x 522+ Poly Haven CC0 props x 4 chiaroscuro lighting moods x 8 PACE cameras, (4) Automatic $0.00 CPU v4.2 apply_painted_canvas_finish() (faceted normals, signed light-event sweeps, 16-bit silhouette edge breakup, 15fps on-twos boil & 3-band dust/rain) + matte charcoal-wash transitions + non-bokeh 3D depth titles, and (5) 100% commercial-clean MIT ACE-Step-1.5 audio."
---
# `reel-cinema-plates` (`v4.2`) — Living Brushstroke Cinema for Editorial Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep strictly decoupled from both `exhibit-b` and `editorial-dossier-studio`; sync `SKILL.md`, `scripts/`, and `references/` via `update_skill` whenever evolving the repo).

## Primary Mission (Single Job Only — Host-Agnostic)
Produce scroll-stopping **1080×1920 @ 30fps CFR BT.709** living-painting hero shots & multi-shot sequences (`look="noir_painted"`, **DEFAULT**) across wildly different noir/bohemian worlds that drop cleanly into **either** `SufiSoulLabs/exhibit-b` (`build/reel.mp4`), `SufiSoulLabs/editorial-dossier-studio` (`4_video.mp4`), or any editorial Reel MP4 — **never** modify host repos, and strictly obey **no hands, no cute props**. (Legacy `"look": "cinema_35mm"` remains available via explicit flag.)

### Default Visual Direction (`look="noir_painted"`)
- **The Look:** Painted, NOT photographed. Matte opaque gouache with touches of dry oil on rough woven linen; visible flat hog-bristle texture; severely muted nocturnal palette (quiet Edward Hopper chiaroscuro solitude — **never** *Arcane*/studio-animation, **never** glossy/plastic CG, **never** photographic). Moved by a real 3D camera through real light and depth.
- **Why `v4.2` Feels Like Living Brushstroke Cinema (`0.00 GB` New Modal Weights):**
  - **Path 1 — True 3D Multi-Camera Painting Projection (`mode: "vace_3d_project"`, `scripts/blender_projector.py`, `~$0.08–$0.11/shot` or `$0.00` GPU pure-Blender):**
    1. **Sticky Object-Space Projection for Moving Openers & Debris (`_is_animated_obj`):** Automatically tracks per-keyframe `matrix_world` on animated meshes (`swinging_doors`, `dilating_iris`, `spinning_gears`, `split_monolith`, `rigidbody_freeze` Bullet shards) so hand-painted gouache brushwork rides locked onto swinging doors, dilating brass iris blades, and drifting mid-air shards with zero sliding.
    2. **`1.15×` VFX Overscan + Cascaded Project-Then-Paint (`render_overscan_clay` + `render_projected_guide`):** Paints Frame 1 at `lens / 1.15` (via non-animated temp camera clone, immune to Blender F-Curves), then projects Frame 1 in 3D onto mid/end frames (`f20`/`f24`/`f48`) before painting them — locking 100% identical palette and brushwork across every angle.
    3. **1-px EXR Silhouette Bleed Guard + 3D-Tracked `LivingMask` + Soft Feathered VACE Masks (`bleed_guard_px=5`, `feather_mask_px=2.5`):** Eliminates prop silhouette ghosting on far walls, locks flames/rain/smoke to depth-occluded 3D `living_zones`, and feathers VACE mask boundaries for seamless blending.
    4. **Pure-Blender `$0.00`-GPU Fast Path:** For subtle atmospheric parallax (`mean_mask_frac < 0.05`), `pure_blender_out` renders the finished `1080p@30fps` living painting locally at `$0.00` Modal GPU.
  - **Path 2 — Multi-Keyframe Pixel-Locked Depth Sweeps (`mode: "vace_depth"` + `keyframes`, `~$0.07/shot`):** For massive 180° sweeps, pins start (`0`), optional mid, and end (`-1`) keyframes (`mask == 0`) while guiding intermediates via painterly wobbled Blender depth.
  - **Path 3 — Single-Painting-to-3D (`mode: "vace_3d_photo"`, `~$0.07/shot`):** Lifts ANY single museum-grade painting of a non-Blender world (stormy ocean, rain city, alpine ridge) into metric 3D parallax via Apache-2.0 `Depth-Anything-V2-Small` ONNX + `Wan2.1-VACE`.

## 1. Blender Living-Painting Scene Studio (`scripts/scene_composer.py` — `$0.00` CPU)
Compose ANY 3D world from **`12` architectural worlds** (`chamber`, `corridor`, `colonnade`, `vertical_shaft`, `tabletop_macro`, `open_terrace`, `void_pedestal`, `rain_alley`, `spiral_stairwell`, `attic_skylight`, `night_train_car`, `observatory_dome`) × `7` Start-Covered openers (now 100% Sticky-UV compatible!) × **`522+` Poly Haven `CC0-1.0` photogrammetry GLTF props** (`scripts/polyhaven_cache.py`) × `5` physics (incl. Bullet `rigidbody_freeze`) × `8` PACE auto-aiming cameras × `4` chiaroscuro lighting moods × `4` kinetic accents × 3D `living_zones` + organic painterly geometry breakup + **16-bit linear `Raw` depth & normal passes**.

## 2. Automatic `$0.00` `v4.2` Living Brushstroke Finish, Snapshotted Modal Worker & Bridge
- **Automatic `v4.2` Painted Canvas Finish (`scripts/cinema_optics.py` -> `apply_painted_canvas_finish`):** Runs automatically on every `look="noir_painted"` clip using lossless 16-bit Blender depth & normals:
  1. **Cody Gindy Faceted Brushstroke Normals (`facet_normals=True`):** Quantizes smooth 16-bit CG normals into flat bristle planes so moving light hits individual paint strokes.
  2. **Signed Light-Event Sweeps (`light_event`: `passing_lantern`, `lighthouse_sweep`, `storm_flash`, `venetian_drift`, `hearth_breath`):** Applies signed `+warm ochre / -cool Prussian` color difference across faceted normals (also eliminates slow Cycles gobo passes on standard shots!).
  3. **16-Bit Depth-Silhouette Edge Breakup (`edge_breakup=0.26`):** Breaks razor-straight 3D mesh edges via subtle `±1.5px` bristle warp + whispering raw-umber dry-brush contact marks (zero cartoon outlines).
  4. **Split Cadence (`step_cadence=2` = `15fps` on-twos boil inside silky `30fps` 3D camera) + 3-Band Depth-Occluded Atmosphere (`dust_motes` / `rain_streaks`):** Near/mid/far painted motes or rain streaks strictly occluded behind foreground 3D geometry.
- **CUDA-Safe Snapshotted Modal H100 Class (`CinemaH100Worker`):** Deployed with `@modal.enter(snap=True)` for CUDA-safe `torch`/`numpy`/`PIL` + `@modal.enter(snap=False)` for `diffusers`/`spandrel` on live H100, and `scaledown_window=2` (`$0.00` idle cost).
- **Painterly Transitions, Non-Bokeh 3D Titles & Audio:** `apply_charcoal_wash_transition()`, `bokeh_radius=0.0` default 3D depth-occluded typography, Frame-0 muted hook overlays, host-agnostic `editorial_bridge.py`, and 100% commercial-clean silent / host / **`MIT ACE-Step-1.5`** audio.

## Mandatory Gates
1. **Approve Lit Clay + Painted Keyframes + Projection Mask Before GPU:** Inspect overscan clay, cascaded keyframes (`f01`, mid, `f48`), and `vace_rgb`/`vace_mask` before calling `cinema_worker.py`. Strictly **no hands, no cute props**.
2. **Default `role: "framed_plate"`:** Never burn `720p` H100 seconds on small framed inset plates.
3. **Visual & GPU Hygiene Gate:** Visually inspect `extract_contact_strip()` + 1:1 full-res still and verify `modal app list` reports `0` active `reel-cinema-*` tasks.
4. **100% Commercial SPDX Lock:** Every entry in `references/license_manifest.json` MUST have `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Bundled Resources
- `scripts/blender_projector.py` — `$0.00` CPU Blender 4.0.2 Multi-Camera 3D Painting Projector (Sticky Object-Space moving-mesh projection, `1.15×` overscan, Cascaded Project-Then-Paint, EXR Silhouette Bleed Guard, 3D `LivingMask`, optional Shadow-Only Gobo, feathered VACE masks, 16-bit depth/normals, `$0.00`-GPU pure-Blender fast path).
- `scripts/scene_composer.py` & `scripts/polyhaven_cache.py` — 12 noir/bohemian architectural worlds × 7 openers × 522+ `CC0` Poly Haven GLTFs × 4 chiaroscuro lighting moods × 4 kinetic accents × `living_zones` × 8 PACE cameras + organic geometry breakup & Kuwahara clay.
- `scripts/cinema_worker.py` — Deployed CUDA-safe snapshotted Modal H100 `CinemaH100Worker` (`vace_3d_project`, multi-keyframe `vace_depth`, `vace_3d_photo`, `vace_matchcut`, `i2v_a14b`; automatic `v4.2` `finish_noir_painted_plate()` on `look="noir_painted"`).
- `scripts/cinema_optics.py`, `scripts/photo_3d_cam.py`, `scripts/composite_helpers.py`, `scripts/depth_title.py`, `scripts/editorial_bridge.py`, `scripts/video_depth.py`, `scripts/soundstage.py`, `scripts/film_emulsion.py`, `scripts/blender_rigs.py`.
- `references/shot_recipes.md`, `references/license_manifest.json`, `references/luts/*.cube`.




