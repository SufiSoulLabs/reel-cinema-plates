---
name: reel-cinema-plates
description: "v7.0.1 MANDATORY STEP 0: Before designing/planning/rendering any shot, ALWAYS read HANDBOOK.md + visually inspect pinned references/taste_anchors/ (20 locked anchors + v3 Subject-Free Taste DNA: luminous color-bathed 3D worlds with translucent/refractive craft & intricate organic or geometric detail across ANY subject — nature, water, botanicals, cosmos, objects, landscapes, or architecture — NEVER constrain to architecture, NEVER bleak concrete, pitch-black gloom, flat 2D panels, chunky linocut, muddy brown, Nocturnal Watercolor, or Handmade Diorama!), grade every Stage 0 render side-by-side via make_reference_comparison_strip(), watch sheet_beats.png + qa/review_proxy.mp4 natively, verify 0.00/hr cloud shutdown, and speak plain visual English in chat. 100% Host-Agnostic (Colab L4/T4 `--local` OR Modal) & 100% commercial-clean (16/16 SPDX) 1080x1920 @ 30fps CFR BT.709 Directed Multi-Beat 3D & AI Hero Cinema studio."
---
# `reel-cinema-plates` (`v7.0.1`) — Literally Awe-Inspiring 3D & AI Hero Cinema

> **Ordered strictly by execution priority (1 = do first / never violate, 6 = repo reference).**
> Source of truth: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`).

## 1. Mandatory First Gate (Before Any Design, Prompt, or GPU)
1. **Read `HANDBOOK.md` first** (Sections 1–3: North Star, Calibrated v3 Subject-Free Taste DNA & 6 Laws, and Mandatory Quality Gates) before proposing any visual direction, lighting, or palette.
2. **Inspect pinned taste anchors (`references/taste_anchors/*.jpg`)** via `view_file` — **20 locked anchors** spanning translucent glass, bioluminescence, caustics, rain, mist, porcelain, alabaster, Aerochrome, enamel, and vivid graphic prints.
   - **Calibrated v3 Taste DNA:** Luminous, color-bathed 3D worlds where colored light passes through translucent, refractive, or finely crafted materials across **ANY subject (nature, ocean, botanicals, cosmos, objects, landscapes, or architecture — NEVER constrain to buildings!)**.
   - **NEVER:** Bleak concrete, pitch-black gloom, flat decorative 2D panels, chunky linocut outlines, cute miniatures (`Handmade Diorama`, `Miniature Twilight`), or muddy washes (`Nocturnal Watercolor`, muddy brown).
3. **Mechanically grade every Stage 0 still side-by-side against its target anchor** via `cinema_optics.make_reference_comparison_strip()` and inspect via `view_file` BEFORE launching video GPU renders.
4. **Speak plain visual English in chat:** Describe what the viewer will actually *see and hear* (with pictures). Keep shader/pipeline internals in code and artifacts.

## 2. Non-Negotiable Guardrails (Never Violate)
- **Extraordinary Physics & Aesthetics:** Every 5–10s `1080×1920 @ 30fps CFR BT.709` cut must have real weight, gravity, optics, and tactile craft — zero AI melting, zero raw-`sin()` organic CG, zero synthetic sine-wave audio, and never start an AI video beat on a frozen mid-air splash crown.
- **Mandatory 3-Point Native Review Gate:** Before ANY delivery or Google Drive upload, inspect **all 6 frames/beat on `sheet_beats.png` AND watch `qa/review_proxy.mp4` natively with audio via `view_file`**. If any beat shows a glitch, morph, or floating artifact, do a surgical 1-beat retake (`$0` on unchanged beats via SHA-256 cache).
- **Zero-Burn Cloud Hygiene:** Unconditionally shut down cloud GPUs (`trap cleanup EXIT`) after every run and verify `Usage rate: 0.00/hr` / `Active assignments: 0` (`colab --auth=adc usage` or `modal container list`).
- **100% Commercial-Clean SPDX Lock:** All `16/16` entries in `references/license_manifest.json` MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`, `OFL-1.1`).

## 3. End-to-End 2-Stage Workflow
- **Stage 0 (Plan & Lock Stills):** Pick a pattern from `references/cinematography_patterns.json` (14 patterns), declare CamPilot attributes (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`, `compute_backend`), write observable-physics prompts (zero slop buzzwords, zero literal `"crane"`/`"dolly"`/`"pan"` in text prompts), and pass the `make_reference_comparison_strip()` visual gate.
- **Stage 1 (Host-Agnostic GPU Render — Colab L4 preferred w/ T4 fallback, or Modal):** Render beats via `scripts/cinema_worker.py --local` / `scripts/blender_worker.py --local` (auto `--fast-exit`) and studio 48 kHz audio via `scripts/soundstage.py --local --stage score|sfx|mix` (all 100% SHA-256 cached).
- **Stage 2 (Assemble, QA & Deliver):** Assemble via `scripts/hero_director.py` (`assemble_edl()`, lossless `-c:v copy`, optional `speed_ramp`/`on_twos_15`/`paper_finish`, auto-resynced `at_beat` audio), pass `scripts/tempo_gate.py`, pass the **Mandatory 3-Point Native Review Gate**, verify `0.00/hr` cloud shutdown, and upload to Drive when requested.

## 4. Two Co-Equal Gold Lanes & Studio Audio
- **Lane 1 — Pure Blender 4.5 Optical/NPR Studio (`blender_native`):** Sculpted museum/glass/porcelain/optical/stylized worlds & 180°–360° impossible cameras (`rig_*`, CC0 Poly Haven/AmbientCG/Smithsonian fetchers, Thin-Film/Dispersion glass, animated Gobos, Living Bokeh, Dynamic Paint waves, Toon-Gouache + Freestyle ink).
- **Lane 2 — Blender-as-Director / Locked Keyframe → AI-as-Renderer (`i2v_ti2v_5b`, `i2v_ttm`, `i2v_a14b`, `vace_*`):** Hyper-organic nature, water, petals, mist, rain, and bioluminescence. Pair Stage 0 keyframes (plus optional Blender `ttm_guide` RGB + Object-Index mask) with `Wan2.2-TI2V-5B` (Colab L4/T4) or `Wan2.2-I2V-A14B + TTM` / `Wan2.1-VACE` + MIT RIFE 30/60fps + GPU finish.
- **Studio Soundstage (`scripts/soundstage.py`):** `MIT ACE-Step-1.5` chamber score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz Foley mixed locally to `-14.0 LUFS / -1.2 dBTP` (isolated `--stage score|sfx|mix` for Colab, built-in `MPLBACKEND=Agg` and T4 DAC VAE offload guards).

## 5. Open Visual Aesthetics (SSOT in `scripts/cinema_optics.py`)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Vivid `ART_PRINT_PALETTES`; blocks `exhibit-b` bans (`venetian_drift`, room-tone hiss, whooshes, hands, cute props).
- **`optical_nocturne`:** Translucent glass, bioluminescence, jewel caustics, and GPU lens dispersion + dual-pass glow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen.
- **`custom`:** Neutral pass-through preserving any custom reference aesthetic.

## 6. Core Repo Map (Reference)
- **Docs & References:** `HANDBOOK.md`, `README.md`, `references/taste_anchors/` (20 tracked anchors), `references/cinematography_patterns.json` (14 patterns), `references/license_manifest.json` (`16/16` SPDX).
- **6 Core Scripts & Tests:** `scripts/hero_director.py`, `scripts/blender_worker.py`, `scripts/cinema_worker.py`, `scripts/soundstage.py`, `scripts/tempo_gate.py`, `scripts/cinema_optics.py`, `tests/test_cinema_plates.py`.
