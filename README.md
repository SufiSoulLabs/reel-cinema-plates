# `reel-cinema-plates` (`v2.0` — Standalone 35mm Cinema Studio)

Standalone, 100% commercial-clean (`Apache-2.0` / `MIT` / `BSD-3-Clause`) **1080×1920 @ 30fps CFR BT.709** cinema studio for short-form Reels, Shorts, TikToks, and standalone 20–60s short films.

Use its outputs either **standalone** (complete with frame-locked neural Foley, original 48 kHz film score, 3D depth-occluded optical-bokeh titles, and digitized Kodak 35mm print-stock emulsion) OR drop its MP4 plates into any Reel workflow (`editorial-dossier-studio`, `social-media-video-agent`, DaVinci/Premiere) with zero repo coupling.

## Four Verified Video Engines (1 Warm Modal H100 Boot)
All weights cache once on persistent Modal Volume `blender-vace-model-cache` and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Pipeline | License | Batched Cost / Shot | Best For |
| --- | --- | --- | ---: | --- |
| `i2v_a14b` *(Flagship)* | `Wan2.2-I2V-A14B` (27B MoE) + `lightx2v/Wan2.2-Distill-Loras` 4-step high/low LoRAs | `Apache-2.0` | `~$0.05` | Hero 35mm cinema shots (hands, faces, fluids, rain, atmospheric lighting) |
| `vace_depth` | Headless Blender 4.0.2 camera rig (`$0.00` CPU) + Dual Refs -> `Wan2.1-VACE-14B` + `LightX2V` 6-step | `Apache-2.0` | `~$0.05` (`~$0.16` 720p) | Impossible camera hooks (window dives, 180° orbits, god's-eye pullbacks) |
| `vace_matchcut` | First+Last frame locked `Wan2.1-VACE-14B` + `LightX2V` 6-step (33f -> 41f eased swoop) | `Apache-2.0` | `~$0.07` | Seamless single-take camera swoops bridging two spatially aligned shots |
| `i2v` *(Lightweight)* | `Wan2.2-TI2V-5B` 20-step native `704×1280 @ 24fps` | `Apache-2.0` | `~$0.07` | Fast fallback / rapid lookdev |

Every clip finishes inside the same H100 container through **MIT RIFE v4.26** (`30fps`) + **BSD-3-Clause RealESRGAN_x2plus** (`1080×1920`) -> `yuv420p` BT.709 MP4.

## Cinema Soundstage (`scripts/soundstage.py`, 100% `MIT`)
- **Frame-Locked Diegetic Foley:** [`hkchengrex/MMAudio`](https://github.com/hkchengrex/MMAudio) (`large_44k_v2`, `MIT`) watches each silent clip frame-by-frame and synthesizes synchronized pouring water, rain on glass, footsteps, and room tone on Modal `L40S` (`<$0.01/clip`).
- **Original 48 kHz Film Score:** [`ACE-Music/ACE-Step-1.5`](https://github.com/ACE-Music/ACE-Step-1.5) (`MIT`) generates studio instrumental cinema scores in `<2s` on Modal `L40S` (`<$0.01/film`).
- **Broadcast Cinema Mix (`$0.00` local):** Crossfades shot-aligned Foley with the original score and applies two-pass EBU R128 loudness normalization (`-14.0 LUFS`, `-1.2 dBTP`).

## `$0.00` Local Physical Finishing
- **[`scripts/film_emulsion.py`](scripts/film_emulsion.py):** Genuine digitized **Kodak Vision3 500T 5219 -> Kodak Vision 2383** and **Kodak 250D 5207 -> 2383** `.cube` 3D LUTs (baked from `MIT` [`JanLohse/spectral_film_lut`](https://github.com/JanLohse/spectral_film_lut)) + dual-radius red-layer base-reflection halation + 35mm organic silver-halide grain + lens vignette.
- **[`scripts/depth_title.py`](scripts/depth_title.py):** 3D depth-occluded + optical shallow-DOF bokeh title fly-throughs projected via exact Blender camera matrices & linear Mist Z-depth.
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py):** Full-bleed-to-framed-plate morphs, soft paper contact shadows, contact-strip verification, and BT.709 `30fps` CFR probing.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Generate 1080p@30fps cinema plates (SHA-256 cached)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Generate MMAudio frame-synced Foley + ACE-Step-1.5 score + -14 LUFS master WAV
.venv/bin/python scripts/soundstage.py soundstage.json --out-dir outputs/audio/

# 3. Apply Kodak 5219 -> 2383 spectral print emulsion + red halation + mux master audio ($0.00)
.venv/bin/python scripts/film_emulsion.py outputs/raw_cut.mp4 outputs/final_35mm.mp4 \
  --audio outputs/audio/master_cinema_audio.wav --stock kodak_500t_2383
```

## Commercial-Clean License Audit
All 10 bundled models & LUT generators are audited in [`references/license_manifest.json`](references/license_manifest.json) (`Apache-2.0`, `MIT`, `BSD-3-Clause`).
