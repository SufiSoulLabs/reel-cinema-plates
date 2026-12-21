---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Directed Multi-Beat 3D & AI Hero Cinema studio (v6.1) for standalone hero shots, SufiSoulLabs/exhibit-b, and editorial-dossier-studio Reels. Lean 6-module core enforcing CamPilot/FilMaster multi-beat film grammar, Anti-AI-Slop rules (observable physics, asymmetric framing, single named light, material wear, organic micro-grain), Stage 0 fast L4 playblast/keyframe gating, 4-way parallel Modal L4 bpy==4.5.0 Cycles GPU + Modal H100 TF32 Wan2.2/VACE + Modal L40S MIT ACE-Step-1.5 & Apache-2.0 MOSS-SFX-v2.0 (100% SHA-256 cached across all 3 tiers), lossless Rough->Fine Cut EDL assembly, tempo_gate.py + native MP4 review, and an evolving HANDBOOK.md craft constitution."
---
# `reel-cinema-plates` (`v6.1`) — Directed Multi-Beat 3D & AI Hero Cinema

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`; sync via `update_skill` whenever evolving the repo).

## Primary Mission
Produce scroll-stopping, zero-slop **5–10 second `1080×1920 @ 30fps CFR BT.709`** multi-beat hero sequences (standalone or drop-in for `SufiSoulLabs/exhibit-b` / `editorial-dossier-studio`) with real 3D animated cameras, genuine on-screen action, crisp non-destructive color, and beat-locked stereo sound — in **~2–4 minutes** end-to-end.

## Visual Aesthetics (Open — Never Locked to One Look)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Luminous mid-century matte gouache / silkscreen / watercolor twilight in Prussian-slate (`#141F33`), banker's-lamp green (`#2F5947`), archival paper (`#F3F1E8`), warm brass (`#F2C56B`), and crimson (`#C62828`) with blank prop surfaces. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Stained-glass jewel light beams, obsidian mirror reflections, bioluminescent/Aerochrome accents inside deep indigo shadow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (v6.1 non-destructive curve + subtle organic paper/canvas micro-grain).
- **`custom` (Open Aesthetic Mode):** Neutral pass-through preserving 100% of any user-chosen aesthetic (Eyvind Earle, Shin-Hanga woodblock, Sumi-e ink wash, Wong Kar-wai rain reflections, Escher matte clay, infrared crimson, etc.) via `style_suffix` + reference keyframes.

## Anti-AI-Slop Mandate (Read `HANDBOOK.md` Section 1 Before Directing)
1. **Observable Physics Only:** Ban hollow buzzwords (`cinematic`, `masterpiece`, `8k`, `hyperrealistic`, `epic`, `stunning`) — checked by `lint_antislop_prompts()`. Name ONE primary light source + direction + what stays distinctly dark, material wear/history, lens, and physical cause-and-reaction.
2. **Break Bilateral Symmetry:** Place subjects off-center (rule of thirds / asymmetric foreground silhouettes / negative space) on at least 2 of 3 beats — checked by `tempo_gate.py` `symmetry_diff_mean`.
3. **Real-Place Grounding & Visual Restraint:** Anchor worlds in real architectural/geographic traditions and vary energy across beats instead of screaming floating spectacle on every frame.

## Industry-Standard 2-Stage Workflow (Mandatory)

### Stage 0 — Plan with Real Film Grammar + Cheap Playblast/Keyframe Gate
1. **Pick a multi-shot pattern** from `references/cinematography_patterns.json` (`macro_to_world_reveal`, `portal_matchcut_bridge`, `three_scale_escalation`, `kinetic_orbit_payoff`, `editorial_hook_to_evidence`, `optical_mirror_inversion`).
2. **Declare constrained camera attributes** per beat in `hero_sequence.json` (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`). Single `>= 4.5s` slow `dolly_in` push-ins and consecutive duplicate `(shot_size, camera_motion)` pairs are rejected by `validate_hero_sequence()`.
3. **Inspect cheap previews first:** Verify each beat's full-bleed keyframe still (zero borders) and a `35%`-res `draft=True` Blender L4 playblast (`~14s`) before launching full cloud renders.

### Stage 1 — 4-Way Parallel Cloud Render (~2–4 min total, 100% SHA-256 Cached)
`scripts/hero_director.py` fans out all 4 lanes **concurrently** (`ThreadPoolExecutor(max_workers=4)`):
- **`blender_native` (Modal L4, `scripts/blender_worker.py` — `bpy==4.5.0`, SHA-256 cached):** Cycles GPU (`OPTIX`/`CUDA`, `use_persistent_data=True`, `adaptive_threshold=0.015`, GPU `OPENIMAGEDENOISE` with `RGB_ALBEDO_NORMAL`, `AgX`, GPU Compositor) chunked via `.starmap()`.
- **`vace_depth_style` (Modal L4 Mist Depth → H100 VACE, parallel H100 lane):** Best for **dense architectural enclosures** (arches, gates, tunnels, colonnades) where depth fills the frame. Avoid feeding isolated smooth primitive toruses/spheres in a void (`mask=255` triggers glossy 3D CG prior — use `i2v_a14b` instead).
- **`i2v_a14b` (Modal H100, parallel H100 lane):** `Wan2.2-I2V-A14B` + `LightX2V 4-step` + `PainterI2V 1.18` + `MIT NAG 3.5` + smart beat frame sizing + MIT RIFE v4.26 30fps + SSOT PyTorch GPU finish & subtle luma-weighted organic micro-grain (`< 2ms/frame`). Best for pixel-exact hand-inked mechanisms and organic living motion.
- **`vace_matchcut` (Modal H100 VACE lane):** Paint-locked 1-to-1 portal bridges (`reference_images=[img_a, img_b]`).
- **3-Scale Stereo Soundstage (Modal L40S, `scripts/soundstage.py`, SHA-256 cached):** `MIT ACE-Step-1.5` score + J/L-cuts + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley (`-14.0 LUFS / -1.2 dBTP`, automatic `video_dur + 0.5s` pad guard).

### Stage 2 — Rough Cut → Native Video Review → Fine Cut (`< 2s` Lossless CPU)
1. `hero_director.py` writes an editable `edl.json` and assembles the Rough Cut via lossless `-c:v copy` concat (`assemble_edl()`).
2. `scripts/tempo_gate.py` (`$0.00` CPU, zero `cv2`) measures optical flow, shot cuts, dead seconds, `p99` luma, bilateral symmetry, sharpness floor, stream/audio parity, and renders `sheet_beats.png`.
3. **Mandatory Native Video Review:** Inspect **both** `sheet_beats.png` **and the actual rendered `.mp4` directly via `view_file`** (never grade motion from stills alone!). Trim weak head/tail frames in `edl.json` and run `hero_director.py edl.json --reassemble` (`< 2s` CPU) for picture lock.
4. **Cloud Hygiene Gate:** Verify `modal container list` reports `0` active containers before finishing.

## Strict 100% Commercial-Clean SPDX Lock
Every model weight in `references/license_manifest.json` MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Living Craft & Engineering Handbook (`HANDBOOK.md`)
- Read `HANDBOOK.md` for accumulated best practices, *why* each decision exists, and the Graveyard of retired traps.
- **Evolution Rule:** Whenever a session discovers a new reusable, shot-agnostic high-ROI technique, hits a non-obvious failure mode worth preventing permanently, or retires a low-ROI practice, update `HANDBOOK.md` (and its Evolution Ledger) in the same commit before pushing and syncing the skill.

## Lean 6-Module Core & References
- `HANDBOOK.md` — Living craft, Anti-AI-Slop Constitution, engine guide, Graveyard, and Evolution Ledger.
- `scripts/hero_director.py` — Constrained schema validator, anti-slop prompt lint, smart frame sizing, 4-way parallel L4+H100+L40S orchestrator, and lossless Rough/Fine Cut EDL assembler.
- `scripts/blender_worker.py` — Deployed Modal L4 `bpy==4.5.0` Cycles GPU farm (Persistent Data, Adaptive Sampling, GPU OIDN, AgX, GPU Compositor, SHA-256 cache).
- `scripts/cinema_worker.py` — Deployed Modal H100 `CinemaH100Worker` (TF32, `i2v_a14b`, `vace_depth_style`, `vace_matchcut`, MIT RIFE v4.26, SSOT PyTorch GPU finish + organic micro-grain).
- `scripts/tempo_gate.py` — `$0.00` CPU optical-flow, cut-rhythm, bilateral-symmetry, sharpness, luma, stream QA, and `sheet_beats.png` generator.
- `scripts/cinema_optics.py` — Non-destructive `LOOK_PRESETS` SSOT + `EXHIBIT_B_BANNED_LIGHT_EVENTS` + `OKLab` `match_shot_palette()`.
- `scripts/soundstage.py` — `MIT ACE-Step-1.5` + `Apache-2.0 MOSS-SoundEffect-v2.0` + `-14 LUFS` EBU R128 mixer + duration-guarded `mux_video_audio()`.
- `references/cinematography_patterns.json`, `references/license_manifest.json`.
