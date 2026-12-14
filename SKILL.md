---
name: reel-cinema-plates
description: Host-agnostic, commercial-clean (Apache-2.0/MIT/BSD-3-Clause) 1080x1920 @ 30fps CFR BT.709 35mm cinema plate, impossible-hook & hook-Foley companion (v3.3) for SufiSoulLabs/exhibit-b and editorial-dossier-studio Reels. Defaults to Modal-frugal direct-VRAM H100 framed_plate routing (~$0.03/shot via Wan2.2-I2V-A14B 4-step LoRA + Apache-2.0 HPS2.1/MPS Reward LoRAs + PainterI2V motion boost; ~$0.16 per 4-plate Reel with MMAudio hook Foley), 10 headless Blender camera rigs with sculpted back-wall architecture (vault_breach, probe_slalom, vertigo_dolly_zoom, cinebot_plunge + 6 editorial rigs; animated lens + ReShot clip-global depth) & match-cut bridges (Wan2.1-VACE-14B, conditioning_scale=0.85), MIT NAG cross-attention negative guidance, BiRefNet pure-white subject ref isolation, MIT RIFE v4.26 + Apache-2.0 FlashVSR+ 1-step RY-DMD diffusion VSR (hero default) / BSD RealESRGAN_x2plus (framed fast path), $0.00 local CPU Z-depth f/1.8 rack-focus bokeh + volumetric god-rays + anamorphic lamp streaks (cinema_optics.py), 3D subject break-out, ambient light spill, cue-synced speed ramps, Kodak 5219/5207 -> 2383 35mm optics, 3D depth-occluded hook titles, and 1-command host-agnostic editorial_bridge.py.
---
# `reel-cinema-plates` (`v3.3`) — Host-Agnostic 35mm Cinema Companion for Editorial Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep strictly decoupled from both `exhibit-b` and `editorial-dossier-studio`; sync `SKILL.md`, `scripts/`, and `references/` via `update_skill` whenever evolving the repo).

## Primary Mission (Single Job Only — Host-Agnostic)
Produce scroll-stopping **1080×1920 @ 30fps CFR BT.709** 35mm cinema hooks, living breakout plates, and frame-synced `MMAudio` hook Foley that drop cleanly into **either** `SufiSoulLabs/exhibit-b` (`build/reel.mp4`), `SufiSoulLabs/editorial-dossier-studio` (`4_video.mp4`), or any editorial Reel MP4 — **never** modify host repos.

## 1. Editorial Plate Engines (`scripts/cinema_worker.py` — Direct-VRAM H100 + `FlashVSR+` + Reward LoRAs + `MIT NAG`)
All weights cache on Modal Volume `blender-vace-model-cache` (CPU pre-warmer `warm_model_cache_cpu` + `enable_memory_snapshot=True`; SHA-256 cached in `<out_dir>/cinema_manifest.json` -> `$0.00` on re-runs):
1. **Default `"role": "framed_plate"` (`~$0.03/shot` — Direct-VRAM H100 Fast Path):** Omitting `role` renders `480×832` directly in 80 GB H100 VRAM with `Apache-2.0` **Alibaba PAI `HPS2.1`/`MPS` Reward LoRAs** (`reward_lora_weight=0.35`, `$0.00` extra runtime) + **`PainterI2V` latent motion-amplitude boost** (`motion_amplitude=1.15`, kills 4-step slow-motion damping) -> `MIT RIFE v4.26` + `BSD RealESRGAN_x2plus` (`upscaler="esrgan"`).
2. **Explicit `"role": "hero_full"` (`~$0.10/shot`):** Full-bleed 2–3s opening hooks (`720×1280` `i2v_a14b`, `steps=6`, `high=1.35 / low=1.0` LoRA balance, `upscaler="flashvsr_plus"`).
3. **`Apache-2.0 FlashVSR+` Turbo `RY-DMD` 1-Step Diffusion VSR (`~$0.007/shot` — Hero & VACE Default):** Replaces waxy 2021 single-frame `RealESRGAN` on `vace_depth`, `vace_matchcut`, and `hero_full` with temporally coherent 1-step reward-aligned diffusion video super-resolution (`1152×2048 -> 1080×1920` exact 9:16 supersample + wavelet color correction, graceful `RealESRGAN` fallback).
4. **`MIT NAG` Cross-Attention Negative Guidance (`nag_scale=4.0` default):** Restores real anti-slop negative prompting on CFG-free 4–6 step LightX2V runs (`vace_depth`, `vace_matchcut`, `i2v_a14b`) inside `attn2` with zero extra DiT forward passes (`ChenDarYen/Normalized-Attention-Guidance`, `MIT`).
5. **`mode: "vace_depth"` (`~$0.06/shot` w/ `FlashVSR+`, `conditioning_scale=0.85` default):** 10 headless Blender 4.0.2 rigs — 4 Start-Covered impossible hero rigs (`vault_breach | probe_slalom | vertigo_dolly_zoom | cinebot_plunge` with sculpted back-wall arched windows & library bookcases, animated `lens_end`, & analytical `eval_rig_focus_distance`) + 6 editorial rigs (`window_dive | bullet_orbit_180 | subtle_dolly_push | gods_eye_pullback | desk_macro_push | archival_flyover`) -> clip-global ReShot depth (`$0.00` CPU) + optional `isolate_ref_bg: true` (`MIT BiRefNet-lite-512` pure `#FFFFFF` white-bg ref) -> `Wan2.1-VACE-14B` + `LightX2V` 6-step (`Apache-2.0`).
6. **`mode: "vace_matchcut"` (`~$0.07/shot`):** First+Last frame locked swoop (`Wan2.1-VACE-14B` 6-step, 33f -> 41f eased). Follow the **1-to-1 Spatial Alignment Rule**.

**Typical 4-Plate Editorial Reel Budget:** `1` impossible hook w/ `FlashVSR+` (`~$0.06`) + `3` framed living plates (`3 × ~$0.03`) + `MMAudio` hook Foley (`~$0.01`) = **`~$0.16` total Modal GPU**.

## 2. Hook Foley & Narration Ducking (`scripts/soundstage.py` + `scripts/editorial_bridge.py`)
- **Frame-Synced Hook Foley ON by Default (`MMAudio`, `~$0.01/run` on L40S):** Uses `reel-cinema-audio-cache` (`MIT`, `enable_memory_snapshot=True`) for physical sound effects under opening cinema hooks & tactile beats.
- **Narration-Aware Sidechain Ducking (`$0.00` CPU):** `editorial_bridge.py` applies J-cut pre-roll + FFmpeg `sidechaincompress` so hook Foley hits full punch before narration starts, ducks smoothly under host audio, and loudnorms to `-14.0 LUFS / -1.2 dBTP`.
- **`ACE-Step-1.5` scores stay opt-in only** (host studios own voiceover and music beds).

## 3. `$0.00` Local Z-Depth Cinema Optics, Tactile Fusion & 1-Command Bridge
- **True Z-Depth Cinema Optics (`scripts/cinema_optics.py` — `$0.00` CPU):** Uses exact Blender Mist meter Z-maps (`load_rig_depth_meters`) or `Depth-Anything-V2` + `eval_rig_focus_distance` to apply physical thin-lens `f/1.8` shallow-DOF rack-focus bokeh (normalized background mask prevents subject bleed; near-camera vault doors blur naturally), depth-occluded diagonal warm tungsten god-rays + drifting golden dust motes, and subtle Panavision horizontal anamorphic highlight streaks strictly on clipped practical lamps (`luma > 0.90`).
- **Host-Agnostic 1-Command Bridge (`scripts/editorial_bridge.py`):** Accepts `--host-video <any_mp4>` OR auto-detects `--episode-dir` (`exhibit-b` `build/reel.mp4` or `editorial-dossier-studio` `4_video.mp4`). Composites opening hook morphs, framed breakout plates, live ambient light spill, and auto-ducked `MMAudio` Foley without touching host code.
- **3D Subject Break-Out + Ambient Light Spill (`scripts/composite_helpers.py`):** `render_editorial_breakout_plate()` (depth or `BiRefNet`), `apply_paper_light_spill()`, and `apply_speed_ramp()`.
- **3D Depth-Occluded Hook Titles (`scripts/depth_title.py` + `scripts/video_depth.py`):** `--mode blender_rig` (synced per-frame animated focal length via `eval_rig_lens`) or universal `--mode video_depth` (`$0.00` CPU).
- **Physical 35mm Emulsion (`scripts/film_emulsion.py`):** Daylight (`kodak_250d_2383`) & Noir (`kodak_500t_2383`) digitized MIT Kodak LUTs + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.

## Mandatory Gates
1. **Approve Hero Keyframes & Blender Depth Before GPU:** Inspect every hero frame + Blender clay/depth strip before calling `cinema_worker.py`. For `exhibit-b`: strictly **no hands, no cute props**.
2. **Default `role: "framed_plate"`:** Never burn `720p` H100 seconds on framed inset plates.
3. **Visual & GPU Hygiene Gate:** Always visually inspect `extract_contact_strip()` and verify `modal app list` reports `0` active `reel-cinema-*` tasks.
4. **Strict SPDX Commercial Lock:** Only use the 16 audited models/algorithms in `references/license_manifest.json` (`Apache-2.0`, `MIT`, `BSD-3-Clause`).

## Bundled Resources
- `scripts/cinema_worker.py` — Direct-VRAM H100 worker (`framed_plate` default, `Apache-2.0 FlashVSR+` Turbo VSR, `Wan2.2-Fun-Reward-LoRAs`, `PainterI2V` motion boost, `MIT NAG`, `conditioning_scale=0.85`, `isolate_ref_bg`, RIFE + ESRGAN, snapshots).
- `scripts/cinema_optics.py` — `$0.00` local CPU Z-depth `f/1.8` rack-focus bokeh, depth-occluded volumetric tungsten god-rays + dust motes, & Panavision horizontal anamorphic highlight streaks.
- `scripts/editorial_bridge.py` — Host-agnostic 1-command bridge for `exhibit-b`, `editorial-dossier-studio`, or any `1080×1920` MP4.
- `scripts/composite_helpers.py` — 3D subject break-out, live paper/noir light spill, speed ramps, full-bleed morphs, paper apertures, contact strips.
- `scripts/video_depth.py` & `scripts/depth_title.py` — `$0.00` CPU `Depth-Anything-V2-Small` + `MIT BiRefNet-lite-512` ONNX extractors, pure-white subject ref isolator, & 3D occluded titles (animated lens sync).
- `scripts/film_emulsion.py` — `$0.00` CPU Kodak 5219/5207 -> 2383 LUT + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.
- `scripts/blender_rigs.py` — 10 headless Blender camera rigs (4 Start-Covered hero rigs with sculpted architectural back-walls + 6 editorial rigs), animated focal-length & focus-distance evaluators, & clip-global ReShot depth normalizer.
- `scripts/soundstage.py` — Modal L40S `MMAudio` hook Foley (snapshots) + local J-cut/L-cut `-14.0 LUFS` mixer.
- `references/luts/*.cube`, `references/shot_recipes.md`, `references/license_manifest.json`.
