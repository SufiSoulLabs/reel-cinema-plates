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
5. **Real-Place / Real-Era Grounding Over Fantasy Clichés:** Generic prompts ("mystical glowing tower", "futuristic city") trigger Midjourney clichés (floating gears, stardust, neon fog). Anchor every world to a real architectural/geographic tradition (e.g., *1920s Baltic iron railway hall*, *Northern Scottish basalt sea stack*, *Meiji wooden canal bridge*).
6. **Contrast in Energy & Visual Restraint:** Do not scream spectacle on every frame. Contrast quiet tight physical triggers (`CU`) → kinetic architectural turns (`MS`) → breathing wide payoffs with open negative space (`WS`).
7. **Settle Stills First (~70% Cheap Iteration) + Surgical One-Variable Retakes:** Never accept the first generation blindly. Inspect clean full-bleed keyframes & `~14s` draft L4 playblasts before running video, watch the real `.mp4` natively, and re-shoot only weak beats (`$0.00` GPU on unchanged beats via SHA-256 cache).

---

## 2. Directing & Film Grammar (`v6.0–v6.1`)

- **Sequence Grammar Over Opt-In Effects:** Always pick a multi-beat pattern from [`references/cinematography_patterns.json`](references/cinematography_patterns.json) and declare constrained *CamPilot* camera attributes (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`) validated by [`validate_hero_sequence()`](scripts/hero_director.py). Single `>= 4.5s` slow push-ins and consecutive duplicate `(shot_size, camera_motion)` pairs are rejected structurally.
- **Two-Stage Rough Cut → Native Video Review → Fine Cut:** Never concatenate raw 4–5s generated clips end-to-end. Raw diffusion clips carry sluggish head/tail frames or late-clip drift (e.g., *Midnight Dispatch* Beat 1 drifted at `3.0s` — trimming to `1.85s` kept only the razor-sharp semaphore strike). Edit `edl.json` and run `hero_director.py edl.json --reassemble` (`< 2s` lossless `-c:v copy` CPU assembly, `$0.00` GPU).
- **Never Grade Motion From Still Strips Alone:** Always pass **both** [`scripts/tempo_gate.py`](scripts/tempo_gate.py) (optical-flow speed, cut detection, dead seconds, symmetry, sharpness, audio duration parity, `sheet_beats.png`) **and** native `.mp4` playback review via `view_file`.
- **Stage 0 Cheap Gate Before Cloud GPU:** Crop out any thin AI-generated borders on keyframes and inspect `35%`-res Modal L4 playblasts (`~14s`) or depth frames (`f01`, `f25`, `f49`) before touching H100.

---

## 3. Picking the Right Engine per Beat (3D + AI Hybrid Craft)

Our `v6.1` studio keeps **only the 4 highest-ROI engines** (all legacy static-room camera-projection & 2.5D photo-warping bloat retired):

| Beat Need | Best Engine | Why (Earned Rule) |
| :--- | :--- | :--- |
| **Bold animated 3D camera inside dense architectural enclosures** (arches, tunnels, iron gates, colonnades) | **`vace_depth_style`** (Modal L4 1-sample Blender Mist depth `~15s` → H100 `Wan2.1-VACE` + Frame-1 style ref) | Delivers exact 3D fly-throughs & crane orbits with zero blocky CG (*Midnight Dispatch* Beat 2). **Boundary Rule (`v6.0.1`):** Do **NOT** feed isolated smooth geometric primitives (floating toruses/spheres in a void) into `mask=255` `vace_depth_style` — they trigger VACE's glossy 3D metallic CGI prior (*The Sunken Observatory* Beat 2 live A/B). |
| **Intricate illustrated hero mechanisms & organic living motion** (flames, prisms, armillary rings, trams, water ripples) | **`i2v_a14b`** (`Wan2.2-I2V-A14B` + `LightX2V 4-step` + `PainterI2V 1.18` + `MIT NAG 3.5`) | Starts 100% pixel-exact from Frame 1 (`hero_image`), preserving hand-inked linework & printmaking texture cleanly across cuts. Use Alibaba's concise `"Motion + Camera movement"` formula and trim to the cleanest `1.5–2.6s` window in Fine Cut. |
| **Physically exact 3D lighting, mirrors, glass caustics, or mechanical precision** | **`blender_native`** (Modal L4 `bpy==4.5.0` Cycles GPU + `AgX` + GPU OIDN) | True path-traced optics and multi-angle 3D consistency where diffusion would hallucinate geometry. |
| **Continuous-illusion portal transition** (mirror, window, archway linking World A → World B) | **`vace_matchcut`** (`reference_images=[img_a, img_b]`) | Follow the **1-to-1 Spatial Alignment Rule**: paint a preview of World B *inside* World A's portal on Act I's end frame; never bridge landmarks rotated 180° apart. |

- **Distilled Diffusion Tuning:** `LightX2V` 4–6 step LoRAs cut H100 denoising `4×`; **`PainterI2V` (`1.18`)** fixes 4-step slow-motion damping; **`MIT NAG` (`3.5`)** restores negative-prompt steering at `guidance_scale=1.0`.
- **Smart Beat Frame Sizing (`v6.1`):** `smart_frames_for_beat()` sizes each `i2v_a14b` beat strictly to `trim_start_s + duration_s * speed + 0.45s` (snapped to `4k+1` in `[33, 65]`), cutting H100 compute ~25–35% on punchy 1.6–2.2s beats.

---

## 4. Aesthetics, Color Science & Brand Safety

- **Non-Destructive Color SSOT ([`scripts/cinema_optics.py`](scripts/cinema_optics.py)):** Render 3D in scene-referred linear → OpenColorIO **`AgX`** (`AgX - Medium High Contrast`), and finish AI plates on H100 CUDA tensors via `LOOK_PRESETS` SSOT (`graphic_twilight` default + auto `exhibit_b_safe=True`, `optical_nocturne`, fixed `noir_painted`, unconstrained neutral `custom`). Never crush highlights or subtract sRGB blues.
- **Reference Image Anchors Style:** Video diffusion models drift photographic on text alone — always condition on an inspected full-bleed stylized reference image.
- **Automatic `exhibit-b` Brand Guardrails:** When `look="graphic_twilight"` (or `exhibit_b_safe=True`), automatically block `venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, and cute props — leaving standalone looks unrestricted.

---

## 5. Audio, Cloud Speed & Pipeline Hygiene (`~38 min → ~3 min`)

- **3-Scale Synchronized Stereo Audio ([`scripts/soundstage.py`](scripts/soundstage.py)):** Layer `MIT ACE-Step-1.5` chamber score + J/L-cuts + timestamped `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley (`-14.0 LUFS / -1.2 dBTP`), with automatic `video_dur + 0.5s` audio padding so `-shortest` never clips video.
- **4-Way Parallel Cloud Fan-Out (`v6.1`):** [`scripts/hero_director.py`](scripts/hero_director.py) dispatches Modal L4 Blender, Modal H100 `i2v_a14b`, Modal H100 `vace_*`, and Modal L40S Soundstage **simultaneously** (`ThreadPoolExecutor(max_workers=4)`), eliminating serial 27B→14B model swapping on one H100 (~9.5 min → ~3.5 min at `$0.00` extra GPU cost).
- **100% SHA-256 Caching Across All 3 Cloud Tiers (`v6.1`):** `blender_manifest.json` (L4), `cinema_manifest.json` (H100), and `soundstage_manifest.json` (L40S) all cache outputs by SHA-256 — one-variable retakes and Fine Cut re-assemblies cost `$0.00` on unchanged beats.
- **Zero Idle Billing, Zero Local Heavy Loops, 100% Commercial-Clean SPDX:** Keep `scaledown_window=2`, verify `modal container list` shows `0` active containers after every cloud run, run QA purely on `ffmpeg + NumPy + PIL` (`zero cv2`), and enforce `Apache-2.0 / MIT / BSD-3-Clause / CC0-1.0` in [`references/license_manifest.json`](references/license_manifest.json) via `pytest` (`< 10s` suite).

---

## 6. The Graveyard — Traps & Low-ROI Ideas We Killed

| Killed / Rejected Item | Version Retired | Why It Failed / Was Cut |
| :--- | :---: | :--- |
| **Local-CPU Static-Room Camera Projection (`blender_projector.py`, `scene_composer.py`, `polyhaven_cache.py`, `~2,900 LOC`)** | `v6.1` | Built to fake 3D motion on slow 2-vCPU local Blender (`22 min/shot`). Punished wide orbits with large disocclusion masks, caused boring slow push-ins, and ate 110s of pytest runtime. Obsoleted by Modal L4 `blender_worker.py` (`15s`) + `vace_depth_style` + `i2v_a14b`. |
| **Slow Local CPU Painterly Filter (`~730 LOC` in `cinema_optics.py` + `finish_noir_painted_plate`)** | `v6.1` | Took ~8 min on 2-vCPU VM and was bypassed by `graphic_twilight`, `optical_nocturne`, and `custom`. Replaced by `<2ms/frame` H100 `apply_gpu_look_finish_torch()` + subtle organic micro-grain. |
| **2.5D Single-Photo Depth Warper (`photo_3d_cam.py`, `video_depth.py`, `656 LOC`)** | `v6.1` | Unused since `v4.0`; `i2v_a14b` animates single illustrations with zero Z-buffer tearing, and Modal L4 Blender (`15s`) handles true 3D moves. |
| **Host-Repo Compositing & Depth-Title Glue (`editorial_bridge.py`, `depth_title.py`, `composite_helpers.py`, `~1,200 LOC`)** | `v6.1` | Outside hero-shots-only scope (host repos simply drop in finished `1080×1920 @ 30fps` hero MP4s). |
| **Stale `references/shot_recipes.md` (`v5.0`)** | `v6.1` | Contradicted `v6.0+` open aesthetics and multi-beat grammar. |
| **35mm Photographic Stack (`film_emulsion.py`, Kodak LUTs, `f/1.8` bokeh, `FlashVSR+`, `RealESRGAN`, `HPS2.1`/`MPS`)** | `v4.4` | Directly fought illustrated/painted aesthetics and added GBs of dead weights. |
| **Non-Commercial / Restricted Weights (`MMAudio`, `LTX-2/2.5`, `HunyuanVideo-Foley`, `TRELLIS.2`, `apple/ml-sharp`, `DA3-Large`)** | `v3.5–v6.0` | `CC-BY-NC`, ARR caps, territorial bans, or `GPL-3.0` — violated strict commercial-clean SPDX lock. |
| **Destructive sRGB Blue-Kill (`excess_b * 0.54`) & `0.82` Luma Crush + `miniature_twilight` Preset** | `v6.0` | Muddy brown skies & dull highlights; `miniature_twilight` explicitly rejected by founder taste review. |
| **Geometry-Nodes Brush Cards, Multiplicative `diffuse(t)/diffuse(kf)` Relighting, 8-bit Depth PNGs, `torch.compile`/`TeaCache` on 4–6 Step Wan** | `v4.0–v6.0` | Slow, noisy, banded, or fragile on short distilled runs. |

---

## 7. Evolution Ledger

| Version | Commit | High-ROI Milestone |
| :---: | :---: | :--- |
| `v1.0–v3.4` | `74cbf8d`..`b90a70f` | Modal H100 foundation (`Wan2.2-I2V-A14B` + `LightX2V` + `PainterI2V` + `MIT NAG`, `Wan2.1-VACE`, `RIFE v4.26`, `MIT ACE-Step-1.5`), SHA-256 caching, `480p`/`720p` cost routing. |
| `v3.5–v5.0.2` | `b1e2aa6`..`aa22c28` | Strict 100% commercial-clean SPDX lock (`MMAudio` purged, `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley added), `v4.4` photographic purge, OKLab palette lock. |
| `v6.0–v6.0.1` | `6f40b48`..`572c14a` | Directed Multi-Beat Hero Cinema (*FilMaster*/*CamPilot* patterns + `hero_director.py`), Rough→Fine Cut `edl.json`, zero-dependency `tempo_gate.py` + mandatory native MP4 review, Modal L4 `bpy==4.5.0` GPU farm (`15s` depth pass), `vace_depth_style` (+ live A/B boundary rule), H100 GPU finish, non-destructive `AgX` + open `LOOK_PRESETS`, audio pad guard, living `HANDBOOK.md`. |
| `v6.1` | `e7a999b` | **Ponytail Purge & Anti-AI-Slop Upgrade:** Deleted `~6,896 LOC` (`-64%` total repo, `pytest 120s → 16.4s`) leaving 6 razor-sharp core modules; shipped 4-way parallel `A14B + VACE` H100 fan-out, L4 Blender SHA-256 caching, `LOOK_PRESETS` SSOT + cached vignette + subtle H100 organic micro-grain, smart beat frame sizing, lossless `-c:v copy` EDL concat, and Anti-AI-Slop Constitution + buzzword/symmetry/sharpness validators. |
| `v6.1.1` | *current* | Anchored **Section 0 — The North Star (Founder Mandate & Gold Standard)** at the top of `HANDBOOK.md`: extraordinary physics + extraordinary aesthetics, every tool/tech/practice worth its weight in gold, evolving continuously as we discover better. |
