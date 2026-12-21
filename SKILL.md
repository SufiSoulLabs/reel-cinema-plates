---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Directed Multi-Beat 3D & AI Hero Cinema studio (v6.4) for standalone hero shots, SufiSoulLabs/exhibit-b, and editorial-dossier-studio Reels. Lean 6-module core combining True 3D Blender 4.5 GPU Gouache/Ink NPR (make_gouache_material, Freestyle calligraphic ink + GPU Kuwahara, 5-Rig Impossible-Camera Suite: keyhole_portal, pano_360_pan, bullet_time_orbit, dolly_zoom, fpv_spline — runnable on Modal L4 OR Google Colab T4/L4 via --local), training-free ICLR 2026 Time-to-Move Dual-Clock Denoising (real 3D Blender physics + M_0|M_t masks -> Wan2.2-I2V-A14B), Apache-2.0 Slow-Mo Fix & un-distilled base_hq physics tiers, non-linear speed_ramp curves (auto-60fps slow-mo) + 4-frame optical whip/zoom bridges + 14 cinematography patterns, beat-locked J/L-cut audio, 6-frame/beat tempo_gate.py + auto review_proxy.mp4 review gate, and an evolving HANDBOOK.md craft constitution."
---
# `reel-cinema-plates` (`v6.4`) — Directed Multi-Beat 3D & AI Hero Cinema

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`; sync via `update_skill` whenever evolving the repo).

## Primary Mission
Produce **extraordinary, marvel-worthy** 5–10 second `1080×1920 @ 30fps CFR BT.709` multi-beat hero sequences — **extraordinary in physics AND extraordinary in aesthetics** (standalone or drop-in for `SufiSoulLabs/exhibit-b` / `editorial-dossier-studio`) — with zero AI melting, zero fake 2.5D cardboard warping, and zero idle cloud burn.

## Visual Aesthetics (Open — Never Locked to One Look)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Luminous mid-century matte gouache / silkscreen / watercolor twilight in Prussian-slate (`#141F33`), banker's-lamp green (`#2F5947`), archival paper (`#F3F1E8`), warm brass (`#F2C56B`), and crimson (`#C62828`) with blank prop surfaces. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Stained-glass jewel light beams, obsidian mirror reflections, bioluminescent/Aerochrome accents inside deep indigo shadow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (non-destructive curve + subtle organic paper/canvas micro-grain).
- **`custom` (Open Aesthetic Mode):** Neutral pass-through preserving 100% of any user-chosen aesthetic via `style_suffix` + reference keyframes.

## Anti-AI-Slop & True-3D Mandate (Read `HANDBOOK.md` Section 0, 1 & 3 Before Directing)
1. **Observable Physics Only:** Ban hollow buzzwords (`cinematic`, `masterpiece`, `8k`, `hyperrealistic`, `epic`, `stunning`) — checked by `lint_antislop_prompts()`. Name ONE primary light source + direction + what stays distinctly dark, material wear/history, lens, and physical cause-and-reaction. Keep rig homonyms (`crane`, `dolly`, `pan`) in JSON `camera_motion` only, never verbatim in text `prompt`.
2. **Real 3D for Impossible Cameras (Never Fake 2.5D):** Bullet-time orbits, keyhole portals, 360° pans, Vertigo dolly-zooms, and FPV splines MUST use **real 3D geometry in Blender 4.5** (`blender_native` with `make_gouache_material` + `stylize="graphic_ink"`, or real-3D `ttm_guide` → `i2v_ttm` `base_hq`). Never fake wide orbits or pull-backs from a flat 2D still.
3. **Break Bilateral Symmetry & Ground Real-World Subjects:** Place subjects off-center on at least 2 of 3 beats and use immediately recognizable real-world physical objects (lantern, brass keyhole, porcelain teacup, ship's bell, iron semaphore, train window, lighthouse lens) — never abstract floating brass rings or unidentifiable contraptions.

## Industry-Standard 2-Stage Workflow (Mandatory)

### Stage 0 — Plan with Real Film Grammar + Cheap Playblast/Still Gate
1. **Pick a multi-shot pattern** from `references/cinematography_patterns.json` (14 patterns, including 5 impossible-camera patterns: `bullet_time_freeze_orbit`, `keyhole_portal_plunge`, `panoramic_360_whip_sweep`, `vertigo_dolly_reveal`, `fpv_needle_thread`, plus 9 classic/title-sequence patterns).
2. **Declare constrained camera attributes** per beat in `hero_sequence.json` (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`, optional `speed_ramp`, `transition_in: "hard_cut" | "match_cut" | "whip_pan_left" | "whip_pan_right" | "zoom_punch"`, `cadence: "on_twos_15"`, `lora_preset: "slowmo_fix" | "base_hq"`). Single `>= 4.5s` slow `dolly_in` push-ins and consecutive duplicate `(shot_size, camera_motion)` pairs are rejected by `validate_hero_sequence()`.
3. **Inspect cheap previews first:** Verify each beat's full-bleed keyframe still or `draft=True` / `--frame-list` Blender 4.5 Gouache+Ink stills (`~15s` on Modal L4 OR Google Colab T4/L4 via `--local`) before rendering full motion.

### Stage 1 — Parallel Cloud Render (Modal OR Google Colab GPU, 100% SHA-256 Cached)
- **`blender_native` (`scripts/blender_worker.py` — `bpy==4.5.0`, Modal L4 OR Colab T4/L4 `--local`, SHA-256 cached):** Cycles GPU (`OPTIX`/`CUDA`, Persistent Data, GPU OIDN, `AgX`), `RCP_BLENDER` painterly studio (`make_gouache_material`, `make_translucent_liquid_material`, `configure_freestyle_ink`, `link_light`, `enable_caustics`, `mark_ttm_mask`), `stylize="graphic_ink"` (Freestyle calligraphic ink + GPU Anisotropic Kuwahara), 5 composable impossible-camera rigs (`rig_keyhole_portal`, `rig_pano_360_pan`, `rig_bullet_time_orbit`, `rig_dolly_zoom`, `rig_fpv_spline`), and automatic `fps=60` on slow-mo ramp beats!
- **`i2v_ttm` (Real 3D Blender `ttm_guide` → `Wan2.2-I2V-A14B` Dual-Clock Denoising, `Apache-2.0`, `0.00 GB` weights):** Bridges real 3D Blender physics + automatic Object-Index motion masks (`M_0 ∪ M_t` + latent dilation) into `Wan2.2-I2V-A14B` 720p. Use `base_hq` (16-step) for full-frame Blender camera/portal guides and avoid `"dust motes"`/`"sparkles"` prompts on 8-step LoRAs.
- **`i2v_a14b` (`Wan2.2-I2V-A14B`):** `slowmo_fix` (`Apache-2.0` LoRA + `MIT NAG 3.5`) or `base_hq` (`CFG=3.5`) + MIT RIFE v4.26 (`30fps` or auto-`60fps` on slow-mo ramps) + SSOT GPU finish & micro-grain.
- **`vace_depth_style` / `vace_matchcut` (`Wan2.1-VACE`):** Dense architectural enclosure fly-throughs and 1-to-1 paint-locked portal bridges.
- **3-Scale Beat-Locked Stereo Soundstage (`scripts/soundstage.py`, SHA-256 cached):** `MIT ACE-Step-1.5` score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley with symbolic `"at_beat": "<key>", "offset_s": -0.25` J/L-cut cues (`-14.0 LUFS / -1.2 dBTP`, auto `video_dur + 0.5s` pad guard).

### Stage 2 — Rough Cut → Mandatory 6-Frame/Beat & Native Video Review → Fine Cut (`< 2s` Lossless CPU)
1. `hero_director.py` writes `edl.json` and assembles the Rough Cut (`assemble_edl()`), applying smooth $C^\infty$ `speed_ramp` curves (`bullet_freeze`, `whip_accel`, `impact_slowmo`, `snap_ramp`), crisp **4-frame optical bridges** (`whip_pan_left`, `whip_pan_right`, `zoom_punch`), per-beat `on_twos_15` cadence, lossless `-c:v copy` concat, and automatic symbolic `at_beat` J/L-cut audio resync.
2. `scripts/tempo_gate.py` (`$0.00` CPU, zero `cv2`) measures optical flow, `sluggish_heads`, cuts, dead seconds, symmetry, sharpness, stream/audio parity, renders a **6-frame-per-beat (`0%..100%`) `sheet_beats.png`**, and auto-encodes `qa/review_proxy.mp4` (`<= 4 MB`).
3. **Mandatory 3-Point Visual Review Gate:** Inspect **all 6 frames/beat on `sheet_beats.png` AND watch `qa/review_proxy.mp4` natively via `view_file`**, explicitly verifying (a) zero hero-object squashing/melting/clipping, (b) zero snapped architectural bars at frame edges, and (c) clean matte surfaces before ANY delivery. Trim in `edl.json` and run `hero_director.py edl.json --reassemble`.
4. **Cloud Hygiene Gate:** Verify `0` active Modal containers (`modal container list`) or `Usage rate: 0.00/hr` / `0` active Colab assignments (`colab --auth=adc usage`) before finishing.

## Strict 100% Commercial-Clean SPDX Lock
Every model weight in `references/license_manifest.json` MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Lean 6-Module Core & References
- `HANDBOOK.md` — Section 0 North Star, Anti-AI-Slop Constitution, `v6.4` True-3D + AI engine guide, Graveyard, and Evolution Ledger.
- `scripts/hero_director.py` — Constrained schema validator, anti-slop lint, parallel orchestrator, `speed_ramp` + auto-60fps slow-mo + 4-frame optical whip/zoom bridges, symbolic `at_beat` J/L-cut auto-sync, `on_twos_15` cadence, and lossless Fine-Cut EDL assembler.
- `scripts/blender_worker.py` — Host-agnostic Modal L4 OR Colab T4/L4 (`--local`) `bpy==4.5.0` Cycles GPU studio (Gouache/Liquid shaders, Freestyle calligraphic ink + GPU Kuwahara, 5 impossible-camera rigs, MNEE Caustics, Light Linking, `ttm_guide`, SHA-256 cache).
- `scripts/cinema_worker.py` — Modal H100 `CinemaH100Worker` (`i2v_a14b` `slowmo_fix`/`base_hq`, training-free ICLR 2026 real-3D `i2v_ttm` Dual-Clock Denoising, `vace_depth_style`, `vace_matchcut`, 30/60fps MIT RIFE v4.26, SSOT GPU finish + micro-grain).
- `scripts/tempo_gate.py` — `$0.00` CPU QA gate + **6-frame-per-beat `sheet_beats.png`** + automatic `qa/review_proxy.mp4`.
- `scripts/cinema_optics.py` — Non-destructive `LOOK_PRESETS` SSOT + `EXHIBIT_B_BANNED_LIGHT_EVENTS` + `OKLab` `match_shot_palette()`.
- `scripts/soundstage.py` — `MIT ACE-Step-1.5` + `Apache-2.0 MOSS-SoundEffect-v2.0` + `-14 LUFS` EBU R128 mixer + duration-guarded `mux_video_audio()`.
- `references/cinematography_patterns.json`, `references/license_manifest.json`.
