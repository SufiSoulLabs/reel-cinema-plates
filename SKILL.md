---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Directed Multi-Beat 3D & AI Hero Cinema studio (v6.2) for standalone hero shots, SufiSoulLabs/exhibit-b, and editorial-dossier-studio Reels. Lean 6-module core combining training-free ICLR 2026 Time-to-Move Dual-Clock Denoising (Blender 3D physics + masks -> Wan2.2-I2V-A14B), Apache-2.0 Slow-Mo Fix & un-distilled base_hq physics tiers, Blender 4.5 GPU NPR (Anisotropic Kuwahara, graphic_ink Sobel, MNEE Caustics, Light Linking), CamPilot/FilMaster + title-sequence grammar, Anti-AI-Slop rules, 5-way parallel Modal L4+H100+L40S execution (100% SHA-256 cached), Fine-Cut beat-locked J/L-cut audio + on-twos cadence, tempo_gate.py + native MP4 review, and an evolving HANDBOOK.md craft constitution."
---
# `reel-cinema-plates` (`v6.2`) — Directed Multi-Beat 3D & AI Hero Cinema

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`; sync via `update_skill` whenever evolving the repo).

## Primary Mission
Produce **extraordinary, marvel-worthy** 5–10 second `1080×1920 @ 30fps CFR BT.709` multi-beat hero sequences — **extraordinary in physics AND extraordinary in aesthetics** (standalone or drop-in for `SufiSoulLabs/exhibit-b` / `editorial-dossier-studio`) — in **~2–4 minutes** end-to-end.

## Visual Aesthetics (Open — Never Locked to One Look)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Luminous mid-century matte gouache / silkscreen / watercolor twilight in Prussian-slate (`#141F33`), banker's-lamp green (`#2F5947`), archival paper (`#F3F1E8`), warm brass (`#F2C56B`), and crimson (`#C62828`) with blank prop surfaces. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Stained-glass jewel light beams, obsidian mirror reflections, bioluminescent/Aerochrome accents inside deep indigo shadow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (non-destructive curve + subtle organic paper/canvas micro-grain).
- **`custom` (Open Aesthetic Mode):** Neutral pass-through preserving 100% of any user-chosen aesthetic via `style_suffix` + reference keyframes.

## Anti-AI-Slop Mandate (Read `HANDBOOK.md` Section 0 & 1 Before Directing)
1. **Observable Physics Only:** Ban hollow buzzwords (`cinematic`, `masterpiece`, `8k`, `hyperrealistic`, `epic`, `stunning`) — checked by `lint_antislop_prompts()`. Name ONE primary light source + direction + what stays distinctly dark, material wear/history, lens, and physical cause-and-reaction. Keep rig homonyms (`crane`, `dolly`, `pan`) in JSON `camera_motion` only, never verbatim in text `prompt`.
2. **Break Bilateral Symmetry:** Place subjects off-center (rule of thirds / asymmetric foreground silhouettes / negative space) on at least 2 of 3 beats — checked by `tempo_gate.py` `symmetry_diff_mean`.
3. **Grounded Real-World Subjects & Visual Restraint:** Anchor worlds in real architectural/geographic traditions and use **immediately recognizable real-world physical objects** (lantern, ship's bell, iron semaphore, flip-clock, train window, lighthouse lens) — never abstract floating brass rings, mystical concentric gimbals, or unidentifiable sci-fi contraptions. Vary energy across beats instead of screaming spectacle on every frame.

## Industry-Standard 2-Stage Workflow (Mandatory)

### Stage 0 — Plan with Real Film Grammar + Cheap Playblast/Keyframe Gate
1. **Pick a multi-shot pattern** from `references/cinematography_patterns.json` (`macro_to_world_reveal`, `portal_matchcut_bridge`, `three_scale_escalation`, `kinetic_orbit_payoff`, `editorial_hook_to_evidence`, `optical_mirror_inversion`, `scale_metamorphosis_match`, `light_sweep_revelation`, `impossible_physics_chain`).
2. **Declare constrained camera attributes** per beat in `hero_sequence.json` (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`, optional `cadence: "on_twos_15"`, optional `lora_preset: "slowmo_fix" | "base_hq"`). Single `>= 4.5s` slow `dolly_in` push-ins and consecutive duplicate `(shot_size, camera_motion)` pairs are rejected by `validate_hero_sequence()`.
3. **Inspect cheap previews first:** Verify each beat's full-bleed keyframe still (zero borders) and a `35%`-res `draft=True` Blender L4 playblast (`~14s`) before launching full cloud renders.

### Stage 1 — 5-Way Parallel Cloud Render (~2–5 min total, 100% SHA-256 Cached)
`scripts/hero_director.py` fans out all 5 lanes **concurrently** (`ThreadPoolExecutor(max_workers=5)` — splitting `base_hq` and `slowmo_fix` into independent H100 containers):
- **`i2v_ttm` (Modal L4 Blender `mode="ttm_guide"` → H100 `Wan2.2-I2V-A14B` Dual-Clock Denoising, `Apache-2.0`, `0.00 GB` weights):** Bridges real 3D Blender physics + automatic Object-Index motion masks (`RCP_BLENDER["mark_ttm_mask"]`) into `Wan2.2-I2V-A14B` 720p handcrafted aesthetics. Automatically unions Frame 0's footprint (`M_eff(t) = dilate(max(M_0, M_t))`) to prevent rotating-object ghosting; keep `ttm_guide` backgrounds cleanly erased under `M_0`.
- **`i2v_a14b` (Modal H100):** `Wan2.2-I2V-A14B` with **`slowmo_fix`** (`Apache-2.0` 4-step LoRA, eliminates slow-motion drag + `MIT NAG 3.5`) OR **`base_hq`** (un-distilled 20-step `CFG=3.5` for flagship Newtonian physics) + resolution-aware `flow_shift` + smart beat frame sizing + MIT RIFE v4.26 30fps + SSOT GPU finish & micro-grain.
- **`blender_native` (Modal L4, `scripts/blender_worker.py` — `bpy==4.5.0`, SHA-256 cached):** Cycles GPU (`OPTIX`/`CUDA`, Persistent Data, GPU OIDN, `AgX`) + opt-in `stylize` (`painterly` GPU Anisotropic Kuwahara, `graphic_ink` Sobel ink contours, `optical_caustics` MNEE) + `RCP_BLENDER` helpers (`link_light`, `enable_caustics`, `mark_ttm_mask`).
- **`vace_depth_style` / `vace_matchcut` (Modal H100 VACE lane):** Dense architectural enclosure fly-throughs (never isolated primitives in a void) and 1-to-1 paint-locked portal bridges.
- **3-Scale Beat-Locked Stereo Soundstage (Modal L40S, `scripts/soundstage.py`, SHA-256 cached):** `MIT ACE-Step-1.5` score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley with symbolic `"at_beat": "<key>", "offset_s": -0.25` J/L-cut cues (`-14.0 LUFS / -1.2 dBTP`, auto `video_dur + 0.5s` pad guard).

### Stage 2 — Rough Cut → Native Video Review → Fine Cut (`< 2s` Lossless CPU)
1. `hero_director.py` writes an editable `edl.json` and assembles the Rough Cut via lossless `-c:v copy` concat (`assemble_edl()`), supporting per-beat `"cadence": "on_twos_15"` (*Spider-Verse* held-twos) and auto-resyncing symbolic `at_beat` audio cues.
2. `scripts/tempo_gate.py` (`$0.00` CPU, zero `cv2`) measures optical flow, per-beat opening-0.3s `flow_head_p99` (`sluggish_heads`), shot cuts, dead seconds, `p99` luma, bilateral symmetry, sharpness floor, stream/audio parity, and renders `sheet_beats.png`.
3. **Mandatory Native Video Review:** Inspect **both** `sheet_beats.png` **and the actual rendered `.mp4` directly via `view_file`** (never grade motion from stills alone!). Trim weak head/tail frames in `edl.json` and run `hero_director.py edl.json --reassemble` (`< 2s` CPU, `$0.00` GPU — auto-resyncs J/L-cut Foley to new cut times!).
4. **Cloud Hygiene Gate:** Verify `modal container list` reports `0` active containers before finishing.

## Strict 100% Commercial-Clean SPDX Lock
Every model weight in `references/license_manifest.json` MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Living Craft & Engineering Handbook (`HANDBOOK.md`)
- Read `HANDBOOK.md` (starting with Section 0 — The North Star) before directing or modifying code.
- **Evolution Rule:** Whenever a session discovers a new reusable, shot-agnostic high-ROI technique, hits a non-obvious failure mode, or retires a low-ROI practice, update `HANDBOOK.md` in the same commit before pushing and syncing the skill.

## Lean 6-Module Core & References
- `HANDBOOK.md` — Section 0 North Star, Anti-AI-Slop Constitution, `v6.2` engine guide, Graveyard, and Evolution Ledger.
- `scripts/hero_director.py` — Constrained schema validator, anti-slop lint, `i2v_ttm` L4→H100 + 4-way parallel orchestrator, symbolic `at_beat` J/L-cut auto-sync, `on_twos_15` cadence, and lossless Fine-Cut EDL assembler.
- `scripts/blender_worker.py` — Deployed Modal L4 `bpy==4.5.0` Cycles GPU farm (GPU Kuwahara/Sobel NPR, MNEE Caustics, Light Linking, `ttm_guide` dual RGB+Mask export, SHA-256 cache).
- `scripts/cinema_worker.py` — Deployed Modal H100 `CinemaH100Worker` (`i2v_a14b` `slowmo_fix`/`base_hq`, training-free ICLR 2026 `i2v_ttm` Dual-Clock Denoising, `vace_depth_style`, `vace_matchcut`, MIT RIFE v4.26, SSOT GPU finish + micro-grain).
- `scripts/tempo_gate.py` — `$0.00` CPU optical-flow, `sluggish_heads`, cut-rhythm, bilateral-symmetry, sharpness, luma, stream QA, and `sheet_beats.png` generator.
- `scripts/cinema_optics.py` — Non-destructive `LOOK_PRESETS` SSOT + `EXHIBIT_B_BANNED_LIGHT_EVENTS` + `OKLab` `match_shot_palette()`.
- `scripts/soundstage.py` — `MIT ACE-Step-1.5` + `Apache-2.0 MOSS-SoundEffect-v2.0` + `-14 LUFS` EBU R128 mixer + duration-guarded `mux_video_audio()`.
- `references/cinematography_patterns.json`, `references/license_manifest.json`.
