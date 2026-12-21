# `reel-cinema-plates` — Living Craft & Engineering Handbook

> **What this handbook is:** Our single source of truth for **what we are building toward** and **why** `reel-cinema-plates` works the way it does — capturing the Founder Mandate, every gold-standard filmmaking, physics, anti-AI-slop, 3D, AI-video, color, audio, and cloud-speed practice earned from `v1.0` through `v6.1`, plus the traps we tested and permanently killed.
>
> **How this handbook evolves (Living Protocol):**
> 1. **The Gold Standard Filter:** Every tool, model, script, and practice kept in this repo must be **worth its weight in gold**. If it is not gold, we are doing something wrong — audit it, upgrade it, or cut it.
> 2. **Promote only universal, shot-agnostic ROI:** Only add rules that elevate *every* future hero shot in physics, aesthetics, visual delight, retention, or speed — never one-off prompt hacks.
> 3. **Always record the *why* & evolve the North Star:** Every rule must state the failure mode, A/B proof, or benchmark that earned it. As we discover better craft, tools, or workflows, refine Section 0 and all subsequent sections openly, move retired practices into [Section 6: The Graveyard](#6-the-graveyard--traps--low-roi-ideas-we-killed), and log every shift in the [Evolution Ledger](#7-evolution-ledger).

---

## 0. The North Star — Founder Mandate & The Gold Standard

> **The Non-Negotiable Standard:** Every 5–10 second hero shot must be **extraordinary — in physics, and in aesthetics**. Every tool, technology, and practice in our stack must be **worth its weight in gold**. If a shot feels ordinary, synthetic, weightless, or derivative — or a tool isn't pulling gold-tier lift — we are doing something wrong.

### Pillar 1 — The Creative Bar (Extraordinary Physics & Aesthetics)
- **Extraordinary Physics:** Weight, inertia, contact, force, real 3D spatial parallax, believable optics, and motivated cause-and-effect motion on screen. Never floaty, weightless, morphing, or frozen-set drift.
- **Extraordinary Aesthetics & Range (Never a Cage):** Scroll-stopping, tactile, handcrafted visual delight with zero synthetic AI slop (never stock-photo drift, never glossy plastic CG, never dead-center Midjourney clichés, never `miniature_twilight`). `graphic_twilight` is the default (`exhibit_b_safe=True` auto-enforced: zero venetian slats, room-tone hiss, stacked whooshes, hands, or cute props), while `optical_nocturne`, `noir_painted`, and unconstrained `custom` keep us free to create **wildly different, unforgettable worlds** — not 5–6 recycled templates.
- **Directed Multi-Beat Cinema:** Real film grammar (`CU → MS → WS`, distinct angles & camera moves, Rough→Fine Cut pacing, beat-locked stereo sound), using Blender 3D wherever it unlocks extraordinary camera choreography or physical simulation — and never forcing a tool where it compromises the look.
- **Clean Ecosystem Boundaries:** Drop-in ready for `SufiSoulLabs/exhibit-b` and `SufiSoulLabs/editorial-dossier-studio` while keeping `reel-cinema-plates` strictly decoupled and **100% commercial-clean** (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0` only).

### Pillar 2 — The Engineering Bar (Gold-Tier ROI Only)
- **Universal Multipliers Only:** Every upgrade must elevate *all* future shots (aesthetics, physics, retention, speed) — never bespoke single-shot bandages.
- **Grounded in Real-World Craft:** Research GitHub, HuggingFace, arXiv, and working film/VFX pipelines before designing — rely on what is actually practiced at the frontier, not guesswork.
- **Fast, Lean, Zero-Waste:** Fast cloud GPU pipelines, parallel fan-out, 100% SHA-256 caching (`$0.00` retakes on unchanged beats), `0` idle Modal containers, and Ponytail ruthlessness against bloat — always explaining clearly what was deleted and why.

### Pillar 3 — How We Operate Together (Structural Trust & Self-Critique)
- **Permanent Structural Fixes Over Promises:** Lock lessons into schemas, validators, pipelines, tests, and this handbook — never rely on "trying harder next time."
- **Prove First & Watch the Real Video:** Gate GPU renders with cheap Stage 0 stills/playblasts, **watch every rendered `.mp4` natively** to catch weak physics, slop, or style breaks before delivery, explain visual choices with pictures when helpful, and deliver finished videos cleanly (including Google Drive when asked).
- **Direct, Honest Partnership:** Give clear `(Recommended)` calls, admit honestly when output is lacking or a past cut deserves revisiting, and evolve this handbook continuously as our craft levels up.

---

## 1. Anti-AI-Slop Constitution (The 7 Practitioner Rules — `v6.1`)

Synthesized from peer-reviewed aesthetic bias research (*Oxford Journal of Aesthetics & Art Criticism* 2026), real AI film production breakdowns (*Flick* / Jaime Yao's *In 'twixt Vows*, *Arcloop*, *Higgsfield*, *Oakgen*, *Kompozy*, *getimg.ai*), and director-grade prompt engineering repos (*clsandoval/seedance-2.0*, *Yuyyxz/kling-prompt-engineering*):

> **Root Truth:** *"AI slop is not a model problem — it is what happens when you leave gaps in a brief and let the model fill every unspecified decision with its statistical training average (dead-center symmetry, ring-light evenness, spotless plastic surfaces, floating spectacle, and generic buzzwords)."*

1. **Observable Physics Only (Kill Hollow Buzzwords):** Anything a camera, light meter, microphone, or stopwatch cannot measure (`"cinematic"`, `"masterpiece"`, `"8k"`, `"4k"`, `"ultra detailed"`, `"hyperrealistic"`, `"epic"`, `"stunning"`, `"breathtaking"`) tells the model nothing and drags output toward generic slop. Write light direction, material state, lens reach, and concrete physical action. Enforced automatically by [`lint_antislop_prompts()`](scripts/hero_director.py).
2. **Break Bilateral Symmetry & Dead-Center Framing:** Generative models systematically default to centered subjects and left/right mirror framing (*Oxford JAAC* 2026). Place subjects off-center (rule of thirds), frame with asymmetric foreground silhouettes, and leave deliberate negative space on at least 2 of 3 beats. Monitored automatically by `symmetry_diff_mean` in [`scripts/tempo_gate.py`](scripts/tempo_gate.py).
3. **One Named Light Source + "What Stays Dark":** Flat light coming from everywhere at once is the #1 synthetic tell. Name ONE primary key light source, its direction, what catches it, and **explicitly state which zones stay distinctly dark**.
4. **Material History + Restrained Micro-Grain Last:** Spotless, newly-minted surfaces scream CGI. Name oxidation, dampness, patina, worn edges, and paper/ink tooth in every keyframe. Apply subtle luma-weighted organic paper/film micro-grain (`grain_strength` in [`LOOK_PRESETS`](scripts/cinema_optics.py)) at the end of H100 finishing to remove smooth plastic RIFE sheen — never as a crutch for weak light.
5. **Real-Place / Real-World Grounding Over Fantasy Clichés & Abstract Contraptions:** Generic prompts ("mystical glowing tower", "futuristic city") and unidentifiable AI props ("floating concentric brass rings", "mysterious hanging astrolabe/gyroscope", "abstract glowing sculpture") trigger instant AI-slop recognition and morphing geometry. Anchor every world to a real architectural/geographic tradition (e.g., *1920s Baltic iron railway hall*, *Northern Scottish basalt sea stack*, *Meiji wooden canal bridge*) and use **immediately recognizable real-world physical objects** with clear real-world mechanics (a ship's bell, swinging brass lantern, iron semaphore arm, mechanical flip-clock, porcelain teacup, rain-streaked train window, lighthouse lens).
6. **Contrast in Energy & Visual Restraint:** Do not scream spectacle on every frame. Contrast quiet tight physical triggers (`CU`) → kinetic architectural turns (`MS`) → breathing wide payoffs with open negative space (`WS`).
7. **Settle Stills First (~70% Cheap Iteration) + Surgical One-Variable Retakes:** Never accept the first generation blindly. Inspect clean full-bleed keyframes & `~14s` draft L4 playblasts before running video, watch the real `.mp4` natively, and re-shoot only weak beats (`$0.00` GPU on unchanged beats via SHA-256 cache).

---

## 2. Directing & Film Grammar (`v6.0–v6.1`)

- **Sequence Grammar Over Opt-In Effects:** Always pick a multi-beat pattern from [`references/cinematography_patterns.json`](references/cinematography_patterns.json) and declare constrained *CamPilot* camera attributes (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`) validated by [`validate_hero_sequence()`](scripts/hero_director.py). Single `>= 4.5s` slow push-ins and consecutive duplicate `(shot_size, camera_motion)` pairs are rejected structurally.
- **Two-Stage Rough Cut → Native Video Review → Fine Cut:** Never concatenate raw 4–5s generated clips end-to-end. Raw diffusion clips carry sluggish head/tail frames or late-clip drift (e.g., *Midnight Dispatch* Beat 1 drifted at `3.0s` — trimming to `1.85s` kept only the razor-sharp semaphore strike). Edit `edl.json` and run `hero_director.py edl.json --reassemble` (`< 2s` lossless `-c:v copy` CPU assembly, `$0.00` GPU).
- **Never Grade Motion From Still Strips Alone:** Always pass **both** [`scripts/tempo_gate.py`](scripts/tempo_gate.py) (optical-flow speed, cut detection, dead seconds, symmetry, sharpness, audio duration parity, `sheet_beats.png`) **and** native `.mp4` playback review via `view_file`.
- **Stage 0 Cheap Gate Before Cloud GPU:** Crop out any thin AI-generated borders on keyframes and inspect `35%`-res Modal L4 playblasts (`~14s`) or depth frames (`f01`, `f25`, `f49`) before touching H100.

---

## 3. Picking the Right Engine per Beat (True 3D + AI Hybrid Craft — `v6.4`)

Our `v6.4` studio keeps **only proven 24K Gold engines** (`0.00 GB` depth-warp bloat, `100%` `Apache-2.0`/`MIT`):

| Beat Need | Best Engine | Why (Earned Rule) |
| :--- | :--- | :--- |
| **True 3D Impossible Cameras** (bullet-time 110°–360° orbits, keyhole portals, 360° panoramic pans, Hitchcock Vertigo dolly-zooms, FPV needle-threads) | **`blender_native`** (Blender 4.5 Cycles GPU — Modal L4 OR Google Colab T4/L4 via `--local` — using **`RCP_BLENDER["rig_*"]`** + **`make_gouache_material`** + **`make_translucent_liquid_material`** + `stylize="graphic_ink"` Freestyle calligraphic ink + GPU Kuwahara) | **True 3D Rule (`v6.4`, earned live on *Through the Brass Keyhole*):** Single-image 2.5D depth-warping (`Depth-Anything-V2-Small`) squashes 2D hero objects flat like cardboard on ~30° orbits and snaps near-edge window bars off in mid-air on dolly-zooms because a 2D picture has no backside or off-screen geometry. Real 3D geometry in Blender 4.5 gives 100.0% solid silhouettes, backsides, and native 60fps slow-motion with zero AI melting. |
| **Exact 3D Blender physics inside 100% handcrafted AI aesthetics** (real 3D moving objects or real 3D rooms) | **`i2v_ttm`** (Real 3D Blender `mode="ttm_guide"` RGB + Object-Index Mask → `Wan2.2-I2V-A14B` **ICLR 2026 Time-to-Move Dual-Clock Denoising**, `Apache-2.0`, `0.00 GB` weights!) | **Anti-Speckle & Ghost-Free Mask Rules (`v6.2.1–v6.4`):** (1) Feed ONLY real 3D Blender `guide_video_mp4` — never single-image 2.5D warps; (2) Use **`base_hq` (16-step `CFG=3.5`)** for full-frame Blender portal/camera guides and **never** put `"dust motes"`/`"sparkles"` into an 8-step `slowmo_fix` TTM prompt (causes bright desk speckle blotches); (3) `build_ttm_latent_mask_np()` unions Frame 0's footprint (`M_eff(t) = dilate(max(M_0, M_t))`) so moving objects never ghost. |
| **Intricate illustrated hero stills & organic living motion** (flames, surface tension drops, rain, steam, swaying lamps, gentle sweeps) | **`i2v_a14b`** (`Wan2.2-I2V-A14B`: default **`slowmo_fix`** 4-step `Apache-2.0` LoRA + `MIT NAG 3.5`, OR flagship **`base_hq`** un-distilled 16–20-step `CFG=3.5`) | Pixel-exact from Frame 1 (`hero_image`). `slowmo_fix` eliminates `LightX2V 1022`'s sluggish slow-motion drag; `base_hq` delivers full un-distilled Newtonian physics. |
| **Bold animated 3D camera inside dense architectural enclosures** (arches, tunnels, iron gates, colonnades) | **`vace_depth_style`** (Blender 4.5 1-sample Mist depth → `Wan2.1-VACE` + Frame-1 style ref) | Exact 3D fly-throughs & crane orbits through dense architecture (*Midnight Dispatch* Beat 2). **Boundary Rule (`v6.0.1`):** Never feed isolated smooth geometric primitives in a void into `mask=255` VACE. |
| **Continuous-illusion portal transition** (mirror, window, archway linking World A → World B) | **`vace_matchcut`** (`reference_images=[img_a, img_b]`) or `i2v_a14b` `last_image` FLF2V | Follow the **1-to-1 Spatial Alignment & Endpoint Consistency Rule** (arXiv:2610.39179): paint a preview of World B inside World A's portal, and keep background camera perspective consistent on `last_image` endpoints. |

- **Speed Ramps, Auto-60fps Slow-Mo & 4-Frame Optical Bridges (`v6.3–v6.4`):** Set per-beat `"speed_ramp"` (`"bullet_freeze"`, `"whip_accel"`, `"impact_slowmo"`, `"snap_ramp"`) and `"transition_in"` (`"whip_pan_left"`, `"whip_pan_right"`, `"zoom_punch"`). Whenever a beat requests `"bullet_freeze"` or `"impact_slowmo"`, [`hero_director.py`](scripts/hero_director.py) automatically sources **60fps** frames (`fps=60` on `blender_native`, `out_fps=60` on H100 RIFE) so slow-motion hangs stay silky smooth. Optical bridges smear 2 tail + 2 head frames (`4` frames = `133 ms`), preserving exact `at_beat` J/L-cut audio timestamps.
- **Kinetic Speed, Prompt Homonym Rule & Resolution Tuning (`v6.2–v6.4`):** Default `i2v_a14b` uses `Apache-2.0` **`rzgar/Wan2.2_I2V_LightX2V_Slow-Mo_Fix`**; flagship physics/`i2v_ttm` beats use **`lora_preset="base_hq"`** (`16–20` steps `CFG=3.5`); resolution-aware `flow_shift` (`5.0` at 720p, `8.0` at 480p). **Homonym Camera-Rig Trap:** Never write `"crane"`, `"dolly"`, or `"pan"` literally inside video generation text prompts — keep rig names strictly in CamPilot JSON `camera_motion`.
- **Mandatory 3-Point Silhouette & Edge-Integrity Review Gate (`v6.4`):** [`scripts/tempo_gate.py`](scripts/tempo_gate.py) renders **6 high-res frames/beat (`0%..100%`)** on `sheet_beats.png` AND automatically encodes a `<= 4 MB` `qa/review_proxy.mp4`. Before ANY Drive upload or push, inspect ALL 6 frames per beat + watch `review_proxy.mp4` natively checking: (1) hero object silhouettes never squash, melt, or clip into supporting tables/surfaces; (2) architectural bars/frames never detach at frame borders; (3) dark matte surfaces stay free of speckle blotches.

---

## 4. Aesthetics, Color Science & Brand Safety

- **Non-Destructive Color SSOT ([`scripts/cinema_optics.py`](scripts/cinema_optics.py)):** Render 3D in scene-referred linear → OpenColorIO **`AgX`** (`AgX - Medium High Contrast`), and finish AI plates on GPU tensors via `LOOK_PRESETS` SSOT (`graphic_twilight` default + auto `exhibit_b_safe=True`, `optical_nocturne`, fixed `noir_painted`, unconstrained neutral `custom`). Never crush highlights or subtract sRGB blues.
- **Reference Image Anchors Style:** Video diffusion models drift photographic on text alone — always condition on an inspected full-bleed stylized reference image.
- **Automatic `exhibit-b` Brand Guardrails:** When `look="graphic_twilight"` (or `exhibit_b_safe=True`), automatically block `venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, and cute props — leaving standalone looks unrestricted.

---

## 5. Audio, Cloud Speed & Pipeline Hygiene (`~38 min → ~3–5 min`)

- **Beat-Locked 3-Scale Synchronized Stereo Audio ([`scripts/soundstage.py`](scripts/soundstage.py) + [`scripts/hero_director.py`](scripts/hero_director.py)):** Layer `MIT ACE-Step-1.5` chamber score + timestamped `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley (`-14.0 LUFS / -1.2 dBTP`, automatic `video_dur + 0.5s` pad guard). Use symbolic **`"at_beat": "beat_2", "offset_s": -0.25`** (250 ms J-cut pre-lap) so Fine-Cut `--reassemble` automatically re-locks every Foley hit to the exact trimmed cut boundaries on local CPU (`$0.00`, `< 2s`).
- **Host-Agnostic GPU Compute (`v6.4`):** [`scripts/blender_worker.py`](scripts/blender_worker.py) runs identically on **Modal L4 (`backend="modal"`)** OR **Google Colab T4/L4 (`backend="local"` / `--local`, zero `modal` package required)** — never hard-locked to a single GPU host. [`scripts/hero_director.py`](scripts/hero_director.py) dispatches all lanes concurrently with per-beat parallel `a14b_hq_*` containers.
- **100% SHA-256 Caching Across All Tiers (`v6.1`):** `blender_manifest.json`, `cinema_manifest.json`, and `soundstage_manifest.json` all cache outputs by SHA-256 — one-variable retakes and Fine Cut re-assemblies cost `$0.00` on unchanged beats.
- **Zero Idle Billing, Zero Local Heavy Loops, 100% Commercial-Clean SPDX:** Verify `0` active containers / `Usage rate: 0.00/hr` (`modal container list` or `colab --auth=adc usage`) after every cloud run, run QA purely on `ffmpeg + NumPy + PIL` (`zero cv2`), and enforce `Apache-2.0 / MIT / BSD-3-Clause / CC0-1.0` in [`references/license_manifest.json`](references/license_manifest.json) via `pytest` (`< 20s` suite).

---

## 6. The Graveyard — Traps & Low-ROI Ideas We Killed

| Killed / Rejected Item | Version Retired | Why It Failed / Was Cut |
| :--- | :---: | :--- |
| **Single-Image 2.5D Depth-Warp Camera Control (`camera_move` + `Depth-Anything-V2-Small-hf`)** | `v6.4` | Proven failure on *Through the Brass Keyhole* Beats 2 & 3: a single 2D illustration has no backside, thickness, or off-screen geometry — ~30° `bullet_arc_right` squashed the teacup flat into the wooden desk, and `dolly_zoom` shrank the window frame inward so the upper-right muntin bar snapped off in mid-air. Purged completely in favor of real 3D Blender 4.5 geometry + Gouache/Ink NPR. |
| **`ostris/wan22_i2v_14b_orbit_shot_lora`** | `v6.3` | Silver-tier / small tutorial-trained LoRA with photoreal drift risk on illustrated gouache aesthetics — explicitly rejected under our 24K-Gold-only mandate in favor of real 3D Blender 4.5 `rig_bullet_time_orbit`. |
| **`ReCamMaster`, `Uni3C`, `Wan2.2-Fun-A14B-Control-Camera`** | `v6.3` | Wrong base or heavy bloat (`ReCamMaster`: Wan2.1 T2V 480p only + 28 GB; `Uni3C`: Wan2.1 + PyTorch3D C++ build; `Wan2.2-Fun-Camera`: 64 GB custom fork). |
| **`MiniMax-H3` (33B), `SkyReels-V3/V4`, `Go-with-the-Flow` (Modified Apache Sec. 10)** | `v6.2` | Violated our strict commercial-clean SPDX lock (territorial/revenue gates, custom community restrictions, or mandatory film-credits clause); `Apache-2.0` TTM also beat GWTF outright without training. |
| **`Helios` (TPAMI 2026), `LongCat-Video`, `Diffusion-as-Shader`, `NewtonGen`, `64 GB` `Wan2.2-VACE-Fun`** | `v6.2` | Wrong job (minute-scale streaming/avatars or older CogVideoX-5B) or massive `64 GB` custom stack bloat — `0.00 GB` TTM on `Wan2.2-I2V-A14B` + Blender 4.5 solves 5–10s hero physics cleaner & sharper. |
| **Local-CPU Static-Room Camera Projection (`blender_projector.py`, `scene_composer.py`, `polyhaven_cache.py`, `~2,900 LOC`)** | `v6.1` | Built to fake 3D motion on slow 2-vCPU local Blender (`22 min/shot`). Obsoleted by cloud GPU `blender_worker.py` (`~15s`) + `i2v_ttm` / `vace_depth_style` + `i2v_a14b`. |
| **Slow Local CPU Painterly Filter (`~730 LOC` in `cinema_optics.py` + `finish_noir_painted_plate`)** | `v6.1` | Took ~8 min on 2-vCPU VM. Replaced by `<2ms/frame` GPU `apply_gpu_look_finish_torch()` + Blender 4.5 GPU Gouache/Kuwahara/Freestyle NPR. |
| **2.5D Single-Photo Depth Warper (`photo_3d_cam.py`, `video_depth.py`, `656 LOC`)** | `v6.1` | Unused since `v4.0`; failed on wide angles due to Z-buffer tearing & missing backsides. |
| **Host-Repo Compositing & Depth-Title Glue (`editorial_bridge.py`, `depth_title.py`, `composite_helpers.py`, `~1,200 LOC`)** | `v6.1` | Outside hero-shots-only scope (host repos simply drop in finished `1080×1920 @ 30fps` hero MP4s). |
| **Stale `references/shot_recipes.md` (`v5.0`)** | `v6.1` | Contradicted `v6.0+` open aesthetics and multi-beat grammar. |
| **35mm Photographic Stack (`film_emulsion.py`, Kodak LUTs, `f/1.8` bokeh, `FlashVSR+`, `RealESRGAN`, `HPS2.1`/`MPS`)** | `v4.4` | Directly fought illustrated/painted aesthetics and added GBs of dead weights. |
| **Non-Commercial / Restricted Weights (`MMAudio`, `LTX-2/2.5`, `HunyuanVideo-Foley`, `TRELLIS.2`, `apple/ml-sharp`, `DA3-Large`)** | `v3.5–v6.0` | `CC-BY-NC`, ARR caps, gated DINOv3/RMBG-2.0, territorial bans, or `GPL-3.0` — violated strict commercial-clean SPDX lock. |
| **Destructive sRGB Blue-Kill (`excess_b * 0.54`) & `0.82` Luma Crush + `miniature_twilight` Preset** | `v6.0` | Muddy brown skies & dull highlights; `miniature_twilight` explicitly rejected by founder taste review. |
| **Geometry-Nodes Brush Cards, Multiplicative `diffuse(t)/diffuse(kf)` Relighting, 8-bit Depth PNGs, `torch.compile`/`TeaCache` on 4–6 Step Wan** | `v4.0–v6.0` | Slow, noisy, banded, or fragile on short distilled runs. |

---

## 7. Evolution Ledger

| Version | Commit | High-ROI Milestone |
| :---: | :---: | :--- |
| `v1.0–v3.4` | `74cbf8d`..`b90a70f` | Modal H100 foundation (`Wan2.2-I2V-A14B` + `LightX2V` + `PainterI2V` + `MIT NAG`, `Wan2.1-VACE`, `RIFE v4.26`, `MIT ACE-Step-1.5`), SHA-256 caching, `480p`/`720p` cost routing. |
| `v3.5–v5.0.2` | `b1e2aa6`..`aa22c28` | Strict 100% commercial-clean SPDX lock (`MMAudio` purged, `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley added), `v4.4` photographic purge, OKLab palette lock. |
| `v6.0–v6.0.1` | `6f40b48`..`572c14a` | Directed Multi-Beat Hero Cinema (*FilMaster*/*CamPilot* patterns + `hero_director.py`), Rough→Fine Cut `edl.json`, zero-dependency `tempo_gate.py` + mandatory native MP4 review, Modal L4 `bpy==4.5.0` GPU farm (`15s` depth pass), `vace_depth_style` (+ live A/B boundary rule), H100 GPU finish, non-destructive `AgX` + open `LOOK_PRESETS`, audio pad guard, living `HANDBOOK.md`. |
| `v6.1–v6.1.1` | `e7a999b`..`91c77bd` | **Ponytail Purge, Anti-AI-Slop Upgrade & North Star:** Deleted `~6,896 LOC` (`-64%` total repo), shipped 4-way parallel H100 fan-out, L4 SHA-256 caching, `LOOK_PRESETS` SSOT + organic micro-grain, smart beat frame sizing, lossless `-c:v copy` concat, Anti-AI-Slop validators, and Section 0 Founder Mandate. |
| `v6.2–v6.2.1` | `848d1b5`..`b8ee25f` | **World-Class Physics + Aesthetics Leap & Ghost-Free TTM Fix:** Shipped training-free ICLR 2026 **`i2v_ttm`** Dual-Clock Denoising (`Apache-2.0`, `0.00 GB` weights) with automatic **`M_0 ∪ M_t` + latent dilation** (`build_ttm_latent_mask_np`); **`Slow-Mo Fix`** (`Apache-2.0`) + un-distilled **`base_hq`** flagship tier; Blender 4.5 GPU NPR/Caustics/Light-Linking/`ttm_guide`; 5-way parallel fan-out; beat-locked J/L-cut audio auto-sync; `on_twos_15` cadence; 3 title-sequence patterns; Homonym Camera-Rig & Grounded Real-World Subjects anti-slop rules; and `tempo_gate.py` beat head-motion telemetry. |
| `v6.3` | `76085b2` | Shipped Blender 4.5 5-Rig Impossible-Camera Suite, `speed_ramp` + auto-`60fps` RIFE + 4-frame optical whip/zoom bridges, 14 patterns, and per-beat parallel `base_hq` dispatch. (Single-image 2.5D depth-warp later failed live silhouette/edge proof and was purged in `v6.4`.) |
| `v6.4` | *current* | **True 3D Impossible-Camera Architecture & Hardened Review Gate (`0.00 GB` extra weights):** Purged fake single-image 2.5D depth-warping (`camera_move` + `Depth-Anything-V2-Small-hf`, back to 12/12 SPDX); upgraded `blender_worker.py` with reusable `make_gouache_material`, `make_translucent_liquid_material`, Cycles `Freestyle` calligraphic ink + GPU Kuwahara, native 60fps slow-mo Blender rendering, and host-agnostic **`backend="local"` / `--local`** execution for **Google Colab T4/L4 GPU** (zero Modal lock-in); upgraded `tempo_gate.py` to **6 high-res frames/beat (`0%..100%`)** + automatic `<= 4 MB` `qa/review_proxy.mp4`. |
