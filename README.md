# `reel-cinema-plates` (`v6.0` — Directed Multi-Beat 3D & AI Hero Cinema)

Decoupled, **100% commercial-clean** (`Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0`) **1080×1920 @ 30fps CFR BT.709** multi-beat hero cinema studio designed for standalone 5–10s hero sequences or drop-in accompaniment for **`SufiSoulLabs/exhibit-b`** and **`SufiSoulLabs/editorial-dossier-studio`** with zero repo coupling.

> **Start Here — Living Best Practices:** Read **[`HANDBOOK.md`](HANDBOOK.md)** for the evolving craft & engineering constitution: *why* every architectural decision exists, which engine to pick per beat, and the Graveyard of traps we tested and retired.

## Open Aesthetic Presets (Default: `graphic_twilight`)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Luminous mid-century matte gouache / silkscreen / watercolor twilight in Prussian-slate, banker's-lamp green, archival paper, warm brass, and crimson. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Stained-glass jewel light beams, obsidian mirror reflections, bioluminescent/Aerochrome accents.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (v6.0 non-destructive curve).
- **`custom`:** Neutral pass-through preserving 100% of any user-chosen aesthetic via reference keyframes + `style_suffix`.

## Concurrent Multi-Engine Architecture (`~2–4 min` End-to-End)
`scripts/hero_director.py` validates multi-beat film grammar (`references/cinematography_patterns.json`) and fans out all three Modal GPU tiers **concurrently**:

| Engine / Tier | Stack | License | Best For |
| :--- | :--- | :---: | :--- |
| **`vace_depth_style`** *(L4 → H100)* | Modal L4 `bpy==4.5.0` 3D animated Mist depth (`~15s`) → H100 `Wan2.1-VACE-14B` + styled Frame-1 reference + RIFE 30fps + PyTorch GPU finish | `Apache-2.0` / `MIT` | Bold 3D camera moves (fly-throughs, swinging gates, rising crane orbits) rendered in 100% cohesive illustrated/painted style |
| **`i2v_a14b`** *(H100)* | `Wan2.2-I2V-A14B` + `LightX2V 4-step` + `PainterI2V` + `MIT NAG` + RIFE 30fps + PyTorch GPU finish | `Apache-2.0` / `MIT` | Single-beat organic living motion (igniting lamps, gliding trains, water ripples) |
| **`blender_native`** *(L4)* | Modal L4 `bpy==4.5.0` Cycles GPU (`OPTIX`/`CUDA`, `Persistent Data`, Adaptive `0.015`, GPU OIDN `RGB_ALBEDO_NORMAL`, `AgX`, GPU Compositor) | `GPL` tool (unrestricted output) | Physically exact 3D optics, mirrors, volumetric lighting, and mechanical geometry |
| **`vace_matchcut` / `vace_3d_project` / `vace_3d_photo`** *(H100)* | Paint-locked portal morphs, static-set Native-30fps Pixel-Space Blend-Back, or sky-aware `DA3MONO-LARGE` single-painting 3D moves | `Apache-2.0` / `MIT` / `CC0-1.0` | Portal bridges, locked matte-painting set extensions, non-Blender 3D parallax |
| **Soundstage** *(L40S)* | `MIT ACE-Step-1.5` chamber score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley (`-14.0 LUFS`, auto `video_dur + 0.5s` pad guard) | `MIT` / `Apache-2.0` | 3-scale beat-locked stereo score + diegetic Foley |

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Direct a multi-beat hero sequence (concurrent L4 + H100 + L40S + Rough Cut + tempo_gate QA)
.venv/bin/python scripts/hero_director.py hero_sequence.json --out-dir outputs/hero

# 2. Fast <2s CPU Fine Cut after inspecting sheet_beats.png & watching the Rough Cut MP4
.venv/bin/python scripts/hero_director.py outputs/hero/edl.json --reassemble --out-dir outputs/hero

# 3. Standalone QA on any rendered MP4 ($0.00 CPU, pure FFmpeg + NumPy + PIL)
.venv/bin/python scripts/tempo_gate.py outputs/hero/hero_master.mp4 --out-dir outputs/hero/qa
```

## Documentation & License Hygiene
- **[`HANDBOOK.md`](HANDBOOK.md):** Living craft & engineering best practices, engine selection guide, Graveyard of retired traps, and version evolution ledger.
- **[`SKILL.md`](SKILL.md):** Agent execution contract (Stage 0 → Stage 1 → Stage 2 mandatory review).
- **[`references/cinematography_patterns.json`](references/cinematography_patterns.json):** 6 curated multi-shot film-grammar patterns.
- **[`references/license_manifest.json`](references/license_manifest.json):** 100% commercial-clean SPDX ledger (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`), enforced by `tests/test_cinema_plates.py`.
