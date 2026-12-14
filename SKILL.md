---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 True 3D Projected Living Painting companion (v4.0) for SufiSoulLabs/exhibit-b and editorial-dossier-studio Reels. Default look='noir_painted' turns hand-painted matte opaque gouache & dry oil keyframes on rough linen into living 3D shots with real camera parallax and Edward Hopper nocturnal chiaroscuro — never photographic, never glossy CG, never studio animation. Zero new Modal weights (0.00 GB): (1) Blender 4.0.2 Multi-Camera 3D Painting Projection (scripts/blender_projector.py — projects actual painted keyframes onto 3D meshes with float32 EXR occlusion masks so 80-92% of pixels stay literal hand-painted brushwork in true 3D parallax, plus a $0.00-GPU pure-Blender fast path for subtle plates), (2) Wan2.1-VACE Inpaint-Only (mode='vace_3d_project', cs=0.95) & Multi-Keyframe Pixel-Locked Depth (mode='vace_depth', mask=0 at start/end), (3) 12 Composable Blender Noir/Bohemian Worlds x 7 Openers x 522+ Poly Haven CC0 props x 4 chiaroscuro lighting moods x organic painterly geometry breakup x 8 PACE cameras, (4) $0.00 CPU apply_painted_canvas_finish() + matte charcoal-wash transitions + non-bokeh 3D depth titles, and (5) 100% commercial-clean MIT ACE-Step-1.5 audio (CC-BY-NC MMAudio removed)."
---
# `reel-cinema-plates` (`v4.0`) — True 3D Projected Living Paintings for Editorial Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep strictly decoupled from both `exhibit-b` and `editorial-dossier-studio`; sync `SKILL.md`, `scripts/`, and `references/` via `update_skill` whenever evolving the repo).

## Primary Mission (Single Job Only — Host-Agnostic)
Produce scroll-stopping **1080×1920 @ 30fps CFR BT.709** living-painting hero shots (`look="noir_painted"`, **DEFAULT**) across wildly different noir/bohemian worlds that drop cleanly into **either** `SufiSoulLabs/exhibit-b` (`build/reel.mp4`), `SufiSoulLabs/editorial-dossier-studio` (`4_video.mp4`), or any editorial Reel MP4 — **never** modify host repos, and strictly obey **no hands, no cute props**. (Legacy `"look": "cinema_35mm"` remains available via explicit flag.)

### Default Visual Direction (`look="noir_painted"`)
- **The Look:** Painted, NOT photographed. Matte opaque gouache with touches of dry oil on rough woven linen; visible flat hog-bristle texture; severely muted nocturnal palette (quiet Edward Hopper chiaroscuro solitude — **never** *Arcane*/studio-animation, **never** glossy/plastic CG, **never** photographic). Moved by a real 3D camera through real light and depth.
- **Why `v4.0` Eliminates Smooth-CG Drift (`0.00 GB` New Modal Weights):**
  - **Path 1 — True 3D Multi-Camera Painting Projection (`mode: "vace_3d_project"`, `scripts/blender_projector.py`, `~$0.05–$0.07/shot` or `$0.00` GPU pure-Blender):** Projects 2–3 hand-painted keyframes (`f01` wide + `f48` close-up) directly onto the exact Blender 3D meshes via Cycles NDC projection + float32 OpenEXR visibility/occlusion depth checks. **80%–92% of every pixel stays literally the unaltered museum painting moving in real 3D parallax (`mask == 0`)**, while `Wan2.1-VACE-14B` (`cs=0.95`, `MIT NAG=3.5`, `bicubic`) ONLY inpaints the ~8%–20% disoccluded back-faces & optional `living_mask_boxes` (e.g. lantern flame)! For subtle atmospheric parallax (`mean_mask_frac < 0.05`), `pure_blender_out` renders the finished 1080p@30fps living painting locally at **`$0.00` Modal GPU**.
  - **Path 2 — Multi-Keyframe Pixel-Locked Depth Sweeps (`mode: "vace_depth"` + `keyframes`, `~$0.07/shot`):** For massive 180° sweeps or Bullet physics shatters, pins start (`0`), optional mid, and end (`-1`) keyframes with `mask == 0` black while guiding intermediate frames via painterly wobbled Blender depth (`mask == 255`), preventing end-of-clip CG drift.
  - **Path 3 — Single-Painting-to-3D (`mode: "vace_3d_photo"`, `~$0.07/shot`):** Lifts ANY single museum-grade painting of a non-Blender world (stormy ocean, rain city, alpine ridge) into metric 3D parallax via cached `Depth-Anything-V2` + `Wan2.1-VACE`.

## 1. Blender Living-Painting Scene Studio (`scripts/scene_composer.py` — `$0.00` CPU)
Compose ANY 3D world from **`12` architectural worlds** (`chamber`, `corridor`, `colonnade`, `vertical_shaft`, `tabletop_macro`, `open_terrace`, `void_pedestal`, `rain_alley`, `spiral_stairwell`, `attic_skylight`, `night_train_car`, `observatory_dome`) × `7` Start-Covered openers × **`522+` Poly Haven `CC0-1.0` photogrammetry GLTF props** (`scripts/polyhaven_cache.py`) × `5` physics × `8` PACE auto-aiming cameras (incl. `arc_push`) × **`4` dramatic chiaroscuro lighting moods** (`hopper_moonlight_slash`, `noir_venetian_slats`, `candle_chiaroscuro_pool`, `studio_clay`) × `4` kinetic accents (`none`, `swaying_lamp`, `drifting_slats`, `opening_shutter`) + organic `DISPLACE` painterly geometry breakup (`painterly_geometry=True`) + Blender 4.0 anisotropic Kuwahara clay stills (`painterly_clay=True`).

## 2. `$0.00` Local Canvas Finish, Painterly Transitions, Audio & Host-Agnostic Bridge
- **Painted Canvas Finish (`scripts/cinema_optics.py` -> `apply_painted_canvas_finish`):** Bright-outlier despeckling + `O(N)` Kuwahara flat-bristle gouache planes + breathing matte Lambertian (`specular=0.0`) 3D chiaroscuro on exact Blender normals + 3D-surface-locked impasto micro-relief + Prussian-slate blue restraint + deep noir matte tone curve (`<= 0.844`) + aerial depth veil + whispering Belgian-linen tooth.
- **Painterly Transitions & Non-Bokeh 3D Titles (`scripts/composite_helpers.py`, `scripts/depth_title.py`):** `apply_charcoal_wash_transition()` (matte charcoal-ink brush dissolve), `bokeh_radius=0.0` default 3D depth-occluded typography, Frame-0 muted hook overlays, 3D subject break-out, and host-agnostic 1-command `editorial_bridge.py`.
- **100% Commercial-Clean Audio (`scripts/soundstage.py`):** Silent delivery, host narration/music, **`MIT ACE-Step-1.5`** 48kHz stereo film scores (`~$0.01/run` on L40S), or local `CC0` SFX mixed to `-14.0 LUFS / -1.2 dBTP`. Non-commercial `MMAudio` (`CC-BY-NC-4.0`) has been removed completely.

## Mandatory Gates
1. **Approve Lit Clay + Painted Keyframes + Projection Mask Before GPU:** Inspect `clay_f01.png`/`clay_f48.png`, painted keyframes, and `projected_rgb.mp4` + `disocclusion_mask.mp4` (`mean_mask_frac`) before calling `cinema_worker.py`. Strictly **no hands, no cute props**.
2. **Default `role: "framed_plate"`:** Never burn `720p` H100 seconds on small framed inset plates.
3. **Visual & GPU Hygiene Gate:** Visually inspect `extract_contact_strip()` + 1:1 crop still (verify unmistakable matte brushwork, zero smooth CG drift, zero shadow speckles) and verify `modal app list` reports `0` active `reel-cinema-*` tasks.
4. **100% Commercial SPDX Lock:** Every entry in `references/license_manifest.json` MUST have `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Bundled Resources
- `scripts/blender_projector.py` — `$0.00` CPU Blender 4.0.2 Multi-Camera 3D Painting Projector + float32 EXR occlusion mask + `$0.00`-GPU pure-Blender fast path.
- `scripts/scene_composer.py` & `scripts/polyhaven_cache.py` — 12 noir/bohemian architectural worlds × 7 openers × 522+ `CC0` Poly Haven GLTFs × 4 chiaroscuro lighting moods × 4 kinetic accents × 8 PACE cameras + organic geometry breakup & Kuwahara clay.
- `scripts/cinema_worker.py` — Modal H100 worker (`vace_3d_project`, multi-keyframe pixel-locked `vace_depth`, `vace_3d_photo`, `vace_matchcut`, `i2v_a14b`; `look="noir_painted"` default, `look="cinema_35mm"` opt-in).
- `scripts/cinema_optics.py`, `scripts/photo_3d_cam.py`, `scripts/composite_helpers.py`, `scripts/depth_title.py`, `scripts/editorial_bridge.py`, `scripts/video_depth.py`, `scripts/soundstage.py`, `scripts/film_emulsion.py`, `scripts/blender_rigs.py`.
- `references/shot_recipes.md`, `references/license_manifest.json`, `references/luts/*.cube`.


