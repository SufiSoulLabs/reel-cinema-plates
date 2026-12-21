# `reel-cinema-plates` (`v6.1` — Directed Multi-Beat 3D & AI Hero Cinema)

Lean, decoupled, **100% commercial-clean** (`Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0`) **1080×1920 @ 30fps CFR BT.709** multi-beat hero cinema studio (~2,500 LOC across 6 core scripts) built for standalone 5–10s hero sequences or drop-in accompaniment for **`SufiSoulLabs/exhibit-b`** and **`SufiSoulLabs/editorial-dossier-studio`** with zero repo coupling.

> **Start Here — Living Best Practices & Anti-AI-Slop Constitution:** Read **[`HANDBOOK.md`](HANDBOOK.md)** for the 7 practitioner rules against synthetic AI slop, *why* every architectural decision exists, which engine to pick per beat, and the Graveyard of retired traps.

## Open Aesthetic Presets (SSOT in `scripts/cinema_optics.py`)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Luminous mid-century matte gouache / silkscreen / watercolor twilight in Prussian-slate, banker's-lamp green, archival paper, warm brass, and crimson. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Stained-glass jewel light beams, obsidian mirror reflections, bioluminescent/Aerochrome accents.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (v6.1 non-destructive curve + subtle organic paper/canvas micro-grain).
- **`custom`:** Neutral pass-through preserving 100% of any user-chosen aesthetic via reference keyframes + `style_suffix`.

## 4-Way Parallel Multi-Engine Architecture (`~2–4 min` End-to-End, 100% SHA-256 Cached)
`scripts/hero_director.py` enforces multi-beat film grammar (`references/cinematography_patterns.json`) + Anti-AI-Slop prompt linting and fans out all 4 cloud lanes **simultaneously**:

| Engine / Lane | Stack | License | Best For |
| :--- | :--- | :---: | :--- |
| **`i2v_a14b`** *(H100 Lane 1)* | `Wan2.2-I2V-A14B` + `LightX2V 4-step` + `PainterI2V 1.18` + `MIT NAG` + smart beat frame sizing + RIFE 30fps + SSOT PyTorch GPU finish & organic micro-grain | `Apache-2.0` / `MIT` | Pixel-exact hand-inked mechanisms and organic living motion (igniting lamps, gliding trains, water ripples) |
| **`vace_depth_style`** *(L4 → H100 Lane 2)* | Modal L4 `bpy==4.5.0` 3D animated Mist depth (`~15s`, SHA-256 cached) → H100 `Wan2.1-VACE-14B` + styled Frame-1 reference + RIFE 30fps + GPU finish | `Apache-2.0` / `MIT` | Bold 3D camera moves inside **dense architectural enclosures** (vaulted tunnels, gates, colonnades) |
| **`vace_matchcut`** *(H100 Lane 2)* | Paint-locked 1-to-1 First+Last keyframe portal bridge (`reference_images=[img_a, img_b]`) | `Apache-2.0` / `MIT` | Continuous-illusion portal transitions (mirrors, windows, archways) |
| **`blender_native`** *(Modal L4 Lane)* | Modal L4 `bpy==4.5.0` Cycles GPU (`OPTIX`/`CUDA`, `Persistent Data`, Adaptive `0.015`, GPU OIDN `RGB_ALBEDO_NORMAL`, `AgX`, GPU Compositor, SHA-256 cached) | `GPL` tool (unrestricted output) | Physically exact 3D optics, mirrors, volumetric lighting, and mechanical precision |
| **Soundstage** *(Modal L40S Lane)* | `MIT ACE-Step-1.5` chamber score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley (`-14.0 LUFS`, auto `video_dur + 0.5s` pad guard, SHA-256 cached) | `MIT` / `Apache-2.0` | 3-scale beat-locked stereo score + diegetic Foley |

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Direct a multi-beat hero sequence (4-way parallel L4 + H100 A14B + H100 VACE + L40S + Rough Cut + tempo_gate QA)
.venv/bin/python scripts/hero_director.py hero_sequence.json --out-dir outputs/hero

# 2. Fast <2s lossless CPU Fine Cut after inspecting sheet_beats.png & watching the Rough Cut MP4
.venv/bin/python scripts/hero_director.py outputs/hero/edl.json --reassemble --out-dir outputs/hero

# 3. Standalone QA on any rendered MP4 ($0.00 CPU, pure FFmpeg + NumPy + PIL)
.venv/bin/python scripts/tempo_gate.py outputs/hero/hero_master.mp4 --out-dir outputs/hero/qa
```

## Documentation & License Hygiene
- **[`HANDBOOK.md`](HANDBOOK.md):** Living craft & engineering best practices, Anti-AI-Slop Constitution, engine selection guide, Graveyard of retired traps, and Evolution Ledger.
- **[`SKILL.md`](SKILL.md):** Agent execution contract (Stage 0 → Stage 1 → Stage 2 mandatory review).
- **[`references/cinematography_patterns.json`](references/cinematography_patterns.json):** 6 curated multi-shot film-grammar patterns.
- **[`references/license_manifest.json`](references/license_manifest.json):** 100% commercial-clean SPDX ledger (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`), enforced by `tests/test_cinema_plates.py`.
