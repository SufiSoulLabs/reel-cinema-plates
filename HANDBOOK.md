# `reel-cinema-plates` — Living Craft & Engineering Handbook

> **What this handbook is:** Our single source of truth for **why** `reel-cinema-plates` is built the way it is — capturing every high-ROI filmmaking, 3D, AI-video, color, audio, and cloud-speed lesson earned from `v1.0` through `v6.0`, plus the traps we tested and permanently killed so we never repeat them.
>
> **How this handbook evolves (Living Protocol):**
> 1. **Promote only universal, shot-agnostic ROI:** Only add rules that improve *every* future hero shot or save significant wall-clock/cost — never one-off prompt hacks.
> 2. **Always record the *why*:** Every rule must state the failure mode, A/B proof, or benchmark that earned it.
> 3. **Retire openly into the Graveyard:** When a newer technique supersedes an old one (or an experiment fails), move the old practice into [Section 6: The Graveyard](#6-the-graveyard--traps--low-roi-ideas-we-killed) and log the change in the [Evolution Ledger](#7-evolution-ledger).

---

## 1. Directing & Film Grammar (How Hero Shots Hook Instead of Looking Like AI Slop)

### 1.1 Sequence Grammar Beats an Opt-In Effects Toolbox (`v6.0`)
- **Rule:** Never invent a 5–10s hero shot as one continuous clip from a blank prompt. Start from a proven multi-beat pattern in [`references/cinematography_patterns.json`](references/cinematography_patterns.json) and declare constrained *CamPilot* camera attributes (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`) validated by [`validate_hero_sequence()`](scripts/hero_director.py).
- **Why:** Earlier versions (`v3.4–v5.0`) already had a rich toolbox of openers, cameras, and light effects in [`scene_composer.py`](scripts/scene_composer.py) and [`cinema_optics.py`](scripts/cinema_optics.py), yet AI still defaulted to a single slow push-in whenever generating a fresh proof. Published *FilMaster* (`arXiv:2506.18899`) and *CamPilot* (`arXiv:2609.10943`) research confirms why: an opt-in single-shot menu doesn't enforce sequence-level cuts or shot variety. A hard schema validator (`>= 2` beats for `>= 5s`, no consecutive duplicate `(shot_size, camera_motion)`, explicit `single_take_override` required to bypass) fixes the bias structurally.

### 1.2 Two-Stage Post-Production: Rough Cut → Native Video Review → Fine Cut (`v6.0`)
- **Rule:** Separate raw clip generation from timeline assembly via an editable `edl.json` ([`assemble_edl()`](scripts/hero_director.py)). Trim raw 3–5s generated clips down to punchy **`1.2–2.8s` peak-action beats**. Re-cutting via `hero_director.py edl.json --reassemble` runs in `< 2s` on CPU at `$0.00` GPU.
- **Why:** Raw video-diffusion outputs almost always carry sluggish opening/closing frames or late-clip artifact drift (e.g., in our `v6.0` *Midnight Dispatch* proof, Beat 1's semaphore arm stayed razor-sharp from `0.15–2.00s` before ghosting at `3.0s` — trimming to `1.85s` kept only the crisp mechanical strike). *FilMaster* §3.3 ablation showed removing editorial rhythm cuts drops perceived quality sharply (`4.67 → 4.17`).

### 1.3 Never Grade Motion From Still Strips Alone (`v6.0`)
- **Rule:** Every hero render must pass **two** checks before delivery:
  1. Quantitative `$0.00` CPU QA via [`scripts/tempo_gate.py`](scripts/tempo_gate.py) (optical-flow speed `p99` & median, 3D RGB Bhattacharyya cut detection, dead-second detector, `p99` luminance, Laplacian sharpness, stream & audio duration parity, and `sheet_beats.png`).
  2. **Mandatory native `.mp4` playback review** (watching the actual video frames over time, not just 4–6 contact-strip stills).
- **Why:** Still strips look great even when a shot has frozen dead seconds, monotonous zoom speed, or shimmering late frames. Watching the live MP4 catches pacing and artifact timing immediately.

### 1.4 Stage 0 Cheap Gate Before Spending Cloud GPU (`v4.1 / v6.0`)
- **Rule:** Before launching multi-frame H100/L40S renders, always inspect:
  1. Clean, full-bleed beat keyframes (`1080×1920` — crop out any thin AI-generated poster borders first).
  2. A `35%`-resolution `draft=True` Modal L4 Blender playblast (`~14s`, `~$0.003`) or key depth frames (`f01`, `f25`, `f49`).
- **Why:** In `v6.0`, a 14-second Stage 0 L4 playblast immediately caught 90°-rotated arch ribs and a blocky-CG aesthetic clash with Beat 1 & Beat 3 — letting us switch to smooth `primitive_torus_add` arches and `vace_depth_style` before burning a single second of H100 compute.

### 1.5 3-Plane Depth, Start-Covered Openers & Non-Linear Camera Velocity (`v3.2 / v4.3`)
- **Rule:** Never place one lonely object on a bare geometric pedestal cube (`show_pedestal=False`). Compose **3 distinct depth planes** (Plane 1 foreground silhouette sweeping past the lens, Plane 2 inhabited midground tableau, Plane 3 deep horizon/vista), start covered (`t=0.00s` gates, doors, arches, or macro detail), and use non-linear velocity (`breach_settle`, `slow_surge`, `pendulum_breath`, or Bezier `AUTO_CLAMPED` splines).
- **Why:** Empty boxes with linear constant-speed splines scream "3D turntable." Foreground silhouettes + eased velocity create immediate cinema parallax on muted Reels autoplay.

---

## 2. Picking the Right Engine per Beat (3D + AI Hybrid Craft)

No single video model excels at everything. The highest-ROI workflow matches each beat's job to the engine built for it:

| Beat Need | Best Engine | Why (Earned Rule) |
| :--- | :--- | :--- |
| **Bold animated 3D camera + moving architecture in *any* illustrated/painted look** | **`vace_depth_style`** (`v6.0`: Modal L4 1-sample Blender Mist depth `~15s` → H100 `Wan2.1-VACE` + Frame-1 style ref) | **Highest-ROI breakthrough of `v6.0`.** Delivers millimeter-accurate 3D fly-throughs, swinging gates, and crane orbits with **zero blocky CG** and **zero disocclusion-mask penalty** (proved on *Midnight Dispatch* Beat 2). |
| **Organic living motion on a strong keyframe** (flames, steam, lamps igniting, gliding trams, water ripples) | **`i2v_a14b`** (`Wan2.2-I2V-A14B` + `LightX2V 4-step` + `PainterI2V 1.15` + `MIT NAG 3.5`) | Best organic physics & living light. Keep prompts to Alibaba's single-beat `"Motion + Camera movement"` formula and trim to the cleanest `1.5–2.5s` window in Fine Cut. |
| **Physically exact 3D lighting, mirrors, glass optics, or mechanical precision** | **`blender_native`** (Modal L4 `bpy==4.5.0` Cycles GPU + `AgX` + GPU OIDN) | True path-traced reflections, caustics, and multi-angle 3D consistency where diffusion would hallucinate geometry. |
| **Static matte-painting set extension with 100% locked hand-painted brushwork** | **`vace_3d_project`** (`blendback=True`, `480×832` VACE + `1080p@30fps` Blender emission Blend-Back + OKLab seam lock) | Locks `90–95%` of pixels to exact brushwork with zero VAE blur or RIFE shimmer (`v5.0`). **Only use for gentle/static-set moves** — never force wide 180° orbits on camera projection when `vace_depth_style` or `blender_native` is cleaner. |
| **Continuous-illusion portal transition** (mirror, window, archway linking World A → World B) | **`vace_matchcut`** (`reference_images=[img_a, img_b]`) | Follow the **1-to-1 Spatial Alignment Rule**: paint a misty preview of World B *inside* World A's portal on Act I's last frame and never bridge landmarks rotated 180° apart (`v4.3`). |
| **3D camera push/orbit/vertigo on a single non-Blender illustration** | **`vace_3d_photo`** (Sky-aware `Apache-2.0 DA3MONO-LARGE` ONNX + native-30fps blend-back) | Clamps painted skies to `z_far` so clouds and horizons never tear against rooflines (`v5.0`). |

### High-ROI Diffusion & Projection Tunings Worth Keeping Forever
- **When `vace_depth_style` shines vs. triggers glossy-CG drift (`v6.0.1`, live A/B on *Midnight Dispatch* vs. *The Sunken Observatory*):** Because `vace_depth_style` uses `mask=255` (regenerating all pixels from the Mist depth map + semantic `reference_images`), **dense architectural enclosures** (vaulted tunnels, iron gates, rails, colonnades) stay 100% cohesive silkscreen/gouache — whereas **isolated smooth geometric primitives** (floating toruses/spheres in an open void) trigger `Wan2.1-VACE`'s glossy 3D metallic CGI prior even at `conditioning_scale=0.72`. For intricate hand-inked hero mechanisms (armillary rings, stained-glass domes, ornate instruments) where linework cohesion across cuts is paramount, anchor pixel-exact on Frame 1 via **`i2v_a14b`** (or `vace_3d_project` + `blendback=True`) instead of `mask=255` depth-only VACE.
- **Distilled speed without slow-mo or prompt-drift (`v2.0–v3.3`):** `LightX2V` 4–6 step LoRAs cut H100 denoising `4×`; **`PainterI2V` mean-centered latent motion-amplitude (`1.15`)** fixes LightX2V's slow-motion damping; **`MIT NAG` (`3.5`)** restores negative-prompt steering at `guidance_scale=1.0`.
- **Smart resolution routing (`v3.0 / v6.0`):** Use `480×832` for framed editorial insets (`role="framed_plate"`, `~$0.03`) **and** for `vace_3d_project` when `blendback=True` (since `90–95%` of pixels come from Blender's crisp 1080p emission pass, saving `~2.5 min` of H100 time with identical sharpness).
- **Camera-projection hygiene (`v4.1–v5.0`):** Whenever using `vace_3d_project`, keep `1.15×` overscan on Frame 1, Cascaded Project-Then-Paint (`render_projected_guide`), Sticky-UV for moving openers/props, `BackdropVista` domes (`0%` sky mask), EXR silhouette bleed guard (`bleed_guard_px=5`), and soft-feathered masks (`2.5px`).

---

## 3. Aesthetics, Color Science & Brand Safety

### 3.1 Non-Destructive Color Only — Never Crush Blues or Highlights (`v6.0`)
- **Rule:** Render 3D scenes in scene-referred linear → OpenColorIO **`AgX`** (`AgX - Medium High Contrast`), and finish AI plates with non-destructive CDL/tone-preserving [`LOOK_PRESETS`](scripts/cinema_optics.py). Never apply ad-hoc sRGB blue subtraction (`excess_b * 0.54`) or hard luminance crush (`0.82` ceiling).
- **Why:** The legacy `v3.5–v5.0` crush turned luminous twilight Prussian-indigo skies into muddy brown and dulled warm brass/amber highlights across every look. Removing it in `v6.0` immediately restored crisp poster contrast and luminous glow.

### 3.2 Open Aesthetic Architecture (`custom` Pass-Through + Curated Looks, `v6.0`)
- **Rule:** Never hard-lock the entire repo to one visual style. Keep **`graphic_twilight`** as the default (`exhibit_b_safe=True` auto-enforced), alongside `optical_nocturne`, fixed `noir_painted`, and **unconstrained neutral `custom`** (zero destructive color shift, `brush_strength=0.0`, full user style via reference keyframes + `style_suffix`).
- **Why:** Aesthetic taste tests reveal range (silkscreen, Shin-Hanga woodblock, Eyvind Earle, Sumi-e ink, Wong Kar-wai rain, Escher matte clay, infrared crimson, etc.), not a single cage.

### 3.3 Stylized Reference Image Anchors Style; Text Prompts Alone Drift Photographic (`v3.5`)
- **Rule:** Always drive non-photographic hero beats from an inspected stylized reference image (`hero_image` / `reference_images`), never text-only diffusion. Always check for and crop out thin border frames from generated keyframes before rendering.
- **Why:** Video diffusion models are heavily photo-biased; text prompts alone drift back toward stock photography or glossy CG within 1–2 seconds.

### 3.4 Automatic `exhibit-b` Brand Guardrails (`v6.0`)
- **Rule:** When `look="graphic_twilight"` (or `exhibit_b_safe=True`), automatically block `venetian_drift` blind slats/gobos, room-tone hiss beds, stacked whooshes, hands, and cute props — while leaving standalone looks (`optical_nocturne`, `noir_painted`, `custom`) unrestricted.

### 3.5 Lossless 16-Bit Depth/Normals & Surface-Locked Texture (`v4.0.1 / v5.0`)
- **Rule:** Export Blender depth and normal passes as **16-bit PNG** (`gray16be` / `rgb48be`), never 8-bit (`~4.3 cm` stair-step banding across 11m mist). When adding linen tooth in `noir_painted`, keep `surface_locked_linen=True` (depth-parallax anchored — eliminates the 2D "shower-door" overlay drag) and use `OKLab` `match_shot_palette()` across cuts.

---

## 4. Audio & Soundstage Craft

### 4.1 3-Scale Synchronized Stereo Soundstage (`v3.0 / v5.0 / v6.0`)
- **Rule:** Pair scene-level **`MIT ACE-Step-1.5`** chamber score with shot-level J/L-cut overlaps and intra-shot timestamped **`Apache-2.0 MOSS-SoundEffect-v2.0`** 48 kHz diegetic Foley (`sfx_cues` with true-stereo `pan` and optional `lowpass_hz`), mastered via two-pass EBU R128 loudnorm (`-14.0 LUFS / -1.2 dBTP`).
- **Why:** Synchronized diegetic sound (mechanical semaphore clack, oiled iron gate latch, distant tram glide) is the #1 retention multiplier after the opening visual hook — and 100% commercially clean after purging `CC-BY-NC` `MMAudio`.

### 4.2 Always Pad Audio Past Video Duration (`v6.0`)
- **Rule:** Always pad mastered audio to **`>= video_dur + 0.5s`** before muxing ([`mix_cinema_soundtrack()`](scripts/soundstage.py) & [`mux_video_audio()`](scripts/soundstage.py)).
- **Why:** Feeding a slightly shorter WAV into `ffmpeg -shortest` silently truncated an earlier 5.0s hero render to `4.50s` mid-motion.

---

## 5. Cloud Speed, Cost & Pipeline Hygiene (`~38 min → ~3–4 min`)

### 5.1 Never Run Heavy Pixel Loops on the Local 2-vCPU VM (`v6.0`)
- **Blender Cycles → Modal L4 (`bpy==4.5.0`, [`scripts/blender_worker.py`](scripts/blender_worker.py)):** Configure `OPTIX`/`CUDA`, `use_persistent_data=True` (keeps BVH & textures in VRAM across chunked frames), `use_adaptive_sampling=True` (`0.015` final / `0.04` draft), GPU `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`), `sample_clamp_indirect=10.0`, and `.starmap()` chunked at `15–30` frames/container. **Benchmark:** 49 frames of 3D depth rendered in **14.99s** (vs ~22 min local CPU).
- **Look Finishing → In-Container PyTorch GPU (`apply_gpu_look_finish_torch()`, [`scripts/cinema_worker.py`](scripts/cinema_worker.py)):** Run finish directly on warm H100 CUDA tensors (`allow_tf32=True`) right after MIT RIFE v4.26 (`< 2ms/frame` → **< 3s** vs ~8 min local CPU NumPy).
- **Concurrent Cloud Fan-Out (`ThreadPoolExecutor`, [`scripts/hero_director.py`](scripts/hero_director.py)):** Dispatch Modal L4 Blender, Modal H100 Wan/VACE, and Modal L40S Soundstage **simultaneously** instead of serially.

### 5.2 Aggressive SHA-256 Caching & Zero Idle Containers (`v1.0–v6.0`)
- **Rule:** Hash every shot's manifest, input assets, and finish knobs (`shot_sha256()`) plus audio cues (`soundstage_manifest.json`). Keep `scaledown_window=2` on all Modal apps, run `@modal.enter(snap=True)` memory snapshots on `CinemaH100Worker`, and **always verify `modal container list` reports `0` active containers** at the end of every run.
- **Why:** Re-rendering a single revised beat or re-cutting `edl.json` costs **`$0.00` GPU** on unchanged beats and audio, and idle cloud billing stays strictly `$0.00`.

### 5.3 Strict 100% Commercial-Clean SPDX Lock & Repo Decoupling (`v3.5–v6.0`)
- **Rule:** Every weight in [`references/license_manifest.json`](references/license_manifest.json) must carry `commercial_ok: true` and an allowed SPDX (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`) — enforced by automated `pytest`. Keep `reel-cinema-plates` strictly decoupled from `SufiSoulLabs/exhibit-b` and `SufiSoulLabs/editorial-dossier-studio`.
- **Watch out for mixed-license model families:** `Depth-Anything-V2-Large` and `DA3-Large/Giant/Nested` are `CC-BY-NC` — **only** `Depth-Anything-V2-Small`, `DA3-SMALL`, `DA3-BASE`, `DA3MONO-LARGE`, and `DA3METRIC-LARGE` are `Apache-2.0`.

### 5.4 Zero-Dependency Local QA (`v6.0`)
- **Rule:** Keep local QA ([`scripts/tempo_gate.py`](scripts/tempo_gate.py)) pure `ffmpeg + NumPy + PIL` with zero `cv2` or `torch` imports so it runs reliably in lightweight CPU environments everywhere.

---

## 6. The Graveyard — Traps & Low-ROI Ideas We Killed

We tested or audited every item below and permanently removed/rejected it so future sessions don't re-introduce it:

| Killed / Rejected Item | Version Retired | Why It Failed / Was Cut |
| :--- | :---: | :--- |
| **35mm Photographic Stack** (`film_emulsion.py`, Kodak 500T/250D LUTs, `f/1.8` bokeh, Panavision flares, `FlashVSR+`, `RealESRGAN`, `HPS2.1`/`MPS` photo reward LoRAs) | `v4.4` | Directly fought illustrated/painted aesthetics, added GBs of dead weights and `~3,000` LOC of bloat. |
| **Non-Commercial / Restricted Weights** (`MMAudio`, `LTX-2/2.5`, `HunyuanVideo-Foley`, `Stable Audio Open`, `TRELLIS.2`, `apple/ml-sharp`, `kanaworksai/painterly-25d`) | `v3.5–v6.0` | `CC-BY-NC`, ARR caps, EU/UK/KR territorial bans, or `GPL-3.0` — violates strict commercial-clean SPDX lock. |
| **Destructive sRGB Blue-Kill (`excess_b * 0.54`) & `0.82` Luma Crush** | `v6.0` | Muddy brown skies and dull highlights across every look; replaced by `AgX` + non-destructive `LOOK_PRESETS`. |
| **`miniature_twilight` Aesthetic Preset** | `v6.0` | Explicitly rejected in founder taste review — do not re-introduce. |
| **Hardcoded Box Rooms (`blender_rigs.py`) & Bare Pedestal Cubes** | `v4.3–v4.4` | Looked synthetic and repetitive; replaced by 3-plane dressed scenes and custom L4 Blender scripts. |
| **Geometry-Nodes 3D Brushstroke Cards in Cycles** | `v4.2` | `3–5×` slower Cycles alpha-bounce renders and looked like messy confetti unless hand-groomed per prop. |
| **Multiplicative `diffuse(t)/diffuse(kf)` Relighting** | `v4.1` | Dividing by dark painted shadow pixels (`0.05`) amplified noise `16×` and couldn't erase baked paint shadows. |
| **Static 2D Screen-Fixed Linen Grain** | `v5.0` | Created a "shower-door" overlay drag during camera moves; replaced by depth/surface-anchored `surface_locked_linen=True`. |
| **`torch.compile` / Custom `SageAttention` / `TeaCache` on 4–6 Step Distilled Wan** | `v6.0` | High container fragility / temporal artifact risk for tiny gain on 25–55s runs; 95% of latency was local CPU Blender + local NumPy finishing. |
| **8-Bit Depth & Normal PNG Passes** | `v4.0.1` | `~4.3 cm` stair-step quantization banding across 11m mist; replaced by lossless 16-bit PNGs. |

---

## 7. Evolution Ledger

| Version | Commit | High-ROI Milestone |
| :---: | :---: | :--- |
| `v1.0–v2.0` | `74cbf8d`, `f257b4d` | Standalone Modal H100 studio: `Wan2.2-I2V-A14B` + `LightX2V`, `Wan2.1-VACE`, `RIFE v4.26`, `MIT ACE-Step-1.5` score, SHA-256 caching. |
| `v3.0–v3.4` | `3dc6e99`..`b90a70f` | Host-agnostic editorial bridge, `framed_plate` (`480p`) vs `hero_full` routing, `MIT NAG`, `PainterI2V` motion boost, composable `scene_composer.py` + `CC0` Poly Haven photogrammetry, `vace_3d_photo`. |
| `v3.5–v4.0.2` | `b1e2aa6`..`a3bed61` | Pivot away from photographic drift toward stylized living worlds, True 3D Multi-Camera Painting Projection (`blender_projector.py`), 16-bit depth/normals, snapshotted `CinemaH100Worker`, 100% commercial-clean SPDX lock (`CC-BY-NC` `MMAudio` removed). |
| `v4.1–v4.3` | `c8a8908`..`f23b240` | `1.15×` overscan + Cascaded Project-Then-Paint, EXR silhouette bleed guard, 3D `LivingMask`, Sticky-UV moving meshes, 3-plane dressed tableaux (`show_pedestal=False`), `BackdropVista` domes, `camera_ease`, paint-locked `vace_matchcut`. |
| `v4.4–v4.4.1` | `c9d7eba`, `c444713` | Ponytail Purge: deleted ~3,000 LOC of photographic/legacy bloat (`film_emulsion.py`, Kodak LUTs, `blender_rigs.py`, photo upscalers, dead Modal volume). |
| `v5.0–v5.0.2` | `cce3415`..`aa22c28` | Native-30fps Pixel-Space Blend-Back + OKLab seam lock, Blender `cloth_breeze`/`water_ripple`/`volumetric_shaft`, surface-locked linen + OKLab palette lock, `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley, sky-aware `Apache-2.0 DA3MONO-LARGE` depth. |
| `v6.0` | `6f40b48` | Directed Multi-Beat Hero Cinema: *FilMaster*/*CamPilot* pattern bank & constrained schema (`hero_director.py`), Rough→Fine Cut `edl.json`, zero-dependency `tempo_gate.py` + mandatory native MP4 review, Modal L4 `bpy==4.5.0` Cycles GPU farm (`14.99s` 49-frame depth pass!), `vace_depth_style`, H100 TF32 + PyTorch GPU finish, non-destructive `AgX` + open `LOOK_PRESETS` (`graphic_twilight` default + `exhibit_b_safe`, `optical_nocturne`, fixed `noir_painted`, neutral `custom`), audio duration pad guard. |
| `v6.0.1` | `live A/B` | Discovered and documented `vace_depth_style` boundary rule (*Midnight Dispatch* vs. *The Sunken Observatory*): dense architectural depth enclosures stay 100% stylized, whereas isolated smooth primitives (toruses/spheres) trigger VACE's glossy 3D CGI prior — use pixel-exact `i2v_a14b` or `vace_3d_project + blendback` when hand-inked linework cohesion across cuts is paramount. |
