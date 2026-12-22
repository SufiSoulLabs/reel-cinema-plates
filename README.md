# `reel-cinema-plates` (`v7.0` — Directed Multi-Beat 3D & AI Hero Cinema)

Decoupled, **100% commercial-clean** (`16/16` `Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0`) and **100% host-agnostic** (Google Colab T4/L4/A100 `--local` OR Modal) **1080×1920 @ 30fps CFR BT.709** multi-beat hero cinema studio built across 6 core modules for standalone 5–10s hero sequences or drop-in accompaniment for **`SufiSoulLabs/exhibit-b`** and **`SufiSoulLabs/editorial-dossier-studio`**.

> **Start Here — Living Craft & Engineering Handbook:** Read **[`HANDBOOK.md`](HANDBOOK.md)** for the Founder Mandate, the 7 Anti-AI-Slop rules, the 6 Laws of Literally Awe-Inspiring Hero Shots, our 20 locked visual taste anchors (`references/taste_anchors/`), and the Graveyard of retired traps.

## Two Co-Equal Gold Lanes (100% SHA-256 Cached)
`scripts/hero_director.py` validates multi-beat film grammar (`references/cinematography_patterns.json`, 14 patterns) + Anti-AI-Slop prompt linting and dispatches sequentially on a single Colab/local GPU (`--backend colab`) or concurrently on Modal (`--backend modal`):

| Lane / Engine | Stack | License | Best For |
| :--- | :--- | :---: | :--- |
| **`blender_native`** *(Lane 1 — Pure 3D)* | `bpy==4.5.0` Cycles GPU (`OPTIX`/`CUDA`, Persistent Data, GPU OIDN, `AgX`, `--fast-exit` Linux deadlock guard), Thin-Film/Dispersion glass, animated Gobos, Living Bokeh, Dynamic Paint waves, Toon-Gouache NPR, 5 impossible-camera rigs, zero-key CC0 fetchers (Poly Haven, AmbientCG, Smithsonian 3D) | `GPL` tool (`CC0-1.0` assets) | Sculpted optical/glass/porcelain/stylized worlds & 180°–360° impossible cameras |
| **`i2v_ttm` / `i2v_ti2v_5b`** *(Lane 2 — 3D→AI Hybrid)* | Blender 4.5 `ttm_guide` RGB + Object-Index Mask → `Wan2.2-I2V-A14B` or T4-friendly `Wan2.2-TI2V-5B` with training-free ICLR 2026 Dual-Clock TTM (`0.00 GB` extra weights) + MIT RIFE 30/60fps + GPU finish | `Apache-2.0` / `MIT` | Exact 3D physics & camera choreography inside lush organic/painterly AI aesthetics |
| **`i2v_a14b` / `vace_*`** *(AI Hero & Portals)* | `Wan2.2-I2V-A14B` (`slowmo_fix` / `base_hq` + `MIT NAG`) and `Wan2.1-VACE-14B` (`vace_depth_style` / `vace_matchcut`) with `detect_gpu_tier()` VRAM routing | `Apache-2.0` / `MIT` | Illustrated hero keyframes, organic motion, dense architectural fly-throughs, portal match-cuts |
| **Soundstage** *(48 kHz Stereo Audio)* | `MIT ACE-Step-1.5` chamber score + `Apache-2.0 MOSS-SoundEffect-v2.0` Foley (`--local`, `--stage score\|sfx\|mix`, T4 low-VRAM guard, `-14.0 LUFS` two-pass loudnorm, symbolic `at_beat` J/L-cut sync) | `MIT` / `Apache-2.0` | Beat-locked stereo film score + diegetic Foley |

## Open Aesthetic Presets (SSOT in `scripts/cinema_optics.py`)
- **`graphic_twilight`** *(Default, `exhibit_b_safe=True` auto-enforced)* — Vivid palettes from `ART_PRINT_PALETTES` (20 locked taste anchors); blocks `exhibit-b` bans (`venetian_drift`, room-tone hiss, whooshes, hands, cute props).
- **`optical_nocturne`** — Translucent glass, bioluminescence, jewel caustics, and GPU Compositor lens dispersion + dual-pass glow.
- **`noir_painted`** — Matte opaque gouache & dry oil on rough linen.
- **`custom`** — Neutral pass-through preserving any custom reference style.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Direct a multi-beat hero sequence on Colab/local GPU (or omit --backend colab for Modal)
.venv/bin/python scripts/hero_director.py hero_sequence.json --out-dir outputs/hero --backend colab

# 2. Fast <2s lossless CPU Fine Cut after inspecting sheet_beats.png & qa/review_proxy.mp4
.venv/bin/python scripts/hero_director.py outputs/hero/edl.json --reassemble --out-dir outputs/hero

# 3. Standalone QA on any rendered MP4 ($0.00 CPU — pure FFmpeg + NumPy + PIL)
.venv/bin/python scripts/tempo_gate.py outputs/hero/hero_master.mp4 --out-dir outputs/hero/qa
```

## Core Layout
- **Docs & References:** [`HANDBOOK.md`](HANDBOOK.md), [`SKILL.md`](SKILL.md), `references/taste_anchors/` (20 locked anchors), [`references/cinematography_patterns.json`](references/cinematography_patterns.json) (14 patterns), [`references/license_manifest.json`](references/license_manifest.json) (`16/16` commercial-clean SPDX).
- **6 Core Scripts:** `scripts/hero_director.py`, `scripts/blender_worker.py`, `scripts/cinema_worker.py`, `scripts/soundstage.py`, `scripts/tempo_gate.py`, `scripts/cinema_optics.py`.
- **Tests:** `tests/test_cinema_plates.py`.
