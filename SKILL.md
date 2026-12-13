---
name: reel-cinema-plates
description: Standalone, commercial-clean (Apache-2.0/MIT/BSD-3-Clause) 1080x1920 @ 30fps CFR BT.709 35mm cinema studio (v3.0) for Instagram Reels, YouTube Shorts, TikTok, and standalone short films. Combines Wan2.2-I2V-A14B (27B MoE + LightX2V 4-step LoRA, ~$0.03 framed / ~$0.10 hero), impossible Blender camera rigs & first+last frame match-cut bridges (Wan2.1-VACE-14B + LightX2V 6-step), MIT RIFE v4.26 30fps + BSD RealESRGAN_x2plus 1080p polish, MIT MMAudio frame-locked Foley + MIT ACE-Step 1.5 scores with J-cut/L-cut overlaps, digitized MIT Kodak 5219/5207 -> 2383 spectral print emulsion + red halation + midtone silver grain + Panavision gate weave + subtle corner CA, and $0.00 local CPU 3D depth-occluded titles on ANY video (Blender Mist Z or Apache-2.0 Depth-Anything-V2-Small ONNX).
---
# `reel-cinema-plates` (`v3.0`) — Standalone 35mm Cinema Studio for Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep `SKILL.md`, `scripts/`, and `references/` in sync via `update_skill` whenever you evolve the repo).

## What This Skill Produces
Complete standalone **1080×1920 @ 30fps CFR BT.709** 35mm short films (with J-cut/L-cut diegetic Foley, original 48 kHz film score, universal 3D depth-occluded titles, and physical Kodak 2383 optics) OR drop-in cinema MP4 plates for any Reel pipeline (`editorial-dossier-studio`, `social-media-video-agent`, etc.).

## 1. Video Engines (`scripts/cinema_worker.py` — 1 Warm Modal H100 Boot)
All weights cache once on persistent Modal Volume `blender-vace-model-cache` (`$0.001192/s` H100 SXM5 on `$30/mo` free credits; CPU pre-warmer `warm_model_cache_cpu` avoids burning GPU on downloads; SHA-256 cached in `<out_dir>/cinema_manifest.json` -> `$0.00` on re-runs):
1. **`mode: "i2v_a14b"` (Flagship I2V, `~$0.03` framed / `~$0.10` hero 720p):** `Wan-AI/Wan2.2-I2V-A14B-Diffusers` (27B MoE, 14B active) + `lightx2v/Wan2.2-Distill-Loras` 4-step high-noise & low-noise LoRAs (`Apache-2.0`, `guidance_scale=1.0`, `num_inference_steps=4`, optional `last_image`).
2. **Smart Cost Routing (`"role": "framed_plate" | "hero_full"`):** Set `"role": "framed_plate"` for plates living inside an editorial paper aperture/card -> renders at `480×832` (~60% lower Modal GPU cost, upscaled cleanly to `1080×1920` via RealESRGAN_x2plus). Reserve `"role": "hero_full"` (`720×1280` native) for full-bleed theatrical hooks and standalone cinema shots.
3. **`mode: "vace_depth"` (`~$0.05/shot` at 480p; `~$0.16` `native_720p`):** Headless Blender 4.0.2 rig (`scripts/blender_rigs.py`: `window_dive | bullet_orbit_180 | subtle_dolly_push | gods_eye_pullback`) + MiDaS-range depth pass (`$0.00` CPU) + Dual Refs -> `Wan2.1-VACE-14B` + `LightX2V` 6-step (`Apache-2.0`).
4. **`mode: "vace_matchcut"` (`~$0.07/shot`):** Locks Frame 0 (Shot A exit) & Frame N-1 (Shot B start) via `Wan2.1-VACE-14B` + `LightX2V` 6-step (33f -> 41f S-curve eased `1.35s` swoop). **Mandatory 1-to-1 Spatial Alignment Rule:** Extract `frame_start` at the exact frame where left/center/right landmarks match `frame_end`.
5. **`mode: "i2v"` (`~$0.07/shot`):** Lightweight `Wan2.2-TI2V-5B` 20-step native `704×1280 @ 24fps` fallback.
6. **Automatic In-Container Polish:** `MIT RIFE v4.26` `30fps` + `BSD-3-Clause RealESRGAN_x2plus` `1080×1920` BT.709 encode.

## 2. Cinema Soundstage (`scripts/soundstage.py` — 100% `MIT`, `<$0.05/film` on L40S)
- **Frame-Locked Diegetic Foley:** `hkchengrex/MMAudio` (`large_44k_v2`, `MIT`, Volume `reel-cinema-audio-cache`) watches each silent shot frame-by-frame and synthesizes synchronized 44.1 kHz Foley (`~3s/clip`).
- **Original 48 kHz Film Score:** `ACE-Music/ACE-Step-1.5` (`MIT`, Volume `ACE-Step-v15-model-cache`) generates studio instrumental cinema scores in `<2s`.
- **Movie J-Cut & L-Cut Broadcast Mix (`$0.00` local):** Supports per-shot `lead_s` (J-cut: next scene's rain/pour enters 0.4–0.7s *before* the picture cuts) and `tail_s` (L-cut: previous ambience lingers into the next shot) + warm analog low-shelf glue + two-pass loudnorm to `-14.0 LUFS / -1.2 dBTP`.

## 3. `$0.00` Local Physical Finishing & Craft
- **Physical 35mm Film Emulsion (`scripts/film_emulsion.py`):** Genuine digitized **Kodak Vision3 500T 5219 -> Kodak 2383** (`kodak_500t_2383`) and **Kodak 250D 5207 -> 2383** (`kodak_250d_2383`) spectral `.cube` LUTs (MIT `JanLohse/spectral_film_lut`) + dual-radius red-layer base-reflection halation + **luminance-modulated midtone/shadow silver-halide grain** + **sub-pixel Panavision 35mm gate weave** + **subtle corner chromatic aberration** + lens vignette.
- **Universal 3D Depth-Occluded Titles (`scripts/depth_title.py` + `scripts/video_depth.py`):**
  - `--mode blender_rig`: Projects 3D typography inside any Blender camera rig using `eval_rig_camera()` + Mist Z-depth + optical shallow-DOF bokeh.
  - `--mode video_depth`: Runs `Apache-2.0` `onnx-community/depth-anything-v2-small` (`onnx/model_int8.onnx`) on local CPU with zero-phase temporal smoothing to tuck depth-occluded typography behind foreground subjects (window frames, umbrellas, pouring kettles, actors) on **any** video clip at `$0.00` GPU.
- **Compositing & QA (`scripts/composite_helpers.py`):** `render_fullbleed_to_frame_morph()`, `make_paper_aperture_overlay()`, `extract_contact_strip()`, and `probe_reel_mp4()`.

## Mandatory Quality & Commercial Gates
1. **Approve Hero Keyframes Before GPU:** Visually verify film-stock coherence (`Kodak Vision3 500T`, zero neon-plastic AI look) before calling `cinema_worker.py`.
2. **Use `role: "framed_plate"` for Editorial Inset Shots:** Never burn `720p` H100 seconds on plates that only appear inside a framed paper window.
3. **Batch All Shots & Run Soundstage in Parallel:** One warm H100 boot for video; parallel `spawn` for `MMAudio` + `ACE-Step-1.5` on `L40S`.
4. **Visual & GPU Hygiene Gate:** Always inspect an extracted contact strip (`extract_contact_strip()`) and verify `modal app list` reports `0` active GPU tasks.
5. **Strict SPDX Commercial Lock:** Only use models listed in `references/license_manifest.json` (`Apache-2.0`, `MIT`, `BSD-3-Clause`).

## Bundled Resources
- `scripts/cinema_worker.py` — Unified Modal H100 video worker (`i2v_a14b`, `vace_depth`, `vace_matchcut`, `i2v`, smart `framed_plate`/`hero_full` cost routing, RIFE + RealESRGAN).
- `scripts/soundstage.py` — Modal L40S `MMAudio` Foley + `ACE-Step-1.5` original score + local J-cut/L-cut `-14.0 LUFS` mixer.
- `scripts/film_emulsion.py` — `$0.00` local Kodak 5219/5207 -> 2383 spectral LUT + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.
- `scripts/video_depth.py` — `$0.00` local CPU temporally stabilized `Depth-Anything-V2-Small` INT8 ONNX depth extractor.
- `scripts/depth_title.py` — `$0.00` local 3D depth-occluded title renderer (`blender_rig` & universal `video_depth` modes).
- `scripts/blender_rigs.py` — 4 headless Blender camera rigs + analytical camera pose evaluator + MiDaS depth normalizer.
- `scripts/composite_helpers.py` — Live morphs, contact shadows, contact strips, and `ffprobe` verifier.
- `references/luts/kodak_5219_to_2383.cube` & `references/luts/kodak_5207_to_2383.cube` — Digitized MIT spectral print LUTs.
- `references/shot_recipes.md` & `references/license_manifest.json` — Living shot recipes and 11-model SPDX commercial-clean manifest.
