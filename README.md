# `reel-cinema-plates` (`v3.3` — Host-Agnostic 35mm Cinema Companion for Editorial Reels)

Decoupled, 100% commercial-clean (`Apache-2.0` / `MIT` / `BSD-3-Clause`) **1080×1920 @ 30fps CFR BT.709** cinema plate, impossible-hook, and `MMAudio` hook-Foley studio designed to drop cleanly into **`SufiSoulLabs/exhibit-b`**, **`SufiSoulLabs/editorial-dossier-studio`**, or any editorial Reel MP4 with zero repo coupling.

## Editorial-First Video Engines (Direct-VRAM H100 + `FlashVSR+` + Reward LoRAs + `MIT NAG`)
All weights cache on Modal Volume `blender-vace-model-cache` (CPU pre-warmer `warm_model_cache_cpu` + `enable_memory_snapshot=True`), and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Pipeline | License | Batched Cost / Shot | Editorial Role |
| --- | --- | --- | ---: | --- |
| `i2v_a14b` *(Default: `framed_plate`)* | `Wan2.2-I2V-A14B` (27B MoE) + `LightX2V` + Alibaba PAI `HPS2.1`/`MPS` Reward LoRAs + `PainterI2V` motion boost + `MIT NAG` | `Apache-2.0` / `MIT` | `~$0.03` (`framed_plate`) / `~$0.10` (`hero_full`) | Living 35mm plates inside editorial apertures (`framed_plate` default); full-bleed hooks (`hero_full`) |
| `vace_depth` | 10 Headless Blender 4.0.2 rigs (sculpted back-wall windows & bookcases, clip-global ReShot depth, `BiRefNet` white-bg refs) -> `Wan2.1-VACE-14B` 6-step (`conditioning_scale=0.85`, `MIT NAG`) + `FlashVSR+` 1-step diffusion VSR | `Apache-2.0` / `MIT` | `~$0.06` | Impossible Start-Covered 2–3s opening hooks |
| `vace_matchcut` | First+Last frame locked `Wan2.1-VACE-14B` + `LightX2V` 6-step + `MIT NAG` + `FlashVSR+` (33f -> 41f eased swoop) | `Apache-2.0` / `MIT` | `~$0.07` | Seamless single-take swoop bridging the opening hook into Beat 1 |

**Typical 4-Plate Editorial Reel Cost:** `1` impossible hook w/ `FlashVSR+` (`~$0.06`) + `3` framed living plates (`3 × ~$0.03`) + `MMAudio` hook Foley (`~$0.01`) = **`~$0.16` total Modal GPU**. Hero & VACE clips finish inside the container via **MIT RIFE v4.26** (`30fps`) + **Apache-2.0 `FlashVSR+` Turbo `RY-DMD`** (`1152×2048 -> 1080×1920` supersampled diffusion VSR), while `framed_plate` uses fast **BSD-3-Clause `RealESRGAN_x2plus`**.

## `$0.00` Local Z-Depth Cinema Optics, Tactile Fusion, Host-Agnostic Bridge & Hook Foley
- **[`scripts/cinema_optics.py`](scripts/cinema_optics.py):** Physical thin-lens `f/1.8` Z-depth rack-focus bokeh (normalized background mask prevents subject halos; near-camera vault doors blur organically), depth-occluded volumetric tungsten god-rays + drifting golden dust motes, and subtle Panavision horizontal anamorphic highlight streaks strictly on clipped practical lamps (`luma > 0.90`).
- **[`scripts/editorial_bridge.py`](scripts/editorial_bridge.py):** 1-command host-agnostic bridge (`--host-video <mp4>` or `--episode-dir` auto-detecting `exhibit-b` `build/reel.mp4` and `editorial-dossier-studio` `4_video.mp4`) with opening hook morphs, breakout framed plates, and narration-aware `sidechaincompress` Foley ducking (`-14.0 LUFS / -1.2 dBTP`).
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py):** **3D out-of-bounds subject break-out** over the 3px editorial paper/noir frame border with soft cast shadows (`render_editorial_breakout_plate`), **live ambient paper/noir light spill** (`apply_paper_light_spill`), **cue-synced speed ramps** with shutter-angle motion blur (`apply_speed_ramp`), full-bleed morphs, and contact strips.
- **[`scripts/video_depth.py`](scripts/video_depth.py) + [`scripts/depth_title.py`](scripts/depth_title.py):** `$0.00` local CPU `Apache-2.0` `Depth-Anything-V2-Small` INT8 ONNX & `MIT` `BiRefNet-lite-512` ONNX matting + pure-white subject ref isolation (`isolate_subject_on_white`) + 3D depth-occluded hook titles synced to animated Blender focal lengths (`eval_rig_lens`).
- **[`scripts/film_emulsion.py`](scripts/film_emulsion.py):** Digitized **Kodak Vision3 500T 5219 (Noir) / 250D 5207 (Daylight) -> Kodak Vision 2383** spectral `.cube` LUTs + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.
- **[`scripts/soundstage.py`](scripts/soundstage.py):** `MIT` `MMAudio` (`reel-cinema-audio-cache`, `~$0.01/run` on `L40S`, snapshots enabled) for frame-synced opening-hook Foley + local `$0.00` J-cut/L-cut `-14.0 LUFS` mixer (`ACE-Step-1.5` scores stay opt-in).

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Generate 1080p@30fps editorial cinema plates (defaults to role="framed_plate", ~$0.03/shot, SHA-256 cached)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Composite hook + 3D breakout framed plates + auto-ducked MMAudio Foley onto exhibit-b OR editorial-dossier-studio ($0.00 CPU)
.venv/bin/python scripts/editorial_bridge.py --episode-dir path/to/episodes/ep005 \
  --bridge-spec cinema_bridge.json --out-mp4 outputs/hybrid_master.mp4 --out-strip outputs/hybrid_strip.png
```

## Commercial-Clean License Audit
All 16 bundled models, LUTs & inference algorithms are audited in [`references/license_manifest.json`](references/license_manifest.json) (`Apache-2.0`, `MIT`, `BSD-3-Clause`).
