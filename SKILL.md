---
name: reel-cinema-plates
description: "v7.2 MANDATORY STEP 0: Before designing/planning/rendering any shot, ALWAYS read HANDBOOK.md + visually inspect pinned references/taste_anchors/ (20 locked anchors + v3 Subject-Free Taste DNA: luminous color-bathed 3D worlds with translucent/refractive craft & intricate organic or geometric detail across ANY subject — NEVER constrain to architecture, NEVER bleak concrete, pitch-black gloom, flat 2D panels, chunky linocut, muddy brown, Nocturnal Watercolor, or Handmade Diorama!), PASS THE TRUE-3D HERO SPECTACLE HARD GATE (flat 2D AI photo-animation alone is hard-rejected — every hero shot MUST include at least one True-3D beat with bullet-time/360/fly-through/dolly-zoom/crane/real physics via blender_native or 3D-guided i2v_ttm/vace_depth_style), grade Stage 0 side-by-side via make_reference_comparison_strip(), pass tempo_gate.py + watch sheet_beats.png + qa/review_proxy.mp4 natively, verify 0.00/hr cloud shutdown, and speak plain visual English in chat. 100% Host-Agnostic (Colab `--local` OR Modal) & 100% commercial-clean (16/16 SPDX) 1080x1920 @ 24/30fps CFR BT.709 Directed Multi-Beat 3D & AI Hero Cinema studio."
---
# `reel-cinema-plates` (`v7.2`) — Literally Awe-Inspiring 3D & AI Hero Cinema

> **Ordered strictly by execution priority (1 = do first / never violate, 6 = repo reference).**
> Source of truth: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`).

## 1. Mandatory First Gate (Before Any Design, Prompt, or GPU)
1. **Read `HANDBOOK.md` first** (Sections 1–3: North Star, Calibrated v3 Subject-Free Taste DNA & 6 Laws, and Mandatory Quality Gates) before proposing any visual direction, lighting, or palette.
2. **Inspect pinned taste anchors (`references/taste_anchors/*.jpg`)** via `view_file` — **20 locked anchors** spanning translucent glass, bioluminescence, caustics, rain, mist, porcelain, alabaster, Aerochrome, enamel, and vivid graphic prints.
   - **Calibrated v3 Taste DNA:** Luminous, color-bathed 3D worlds where colored light passes through translucent, refractive, or finely crafted materials across **ANY subject (nature, ocean, botanicals, cosmos, objects, landscapes, or architecture — NEVER constrain to buildings!)**.
   - **NEVER:** Bleak concrete, pitch-black gloom, flat decorative 2D panels, chunky linocut outlines, cute miniatures (`Handmade Diorama`, `Miniature Twilight`), or muddy washes (`Nocturnal Watercolor`, muddy brown).
3. **Pass the True-3D Hero Spectacle Hard Gate (`validate_hero_sequence()`):** Flat 2D image-to-video photo-animation alone **never counts as a hero shot** and is hard-rejected. Every hero shot MUST include at least one **True-3D Spectacle Beat** (`blender_native`, `i2v_ttm`, `vace_depth_style`, or 3D-guided `i2v_ti2v_5b`) with a real hero camera or bullet-time move (`bullet_orbit`, `orbit`, `flythrough`, `dolly_zoom`, `crane`, `whip`, or `bullet_freeze`/`impact_slowmo`).
4. **Mechanically grade every Stage 0 still / 35% Blender draft side-by-side against its target anchor** via `cinema_optics.make_reference_comparison_strip()` and inspect via `view_file` BEFORE launching video GPU renders.
5. **Speak plain visual English in chat:** Describe what the viewer will actually *see and hear* (with pictures). Keep shader/pipeline internals in code and artifacts.

## 2. Non-Negotiable Guardrails (Never Violate)
- **Extraordinary Physics & Real 3D Spectacle:** Every 5–10s `1080×1920 @ 24/30fps CFR BT.709` cut must have real weight, gravity, optics, true 3D parallax, and smooth inertia — zero flat-2D-only hero shots, zero recoil snaps, zero fractional `24→30` RIFE stutter, zero AI melting, zero raw-`sin()` organic CG, zero synthetic sine-wave audio, and never start an AI beat on a frozen mid-air splash crown.
- **Mandatory 3-Point Native Review Gate:** Before ANY delivery or Google Drive upload, pass `scripts/tempo_gate.py` (including 2D-FFT lurch, freeze-snap, and 5-frame cadence checks), inspect **all 6 frames/beat on `sheet_beats.png`**, AND **watch `qa/review_proxy.mp4` natively with audio via `view_file`**. If any beat shows a glitch, recoil, or floating artifact, do a surgical 1-beat retake (`$0` on unchanged beats via SHA-256 cache).
- **Zero-Burn Cloud Hygiene:** Unconditionally shut down cloud GPUs (`trap cleanup EXIT`) after every run and verify `Usage rate: 0.00/hr` / `Active assignments: 0` (`colab --auth=adc usage` or `modal container list`).
- **100% Commercial-Clean SPDX Lock:** All `16/16` entries in `references/license_manifest.json` MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`, `OFL-1.1`).

## 3. End-to-End 2-Stage Workflow
- **Stage 0 (Plan & Lock Stills / 3D Drafts):** Pick a pattern from `references/cinematography_patterns.json` (14 patterns), declare CamPilot attributes (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`, `compute_backend`), pass `validate_hero_sequence()` (including the True-3D Hero Spectacle Hard Gate), write 5-slot Wan 2.2 motion prompts for any supporting AI beats, and pass the `make_reference_comparison_strip()` visual gate.
- **Stage 1 (Host-Agnostic GPU Render — Colab `--local` OR Modal):** Render beats via `scripts/blender_worker.py --local` (auto `--fast-exit`) / `scripts/cinema_worker.py --local` (`+0.60s` tail buffer) and studio 48 kHz audio via `scripts/soundstage.py --local --stage score|sfx|mix` (all 100% SHA-256 cached).
- **Stage 2 (Assemble, QA & Deliver):** Assemble via `scripts/hero_director.py` (`assemble_edl()`, lossless `-c:v copy`, optional `fps: 24`, `speed_ramp`/`on_twos_15`/`paper_finish`, auto-resynced `at_beat` audio), pass `scripts/tempo_gate.py`, pass the **Mandatory 3-Point Native Review Gate**, verify `0.00/hr` cloud shutdown, and upload to Drive when requested.

## 4. True-3D Spectacle Anchor + Supporting AI & Studio Audio
- **Primary Anchor (Required) — Pure Blender 4.5 Optical/NPR Studio (`blender_native`) & 3D-Guided AI (`i2v_ttm` / `vace_depth_style`):** Real sculpted/CC0 museum 3D models + real physics + 5 impossible camera rigs (`rig_bullet_time_orbit`, `rig_keyhole_portal`, `rig_pano_360_pan`, `rig_dolly_zoom`, `rig_fpv_spline`), Thin-Film/Dispersion glass, animated Gobos, Living Bokeh, Dynamic Paint waves, Toon-Gouache + Freestyle ink.
- **Supporting Organic Beats Only (`i2v_a14b`, `i2v_ti2v_5b`):** Hyper-organic supporting atmosphere beats only (never a standalone flat-2D hero shot). Use `i2v_a14b` (27B MoE, 6-step `Euler` `high_lora_weight=0.75`, symmetric `2×` midpoint RIFE to `30 fps`) on Colab A100 `--high-mem` (`83.5 GB` RAM); use `i2v_ti2v_5b` (`704×1280`, `32+` steps, native `24 fps` 1:1 bypass; `flow_shift=3.0` on T4 `fp16`) on Colab L4 (`53 GB` RAM) or T4 `--high-mem` (`51 GB` RAM).
- **Studio Soundstage (`scripts/soundstage.py`):** `MIT ACE-Step-1.5` chamber score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz Foley mixed locally to `-14.0 LUFS / -1.2 dBTP` (isolated `--stage score|sfx|mix` for Colab, built-in `MPLBACKEND=Agg`, LM fallback VRAM reclaim, and T4 DAC VAE offload guards).

## 5. Open Visual Aesthetics (SSOT in `scripts/cinema_optics.py`)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Vivid `ART_PRINT_PALETTES`; blocks `exhibit-b` bans (`venetian_drift`, room-tone hiss, whooshes, hands, cute props).
- **`optical_nocturne`:** Translucent glass, bioluminescence, jewel caustics, and GPU lens dispersion + dual-pass glow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen.
- **`custom`:** Neutral pass-through preserving any custom reference aesthetic.

## 6. Core Repo Map (Reference)
- **Docs & References:** `HANDBOOK.md`, `README.md`, `references/taste_anchors/` (20 tracked anchors), `references/cinematography_patterns.json` (14 patterns), `references/license_manifest.json` (`16/16` SPDX).
- **6 Core Scripts & Tests:** `scripts/hero_director.py`, `scripts/blender_worker.py`, `scripts/cinema_worker.py`, `scripts/soundstage.py`, `scripts/tempo_gate.py`, `scripts/cinema_optics.py`, `tests/test_cinema_plates.py`.
