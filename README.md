# `reel-cinema-plates` (`v8.4` — 3D-Directed Multi-Beat & One-Take Hero Cinema)

Decoupled, **100% commercial-clean** (`17/17` core `Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0` + isolated optional `<$10M/yr` `LTX-2.5` / `WanGP` community entries) and **100% host-agnostic** (Google Colab `T4 --high-mem` / `L4` / `A100` `--local` OR Modal) **1080×1920 @ 24/30fps CFR BT.709** hero cinema studio built across 6 core modules for standalone 5–10s hero shots or drop-in accompaniment for **`SufiSoulLabs/exhibit-b`** and **`SufiSoulLabs/editorial-dossier-studio`**.

> **Start Here — Living Craft Handbook & Rebuild Blueprint:** Read **[`HANDBOOK.md`](HANDBOOK.md)** — including **Section 2 (Zero-to-Cinema Rebuild Blueprint)** to jump straight to our winning 4-piece stack and 10 rules from scratch, our locked Quality Floors (`v8.2.2` Scenic Orbit + `v8.4` Kinetic One-Take), the True-3D Hero Spectacle Hard Gate, 20 locked visual taste anchors (`references/taste_anchors/`), and the Graveyard of retired traps. Pair with **[`references/directing_playbook.md`](references/directing_playbook.md)** before designing any shot.

## 3D-Directed Cinema Stack (100% SHA-256 Cached)
`scripts/hero_director.py` enforces the **True-3D Hero Spectacle Hard Gate** (flat 2D photo-animation alone is hard-rejected; raw primitive-only Python Blender never ships as final plastic CG), validates 14 multi-beat film-grammar patterns (`references/cinematography_patterns.json`), lints prompts (zero buzzwords or camera-rig homonyms), and dispatches on Colab/local GPU (`--backend colab`) or Modal (`--backend modal`):

| Engine | Stack | License | Best For |
| :--- | :--- | :---: | :--- |
| **`ltx25_layout`** *(Primary 3D→Film)* | Blender 4.5 multi-tone `clay_layout` (`tag_clay_role`) + pixel-aligned start/end bookends → auto **`WanGP` `INT8 ConvRot`** on Colab `T4 --high-mem` (`--attention sdpa`, zero `HF_TOKEN`; auto `VGI~` tiled Phase-2 + `TE` bookends for 169f unbroken one-takes) or native `ltx_pipelines --chunked` on `A100`/`L4`, preserving native 48 kHz synced audio | Optional Community (`<$10M/yr` free) | Axis-breaking 180°–360° orbits, banking arc-length FPV, unbroken 7s+ chase one-takes, and tactile film-grade materials |
| **`vace_depth_style` / `i2v_ttm`** *(Unrestricted 3D→AI)* | Auto-calibrated Blender `depth_canny` → `Wan2.1-VACE-14B` (`base_hq`, 20st `CFG=5.0`) or `ttm_guide` RGB+Mask → `Wan2.2` Dual-Clock TTM (`0.00 GB` extra weights) | `Apache-2.0` / `MIT` | 100% Apache-2.0 3D-locked style transfer, portal match-cuts (`vace_matchcut`), and exact 3D physics |
| **`blender_native`** *(Pure CC0 3D)* | `bpy==4.5.0` Cycles GPU (`OPTIX`/`CUDA`, Persistent Data, GPU OIDN, `AgX`, `--fast-exit`), Thin-Film glass, animated Gobos, Living Bokeh, Dynamic Paint, Toon-Gouache NPR, **6 impossible-camera rigs** (`keyhole_portal`, `pano_360_pan`, `bullet_time_orbit`, `dolly_zoom`, `fpv_spline`, `chase_follow`), Frame-1 SAT OBB overlap + rigid-body pre-flight & motion telemetry, zero-key CC0 fetchers (Poly Haven, AmbientCG, Smithsonian 3D) | `GPL` tool (`CC0-1.0` assets) | Museum-grade optical/refraction showcases backed by real CC0 `.glb` scans & 3D clay layout direction |
| **Soundstage** *(48 kHz Stereo Audio)* | `MIT ACE-Step-1.5` chamber score + `Apache-2.0 MOSS-SoundEffect-v2.0` Foley (`--local`, `--stage score\|sfx\|mix`, `-14.0 LUFS` two-pass loudnorm, symbolic `at_beat` J/L-cut sync) — or preserve `LTX-2.5` native 48 kHz synced audio (with `80ms` `acrossfade` on `seamless_chain`) | `MIT` / `Apache-2.0` | Beat-locked film score + diegetic Foley |

## Open Aesthetic Presets (SSOT in `scripts/cinema_optics.py`)
- **`graphic_twilight`** *(Default, `exhibit_b_safe=True` auto-enforced)* — Vivid palettes from `ART_PRINT_PALETTES` (20 locked taste anchors); blocks `exhibit-b` bans (`venetian_drift`, room-tone hiss, whooshes, hands, cute props).
- **`optical_nocturne`** — Translucent glass, bioluminescence, jewel caustics, and GPU Compositor lens dispersion + dual-pass glow.
- **`noir_painted`** — Matte opaque gouache & dry oil on rough linen.
- **`custom`** — Neutral pass-through preserving any custom reference style.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Direct a multi-beat or unbroken one-take sequence on Colab/local GPU (or omit --backend colab for Modal)
.venv/bin/python scripts/hero_director.py hero_sequence.json --out-dir outputs/hero --backend colab

# (stops before any GPU work if an input is missing; exits non-zero with status QA_FAIL when the finished film fails QA)

# 2. Fast <2s lossless CPU Fine Cut after inspecting sheet_beats.png & qa/review_proxy.mp4
.venv/bin/python scripts/hero_director.py outputs/hero/edl.json --reassemble --out-dir outputs/hero   # add --qa to re-run the tempo gate too

# 3. Standalone QA on any rendered MP4 ($0.00 CPU — pure FFmpeg + NumPy + PIL; generates seams_audit.png on cuts)
.venv/bin/python scripts/tempo_gate.py outputs/hero/hero_master.mp4 --out-dir outputs/hero/qa --require-audio
```

## Core Layout
- **Docs & References:** [`HANDBOOK.md`](HANDBOOK.md), [`SKILL.md`](SKILL.md), [`references/directing_playbook.md`](references/directing_playbook.md), `references/taste_anchors/` (20 locked anchors), `references/floor_v82_celadon_orbit_sheet.jpg` & `references/floor_v84_one_take_bullet_sheet.jpg` (locked quality floors), [`references/cinematography_patterns.json`](references/cinematography_patterns.json) (14 patterns), [`references/license_manifest.json`](references/license_manifest.json) (`17/17` core SPDX + optional community + excluded models).
- **6 Core Scripts:** `scripts/hero_director.py`, `scripts/blender_worker.py`, `scripts/cinema_worker.py`, `scripts/soundstage.py`, `scripts/tempo_gate.py`, `scripts/cinema_optics.py`.
- **Tests:** `tests/test_cinema_plates.py` (unit & integration), `tests/test_delivery_fixes.py` (frame, seam & sound continuity) and `tests/test_render_fixes.py` (camera rigs, colour, caching; also renders real Blender chunks when `bpy==4.5.0` is installed on Python 3.11).
