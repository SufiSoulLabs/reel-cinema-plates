---
name: reel-cinema-plates
description: "Host-agnostic, 100% commercial-clean (Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Multi-Beat 3D & AI Hero Cinema Studio (v6.0) for standalone hero shots, SufiSoulLabs/exhibit-b, and editorial-dossier-studio Reels. Enforces CamPilot/FilMaster multi-beat cinematography patterns (no single static push-ins), Two-Stage Rough Cut -> Fine Cut editing (edl.json), VBench/Farneback optical-flow tempo_gate + native MP4 playback review, non-destructive AgX & open aesthetic looks (default graphic_twilight with exhibit-b safety, optical_nocturne, fixed noir_painted, and unconstrained custom), Modal L4 bpy==4.5.0 Cycles GPU farm (Persistent Data + GPU OIDN + AgX), Modal H100 TF32 Wan2.2/VACE + in-container PyTorch GPU finish, and 3-scale MIT ACE-Step-1.5 + Apache-2.0 MOSS-SoundEffect-v2.0 stereo soundstage."
---
# `reel-cinema-plates` (`v6.0`) — Directed Multi-Beat 3D & AI Hero Cinema

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`; sync via `update_skill` whenever evolving the repo).

## Primary Mission
Produce scroll-stopping **5–10 second `1080×1920 @ 30fps CFR BT.709`** multi-beat hero sequences (standalone or drop-in for `SufiSoulLabs/exhibit-b` / `editorial-dossier-studio`) with real 3D animated cameras, genuine on-screen action, crisp non-destructive color, and beat-locked stereo sound — in **~2–4 minutes** end-to-end.

## Visual Aesthetics (Open — Never Locked to One Look)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Luminous mid-century matte gouache / silkscreen / watercolor twilight in Prussian-slate (`#141F33`), banker's-lamp green (`#2F5947`), archival paper (`#F3F1E8`), warm brass (`#F2C56B`), and crimson (`#C62828`) with blank prop surfaces. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Stained-glass jewel light beams, obsidian mirror reflections, bioluminescent/Aerochrome accents inside deep indigo shadow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (v6.0 non-destructive curve — legacy `0.54` blue-kill & `0.82` crush permanently removed).
- **`custom` (Open Aesthetic Mode):** Neutral pass-through preserving 100% of any user-chosen aesthetic (Eyvind Earle, Shin-Hanga woodblock, Sumi-e ink wash, Wong Kar-wai rain reflections, Escher matte clay, infrared crimson, etc.) via `style_suffix` + reference keyframes.

## Industry-Standard 2-Stage Workflow (Mandatory)

### Stage 0 — Plan with Real Film Grammar + Cheap Playblast/Keyframe Gate
1. **Pick a multi-shot pattern** from `references/cinematography_patterns.json` (`macro_to_world_reveal`, `portal_matchcut_bridge`, `three_scale_escalation`, `kinetic_orbit_payoff`, `editorial_hook_to_evidence`, `optical_mirror_inversion`).
2. **Declare constrained camera attributes** per beat in `hero_sequence.json` (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`). Single slow `dolly_in` push-ins on frozen sets are structurally rejected by `validate_hero_sequence()`.
3. **Inspect cheap previews first:** Verify each beat's keyframe still and a `35%`-res `draft=True` Blender L4 playblast still before launching full multi-frame renders.

### Stage 1 — Concurrent Multi-Engine Cloud Render (~2–4 min total)
`scripts/hero_director.py` fans out all 3 cloud engines **concurrently** (`ThreadPoolExecutor`):
- **`blender_native` (Modal L4, `scripts/blender_worker.py` — `bpy==4.5.0`):** Real animated 3D Cycles GPU (`OPTIX`/`CUDA`, `use_persistent_data=True`, `adaptive_threshold=0.015`, GPU `OPENIMAGEDENOISE` with `RGB_ALBEDO_NORMAL`, `AgX - Medium High Contrast`, in-L4 GPU Compositor bloom) chunked across L4 containers via `.starmap()`. Use for impossible cameras (orbits, fly-throughs, plunges) and moving 3D doors/lights/beams.
- **`vace_depth_style` (Blender L4 Depth/Control → Modal H100 VACE):** Animates bold 3D geometry/camera motion in Blender and transfers any stylized Frame-1 look across moving 3D geometry via Wan2.1-VACE.
- **`i2v_a14b` (Modal H100, `Wan2.2-I2V-A14B` + `LightX2V 4-step` + `MIT NAG`):** Use Alibaba's single-beat `"Motion + Camera movement"` formula for organic living action (bulbs igniting, water rippling, steam, passing trains), finished on H100 CUDA tensors (`apply_gpu_look_finish_torch()`, `< 3s`) right after MIT RIFE v4.26 30fps.
- **`vace_matchcut` / `vace_3d_project` / `vace_3d_photo` (Modal H100):** Portal match-cut transitions, optional static matte-painting projections (`480×832` VACE + high-res Blend-Back default), or single-painting 3D camera moves.
- **3-Scale Stereo Soundstage (Modal L40S, `scripts/soundstage.py`):** Scene-level `MIT ACE-Step-1.5` score + shot-level J/L-cuts + intra-shot `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz Foley, mastered to `-14.0 LUFS / -1.2 dBTP` with an automatic **`video_dur + 0.5s` audio pad guard** (never clipped by `-shortest`).

### Stage 2 — Rough Cut → Native Video Review → Fine Cut (`< 2s` CPU)
1. `hero_director.py` writes an editable `edl.json` and assembles the Rough Cut (`assemble_edl()`).
2. `scripts/tempo_gate.py` (`$0.00` CPU) measures Farneback optical flow (`flow_med`, `flow_p95`), HSV Bhattacharyya shot cuts, dead seconds, `p99` luminance, audio-vs-video duration, and renders `sheet_beats.png` (Start / Mid / End per beat).
3. **Mandatory Native Video Review:** Inspect **both** `sheet_beats.png` **and the actual rendered `.mp4` directly via `view_file`** (never grade motion from stills alone!). Trim dead head/tail frames in `edl.json` and re-run `hero_director.py edl.json --reassemble` (`< 2s` CPU) for picture lock.
4. **Cloud Hygiene Gate:** Verify `modal container list` reports `0` active containers before finishing.

## Strict 100% Commercial-Clean SPDX Lock
Every model weight in `references/license_manifest.json` MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`). Blender (`bpy==4.5.0`) runs strictly as an external renderer whose rendered outputs are 100% commercially unrestricted.

## Living Craft & Engineering Handbook (`HANDBOOK.md`)
- Read `HANDBOOK.md` for the accumulated best practices, *why* each decision exists, and the Graveyard of retired traps.
- **Evolution Rule:** Whenever a session discovers a new reusable, shot-agnostic high-ROI technique, hits a non-obvious failure mode worth preventing permanently, or retires a low-ROI practice, update `HANDBOOK.md` (and its Evolution Ledger) in the same commit before pushing and syncing the skill.

## Bundled Scripts & References
- `HANDBOOK.md` — Living craft & engineering best practices, engine guide, Graveyard, and Evolution Ledger.
- `scripts/hero_director.py` — Constrained schema validator, concurrent L4+H100+L40S orchestrator, and editable Rough/Fine Cut EDL assembler.
- `scripts/blender_worker.py` — Deployed Modal L4 `bpy==4.5.0` Cycles GPU farm (Persistent Data, Adaptive Sampling, GPU OIDN, AgX, GPU Compositor).
- `scripts/cinema_worker.py` — Deployed Modal H100 `CinemaH100Worker` (TF32, `i2v_a14b`, `vace_depth_style`, `vace_matchcut`, `vace_3d_project`, `vace_3d_photo`, MIT RIFE v4.26, in-container PyTorch GPU look finish).
- `scripts/tempo_gate.py` — `$0.00` CPU optical-flow, cut-rhythm, luma, stream QA, and `sheet_beats.png` generator.
- `scripts/cinema_optics.py` — Non-destructive `LOOK_PRESETS` (`graphic_twilight`, `optical_nocturne`, `noir_painted`, `custom`) + OKLab palette lock & 16-bit depth/normal loaders.
- `scripts/soundstage.py` — `MIT ACE-Step-1.5` + `Apache-2.0 MOSS-SoundEffect-v2.0` + `-14 LUFS` EBU R128 mixer + duration-guarded `mux_video_audio()`.
- `scripts/blender_projector.py`, `scripts/scene_composer.py`, `scripts/photo_3d_cam.py`, `scripts/video_depth.py`, `scripts/editorial_bridge.py`, `scripts/composite_helpers.py`.
- `references/cinematography_patterns.json`, `references/shot_recipes.md`, `references/license_manifest.json`.
