---
name: reel-cinema-plates
description: "v7.0 MANDATORY STEP 0: Before designing/planning/rendering any shot, ALWAYS read HANDBOOK.md + visually inspect pinned references/taste_anchors/ (20 locked anchors + v3 Subject-Free Taste DNA: luminous color-bathed 3D worlds with translucent/refractive craft & intricate organic or geometric detail across ANY subject — nature, water, botanicals, cosmos, objects, landscapes, or architecture — NEVER constrain to architecture, NEVER bleak concrete, pitch-black gloom, flat 2D panels, chunky linocut, muddy brown, Nocturnal Watercolor, or Handmade Diorama!), grade every Stage 0 render side-by-side via make_reference_comparison_strip(), and speak plain visual English in chat. 100% Host-Agnostic (Colab T4/L4/A100 `--local` OR Modal) & 100% commercial-clean (16/16 Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Directed Multi-Beat 3D & AI Hero Cinema studio."
---
# `reel-cinema-plates` (`v7.0`) — Literally Awe-Inspiring 3D & AI Hero Cinema

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`; sync via `update_skill` whenever evolving the repo).

## MANDATORY STEP 0 — Anti-Amnesia & Visual Taste Gate (Run FIRST Every Session / After Any Compaction!)
1. **Read `HANDBOOK.md` first** (especially Section 0 Founder Mandate, Section 4 Calibrated v3 Subject-Free Visual Taste DNA & `v7.0` 6 Laws of Literally Awe-Inspiring Hero Shots, and Section 6 Graveyard) before proposing ANY visual fix, lighting change, or color palette.
2. **Inspect pinned visual anchors (`references/taste_anchors/*.jpg`)** via `view_file` before designing — **20 locked anchors** spanning luminous graphic prints, translucent glass/alabaster/celadon, caustics, rain, mist, bioluminescence, and Aerochrome. **Calibrated v3 Taste DNA:** luminous color-bathed 3D worlds where colored light passes through translucent/refractive/fine-crafted forms across **ANY subject (nature, ocean, botanicals, cosmos, objects, landscapes, or architecture — NEVER constrain to buildings!)** — **NEVER bleak concrete, pitch-black gloom, flat 2D decorative panels, chunky outlines, cute miniatures, or muddy washes.**
3. **Mechanically grade every Stage 0 render side-by-side against its Target Taste Anchor** using `cinema_optics.make_reference_comparison_strip()` before showing the user or committing to full-video rendering.
4. **Plain Visual English in Chat:** Describe aesthetic choices and fixes by what the user will actually *see* on screen (and show pictures). Keep shader/pipeline internals inside code and plan docs.

## Primary Mission
Produce **literally awe-inspiring, marvel-worthy** 5–10 second `1080×1920 @ 30fps CFR BT.709` multi-beat hero sequences — **extraordinary in physics AND extraordinary in aesthetics** (standalone or drop-in for `SufiSoulLabs/exhibit-b` / `editorial-dossier-studio`) — with zero AI melting, zero raw-`sin()` plastic CG, zero synthetic sine-wave audio, and zero idle cloud burn.

## Two Co-Equal Gold Lanes (Never Force One Tool Where It Compromises the Look)
- **Lane 1 — Pure Blender 4.5 Optical/NPR Studio (`blender_native` on Colab T4 `--local` OR Modal L4):** Best for sculpted museum/glass/porcelain/optical/stylized worlds & 180°–360° impossible cameras. Use real CC0 assets (`fetch_smithsonian_cc0`, `fetch_polyhaven_cc0`, `fetch_polyhaven_hdri_cc0`, `fetch_ambientcg_cc0`), `make_thin_film_glass_material()` (Thin-Film Interference + RGB Spectral Dispersion), animated `make_gobo_light()` (`water_caustics`, `rose_window`, `lattice_lace`), `add_living_bokeh_particles()` (4-Layer Living Depth), `add_dynamic_paint_water()`, `make_gouache_material(..., style="graphic_toon")`, and GPU Compositor optical lens dispersion + glow.
- **Lane 2 — Blender-as-Director → AI-as-Renderer (`i2v_ttm` / `vace_depth_style` on Colab L4/A100 `--local`, T4 `i2v_ti2v_5b`, OR Modal H100):** Best for hyper-organic nature, living bioluminescence, petals, mist, rain, and lush painterly silk. Block exact 3D camera + physics + Object-Index mask in Blender (`mode="ttm_guide"`), lock a breathtaking Stage 0 Frame 1 matching `references/taste_anchors/`, and drive `Wan2.2-I2V-A14B + TTM` (`0.00 GB` extra weights) or `Wan2.1-VACE`.

## Visual Aesthetics (Open — Never Locked to One Look)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Crisp, vivid palettes from `ART_PRINT_PALETTES` (20 locked anchors) with bright lit planes, jewel-colored shadows, and blank prop surfaces. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Luminous translucent glass, bioluminescence, stained-glass jewel light beams, animated water caustics, and subtle optical lens dispersion + dual-pass glow inside deep indigo/teal shadow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (non-destructive curve + subtle organic paper/canvas micro-grain).
- **`custom` (Open Aesthetic Mode):** Neutral pass-through preserving 100% of any user-chosen aesthetic via `style_suffix` + reference keyframes.

## Industry-Standard 2-Stage Workflow (Mandatory)

### Stage 0 — Plan with Real Film Grammar + Side-by-Side Anchor Still Gate
1. **Pick a multi-shot pattern** from `references/cinematography_patterns.json` (14 patterns) and declare constrained camera attributes (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`, `compute_backend: "colab"|"local"|"modal"`). Cut on physical energy peaks (`hard_cut`/`match_cut` on serene optical worlds rather than forcing smear bridges everywhere).
2. **Inspect cheap previews side-by-side against `references/taste_anchors/` first:** Stitch every Stage 0 keyframe next to its target anchor via `make_reference_comparison_strip()` and inspect via `view_file` BEFORE rendering full motion.

### Stage 1 — 100% Host-Agnostic GPU Render (Colab `--local` OR Modal, 100% SHA-256 Cached)
- **`scripts/blender_worker.py` (`bpy==4.5.0`, `--local` auto-enables `--fast-exit` `os._exit(0)` deadlock guard):** Cycles `OPTIX`/`CUDA`, Persistent Data, GPU OIDN, `AgX`, CC0 Poly Haven/AmbientCG/Smithsonian fetchers, Thin-Film glass, animated optical Gobos, Living Bokeh particles, Dynamic Paint waves, Graphic Toon-Gouache NPR, 5 impossible-camera rigs, `ttm_guide` dual RGB+Mask export.
- **`scripts/cinema_worker.py` (`--local` VRAM-aware `detect_gpu_tier()` across Colab T4/L4/A100 OR Modal H100):** `i2v_ttm` (Real 3D Blender `ttm_guide` → `Wan2.2-I2V-A14B` Dual-Clock Denoising, `0.00 GB` extra weights), `i2v_a14b` (`slowmo_fix`/`base_hq`), `i2v_ti2v_5b` (`Apache-2.0 Wan2.2-TI2V-5B`, T4 16GB friendly), `vace_depth_style`, `vace_matchcut`, 30/60fps MIT RIFE v4.26 + GPU finish.
- **`scripts/soundstage.py` (`--local` sequential single-GPU Colab T4 OR Modal L40S, SHA-256 cached):** `MIT ACE-Step-1.5` (`<4 GB VRAM`) original 48 kHz film score + `Apache-2.0 MOSS-SoundEffect-v2.0` (`~7 GB VRAM`, T4 `fp16` / L4+ `bf16`) 48 kHz stereo Foley with symbolic `"at_beat": "<key>", "offset_s": -0.25` J/L-cut cues (`-14.0 LUFS / -1.2 dBTP`, auto pad guard).

### Stage 2 — Rough Cut → Mandatory 6-Frame/Beat & Native Video Review → Fine Cut (`< 2s` CPU)
1. `hero_director.py` writes `edl.json` and assembles via `assemble_edl()` (smooth $C^\infty$ `speed_ramp`, optional 4-frame optical bridges, `on_twos_15` cadence, optional `paper_finish=True`, lossless `-c:v copy` concat, automatic symbolic `at_beat` audio resync).
2. `scripts/tempo_gate.py` (`$0.00` CPU, zero `cv2`) verifies flow, cuts, dead seconds, symmetry, sharpness, audio parity, renders **6 frames/beat (`0%..100%`) `sheet_beats.png`**, and encodes `qa/review_proxy.mp4` (`<= 4 MB`).
3. **Mandatory 3-Point Visual Review Gate:** Inspect **all 6 frames/beat on `sheet_beats.png` AND watch `qa/review_proxy.mp4` natively via `view_file`** before ANY delivery or Drive upload.
4. **Cloud Hygiene Gate:** Unconditionally shut down cloud GPUs and verify `Usage rate: 0.00/hr` / `0` active assignments (`colab --auth=adc usage` or `modal container list`) before finishing.

## Strict 100% Commercial-Clean SPDX Lock
Every entry in `references/license_manifest.json` (`16/16`) MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Lean 6-Module Core & References
- `HANDBOOK.md`, `references/taste_anchors/` (20 tracked anchors), `references/cinematography_patterns.json`, `references/license_manifest.json` (16/16).
- `scripts/hero_director.py`, `scripts/blender_worker.py`, `scripts/cinema_worker.py`, `scripts/soundstage.py`, `scripts/tempo_gate.py`, `scripts/cinema_optics.py`.
