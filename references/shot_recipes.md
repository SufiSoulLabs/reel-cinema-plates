# Reel Cinema Plates — Living Shot Recipes & Craft Rules

Add newly discovered Blender rigs, lighting stocks, transition rules, and viral hook templates here as this toolkit evolves.

## 1. The 5 Non-Negotiable Craft Rules
1. **Approve Hero Keyframes Before GPU:** Always inspect every hero frame before dispatching H100 video generation. Enforce cohesive film stock (`Kodak Vision3 500T` warm amber highlights + deep Prussian-slate shadows, zero neon-plastic AI colors) and varied framing across beats.
2. **1-to-1 Spatial Alignment Rule for Match-Cut Bridges (`vace_matchcut`):** Never bridge two frames whose hero objects are mirrored or rotated 180° apart (VACE will spawn a duplicate foreground object). Cut out of Shot A at the exact frame where left/center/right landmarks match Shot B's Frame 0, then bridge across `33` frames -> `41` S-curve eased frames (`1.35s`).
3. **Zero Hard Cuts in the Opening Hook (`0:00–0:04`):** Chain `Blender Rig + 3D Depth-Occluded Bokeh Title` -> `Spatially Aligned VACE Match-Cut Bridge` -> `Live Full-Bleed-to-Framed-Plate Morph` for an unbroken single-take opening.
4. **Never Leave Static Frames on Slow B-Roll:** Apply `1.00 -> 1.04x` slow handheld breathing drift on `i2v` plates and keep every beat between `2.2s` and `6.0s`.
5. **Instagram Reels Safe-Zone Discipline:** Keep all titles, framed plates, and captions strictly inside `x in [68, 884]`, `y in [276, 1365]`, reserving `y in [1292, 1358]` for quiet editorial subtitles when captions are enabled.

## 2. Proven Blender Camera Rigs (`scripts/blender_rigs.py` — 6 Rigs)
- **`window_dive` (26mm, `bank_deg=5.5`):** Rainy exterior facade -> dives through open arched French window -> glides toward interior workbench. Ideal `3D title plane`: `plane_y=0.58, plane_cz=1.56, half_w=1.06, half_h=0.50`.
- **`bullet_orbit_180` (35mm, `bank_deg=2.5`):** Smooth 180° parallax hero orbit around a tabletop centerpiece (`Y=2.85m`). Great for luxury teardowns and finance/artifact reveals.
- **`subtle_dolly_push` (35mm, `bank_deg=0.8`):** Slow intimate forward push toward an interior focal object. High retention under narration.
- **`gods_eye_pullback` (28mm, `bank_deg=0.0`):** Vertical overhead reveal pulling upward from a desk/artifact to show full context.
- **`desk_macro_push` (40mm, `bank_deg=1.2`):** Low editorial glide across a mahogany desk/document/artifact straight into the hero object (built for `exhibit-b` & `editorial-dossier-studio` openers).
- **`archival_flyover` (28mm, `bank_deg=2.0`):** High-angle tilt-down sweeping smoothly over a scene into an exhibit frame.

## 3. Film Stock Prompt Suffixes & CVPR 2026 SVO Prompt Rule
- **CVPR 2026 `IdentityFlow` SVO Slow-Verb Rule:** Keep the action clause to **15–25 words** (`subject + slow continuous verb + gentle camera move`) — verbose multi-clause prompts degrade `Wan2.2-I2V-A14B` 4-step identity fidelity. For `exhibit-b` episodes, strictly obey **no hands, no cute props**.
- **Noir Slash / Warm Tungsten (`kodak_500t_2383` — default):**
  > `Shot on Kodak Vision3 500T 35mm cinema film, warm amber tungsten highlights contrasting deep Prussian-slate shadows, rich readable shadow detail with zero crushed blacks, natural 35mm grain, subtle optical halation, authentic live-action documentary cinematography.`
- **Daylight Archival Paper (`kodak_250d_2383`):**
  > `Shot on Kodak Vision3 250D 35mm cinema film, soft overcast architectural window light, natural muted earthy tones, delicate highlight roll-off, authentic live-action documentary cinematography.`

## 4. `v3.1` Editorial Fusion & Modal Efficiency Rules
1. **Default `role: "framed_plate"` (`~$0.03/shot`, Direct-VRAM H100 Fast Path):** Omitting `role` renders `480×832` directly in H100 VRAM -> upscaled via RealESRGAN_x2plus to `1080×1920`. Reserve `"role": "hero_full"` (and optional `"steps": 6`) for full-bleed 2–3s opening hooks.
2. **Frame-Synced Hook Foley (`MMAudio` ON, Auto-Ducked):** Run `MMAudio` (`reel-cinema-audio-cache`, `~$0.01/run`) on the opening cinema hook; let `editorial_bridge.py` sidechain-duck it under host narration (`exhibit-b` OR `editorial-dossier-studio`).
3. **Tactile Paper/Noir Fusion (`$0.00` CPU):** Pair `render_editorial_breakout_plate()` (foreground subject breaking over the 3px ink frame with soft drop shadow via `Depth-Anything-V2-Small` or `MIT BiRefNet-lite-512`) + `apply_paper_light_spill()` so cinema plates physically illuminate the surrounding mat.
4. **Cue-Locked Speed Ramps (`$0.00` CPU):** Use `apply_speed_ramp()` to surge opening hooks (`0.85× -> 2.2× -> 1.0×`) cleanly into the editorial card on a punchword cue.
