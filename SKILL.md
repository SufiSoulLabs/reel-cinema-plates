---
name: reel-cinema-plates
description: Decoupled, commercial-clean (Apache-2.0/MIT/BSD-3-Clause) 1080x1920 @ 30fps CFR BT.709 35mm cinema plate & impossible-hook companion (v3.0) for editorial-dossier-studio Reels. Defaults to Modal-frugal framed_plate routing (~$0.03/shot via Wan2.2-I2V-A14B 4-step LoRA; ~$0.15 per full 4-plate editorial Reel with hook Foley), headless Blender camera rigs & first+last frame match-cut bridges (Wan2.1-VACE-14B 6-step), MIT RIFE v4.26 + BSD RealESRGAN_x2plus 1080p polish, MIT MMAudio frame-synced opening-hook Foley (~$0.01/run) + local J-cut/L-cut mixer, $0.00 local Kodak 5219/5207 -> 2383 35mm optics (red halation, midtone silver grain, Panavision gate weave, subtle corner CA), $0.00 local CPU 3D depth-occluded titles (Blender Mist Z or Apache-2.0 Depth-Anything-V2-Small ONNX), and full-bleed-to-paper-card morphs.
---
# `reel-cinema-plates` (`v3.0`) — 35mm Cinema Companion for `editorial-dossier-studio` Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep strictly decoupled from `editorial-dossier-studio`; sync `SKILL.md`, `scripts/`, and `references/` via `update_skill` whenever evolving the repo).

## Primary Mission (Single Job Only)
Produce scroll-stopping **1080×1920 @ 30fps CFR BT.709** 35mm cinema hooks and living inset plates that drop cleanly into `editorial-dossier-studio` (or any editorial Reel pipeline) — **never** build standalone silent short films or merge cinema code into `editorial-dossier-studio`.

## 1. Editorial Plate Engines (`scripts/cinema_worker.py` — 1 Warm Modal H100 Boot)
All weights cache on Modal Volume `blender-vace-model-cache` (CPU pre-warmer `warm_model_cache_cpu` avoids GPU download burn; SHA-256 cached in `<out_dir>/cinema_manifest.json` -> `$0.00` on re-runs):
1. **Default `"role": "framed_plate"` (`~$0.03/shot` — ~60% GPU savings):** Omitting `role` defaults to `framed_plate` (`480×832` -> upscaled inside container to `1080×1920 @ 30fps` via `MIT RIFE v4.26` + `BSD RealESRGAN_x2plus`). Use for all living 35mm plates framed inside Swiss-editorial paper apertures.
2. **Explicit `"role": "hero_full"` (`~$0.10/shot`):** Reserve **strictly** for full-bleed 2–3s opening hooks when using `mode: "i2v_a14b"` (`Wan2.2-I2V-A14B` 27B MoE + `LightX2V` 4-step high/low LoRAs, `Apache-2.0`).
3. **`mode: "vace_depth"` (`~$0.05/shot`):** Headless Blender 4.0.2 impossible camera hook (`window_dive | bullet_orbit_180 | subtle_dolly_push | gods_eye_pullback`) + `$0.00` CPU Mist Z depth + Dual Refs -> `Wan2.1-VACE-14B` + `LightX2V` 6-step (`Apache-2.0`).
4. **`mode: "vace_matchcut"` (`~$0.07/shot`):** Locks Frame 0 (Hook exit) & Frame N-1 (Beat 1 start) via `Wan2.1-VACE-14B` 6-step (33f -> 41f S-curve eased `1.35s` swoop). **1-to-1 Spatial Alignment Rule:** Extract `frame_start` where left/center/right landmarks match `frame_end`.

**Typical 4-Plate Editorial Reel Budget:** `1` impossible hook (`~$0.05`) + `3` framed living plates (`3 × ~$0.03`) + `MMAudio` hook Foley (`~$0.01`) = **`~$0.15` total Modal GPU** (~200 Reels per `$30/mo` free credits).

## 2. Hook Foley & Audio (`scripts/soundstage.py` — `MMAudio` ON for Hooks)
- **Default = Frame-Synced Hook Foley (`MMAudio`, `~$0.01/run` on L40S):** Run `hkchengrex/MMAudio` (`large_44k_v2`, `MIT`, Volume `reel-cinema-audio-cache`) on the opening cinema hook (and any key physical-action beat) to generate frame-locked rain, glass whooshes, coffee pours, or tactile ambience right underneath narration.
- **No AI Music Scores by Default:** `editorial-dossier-studio` owns narrator voiceover and the editorial music bed — skip `ACE-Step-1.5` unless explicitly requested.
- **Local J-Cut / L-Cut Mixer (`$0.00` CPU):** `mix_cinema_soundtrack()` blends hook Foley with `lead_s` / `tail_s` overlaps and `-14.0 LUFS / -1.2 dBTP` loudnorm.

## 3. `$0.00` Local Editorial Finishing & Handoff
- **Editorial Aperture & Morph (`scripts/composite_helpers.py`):**
  - `render_fullbleed_to_frame_morph()` smoothly shrinks the full-bleed opening cinema hook right into the editorial Swiss-paper card box (`hold_full_frames` -> `morph_frames`).
  - `make_paper_aperture_overlay()` punches a clean soft-shadow paper cutout around framed cinema plates.
  - `extract_contact_strip()` & `probe_reel_mp4()` enforce `1080×1920 @ 30/1 CFR BT.709`.
- **Universal 3D Depth-Occluded Hook Titles (`scripts/depth_title.py` + `scripts/video_depth.py`):**
  - `--mode blender_rig`: Exact Blender camera matrix + Mist Z-depth + shallow-DOF optical bokeh fly-through.
  - `--mode video_depth`: `Apache-2.0` `Depth-Anything-V2-Small` INT8 ONNX on local CPU with zero-phase smoothing to tuck a hook headline behind foreground subjects on *any* shot (`$0.00` GPU).
- **Physical 35mm Emulsion (`scripts/film_emulsion.py`):** Digitized MIT Kodak `5219/5207 -> 2383` spectral `.cube` LUTs + red halation + midtone silver grain + Panavision gate weave + subtle corner CA to erase the AI look on cinema plates before handoff.

## Mandatory Gates
1. **Approve Hero Keyframes Before GPU:** Inspect every hero frame for cohesive Kodak film stock and zero AI-plastic colors before running `cinema_worker.py`.
2. **Never Burn 720p on Framed Plates:** Keep default `role: "framed_plate"` for all inset editorial plates; use `role: "hero_full"` only on full-bleed opening hooks.
3. **Hook Foley via `MMAudio`, Narration via `editorial-dossier-studio`:** Use `reel-cinema-audio-cache` (`MMAudio`) for physical cinema hook Foley (`~$0.01`); keep `ACE-Step-1.5` opt-in only.
4. **Visual & GPU Hygiene Gate:** Always visually inspect `extract_contact_strip()` and verify `modal app list` reports `0` active `reel-cinema-*` tasks.
5. **Strict SPDX Commercial Lock:** Only use models in `references/license_manifest.json` (`Apache-2.0`, `MIT`, `BSD-3-Clause`).

## Bundled Resources
- `scripts/cinema_worker.py` — Unified Modal H100 plate worker (`framed_plate` default, `i2v_a14b`, `vace_depth`, `vace_matchcut`, RIFE + RealESRGAN).
- `scripts/composite_helpers.py` — Full-bleed-to-framed-card morphs, paper aperture overlays, contact strips, `ffprobe` verifier.
- `scripts/film_emulsion.py` — `$0.00` local Kodak 5219/5207 -> 2383 LUT + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.
- `scripts/video_depth.py` & `scripts/depth_title.py` — `$0.00` local CPU 3D depth-occluded hook titles (`blender_rig` & universal `video_depth`).
- `scripts/blender_rigs.py` — 4 headless Blender camera rigs + camera pose evaluator + MiDaS depth normalizer.
- `scripts/soundstage.py` — Opt-in Modal L40S hook Foley (`MMAudio`) + local J-cut/L-cut `-14.0 LUFS` mixer.
- `references/luts/*.cube`, `references/shot_recipes.md`, `references/license_manifest.json`.
