# `reel-cinema-plates` (`v3.0` — 35mm Cinema Companion for Editorial Reels)

Decoupled, 100% commercial-clean (`Apache-2.0` / `MIT` / `BSD-3-Clause`) **1080×1920 @ 30fps CFR BT.709** cinema plate & impossible-hook studio designed as a drop-in companion for **`editorial-dossier-studio`** (and any Swiss-editorial Reel pipeline) with zero repo coupling.

## Editorial-First Video Engines (1 Warm Modal H100 Boot)
All weights cache on Modal Volume `blender-vace-model-cache` (pre-warmed on cheap CPU via `warm_model_cache_cpu`), and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Pipeline | License | Batched Cost / Shot | Editorial Role |
| --- | --- | --- | ---: | --- |
| `i2v_a14b` *(Default: `framed_plate`)* | `Wan2.2-I2V-A14B` (27B MoE) + `LightX2V` 4-step high/low LoRAs | `Apache-2.0` | `~$0.03` (`framed_plate`) / `~$0.10` (`hero_full`) | Living 35mm plates inside Swiss-paper apertures (`framed_plate` default); full-bleed hooks (`hero_full`) |
| `vace_depth` | Headless Blender 4.0.2 camera rig (`$0.00` CPU) + Dual Refs -> `Wan2.1-VACE-14B` + `LightX2V` 6-step | `Apache-2.0` | `~$0.05` | Impossible 2–3s opening hooks (window dives, 180° orbits, god's-eye pullbacks) |
| `vace_matchcut` | First+Last frame locked `Wan2.1-VACE-14B` + `LightX2V` 6-step (33f -> 41f eased swoop) | `Apache-2.0` | `~$0.07` | Seamless single-take swoop bridging the opening hook into Beat 1 |

**Typical 4-Plate Editorial Reel Cost:** `1` impossible hook (`~$0.05`) + `3` framed living plates (`3 × ~$0.03`) + `MMAudio` hook Foley (`~$0.01`) = **`~$0.15` total Modal GPU** (~200 Reels per `$30/mo` free credits). Every clip finishes inside the container via **MIT RIFE v4.26** (`30fps`) + **BSD-3-Clause RealESRGAN_x2plus** (`1080×1920`).

## `$0.00` Local Editorial Finishing & Hook Foley
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py):** Full-bleed-to-framed-card morphs (`render_fullbleed_to_frame_morph`), soft-shadow paper apertures (`make_paper_aperture_overlay`), contact strips, and `ffprobe` BT.709 `30fps` CFR verification.
- **[`scripts/film_emulsion.py`](scripts/film_emulsion.py):** Digitized **Kodak Vision3 500T 5219 / 250D 5207 -> Kodak Vision 2383** spectral `.cube` LUTs (MIT [`JanLohse/spectral_film_lut`](https://github.com/JanLohse/spectral_film_lut)) + dual-radius red halation + midtone silver-halide grain + Panavision gate weave + subtle corner CA.
- **[`scripts/video_depth.py`](scripts/video_depth.py) + [`scripts/depth_title.py`](scripts/depth_title.py):** `$0.00` local CPU 3D depth-occluded hook titles — exact Blender Mist Z-depth (`--mode blender_rig`) OR `Apache-2.0` `Depth-Anything-V2-Small` INT8 ONNX (`--mode video_depth`) on any shot.
- **[`scripts/soundstage.py`](scripts/soundstage.py):** `MIT` `MMAudio` (`reel-cinema-audio-cache`, `~$0.01/run` on `L40S`) for frame-synced opening-hook Foley + local `$0.00` J-cut/L-cut `-14.0 LUFS` mixer (`ACE-Step-1.5` scores stay opt-in since `editorial-dossier-studio` owns voiceover & bed).

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Generate 1080p@30fps editorial cinema plates (defaults to role="framed_plate", ~$0.03/shot, SHA-256 cached)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Optional $0.00 local CPU 3D depth-occluded hook title behind foreground subjects on ANY shot
.venv/bin/python scripts/depth_title.py --mode video_depth --plate outputs/hook.mp4 \
  --out-mp4 outputs/hook_titled.mp4 --eyebrow "EXHIBIT 01" --line1 "Opening" --line2 "Hook"

# 3. Apply Kodak 5219 -> 2383 physical 35mm optics ($0.00 local CPU) before handing off to editorial-dossier-studio
.venv/bin/python scripts/film_emulsion.py outputs/hook_titled.mp4 outputs/hook_35mm.mp4 --stock kodak_500t_2383
```

## Commercial-Clean License Audit
All 11 bundled models & LUT generators are audited in [`references/license_manifest.json`](references/license_manifest.json) (`Apache-2.0`, `MIT`, `BSD-3-Clause`).
