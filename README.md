# `reel-cinema-plates` (`v3.5` — Noir Bohemian Living Painting & 35mm Cinema Companion)

Decoupled, commercial-clean (`Apache-2.0` / `MIT` / `BSD-3-Clause` / `CC0-1.0`) **1080×1920 @ 30fps CFR BT.709** living-painting and 35mm cinema plate studio designed to drop cleanly into **`SufiSoulLabs/exhibit-b`**, **`SufiSoulLabs/editorial-dossier-studio`**, or any editorial Reel MP4 with zero repo coupling.

- **Default Look (`look="noir_painted"`):** Matte opaque gouache with dry oil on rough woven linen; visible hog-bristle texture; muted Edward Hopper nocturnal chiaroscuro moved by a real 3D camera through real light and depth (never photographic, never glossy/plastic CG, never studio animation).
- **Optional Photoreal Look (`look="cinema_35mm"`):** Pass `"look": "cinema_35mm"` on any shot to switch back to Kodak `5219`/`5207 -> 2383` live-action optics, `Wan2.2` Low-Noise refiner, `FlashVSR+`, and `f/1.8` bokeh.

## Universal Hero & Editorial Video Engines (`0.00 GB` New Modal Weights)
All weights cache on Modal Volume `blender-vace-model-cache` (`warm_model_cache_cpu` + `enable_memory_snapshot=True`), and every shot is SHA-256 cached locally (`$0.00` on re-runs):

| Mode | Default `noir_painted` Pipeline | License | Batched Cost / Shot | Editorial Role |
| --- | --- | --- | ---: | --- |
| `vace_depth` + `scene_spec` *(Path A)* | **Universal Composable Blender Engine** (`7 stages × 7 openers × 522+ Poly Haven CC0 GLTFs × 5 physics × 8 PACE cameras incl. arc_push`) + Kuwahara clay & painted depth edge wobble -> **Native `720×1280` `Wan2.1-VACE-14B`** (`cs=0.68`, `MIT NAG=3.5`, `bicubic`) + `$0.00` `apply_painted_canvas_finish()` | `Apache-2.0` / `MIT` / `CC0-1.0` | `~$0.07` | Noir bohemian living-painting impossible camera hero shots |
| `vace_3d_photo` *(Path B)* | **Single-Photo-to-3D Impossible Camera** (`5` curves incl. Vertigo warp, anti-smear discontinuity filter, Z-buffer splatting) -> **Native `720×1280` `Wan2.1-VACE-14B`** (`bicubic`) | `Apache-2.0` / `MIT` | `~$0.07` | Literally ANY painted or photoreal still lifted into 3D parallax |
| `i2v_a14b` *(Default: `framed_plate`)* | `Wan2.2-I2V-A14B` (27B MoE) + `LightX2V` + `PainterI2V` motion boost + `MIT NAG` (`bicubic` on painted / `ESRGAN` on `cinema_35mm`) | `Apache-2.0` / `MIT` | `~$0.03` (`framed_plate`) / `~$0.09` (`hero_full`) | Living painted plates inside editorial apertures (`framed_plate` default) |
| `vace_matchcut` | First+Last frame locked `Wan2.1-VACE-14B` + `LightX2V` 6-step + `MIT NAG` (33f -> 41f eased swoop) | `Apache-2.0` / `MIT` | `~$0.06` | Seamless single-take swoop bridging the opening hook into Beat 1 |

## `$0.00` Local Painted Canvas Finish, Exact-Normal Lighting & Host-Agnostic Bridge
- **[`scripts/scene_composer.py`](scripts/scene_composer.py) + [`scripts/polyhaven_cache.py`](scripts/polyhaven_cache.py):** Universal Composable Blender 4.0.2 Scene Engine (`7 stages × 7 openers × 522+ CC0 Poly Haven GLTFs × 5 physics × 8 PACE cameras incl. arc_push`) with native Blender 4.0 `CompositorNodeKuwahara` clay stills, painterly depth edge wobble (`wobble_depth_sequence`), clip-global Mist Z, and exact analytical camera-space `Normal` passes.
- **[`scripts/cinema_optics.py`](scripts/cinema_optics.py):** `apply_painted_canvas_finish()` delivers `$0.00` CPU breathing matte Lambertian (`specular=0.0`) 3D chiaroscuro on exact Blender normals, 3D-surface-locked impasto micro-relief (`∇L` + `normal_z`), muted deep noir matte gouache tone curve, Prussian-midnight aerial depth veil, and whispering Belgian-linen canvas tooth. Also retains `apply_dynamic_light_sweep()` and `apply_cinema_depth_optics()` for `look="cinema_35mm"`.
- **[`scripts/photo_3d_cam.py`](scripts/photo_3d_cam.py):** Lifts ANY single still into metric 3D across 5 impossible camera curves (`dolly_push_3d`, `parallax_orbit_35`, `vertigo_warp_3d`, `crane_plunge_3d`, `whip_surge_3d`).
- **[`scripts/composite_helpers.py`](scripts/composite_helpers.py) & [`scripts/editorial_bridge.py`](scripts/editorial_bridge.py):** Host-agnostic 1-command bridge (`--episode-dir` auto-detecting `exhibit-b` `build/reel.mp4` and `editorial-dossier-studio` `4_video.mp4`), Frame-0 muted hook typography, 3D subject break-out, ambient light spill, speed ramps, and `-14.0 LUFS` audio ducking.
- **[`scripts/soundstage.py`](scripts/soundstage.py):** Commercial-clean `MIT` `ACE-Step-1.5` 48kHz stereo film score (`~$0.01/run` on L40S) + `-14.0 LUFS` local mixer. `hkchengrex/MMAudio` Foley weights are `CC-BY-NC-4.0` (non-commercial) and are blocked by default unless explicitly opted in via `--allow-noncommercial-weights`.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# 1. Generate 1080p@30fps living-painting hero shots & editorial plates (SHA-256 cached)
.venv/bin/python scripts/cinema_worker.py shots.json --out-dir outputs/

# 2. Composite hook + 3D breakout framed plates onto exhibit-b OR editorial-dossier-studio ($0.00 CPU)
.venv/bin/python scripts/editorial_bridge.py --episode-dir path/to/episodes/ep005 \
  --bridge-spec cinema_bridge.json --out-mp4 outputs/hybrid_master.mp4 --out-strip outputs/hybrid_strip.png
```

## Commercial-Clean License Audit
All default models, 3D asset APIs, LUTs & inference algorithms in [`references/license_manifest.json`](references/license_manifest.json) are verified commercial-clean (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`). Non-commercial research weights (`hkchengrex/MMAudio::large_44k_v2`, `CC-BY-NC-4.0`) are explicitly flagged `"commercial_ok": false, "non_commercial_opt_in": true` and code-guarded.

