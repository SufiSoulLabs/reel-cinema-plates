# `reel-cinema-plates` — Living Craft & Engineering Handbook

> **Ordered strictly by importance (top = non-negotiable on every shot, bottom = reference history).**
> Every rule earns its place through live A/B proof, failure-mode prevention, or frontier VFX craft. Anything that isn't 24K gold gets upgraded or moved to the Graveyard.

---

## 1. The North Star & Non-Negotiables (Highest Priority)

> **Founder Mandate:** Every 5–10 second hero shot must be **extraordinary — in physics, and in aesthetics**. Every tool, model, script, and practice in our stack must be **worth its weight in gold**. If a shot feels ordinary, synthetic, weightless, or derivative — or a tool isn't pulling gold-tier lift — we are doing something wrong.

- **Extraordinary Physics & Mandatory 3D Spectacle Hard Gate (`v7.2`):** Weight, inertia, contact, gravity, real 3D spatial parallax, believable optics, and motivated cause-and-effect motion on screen. **Flat 2D image-to-video photo-animation alone NEVER counts as a hero shot.** Enforced structurally by [`validate_hero_sequence()`](scripts/hero_director.py): every hero sequence MUST include at least one **True-3D Spectacle Beat** (`blender_native`, `i2v_ttm`, `vace_depth_style`, or 3D-guided `i2v_ti2v_5b`) with a real hero camera/time move (`bullet_orbit`, `orbit` 180°–360°, `flythrough`/keyhole/FPV, `dolly_zoom`, `crane`, `whip`, or `bullet_freeze`/`impact_slowmo`). Flat 2D AI beats claiming `bullet_orbit`/`orbit`/`flythrough`/`dolly_zoom` are hard-rejected. Never floaty, weightless, morphing, or frozen-set drift.
- **Extraordinary Aesthetics & Range (Never a Cage):** Scroll-stopping, tactile, handcrafted visual delight with zero synthetic AI slop. Never lock into 5–6 recycled templates — create **wildly different, unforgettable worlds**.
- **Permanent Structural Fixes Over Promises:** Lock every lesson into schemas, validators, pipelines, tests, and this handbook — never rely on "trying harder next time."
- **Zero-Burn Cloud Hygiene:** Unconditionally shut down cloud GPUs (`trap cleanup EXIT`) after every run and verify `Usage rate: 0.00/hr` / `Active assignments: 0` (`colab --auth=adc usage` or `modal container list`).
- **100% Commercial-Clean SPDX Lock:** Every entry in [`references/license_manifest.json`](references/license_manifest.json) (`16/16`) MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`, `OFL-1.1` only).
- **Strict Repo Decoupling:** Drop-in ready for `SufiSoulLabs/exhibit-b` and `SufiSoulLabs/editorial-dossier-studio` with zero repo coupling.
- **Plain Visual English & Honest Partnership:** Describe aesthetic choices and fixes in plain visual English with side-by-side pictures (keep shader/pipeline internals in code and plan docs). Give clear `(Recommended)` calls and admit honestly when a beat needs a surgical retake.

---

## 2. Visual Taste DNA, 20 Pinned Anchors & The 6 Laws of Awe-Inspiring Hero Shots

- **Mandatory Step 0 — Anti-Amnesia Anchor Check:** Never guess aesthetics from memory after compaction. Always open [`references/taste_anchors/`](references/taste_anchors/) via `view_file` before designing, and mechanically stitch every Stage 0 still beside its target painting via `cinema_optics.make_reference_comparison_strip()`.
- **20 Locked User-Approved Visual Anchors (`references/taste_anchors/*.jpg`):** `graphic_twilight_vermilion`, `risograph_overprint`, `shin_hanga_indigo_lantern`, `eyvind_earle_terracotta`, `wong_kar_wai_rain`, `bioluminescent_abyss`, `sumie_ink_mist`, `stained_glass_jewel`, `monument_valley_escher`, `aerochrome_crimson`, `cloisonne_enamel`, `architectural_papercut`, `wet_cyanotype`, `dichroic_glass`, `persian_muqarnas_tilework`, `backlit_alabaster`, `tiffany_artnouveau_glass`, `andalusian_lattice_pool`, `celadon_porcelain_mist`, and `murano_glass_caustics`.
- **Calibrated Visual Taste DNA (v3 — Subject-Free):**
  - **YES:** **Luminous, color-bathed, 3-dimensional worlds** where colored light passes through or transforms **translucent, refractive, or finely crafted materials** (blown/stained/dichroic glass, backlit alabaster, celadon porcelain, water caustics, rain, mist, bioluminescence, silkscreen/woodblock/cyanotype/enamel) with **intricate, graceful organic OR geometric detail**.
  - **NEVER CONSTRAIN TO ARCHITECTURE:** Apply this light-and-material poetry freely across **nature, ocean, sky, botanicals, landscapes, cosmos, everyday hero objects, AND architecture**.
  - **NEVER:** Bleak concrete minimalism or empty brutalist slabs; pitch-black/charcoal noir gloom or drab gray stone; flat decorative 2D book/screen panels lacking spatial depth; heavy/chunky rough linocut outlines; floating stock-wallpaper clichés; cute cozy miniatures (`Handmade Diorama`, `Miniature Twilight`); or blurry/muddy washes (`Nocturnal Watercolor`, muddy brown).

### The 6 Laws of Literally Awe-Inspiring Hero Shots (`v7.2`)
1. **True-3D Spectacle First — Never Ship Flat 2D Photo-Wiggles Alone (`v7.2` Hard Gate):** Every hero shot MUST anchor at least one signature spectacle beat in **True 3D (`blender_native` with real sculpted/CC0 museum scans + 5 impossible camera rigs, OR Blender-as-Director 3D guides driving `i2v_ttm` / `vace_depth_style`)** — bullet-time 180°–360° orbits, keyhole portal fly-throughs, banking FPV dives, Vertigo dolly-zooms, or real physics impacts. Supporting organic beats may use `i2v_a14b` / `i2v_ti2v_5b`, and never fake living organic forms with raw Python `sin()` math.
2. **4-Layer Living Depth:** Every beat carries (1) soft foreground bokeh motes (`add_living_bokeh_particles`), (2) micro-imperfect hero detail, (3) **animated** light-reactive midground (moving ripples, living caustic webs, curling mist), and (4) breathing negative-space horizon/abyss. Never leave water surfaces, skies, or light shafts frozen.
3. **Real Optical Phenomena Over Generic PBR Plastic:** Use Blender 4.5 `make_thin_film_glass_material()` (Thin-Film Interference + 3-channel RGB Spectral Dispersion), animated `make_gobo_light()` (`water_caustics`, `rose_window`, `lattice_lace`), `add_dynamic_paint_water()`, and GPU Compositor lens dispersion + dual-pass glow (`optical_finish=True`).
4. **Crisp Painted Light Planes for Graphic Worlds:** For graphic-print worlds (`graphic_twilight`, `risograph_overprint`, `shin_hanga_indigo_lantern`, `eyvind_earle_terracotta`), use `make_gouache_material(..., style="graphic_toon")` (`ShaderNodeBsdfToon` + flat-bristle normal maps), `make_translucent_liquid_material()`, `make_painted_sky_world()` (`Is Camera Ray` sky/jewel-shadow split), `setup_graphic_light_rig()`, Cycles Freestyle calligraphic ink, and fast `<15ms/frame` `apply_painted_canvas_finish()`.
5. **Embodied Camera Physics & Pulse-Timed Cuts:** Cameras obey weight, anticipation, and settle. Cut on physical energy peaks (droplet impact, bell pulse, light sweep) with clean `hard_cut` / `match_cut` on serene optical worlds rather than forcing synthetic smear bridges everywhere.
6. **Open Color SSOT & Automatic `exhibit-b` Brand Guardrails ([`scripts/cinema_optics.py`](scripts/cinema_optics.py)):** Render 3D in linear → OpenColorIO `AgX` (`AgX - Medium High Contrast`), finish AI plates non-destructively on GPU (`LOOK_PRESETS`: `graphic_twilight` default with auto `exhibit_b_safe=True`, `optical_nocturne`, `noir_painted`, neutral `custom`). Never crush highlights or subtract sRGB blues. When `exhibit_b_safe=True`, automatically block `venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, and cute props.

---

## 3. Mandatory Quality Gates & Directing Workflow

1. **Stage 0 — Film Grammar + True-3D Spectacle Hard Gate + Side-by-Side Still Gate (~70% Cheap Iteration):**
   - Pick a multi-shot pattern from [`references/cinematography_patterns.json`](references/cinematography_patterns.json) (14 patterns) and declare constrained *CamPilot* camera attributes (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`) validated by [`validate_hero_sequence()`](scripts/hero_director.py). Single `>= 4.5s` slow push-ins, consecutive duplicate `(shot_size, camera_motion)` pairs, **pure 2D flat-photo AI sequences with no True-3D spectacle beat**, and **flat 2D AI beats claiming `bullet_orbit`/`orbit`/`flythrough`/`dolly_zoom`** are hard-rejected structurally before any GPU runs.
   - Always condition video diffusion on an inspected full-bleed stylized reference keyframe (never text-only, and crop any thin AI borders).
   - **Continuous-Motion Keyframe Rule (`v7.0.1`):** Never start an AI video beat on a frozen mid-air splash crown — diffusion models struggle to collapse frozen splashes and hallucinate floating bubbles. Start beats on poised pre-impact tension or continuous fluid motion.
   - **Wan 2.2 5-Slot Motion Prompt Grammar (`v7.1`):** Prevent end-of-clip "snap-back" recoils and invented camera drift by structuring AI beat prompts in order: (1) stationary anchor, (2) explicit camera behavior (`"locked-off static frame, camera remains completely unmoving"` on `static` beats, checked by `lint_antislop_prompts()`), (3) single chronological action with an **explicit end state** (*"ending with..."*), (4) **positive motion boundaries** (*"only X moves; Y stays completely still"* — essential when `CFG=1`), and (5) light/material/mood last.
   - Stitch every Stage 0 keyframe (or `35%` draft Blender render) beside its target anchor via `make_reference_comparison_strip()` and inspect via `view_file` BEFORE launching video GPU passes.
2. **Stage 1 — Host-Agnostic GPU Render (100% SHA-256 Cached):**
   - `blender_manifest.json`, `cinema_manifest.json`, and `soundstage_manifest.json` cache every beat and stem by SHA-256 so surgical 1-beat retakes cost `$0.00` on unchanged beats.
   - Reserve a `+0.60s` tail buffer (`smart_frames_for_beat()` capped at `81f @ 16fps` / `97f @ 24fps`) so Fine Cut trims *before* late-clip AI drift.
3. **Stage 2 — Mandatory 3-Point Visual & Native Video Review Gate → Surgical Retake → Fine Cut (`<2s` CPU):**
   - Never grade motion from still strips alone. Always run [`scripts/tempo_gate.py`](scripts/tempo_gate.py) (`$0.00` CPU, zero `cv2` — checks **2D-FFT global lurch/recoil**, **1-frame freeze-snaps**, and **5-frame pulldown cadence**) AND inspect **both** all **6 frames/beat (`0%..100%`) on `sheet_beats.png`** AND **native playback of `qa/review_proxy.mp4` (`<= 4 MB`) with audio** via `view_file` before any delivery or Drive upload.
   - Check every beat for: (1) smooth physical inertia with zero recoil/lurch snaps, (2) solid silhouettes (no melting or floating artifacts), (3) intact frame-edge geometry, and (4) clean dark surfaces + audio-to-impact sync.
   - Trim sluggish heads/tails or retiming via `edl.json` + `hero_director.py edl.json --reassemble` (`< 2s` lossless `-c:v copy` concat, `$0.00` GPU, auto-resyncs symbolic `at_beat` audio).

---

## 4. Anti-AI-Slop Constitution (The 7 Practitioner Rules)

> **Root Truth:** *"AI slop is not a model problem — it is what happens when you leave gaps in a brief and let the model fill every unspecified decision with its statistical training average (dead-center symmetry, ring-light evenness, spotless plastic surfaces, floating spectacle, and generic buzzwords)."*

1. **Observable Physics Only (Kill Hollow Buzzwords):** Never write unmeasurable buzzwords (`"cinematic"`, `"masterpiece"`, `"8k"`, `"4k"`, `"ultra detailed"`, `"hyperrealistic"`, `"epic"`, `"stunning"`, `"breathtaking"`). Name light direction, material state, lens reach, and concrete physical action. Checked automatically by [`lint_antislop_prompts()`](scripts/hero_director.py).
2. **Break Bilateral Symmetry & Dead-Center Framing:** Place subjects off-center (rule of thirds), frame with asymmetric foreground silhouettes, and leave deliberate negative space on at least 2 of 3 beats. Tracked automatically by `symmetry_diff_mean` in [`scripts/tempo_gate.py`](scripts/tempo_gate.py).
3. **One Named Light Source + "What Stays Dark":** Name ONE primary key light source, its direction, what catches it, and **explicitly state which zones stay distinctly dark**.
4. **Material History + Restrained Micro-Grain Last:** Name oxidation, dampness, patina, veins, wear, and paper/ink tooth in every keyframe. Apply subtle luma-weighted organic micro-grain (`grain_strength` in `LOOK_PRESETS`) last on GPU to kill smooth RIFE sheen.
5. **Real-World Grounding Over Fantasy Clichés & Abstract Contraptions:** Anchor worlds to real geographic/material craft traditions and immediately recognizable objects (a ship's bell, glass lantern, orchid petal, porcelain bowl, rowboat) — never vague "mystical floating brass rings."
6. **Contrast in Energy & Visual Restraint:** Contrast quiet tight physical triggers (`CU`) → tactile macro/kinetic turns (`ECU`/`MS`) → breathing wide payoffs with open negative space (`WS`).
7. **Homonym Camera-Rig Rule:** Never write `"crane"`, `"dolly"`, or `"pan"` literally inside video generation text prompts (triggers literal metal cranes/dolls/frying pans) — keep rig names strictly in CamPilot JSON `camera_motion`.

---

## 5. Engine Selection, Frame Cadence, Host-Agnostic Compute & 48 kHz Soundstage

### Picking the Right Engine per Beat (`v7.2`)
| Beat Need | Best Engine | Why (Earned Rule) |
| :--- | :--- | :--- |
| **True 3D Impossible Cameras & Real Physics Spectacle (REQUIRED anchor in every hero shot)** | **`blender_native`** (Blender 4.5 Cycles GPU — Colab `--local` w/ `--fast-exit` OR Modal L4 — using `RCP_BLENDER["rig_*"]`, Thin-Film glass, Gobos, Toon-Gouache, CC0 assets) | Real 3D geometry & physics deliver true bullet-time 180°–360° orbits, keyhole portals, banking FPV dives, Vertigo dolly-zooms, optical refraction, and solid silhouettes at native 24/30/60fps with zero AI morphing or unnatural object behavior. |
| **3D-Directed AI Hero Motion** (real Blender trajectories + AI organic look) | **`i2v_ttm`** (`Blender ttm_guide` → `Wan2.2-I2V-A14B` on A100 High-RAM) or **`i2v_ti2v_5b` + `ttm_guide`** (on L4) | Feed real 3D Blender guides starting smoothly from rest (`ease-in` from `v=0`); step-proportional dual-clock indices + soft `f0→f1` handoff prevent opening snaps; `M_0 ∪ M_t` union prevents silhouette ghosting. |
| **Dense Architectural Fly-Throughs & Portal Match-Cuts** | **`vace_depth_style`** (Blender Mist depth → `Wan2.1-VACE`) or **`vace_matchcut`** (`reference_images=[img_a, img_b]`) | Never feed isolated smooth geometric primitives in a void into `mask=255` VACE; paint a preview of World B inside World A's portal for match-cuts. |
| **Supporting Organic Beats Only (Colab A100 High-RAM `83.5 GB`)** | **`i2v_a14b`** (`Wan2.2-I2V-A14B`, 27B two-expert MoE, `Apache-2.0`) — `slowmo_fix` 6-step `Euler` (`high_lora_weight=0.75`, Low `1.0`) OR 24-step `base_hq` (`UniPC`, `CFG=3.5`, `motion_amplitude=1.0`) | Supporting organic atmosphere beats only (never a standalone flat-2D hero shot). Lowering High-Noise LoRA to `0.75` kills Wan 2.2 end-of-clip snap-back. *(BF16 two-expert + UMT5-XXL needs ~67 GB host RAM — use A100 `--high-mem`, not 53 GB L4.)* |
| **Supporting Organic Beats Only (Colab L4 `53 GB` / T4 `--high-mem` `51 GB`)** | **`i2v_ti2v_5b`** (`Wan2.2-TI2V-5B`, `Apache-2.0`, 5B dense, **`704×1280` @ `32+` steps**, **`out_fps=24` 1:1 bypass**) | Supporting organic beats only (or 3D-guided with `ttm_guide`). Needs ~21 GB host RAM (fits L4 and T4 `--high-mem`; never use 12.7 GB non-high-mem T4). Keep `flow_shift=3.0` on T4 `fp16` to avoid highlight overflow artifacts, never pass `last_image`, and keep at native `24 fps` (1:1 bypass). |

- **Zero Fractional Pulldown Cadence (`plan_rife_schedule()`):** Never run fractional `24→30` RIFE on shimmering/refractive shots. Use either **`24 fps` 1:1 native bypass** (`"fps": 24` in manifest, skips RIFE completely) OR **`16 fps → 30 fps` symmetric `2×` midpoint RIFE (`frac=0.5` only)** (zero 5-frame stutter + subtle `1.067×` lift). Slow-mo speed ramps (`bullet_freeze`, `impact_slowmo`) auto-source symmetric `4×` (`60 fps`).
- **100% Host-Agnostic Compute (`v7.0+`):** [`scripts/blender_worker.py`](scripts/blender_worker.py) (`--fast-exit` fixes `bpy==4.5.0` Linux `atexit` deadlock), [`scripts/cinema_worker.py`](scripts/cinema_worker.py) (`detect_gpu_tier()` across T4/L4/A100/H100), [`scripts/soundstage.py`](scripts/soundstage.py), and [`scripts/hero_director.py`](scripts/hero_director.py) (`--backend colab|local|modal`) all import `modal` optionally and run with zero Modal dependency.
- **48 kHz Beat-Locked Studio Soundstage ([`scripts/soundstage.py`](scripts/soundstage.py)):** Layer `MIT ACE-Step-1.5` (`<4 GB VRAM`) original film score + `Apache-2.0 MOSS-SoundEffect-v2.0` stereo Foley (`-14.0 LUFS / -1.2 dBTP`, auto pad guard). Never ship synthetic sine-wave audio. Use `--stage score` / `--stage sfx` / `--stage mix` on Colab to keep `ACE-Step` and `MOSS` in isolated `uv` Python 3.12 venvs (with built-in `MPLBACKEND=Agg`, ACE-Step LM fallback VRAM reclaim, and `<20 GB` T4 DAC VAE offload guards). Use symbolic `"at_beat"` + `"offset_s"` for J/L-cut sync.

---

## 6. The Graveyard — Traps & Low-ROI Ideas We Killed

| Killed / Rejected Item | Version Retired | Why It Failed / Was Cut |
| :--- | :---: | :--- |
| **Pure 2D AI Photo-Animation Hero Shots (Zero 3D Rig / Zero Real Physics)** | `v7.2` | Proven on *Opalescent Orchid Drop* & *Crimson Forest Skiff*: routing 100% of beats into flat image-to-video AI produced gentle static photo-wiggles with unnatural 2D object physics and zero bullet-time / 360° / fly-through spectacle. Hard-blocked by `validate_hero_sequence()`'s True-3D Spectacle Hard Gate. |
| **Starved `TI2V-5B` (`480p / 18st`), High-Noise LoRA `1.25`, & Fractional `24→30` RIFE** | `v7.1` | Proven on *Opalescent Orchid Drop* & *Glass Lantern v2*: starved 5B + zero tail margin caused a `76×` delayed recoil snap; High-Noise LoRA `>=1.0` amplifies Wan 2.2 snap-back; fractional `24→30` RIFE caused `6` ripple freeze-snaps and `5.98×` 6 Hz chug. Replaced by `i2v_a14b` (`hi_w=0.75`, `Euler`), `704×1280 / 32st` 24p bypass, symmetric `2×` RIFE, `+0.60s` tail buffer, and `tempo_gate.py` jerk/freeze/cadence gates. |
| **Frozen Mid-Air Splash Crowns as Beat-Start Keyframes** | `v7.0.1` | Proven on *Opalescent Orchid Drop* Beat 2 Take 1: starting video diffusion on a frozen splash crown caused a hallucinated floating bubble and streak. Replaced by poised pre-impact or continuous ripple keyframes. |
| **Raw Procedural Python `sin()` Geometry Faking Organic Life + Synthetic Sine-Wave Audio** | `v7.0` | Proven on *Glass Lantern v1*: passed `tempo_gate.py` yet read as robotic CG with synthetic tones. Replaced by real sculpted/CC0 3D models + Colab `ACE-Step-1.5` & `MOSS-SoundEffect-v2.0`. |
| **Smooth PBR `Principled BSDF` + Voronoi Polka-Dots + Glossy Liquid on 3D NPR Scenes** | `v6.5` | Read like cheap CG; replaced by Cycles `ShaderNodeBsdfToon` + flat-bristle normal maps + matte-luminous graphic liquid + `ART_PRINT_PALETTES`. |
| **Single-Image 2.5D Depth-Warp Camera Control (`Depth-Anything-V2-Small-hf`)** | `v6.4` | Proven failure on *Through the Brass Keyhole*: squashed 2D hero objects flat on ~30° orbits and snapped edge window bars off. Replaced by real 3D Blender geometry. |
| **Silver/Heavy/Restricted Video Models (`ostris` orbit LoRA, `ReCamMaster`, `Uni3C`, `Wan2.2-Fun`, `MiniMax-H3`, `SkyReels`, `GWTF`, `Helios`, `LongCat`, `NewtonGen`)** | `v6.2–v6.3` | Photoreal drift, 28–64 GB bloat, or SPDX license restrictions; beaten cleanly by `0.00 GB` Apache-2.0 TTM + Blender 4.5. |
| **Local-CPU Projection & Slow Per-Frame CPU Painterly Filters (`~4,750 LOC` purged)** | `v6.1` | 8–22 min/shot on 2-vCPU VM; obsoleted by GPU Blender, GPU look finish (`<2ms/f`), and vectorized `<15ms/f` paper finish. |
| **35mm Photographic Stack, Non-Commercial Weights (`MMAudio`, `LTX-2`, `TRELLIS.2`, `DA3`), Destructive sRGB Blue-Kill & `miniature_twilight`** | `v3.5–v6.0` | Violated commercial-clean SPDX lock, caused muddy brown skies, or explicitly rejected by founder taste review. |

---

## 7. Evolution Ledger (Historical Reference)

| Version | Commit | High-ROI Milestone |
| :---: | :---: | :--- |
| `v7.2` | *current* | **True-3D Hero Spectacle Hard Gate:** Hard-blocked pure 2D AI photo-animation sequences and flat 2D beats claiming `bullet_orbit`/`orbit`/`flythrough`/`dolly_zoom` in `validate_hero_sequence()`; every hero shot now structurally requires at least one True-3D spectacle beat (`blender_native` / `i2v_ttm` / `vace_depth_style` / 3D-guided `i2v_ti2v_5b`) with a real hero camera or bullet-time move; closed the "Two Co-Equal Lanes" loophole in `HANDBOOK.md`/`SKILL.md` and fixed ACE-Step T4 LM fallback VRAM reclaim. |
| `v7.1` | `3eadc95` | **Universal Motion Smoothness & Physics Coherence:** Promoted `i2v_a14b` (27B MoE, 6-step `Euler`, `high_lora_weight=0.75`) for Colab A100 High-RAM, fixed `PainterI2V` leak on `base_hq`, upgraded `TI2V-5B` to `704×1280 / 32st` + native `24 fps` 1:1 bypass, replaced fractional RIFE with symmetric `2×`/`4×` midpoint `plan_rife_schedule()`, added engine-FPS-aware `+0.60s` tail buffers + soft TTM `f0→f1` handoff, and added `$0.00` CPU 2D-FFT lurch, freeze-snap, and 5-frame cadence gates to `tempo_gate.py`. |
| `v7.0.1` | `ebc78db` | **Ponytail Audit, Consolidation & *Opalescent Orchid Drop*:** Fixed `--reassemble` local backend forwarding, `i2v_ti2v_5b` TTM cache key + auto-guide, unified T4/L4 offload & shared TTM helper, added CC0 path-traversal (`_safe_join`) + missing-asset guards (`-99` net prod LOC), consolidated `README.md`/`requirements.txt`, cleaned idle `reel-cinema-*` Modal apps/volumes, and proved *Opalescent Orchid Drop* end-to-end on Colab L4 (`~1.11 CU`). |
| `v7.0` | `93ce266` | **Literally Awe-Inspiring Hero Cinema & Host-Agnostic Colab+Modal (`16/16` SPDX):** Made all workers 100% Modal-optional (`detect_gpu_tier()`, `Wan2.2-TI2V-5B` + TTM, `--stage score\|sfx\|mix`, `MPLBACKEND=Agg`, T4 DAC VAE offload, Blender `--fast-exit`), added Thin-Film/Dispersion glass, animated Gobos, Living Bokeh, Dynamic Paint waves, CC0 HDRI/AmbientCG/Smithsonian fetchers, tracked all 20 taste anchors in git, and proved *Glass Lantern v2* on Colab. |
| `v6.5` | `a28b601` | **20 Pinned Taste Anchors & Vibrant Toon-Gouache (`13/13` SPDX):** Locked 20 taste anchors + v3 Subject-Free Taste DNA + `make_reference_comparison_strip()`; Cycles `ShaderNodeBsdfToon` + flat-bristle normal maps + Poly Haven CC0 glTF fetcher + fast `<15ms/f` paper finish. |
| `v6.4` | `e854981` | **True 3D Impossible Cameras & 6-Frame Review Gate:** Purged 2.5D depth-warping; added Blender 4.5 Freestyle calligraphic ink, native 60fps Blender, `--local` Colab support, and 6-frame/beat `sheet_beats.png` + `review_proxy.mp4`. |
| `v6.2–v6.3` | `848d1b5`..`76085b2` | Shipped ICLR 2026 `i2v_ttm` Dual-Clock (`M_0 ∪ M_t` ghost-free mask), `Slow-Mo Fix` + `base_hq`, 5-Rig Impossible-Camera suite, `speed_ramp` + 60fps RIFE, 4-frame optical bridges, 14 cinematography patterns, and symbolic `at_beat` J/L-cut audio. |
| `v6.0–v6.1.1` | `6f40b48`..`91c77bd` | Multi-beat `hero_director.py`, `tempo_gate.py`, Blender GPU worker, Anti-AI-Slop Constitution, Founder Mandate, and `-64%` (`-6,896 LOC`) Ponytail purge. |
| `v1.0–v5.0.2` | `74cbf8d`..`aa22c28` | Wan2.2/VACE/RIFE/ACE-Step/MOSS-SFX foundation, strict commercial-clean SPDX lock, SHA-256 caching, OKLab palette lock. |
