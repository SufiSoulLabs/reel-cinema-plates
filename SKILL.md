---
name: reel-cinema-plates
description: Host-agnostic, commercial-clean (Apache-2.0/MIT/BSD-3-Clause) 1080x1920 @ 30fps CFR BT.709 35mm cinema plate, impossible-hook & hook-Foley companion (v3.1) for SufiSoulLabs/exhibit-b and editorial-dossier-studio Reels. Defaults to Modal-frugal direct-VRAM H100 framed_plate routing (~$0.03/shot via Wan2.2-I2V-A14B 4-step LoRA; ~$0.15 per 4-plate Reel with MMAudio hook Foley), 6 headless Blender camera rigs (incl. desk_macro_push & archival_flyover) & match-cut bridges (Wan2.1-VACE-14B), MIT RIFE v4.26 + BSD RealESRGAN_x2plus 1080p polish, $0.00 local 3D subject break-out over editorial paper/noir frames (Depth-Anything-V2-Small or MIT BiRefNet-lite-512 ONNX), live ambient paper light spill, cue-synced speed ramps, Kodak 5219/5207 -> 2383 35mm optics, 3D depth-occluded hook titles, and 1-command host-agnostic editorial_bridge.py.
---
# `reel-cinema-plates` (`v3.1`) — Host-Agnostic 35mm Cinema Companion for Editorial Reels

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (keep strictly decoupled from both `exhibit-b` and `editorial-dossier-studio`; sync `SKILL.md`, `scripts/`, and `references/` via `update_skill` whenever evolving the repo).

## Primary Mission (Single Job Only — Host-Agnostic)
Produce scroll-stopping **1080×1920 @ 30fps CFR BT.709** 35mm cinema hooks, living breakout plates, and frame-synced `MMAudio` hook Foley that drop cleanly into **either** `SufiSoulLabs/exhibit-b` (`build/reel.mp4`), `SufiSoulLabs/editorial-dossier-studio` (`4_video.mp4`), or any editorial Reel MP4 — **never** modify host repos.

## 1. Editorial Plate Engines (`scripts/cinema_worker.py` — Direct-VRAM H100 Fast Path + Snapshots)
All weights cache on Modal Volume `blender-vace-model-cache` (CPU pre-warmer `warm_model_cache_cpu` + `enable_memory_snapshot=True`; SHA-256 cached in `<out_dir>/cinema_manifest.json` -> `$0.00` on re-runs):
1. **Default `"role": "framed_plate"` (`~$0.03/shot` — Direct-VRAM H100 Fast Path):** Omitting `role` renders `480×832` directly in 80 GB H100 VRAM (zero PCIe offload stall; automatic OOM fallback) -> upscaled inside container to `1080×1920 @ 30fps` via `MIT RIFE v4.26` + `BSD RealESRGAN_x2plus`.
2. **Explicit `"role": "hero_full"` (`~$0.10/shot`):** Reserve strictly for full-bleed 2–3s opening hooks (`720×1280` `i2v_a14b`, optional `"steps": 6` for fine close-up detail per CVPR 2026 `IdentityFlow`).
3. **15–25 Word SVO Slow-Verb Prompts:** Keep motion prompts concise (`subject + slow verb + camera movement`) — proven `+0.029` identity fidelity on `Wan2.2-I2V-A14B` 4-step LoRAs. For `exhibit-b` brand compliance: **no hands, no cute props**.
4. **`mode: "vace_depth"` (`~$0.05/shot`):** 6 headless Blender 4.0.2 rigs (`window_dive | bullet_orbit_180 | subtle_dolly_push | gods_eye_pullback | desk_macro_push | archival_flyover`) + `$0.00` CPU Mist Z depth -> `Wan2.1-VACE-14B` + `LightX2V` 6-step (`Apache-2.0`).
5. **`mode: "vace_matchcut"` (`~$0.07/shot`):** First+Last frame locked swoop (`Wan2.1-VACE-14B` 6-step, 33f -> 41f eased). Follow the **1-to-1 Spatial Alignment Rule**.

**Typical 4-Plate Editorial Reel Budget:** `1` impossible hook (`~$0.05`) + `3` framed living plates (`3 × ~$0.03`) + `MMAudio` hook Foley (`~$0.01`) = **`~$0.15` total Modal GPU**.

## 2. Hook Foley & Narration Ducking (`scripts/soundstage.py` + `scripts/editorial_bridge.py`)
- **Frame-Synced Hook Foley ON by Default (`MMAudio`, `~$0.01/run` on L40S):** Uses `reel-cinema-audio-cache` (`MIT`, `enable_memory_snapshot=True`) for physical sound effects under opening cinema hooks & tactile beats.
- **Narration-Aware Sidechain Ducking (`$0.00` CPU):** `editorial_bridge.py` applies J-cut pre-roll + FFmpeg `sidechaincompress` so hook Foley hits full punch before narration starts, ducks smoothly under host audio, and loudnorms to `-14.0 LUFS / -1.2 dBTP`.
- **`ACE-Step-1.5` scores stay opt-in only** (host studios own voiceover and music beds).

## 3. `$0.00` Local Tactile Editorial Fusion & 1-Command Bridge
- **Host-Agnostic 1-Command Bridge (`scripts/editorial_bridge.py`):** Accepts `--host-video <any_mp4>` OR auto-detects `--episode-dir` (`exhibit-b` `build/reel.mp4` or `editorial-dossier-studio` `4_video.mp4`). Composites opening hook morphs, framed breakout plates, live ambient light spill, and auto-ducked `MMAudio` Foley without touching host code.
- **3D Subject Break-Out + Ambient Light Spill (`scripts/composite_helpers.py`):**
  - `render_editorial_breakout_plate()` lets foreground cinema subjects physically break *outside* the 3px editorial paper/noir frame border with a soft drop shadow (`mask_mode="depth"` via `Depth-Anything-V2-Small` OR `mask_mode="birefnet"` via `MIT BiRefNet-lite-512` ONNX).
  - `apply_paper_light_spill()` samples live cinema perimeter colors so surrounding Daylight paper or Noir slate mats subtly breathe with flickering tungsten/rain light.
  - `apply_speed_ramp()` remaps clip speed along smoothstep `(time_s, speed)` keyframes with shutter-angle motion blur on surges (`>1.35×`).
- **3D Depth-Occluded Hook Titles (`scripts/depth_title.py` + `scripts/video_depth.py`):** `--mode blender_rig` or universal `--mode video_depth` (`$0.00` CPU).
- **Physical 35mm Emulsion (`scripts/film_emulsion.py`):** Daylight (`kodak_250d_2383`) & Noir (`kodak_500t_2383`) digitized MIT Kodak LUTs + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.

## Mandatory Gates
1. **Approve Hero Keyframes Before GPU:** Inspect every hero frame for cohesive Kodak film stock before calling `cinema_worker.py`.
2. **Default `role: "framed_plate"`:** Never burn `720p` H100 seconds on framed inset plates.
3. **Visual & GPU Hygiene Gate:** Always visually inspect `extract_contact_strip()` and verify `modal app list` reports `0` active `reel-cinema-*` tasks.
4. **Strict SPDX Commercial Lock:** Only use the 12 audited models in `references/license_manifest.json` (`Apache-2.0`, `MIT`, `BSD-3-Clause`).

## Bundled Resources
- `scripts/cinema_worker.py` — Direct-VRAM H100 plate worker (`framed_plate` default, `i2v_a14b`, `vace_depth`, `vace_matchcut`, RIFE + RealESRGAN, snapshots).
- `scripts/editorial_bridge.py` — Host-agnostic 1-command bridge for `exhibit-b`, `editorial-dossier-studio`, or any `1080×1920` MP4.
- `scripts/composite_helpers.py` — 3D subject break-out, live paper/noir light spill, speed ramps, full-bleed morphs, paper apertures, contact strips.
- `scripts/video_depth.py` & `scripts/depth_title.py` — `$0.00` CPU `Depth-Anything-V2-Small` + `MIT BiRefNet-lite-512` ONNX extractors & 3D occluded titles.
- `scripts/film_emulsion.py` — `$0.00` CPU Kodak 5219/5207 -> 2383 LUT + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.
- `scripts/blender_rigs.py` — 6 headless Blender camera rigs + camera pose evaluator + MiDaS depth normalizer.
- `scripts/soundstage.py` — Modal L40S `MMAudio` hook Foley (snapshots) + local J-cut/L-cut `-14.0 LUFS` mixer.
- `references/luts/*.cube`, `references/shot_recipes.md`, `references/license_manifest.json`.
