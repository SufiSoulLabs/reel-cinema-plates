# `reel-cinema-plates` (`v3.4` — Universal Host-Agnostic 35mm Cinema Companion for Editorial Reels)

Decoupled, 100% commercial-clean (`Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0`) **1080×1920 @ 30fps CFR BT.709** cinema plate, universal impossible-hook, and `MMAudio` hook-Foley studio designed to drop cleanly into **`SufiSoulLabs/exhibit-b`**, **`SufiSoulLabs/editorial-dossier-studio`**, or any editorial Reel MP4 with zero repo coupling.

## Universal Hero & Editorial Video Engines (`0.00 GB` New Modal Weights)
All weights cache on Modal Volume `blender-vace-model-cache` (`warm_model_cache_cpu` + `enable_memory_snapshot=True`), and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Pipeline | License | Batched Cost / Shot | Editorial Role |
| --- | --- | --- | ---: | --- |
| `vace_depth` + `scene_spec` *(Path A)* | **Universal Composable Blender Engine** (`7 stages × 7 openers × 522+ Poly Haven CC0 GLTFs × 5 physics incl. Bullet rigidbody_freeze × 7 PACE cameras`) + Clay-to-Photoreal `frame0_image` -> `Wan2.1-VACE-14B` -> **Zero-Weight `Wan2.2` Low-Noise Expert 2-Step Refiner (`transformer_2 + MPS`)** + native Triton `FlashVSR+` | `Apache-2.0` / `MIT` / `CC0-1.0` | `~$0.075` | Wildly different kinetic/3D/physics impossible opening hooks |
| `vace_3d_photo` *(Path B)* | **Single-Photo-to-3D Impossible Camera** (`5` curves incl. Vertigo warp, anti-smear discontinuity filter, Z-buffer splatting) -> `Wan2.1-VACE-14B` inpaint -> **Zero-Weight `Wan2.2` Low-Noise Refiner** + native Triton `FlashVSR+` | `Apache-2.0` / `MIT` | `~$0.075` | Literally ANY non-Blender scene on Earth (ocean, neon city, alpine peak) |
| `i2v_a14b` *(Default: `framed_plate`)* | `Wan2.2-I2V-A14B` (27B MoE) + `LightX2V` + Alibaba PAI `HPS2.1`/`MPS` Reward LoRAs + `PainterI2V` motion boost + `MIT NAG` | `Apache-2.0` / `MIT` | `~$0.03` (`framed_plate`) / `~$0.10` (`hero_full`) | Living 35mm plates inside editorial apertures (`framed_plate` default); full-bleed hooks (`hero_full`) |
| `vace_matchcut` | First+Last frame locked `Wan2.1-VACE-14B` + `LightX2V` 6-step + `MIT NAG` + `FlashVSR+` (33f -> 41f eased swoop) | `Apache-2.0` / `MIT` | `~$0.07` | Seamless single-take swoop bridging the opening hook into Beat 1 |

**Typical 4-Plate Editorial Reel Cost:** `1` universal hero hook w/ Wan2.2 refiner + `FlashVSR+` (`~$0.075`) + `3` framed living plates (`3 × ~$0.03`) + `MMAudio` hook Foley (`~$0.01`) = **`~$0.175` total Modal GPU**. Hero & VACE clips finish inside the container via **MIT RIFE v4.26** (`30fps`) + **Apache-2.0 `FlashVSR+` Turbo `RY-DMD`** (`triton_block_sparse`, `1152×2048 -> 1080×1920`), while `framed_plate` uses fast **BSD-3-Clause `RealESRGAN_x2plus`**.

## `$0.00` Local Exact-Normal Relighting, Z-Depth Cinema Optics, Scroll-Stop Hooks & Host-Agnostic Bridge
- **[`scripts/scene_composer.py`](scripts/scene_composer.py) + [`scripts/polyhaven_cache.py`](scripts/polyhaven_cache.py):** Universal Composable Blender 4.0.2 Scene Engine combining 7 architectural stages, 7 animated openers, 522+ live `CC0-1.0` Poly Haven photogrammetry GLTFs, 5 physics modes (including real Bullet `rigidbody_freeze`), and 7 PACE auto-aiming cameras, exporting clay stills, clip-global Mist Z, and exact analytical camera-space `Normal` passes.
- **[`scripts/photo_3d_cam.py`](scripts/photo_3d_cam.py):** Lifts ANY single photorealistic still into metric 3D with silhouette-discontinuity anti-smear filtering and Z-buffer splatting across 5 impossible cinema curves (`dolly_push_3d`, `parallax_orbit_35`, `vertigo_warp_3d`, `crane_plunge_3d`, `whip_surge_3d`).
- **[`scripts/cinema_optics.py`](scripts/cinema_optics.py):** Exact-normal 3D dynamic light sweeps (`apply_dynamic_light_sweep`: `golden_sweep`, `aperture_reveal`, `storm_flash`, `venetian_sweep`), physical thin-lens `f/1.8` Z-depth rack-focus bokeh, depth-occluded volumetric tungsten god-rays + drifting golden dust motes, and subtle Panavision horizontal anamorphic lamp streaks.
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py):** Unclipped Frame-0 muted scroll-stop typography (`render_frame0_hook_overlay`), 35mm celluloid gate-flash (`apply_film_gate_flash`), directional optical whip-cut (`apply_optical_whip_cut`), **3D out-of-bounds subject break-out** (`render_editorial_breakout_plate`), **live ambient light spill** (`apply_paper_light_spill`), **cue-synced speed ramps** (`apply_speed_ramp`), full-bleed morphs, and contact strips.
- **[`scripts/editorial_bridge.py`](scripts/editorial_bridge.py):** 1-command host-agnostic bridge (`--host-video <mp4>` or `--episode-dir` auto-detecting `exhibit-b` `build/reel.mp4` and `editorial-dossier-studio` `4_video.mp4`) with opening hook morphs, breakout framed plates, and narration-aware `sidechaincompress` Foley ducking (`-14.0 LUFS / -1.2 dBTP`).
- **[`scripts/film_emulsion.py`](scripts/film_emulsion.py):** Digitized **Kodak Vision3 500T 5219 (Noir) / 250D 5207 (Daylight) -> Kodak Vision 2383** spectral `.cube` LUTs + red halation + midtone silver grain + Panavision gate weave + subtle corner CA.
- **[`scripts/soundstage.py`](scripts/soundstage.py):** `MIT` `MMAudio` (`reel-cinema-audio-cache`, `~$0.01/run` on `L40S`, snapshots enabled) for `0.05s`-anchored opening-hook Foley + local `$0.00` J-cut/L-cut `-14.0 LUFS` mixer.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Generate 1080p@30fps universal hero hooks & editorial cinema plates (SHA-256 cached)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Composite hook + 3D breakout framed plates + auto-ducked MMAudio Foley onto exhibit-b OR editorial-dossier-studio ($0.00 CPU)
.venv/bin/python scripts/editorial_bridge.py --episode-dir path/to/episodes/ep005 \
  --bridge-spec cinema_bridge.json --out-mp4 outputs/hybrid_master.mp4 --out-strip outputs/hybrid_strip.png
```

## Commercial-Clean License Audit
All 17 bundled models, 3D asset APIs, LUTs & inference algorithms are audited in [`references/license_manifest.json`](references/license_manifest.json) (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).
