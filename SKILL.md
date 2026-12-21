---
name: reel-cinema-plates
description: "v6.5 MANDATORY STEP 0: Before designing/planning/rendering any shot, ALWAYS read HANDBOOK.md + visually inspect pinned references/taste_anchors/ (vivid Graphic Twilight, Shin-Hanga, Eyvind Earle, Nocturnal Watercolor — NEVER muddy brown!), grade every Stage 0 render side-by-side against its target anchor via make_reference_comparison_strip(), and speak plain visual English in chat. Host-agnostic, 100% commercial-clean (13/13 Apache-2.0/MIT/BSD-3-Clause/CC0-1.0) 1080x1920 @ 30fps CFR BT.709 Directed Multi-Beat 3D & AI Hero Cinema studio combining True 3D Blender 4.5 Graphic Toon-Gouache NPR (Cycles Toon BSDF + flat-bristle normal maps, Poly Haven CC0 reskinning, painted sky + jewel shadow split, Freestyle calligraphic ink + GPU Kuwahara, 5-Rig Impossible-Camera Suite on Modal L4 OR Google Colab T4/L4 --local), fast paper-tooth finish, training-free ICLR 2026 Time-to-Move Dual-Clock Denoising, Slow-Mo Fix & base_hq physics tiers, speed_ramp + 4-frame optical bridges + 14 patterns, beat-locked J/L-cut audio, and 6-frame/beat tempo_gate.py."
---
# `reel-cinema-plates` (`v6.5`) — Directed Multi-Beat 3D & AI Hero Cinema

Source of truth repository: `https://github.com/SufiSoulLabs/reel-cinema-plates` (strictly decoupled from `exhibit-b` and `editorial-dossier-studio`; sync via `update_skill` whenever evolving the repo).

## MANDATORY STEP 0 — Anti-Amnesia & Visual Taste Gate (Run FIRST Every Session / After Any Compaction!)
1. **Read `HANDBOOK.md` first** (especially Section 0 Founder Mandate, Section 4 Vibrant Graphic-Painted Craft Law, and Section 6 Graveyard) before proposing ANY visual fix, lighting change, or color palette.
2. **Inspect pinned visual anchors (`references/taste_anchors/*.jpg`)** via `view_file` before designing: `graphic_twilight_vermilion.jpg`, `shin_hanga_indigo_lantern.jpg`, `eyvind_earle_terracotta.jpg`, `nocturnal_watercolor_ochre.jpg`. The user's taste is **VIVID, LUMINOUS, CRISP GRAPHIC-PAINTED ART** with rich jewel-colored shadows (emerald-slate, Prussian indigo, deep plum) — **NEVER dull muddy brown or flat gray**.
3. **Mechanically grade every Stage 0 render side-by-side against its Target Taste Anchor** using `cinema_optics.make_reference_comparison_strip()` before showing the user or committing to full-video rendering.
4. **Plain Visual English in Chat:** Describe aesthetic choices and fixes by what the user will actually *see* on screen (and show pictures). Keep shader/pipeline internals inside code and plan docs.

## Primary Mission
Produce **extraordinary, marvel-worthy** 5–10 second `1080×1920 @ 30fps CFR BT.709` multi-beat hero sequences — **extraordinary in physics AND extraordinary in aesthetics** (standalone or drop-in for `SufiSoulLabs/exhibit-b` / `editorial-dossier-studio`) — with zero AI melting, zero smooth plastic CG, zero fake 2.5D cardboard warping, and zero idle cloud burn.

## Visual Aesthetics (Open — Never Locked to One Look)
- **`graphic_twilight` (Default, `exhibit_b_safe=True` auto-enforced):** Crisp, vivid mid-century graphic gouache / silkscreen / woodblock palettes from `ART_PRINT_PALETTES` (`graphic_twilight_vermilion`, `shin_hanga_indigo_lantern`, `eyvind_earle_terracotta`, `nocturnal_watercolor_ochre`) with bright sunlit planes, jewel-colored shadows, and blank prop surfaces. Automatically blocks `exhibit-b` bans (`venetian_drift` slats/gobos, room-tone hiss beds, stacked whooshes, hands, cute props).
- **`optical_nocturne`:** Stained-glass jewel light beams, obsidian mirror reflections, bioluminescent/Aerochrome accents inside deep indigo shadow.
- **`noir_painted`:** Matte opaque gouache & dry oil on rough linen (non-destructive curve + subtle organic paper/canvas micro-grain).
- **`custom` (Open Aesthetic Mode):** Neutral pass-through preserving 100% of any user-chosen aesthetic via `style_suffix` + reference keyframes.

## Anti-AI-Slop & True-3D Mandate (Read `HANDBOOK.md` Section 0, 1, 3 & 4 Before Directing)
1. **Observable Physics Only:** Ban hollow buzzwords (`cinematic`, `masterpiece`, `8k`, `hyperrealistic`, `epic`, `stunning`) — checked by `lint_antislop_prompts()`. Name ONE primary light source + direction + what stays distinctly dark, material wear/history, lens, and physical cause-and-reaction. Keep rig homonyms (`crane`, `dolly`, `pan`) in JSON `camera_motion` only, never verbatim in text `prompt`.
2. **Real 3D for Impossible Cameras — Styled as Crisp Graphic Art (Never Smooth CG or Fake 2.5D):** Bullet-time orbits, keyhole portals, 360° pans, Vertigo dolly-zooms, and FPV splines MUST use **real 3D geometry in Blender 4.5** (`blender_native` with `v6.5` `make_gouache_material(..., style="graphic_toon")` Cycles Toon BSDF + flat-bristle normal maps, `fetch_polyhaven_cc0` + `apply_painterly_reskin`, `make_painted_sky_world` camera/shadow split, `setup_graphic_light_rig`, `stylize="graphic_ink"`, and fast `apply_painted_canvas_finish()`, OR real-3D `ttm_guide` → `i2v_ttm` `base_hq`). Never fake wide orbits or pull-backs from a flat 2D still.
3. **Break Bilateral Symmetry & Ground Real-World Subjects:** Place subjects off-center on at least 2 of 3 beats and use immediately recognizable real-world physical objects (lantern, brass keyhole, porcelain teacup, ship's bell, iron semaphore, train window, lighthouse lens) — never abstract floating brass rings or unidentifiable contraptions.

## Industry-Standard 2-Stage Workflow (Mandatory)

### Stage 0 — Plan with Real Film Grammar + Side-by-Side Anchor Still Gate
1. **Pick a multi-shot pattern** from `references/cinematography_patterns.json` (14 patterns, including 5 impossible-camera patterns: `bullet_time_freeze_orbit`, `keyhole_portal_plunge`, `panoramic_360_whip_sweep`, `vertigo_dolly_reveal`, `fpv_needle_thread`, plus 9 classic/title-sequence patterns).
2. **Declare constrained camera attributes** per beat in `hero_sequence.json` (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`, `engine`, `action`, `duration_s`, optional `speed_ramp`, `transition_in: "hard_cut" | "match_cut" | "whip_pan_left" | "whip_pan_right" | "zoom_punch"`, `cadence: "on_twos_15"`, `lora_preset: "slowmo_fix" | "base_hq"`, `palette`, `paper_finish`). Single `>= 4.5s` slow `dolly_in` push-ins and consecutive duplicate `(shot_size, camera_motion)` pairs are rejected by `validate_hero_sequence()`.
3. **Inspect cheap previews side-by-side against `references/taste_anchors/` first:** Render a 1-frame still (`--frame-list`) on Modal L4 OR Google Colab T4/L4 (`--local`), stitch it directly next to the target anchor painting via `make_reference_comparison_strip()`, and inspect via `view_file` BEFORE rendering full motion.

### Stage 1 — Parallel Cloud Render (Modal OR Google Colab GPU, 100% SHA-256 Cached)
- **`blender_native` (`scripts/blender_worker.py` — `bpy==4.5.0`, Modal L4 OR Colab T4/L4 `--local`, SHA-256 cached):** Cycles GPU (`OPTIX`/`CUDA`, Persistent Data, GPU OIDN, `AgX`), `RCP_BLENDER` `v6.5` Graphic-Painted studio (`make_gouache_material` Toon BSDF + flat-bristle normal maps, `make_translucent_liquid_material` matte-luminous graphic liquid, `make_painted_sky_world` camera/shadow split, `setup_graphic_light_rig` tight shaft + jewel shadows, `fetch_polyhaven_cc0` + `apply_painterly_reskin`, Blender 4.5 Freestyle calligraphic ink + GPU Kuwahara, `link_light`, `enable_caustics`, `mark_ttm_mask`), 5 composable impossible-camera rigs (`rig_keyhole_portal`, `rig_pano_360_pan`, `rig_bullet_time_orbit`, `rig_dolly_zoom`, `rig_fpv_spline`), and automatic `fps=60` on slow-mo ramp beats!
- **`i2v_ttm` (Real 3D Blender `ttm_guide` → `Wan2.2-I2V-A14B` Dual-Clock Denoising, `Apache-2.0`, `0.00 GB` weights):** Bridges real 3D Blender physics + automatic Object-Index motion masks (`M_0 ∪ M_t` + latent dilation) into `Wan2.2-I2V-A14B` 720p. Use `base_hq` (16-step) for full-frame Blender camera/portal guides and avoid `"dust motes"`/`"sparkles"` prompts on 8-step LoRAs.
- **`i2v_a14b` (`Wan2.2-I2V-A14B`):** `slowmo_fix` (`Apache-2.0` LoRA + `MIT NAG 3.5`) or `base_hq` (`CFG=3.5`) + MIT RIFE v4.26 (`30fps` or auto-`60fps` on slow-mo ramps) + SSOT GPU finish & micro-grain.
- **`vace_depth_style` / `vace_matchcut` (`Wan2.1-VACE`):** Dense architectural enclosure fly-throughs and 1-to-1 paint-locked portal bridges.
- **3-Scale Beat-Locked Stereo Soundstage (`scripts/soundstage.py`, SHA-256 cached):** `MIT ACE-Step-1.5` score + `Apache-2.0 MOSS-SoundEffect-v2.0` 48 kHz stereo Foley with symbolic `"at_beat": "<key>", "offset_s": -0.25` J/L-cut cues (`-14.0 LUFS / -1.2 dBTP`, auto `video_dur + 0.5s` pad guard).

### Stage 2 — Rough Cut → Mandatory 6-Frame/Beat & Native Video Review → Fine Cut (`< 2s` CPU)
1. `hero_director.py` writes `edl.json` and assembles the Rough Cut (`assemble_edl()`), applying smooth $C^\infty$ `speed_ramp` curves (`bullet_freeze`, `whip_accel`, `impact_slowmo`, `snap_ramp`), crisp **4-frame optical bridges** (`whip_pan_left`, `whip_pan_right`, `zoom_punch`), per-beat `on_twos_15` cadence, optional fast `paper_finish=True` cold-press print finish (`apply_painted_canvas_finish()`), lossless `-c:v copy` concat, and automatic symbolic `at_beat` J/L-cut audio resync.
2. `scripts/tempo_gate.py` (`$0.00` CPU, zero `cv2`) measures optical flow, `sluggish_heads`, cuts, dead seconds, symmetry, sharpness, stream/audio parity, renders a **6-frame-per-beat (`0%..100%`) `sheet_beats.png`**, and auto-encodes `qa/review_proxy.mp4` (`<= 4 MB`).
3. **Mandatory 3-Point Visual Review Gate:** Inspect **all 6 frames/beat on `sheet_beats.png` AND watch `qa/review_proxy.mp4` natively via `view_file`**, explicitly verifying (a) zero hero-object squashing/melting/clipping, (b) zero snapped architectural bars at frame edges, and (c) crisp graphic-painted surfaces matching `references/taste_anchors/` before ANY delivery. Trim in `edl.json` and run `hero_director.py edl.json --reassemble`.
4. **Cloud Hygiene Gate:** Verify `0` active Modal containers (`modal container list`) or `Usage rate: 0.00/hr` / `0` active Colab assignments (`colab --auth=adc usage`) before finishing.

## Strict 100% Commercial-Clean SPDX Lock
Every entry in `references/license_manifest.json` (13/13) MUST remain `commercial_ok: true` (`Apache-2.0`, `MIT`, `BSD-3-Clause`, `CC0-1.0`).

## Lean 6-Module Core & References
- `HANDBOOK.md` — Section 0 North Star, Anti-AI-Slop Constitution, `v6.5` Vibrant Graphic-Painted Craft Law, Graveyard, and Evolution Ledger.
- `references/taste_anchors/` — 4 pinned user-approved visual target paintings (`graphic_twilight_vermilion.jpg`, `shin_hanga_indigo_lantern.jpg`, `eyvind_earle_terracotta.jpg`, `nocturnal_watercolor_ochre.jpg`) mechanically compared against Stage 0 renders.
- `scripts/hero_director.py` — Constrained schema validator, anti-slop lint, parallel orchestrator, `speed_ramp` + auto-60fps slow-mo + 4-frame optical bridges, optional fast `paper_finish`, symbolic `at_beat` J/L-cut auto-sync, `on_twos_15` cadence, and Fine-Cut EDL assembler.
- `scripts/blender_worker.py` — Host-agnostic Modal L4 OR Colab T4/L4 (`--local`) `bpy==4.5.0` Cycles GPU studio (`graphic_toon` Toon BSDF + flat-bristle normal maps, matte-luminous liquid, painted sky/jewel-shadow split, Poly Haven CC0 reskinning, Blender 4.5 Freestyle calligraphic ink + GPU Kuwahara, 5 impossible-camera rigs, MNEE Caustics, Light Linking, `ttm_guide`, SHA-256 cache).
- `scripts/cinema_worker.py` — Modal H100 `CinemaH100Worker` (`i2v_a14b` `slowmo_fix`/`base_hq`, training-free ICLR 2026 real-3D `i2v_ttm` Dual-Clock Denoising, `vace_depth_style`, `vace_matchcut`, 30/60fps MIT RIFE v4.26, SSOT GPU finish + micro-grain).
- `scripts/tempo_gate.py` — `$0.00` CPU QA gate + **6-frame-per-beat `sheet_beats.png`** + automatic `qa/review_proxy.mp4`.
- `scripts/cinema_optics.py` — `LOOK_PRESETS` SSOT + `ART_PRINT_PALETTES` + fast `apply_painted_canvas_finish()` + mechanical `make_reference_comparison_strip()` + `OKLab` `match_shot_palette()`.
- `scripts/soundstage.py` — `MIT ACE-Step-1.5` + `Apache-2.0 MOSS-SoundEffect-v2.0` + `-14 LUFS` EBU R128 mixer + duration-guarded `mux_video_audio()`.
- `references/cinematography_patterns.json`, `references/license_manifest.json`.
