# Reel Cinema Plates — Living Shot Recipes & Craft Rules

Add newly discovered Blender rigs, lighting stocks, transition rules, and viral hook templates here as this toolkit evolves.

## 1. The 5 Non-Negotiable Craft Rules
1. **Approve Hero Keyframes Before GPU:** Always inspect every hero frame before dispatching H100 video generation. Enforce cohesive film stock (`Kodak Vision3 500T` warm amber highlights + deep Prussian-slate shadows, zero neon-plastic AI colors) and varied framing across beats.
2. **1-to-1 Spatial Alignment Rule for Match-Cut Bridges (`vace_matchcut`):** Never bridge two frames whose hero objects are mirrored or rotated 180° apart (VACE will spawn a duplicate foreground object). Cut out of Shot A at the exact frame where left/center/right landmarks match Shot B's Frame 0, then bridge across `33` frames -> `41` S-curve eased frames (`1.35s`).
3. **Zero Hard Cuts in the Opening Hook (`0:00–0:04`):** Chain `Blender Rig + 3D Depth-Occluded Bokeh Title` -> `Spatially Aligned VACE Match-Cut Bridge` -> `Live Full-Bleed-to-Framed-Plate Morph` for an unbroken single-take opening.
4. **Never Leave Static Frames on Slow B-Roll:** Apply `1.00 -> 1.04x` slow handheld breathing drift on `i2v` plates and keep every beat between `2.2s` and `6.0s`.
5. **Instagram Reels Safe-Zone Discipline:** Keep all titles, framed plates, and captions strictly inside `x in [68, 884]`, `y in [276, 1365]`, reserving `y in [1292, 1358]` for quiet editorial subtitles when captions are enabled.

## 2. Proven Blender Camera Rigs (`scripts/blender_rigs.py` — 10 Rigs, Clip-Global Depth)
### Flagship Start-Covered Impossible Hero Rigs (`v3.2`)
- **`vault_breach` (24→32mm, `bank_deg=3.5`, `vault_chamber`):** Fincher *Panic Room* surge through heavy recessed stone/brass vault doors past a 3D depth-occluded title into an amber archive chamber. Ideal 3D title plane: `plane_pos=(0.0, 0.72, 1.48)`, `plane_half_size=(0.74, 0.35)`.
- **`probe_slalom` (22→28mm, `bank_deg=4.2`, `probe_corridor`):** Laowa 24mm Macro Probe glide centimeters above a mahogany tabletop weaving between towering foreground monoliths & straight through a hollow brass archway. Ideal 3D title plane: `plane_pos=(0.0, 1.98, 1.24)`, `plane_half_size=(0.56, 0.26)`.
- **`vertigo_dolly_zoom` (24→72mm Vertigo-locked, `archive_hall`):** True mathematical Hitchcock Dolly-Zoom keeping the brass centerpiece pixel-locked (`d(t) / f(t) = const`) while 6 pairs of archive columns compress behind it.
- **`cinebot_plunge` (26→36mm, `bank_deg=6.0`, `archive_hall`):** MRMC Bolt 90° overhead God's-eye plunge swooping past ceiling beams down to an eye-level hero close-up.
### Classic Editorial Rigs (`window_study`)
- **`window_dive` (26mm, `bank_deg=5.5`):** Rainy exterior facade -> dives through open arched French window -> glides toward interior workbench. Ideal `3D title plane`: `plane_pos=(0.0, 0.58, 1.56)`, `plane_half_size=(1.06, 0.50)`.
- **`bullet_orbit_180` (35mm, `bank_deg=2.5`):** Smooth 180° parallax hero orbit around a tabletop centerpiece (`Y=2.85m`).
- **`subtle_dolly_push` (35mm, `bank_deg=0.8`):** Slow intimate forward push toward an interior focal object.
- **`gods_eye_pullback` (28mm, `bank_deg=0.0`):** Vertical overhead reveal pulling upward from a desk/artifact.
- **`desk_macro_push` (40mm, `bank_deg=1.2`):** Low editorial glide across a mahogany desk straight into the hero object.
- **`archival_flyover` (28mm, `bank_deg=2.0`):** High-angle tilt-down sweeping smoothly over a scene into an exhibit frame.

## 3. Film Stock Prompt Suffixes & Prompt Discipline
- **CVPR 2026 `IdentityFlow` SVO Slow-Verb + Lens/Aperture Lock (`higgsfield-camera`):** Keep the action clause to **15–25 words** (`subject + slow continuous verb + physical lens & aperture`, e.g., `24mm cinema prime f/2.0`, `24mm wide-angle macro f/2.8`). Never write "zoom" for a physical dolly. For `exhibit-b` episodes, strictly obey **no hands, no cute props**.
- **Noir Slash / Warm Tungsten (`kodak_500t_2383` — default):**
  > `Shot on Kodak Vision3 500T 35mm cinema film, warm amber tungsten highlights contrasting deep Prussian-slate shadows, rich readable shadow detail with zero crushed blacks, natural 35mm grain, subtle optical halation, authentic live-action documentary cinematography.`
- **Daylight Archival Paper (`kodak_250d_2383`):**
  > `Shot on Kodak Vision3 250D 35mm cinema film, soft overcast architectural window light, natural muted earthy tones, delicate highlight roll-off, authentic live-action documentary cinematography.`

## 4. `v3.3` GitHub & HuggingFace Craft Rules & Modal Efficiency
1. **Clip-Global Depth Normalization (`maosika-ai/reshot`, `Apache-2.0`):** Never normalize depth per frame — clip-global `(1.0%, 99.5%)` scaling with `gamma=1.15` eliminates background wall breathing during doorway/pillar sweeps.
2. **Few-Step Negative Guidance (`MIT NAG`, `nag_scale=4.0`):** Restores real anti-slop negative prompting inside cross-attention (`attn2`) on 4–6 step CFG-free LightX2V runs (`vace_depth`, `vace_matchcut`, `i2v_a14b`) with zero extra DiT forward passes.
3. **Anti-Stiffness VACE Scale + Pure-White Isolated Hero Refs (`conditioning_scale=0.85`, `isolate_ref_bg=True`):** Setting `conditioning_scale=0.85` on `vace_depth` locks the exact 3D Blender camera curve while letting VACE synthesize rich stone/brass/wood textures; isolating the primary hero object onto `#FFFFFF` locally via `MIT BiRefNet-lite-512` (`$0.00` CPU) prevents 2D background ghosting onto moving 3D walls.
4. **Sculpted Architectural Depth Back-Walls (`blender_rigs.py`):** Never leave a flat back wall behind the hero centerpiece (`vault_chamber`, `probe_corridor`, `archive_hall` all include recessed arched leaded windows + flanking floor-to-ceiling library bookcases with staggered ledger volumes).
5. **1-Step Diffusion VSR (`Apache-2.0 FlashVSR+` Turbo `RY-DMD`) + `Wan2.2-Fun-Reward-LoRAs` + `PainterI2V` Motion Boost:** Hero & VACE plates default to `upscaler="flashvsr_plus"` (`1152×2048 -> 1080×1920`, wavelet color correction) for temporally stable 35mm micro-texture; `i2v_a14b` stacks `HPS2.1`/`MPS` aesthetic reward LoRAs (`0.35`) and `motion_amplitude=1.15` to prevent 4-step slow-motion damping.
6. **True Z-Depth Cinema Optics (`scripts/cinema_optics.py`, `$0.00` CPU):** Always run `apply_cinema_depth_optics()` before film emulsion on Blender hero rigs to replace flat webcam focus with physical `f/1.8` rack-focus bokeh, depth-occluded warm tungsten god-rays + drifting dust motes, and subtle Panavision horizontal lamp streaks.
7. **7-Slot Hero Prompt Discipline (`awesome-seedance-2.5-prompts-skills`):** Structure hero prompts concisely across: (1) Reference binding, (2) Observable slow-verb camera motion, (3) Left/center/right spatial layout, (4) Physical lens & aperture (`24mm cinema prime f/1.8`), (5) Material/lighting stock (`Kodak Vision3 500T`), (6) Architectural backdrop depth (leaded arched window + mahogany bookcases), (7) Essential constraints (`no hands, no cute props`).

## 5. `v3.4` Universal Hero Multipliers (Infinite Worlds, `0.00 GB` New Weights)
1. **Path A — Composable Blender Engine (`scripts/scene_composer.py` + `scripts/polyhaven_cache.py`):** Instead of hardcoding one room per shot, compose `stage (7) × opener (7) × Poly Haven CC0 photogrammetry GLTF props (522+) × physics (5 incl. real Bullet rigidbody_freeze) × PACE auto-aiming camera (7)`. Every composed run exports `clay_f01.png` + `clay_f48.png`, clip-global Mist Z, and exact analytical `Normal` passes.
2. **Path B — Single-Photo-to-3D Impossible Camera (`mode: "vace_3d_photo"`, `scripts/photo_3d_cam.py`):** For non-Blender worlds (oceans, rain cities, mountain ridges, crowd architecture), generate one 10/10 photorealistic still and run `photo_rig` (`dolly_push_3d`, `parallax_orbit_35`, `vertigo_warp_3d`, `crane_plunge_3d`, `whip_surge_3d`) with silhouette discontinuity filtering (`|∇Z|/Z < 0.085`).
3. **Clay-to-Photoreal Frame-0 Pixel-Lock + Zero-Weight `Wan2.2` Low-Noise Refiner (`frame0_image` + `refine_wan22=True`):** Render photorealistic `frame0_image` directly from `clay_f01.png`, pass into `vace_depth`, and refine VACE's latent output via `Wan2.2-I2V-A14B` `transformer_2` + `LightX2V Low-Noise` + `Alibaba PAI MPS` LoRA (`2` Euler flow-matching steps at `sigma=0.28`). Preserves 100% of 3D camera motion while raising surface realism to `Wan2.2`.
4. **Exact-Normal 3D Dynamic Light Sweeps (`apply_dynamic_light_sweep`):** Use Blender's exported `normal_*.png` (`golden_sweep`, `aperture_reveal`, `storm_flash`, `venetian_sweep`) to sweep volumetric light across metallic edges, arches, and rigid-body shards at `$0.00` CPU.
5. **Emulsion-Before-Paper Ordering Rule:** Always run `apply_film_emulsion()` **before** compositing the `#F7F3EA` Swiss editorial card morph (`render_fullbleed_to_frame_morph`) so the archival ivory card stays crisp and never picks up olive/amber LUT tinting.
6. **3-Filter Scroll-Stop Hook Craft:** (1) Immediate motion/breach at `t = 0.00s`, (2) Unclipped muted Frame-0 hook typography (`render_frame0_hook_overlay`, readable `<0.4s`), (3) `0.05s`-anchored `MMAudio` Foley (`-14.0 LUFS`). Join multi-shot cuts with `apply_film_gate_flash()` or `apply_optical_whip_cut()`.
