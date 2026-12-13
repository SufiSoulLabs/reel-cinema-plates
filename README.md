# `reel-cinema-plates` (`v3.0` — Standalone 35mm Cinema Studio)

Standalone, 100% commercial-clean (`Apache-2.0` / `MIT` / `BSD-3-Clause`) **1080×1920 @ 30fps CFR BT.709** cinema studio for short-form Reels, Shorts, TikToks, and standalone 20–60s short films.

Use its outputs either **standalone** (complete with J-cut/L-cut neural Foley, original 48 kHz film score, universal 3D depth-occluded titles on any clip, and digitized Kodak 35mm optics) OR drop its MP4 plates into any Reel workflow (`editorial-dossier-studio`, `social-media-video-agent`, DaVinci/Premiere) with zero repo coupling.

## Four Verified Video Engines (1 Warm Modal H100 Boot + Smart Cost Routing)
All weights cache once on persistent Modal Volume `blender-vace-model-cache` (pre-warmed on cheap CPU via `warm_model_cache_cpu`), and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Pipeline | License | Batched Cost / Shot | Best For |
| --- | --- | --- | ---: | --- |
| `i2v_a14b` *(Flagship)* | `Wan2.2-I2V-A14B` (27B MoE) + `lightx2v/Wan2.2-Distill-Loras` 4-step high/low LoRAs | `Apache-2.0` | `~$0.03` (`framed_plate`) / `~$0.10` (`hero_full`) | Hero 35mm cinema shots & editorial inset plates (hands, faces, fluids, rain) |
| `vace_depth` | Headless Blender 4.0.2 camera rig (`$0.00` CPU) + Dual Refs -> `Wan2.1-VACE-14B` + `LightX2V` 6-step | `Apache-2.0` | `~$0.05` (`~$0.16` 720p) | Impossible camera hooks (window dives, 180° orbits, god's-eye pullbacks) |
| `vace_matchcut` | First+Last frame locked `Wan2.1-VACE-14B` + `LightX2V` 6-step (33f -> 41f eased swoop) | `Apache-2.0` | `~$0.07` | Seamless single-take camera swoops bridging two spatially aligned shots |
| `i2v` *(Lightweight)* | `Wan2.2-TI2V-5B` 20-step native `704×1280 @ 24fps` | `Apache-2.0` | `~$0.07` | Fast fallback / rapid lookdev |

Set `"role": "framed_plate"` on editorial inset plates to cut H100 GPU spend by ~60% (`480×832` -> upscaled cleanly inside the container via **MIT RIFE v4.26** `30fps` + **BSD-3-Clause RealESRGAN_x2plus** `1080×1920`).

## Cinema Soundstage (`scripts/soundstage.py`, 100% `MIT`)
- **Frame-Locked Diegetic Foley:** [`hkchengrex/MMAudio`](https://github.com/hkchengrex/MMAudio) (`large_44k_v2`, `MIT`) watches each silent clip frame-by-frame and synthesizes synchronized pouring water, rain on glass, footsteps, and room tone on Modal `L40S` (`<$0.01/clip`).
- **Original 48 kHz Film Score:** [`ACE-Music/ACE-Step-1.5`](https://github.com/ACE-Music/ACE-Step-1.5) (`MIT`) generates studio instrumental cinema scores in `<2s` on Modal `L40S` (`<$0.01/film`).
- **Movie J-Cut / L-Cut Broadcast Mix (`$0.00` local):** Supports overlapping `lead_s` (J-cut pre-roll) and `tail_s` (L-cut overhang) + warm analog low-shelf glue + two-pass EBU R128 loudness normalization (`-14.0 LUFS`, `-1.2 dBTP`).

## `$0.00` Local Physical Finishing & Universal 3D Titles
- **[`scripts/film_emulsion.py`](scripts/film_emulsion.py):** Genuine digitized **Kodak Vision3 500T 5219 -> Kodak Vision 2383** and **Kodak 250D 5207 -> 2383** `.cube` 3D LUTs (baked from `MIT` [`JanLohse/spectral_film_lut`](https://github.com/JanLohse/spectral_film_lut)) + dual-radius red-layer base-reflection halation + **luminance-modulated midtone/shadow silver-halide grain** + **sub-pixel Panavision 35mm gate weave** + **subtle corner chromatic aberration** + lens vignette.
- **[`scripts/video_depth.py`](scripts/video_depth.py) + [`scripts/depth_title.py`](scripts/depth_title.py):** 3D depth-occluded typography on **any** video clip at `$0.00` local CPU — either exact Blender camera projection + Mist Z-depth (`--mode blender_rig`) OR `Apache-2.0` `Depth-Anything-V2-Small` INT8 ONNX temporally stabilized depth (`--mode video_depth`).
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py):** Full-bleed-to-framed-plate morphs, soft paper contact shadows, contact-strip verification, and BT.709 `30fps` CFR probing.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Generate 1080p@30fps cinema plates (SHA-256 cached; role="framed_plate" saves ~60% GPU)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Optional $0.00 local CPU 3D depth-occluded title behind foreground subjects on ANY shot
.venv/bin/python scripts/depth_title.py --mode video_depth --plate outputs/shot.mp4 \
  --out-mp4 outputs/shot_titled.mp4 --eyebrow "CHAPTER II" --line1 "Rain" --line2 "on Glass"

# 3. Generate MMAudio frame-synced Foley + ACE-Step-1.5 score + J-cut/L-cut -14 LUFS master WAV
.venv/bin/python scripts/soundstage.py soundstage.json --out-dir outputs/audio/

# 4. Apply Kodak 5219 -> 2383 physical 35mm optics (halation, midtone grain, gate weave, CA) + mux ($0.00)
.venv/bin/python scripts/film_emulsion.py outputs/raw_cut.mp4 outputs/final_35mm.mp4 \
  --audio outputs/audio/master_cinema_audio.wav --stock kodak_500t_2383
```

## Commercial-Clean License Audit
All 11 bundled models & LUT generators are audited in [`references/license_manifest.json`](references/license_manifest.json) (`Apache-2.0`, `MIT`, `BSD-3-Clause`).
