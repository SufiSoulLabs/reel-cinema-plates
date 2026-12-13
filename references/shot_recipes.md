# Reel Cinema Plates — Living Shot Recipes & Craft Rules

Add newly discovered Blender rigs, lighting stocks, transition rules, and viral hook templates here as this toolkit evolves.

## 1. The 5 Non-Negotiable Craft Rules
1. **Approve Hero Keyframes Before GPU:** Always inspect every hero frame before dispatching H100 video generation. Enforce cohesive film stock (`Kodak Vision3 500T` warm amber highlights + deep Prussian-slate shadows, zero neon-plastic AI colors) and varied framing across beats.
2. **1-to-1 Spatial Alignment Rule for Match-Cut Bridges (`vace_matchcut`):** Never bridge two frames whose hero objects are mirrored or rotated 180° apart (VACE will spawn a duplicate foreground object). Cut out of Shot A at the exact frame where left/center/right landmarks match Shot B's Frame 0, then bridge across `33` frames -> `41` S-curve eased frames (`1.35s`).
3. **Zero Hard Cuts in the Opening Hook (`0:00–0:04`):** Chain `Blender Rig + 3D Depth-Occluded Bokeh Title` -> `Spatially Aligned VACE Match-Cut Bridge` -> `Live Full-Bleed-to-Framed-Plate Morph` for an unbroken single-take opening.
4. **Never Leave Static Frames on Slow B-Roll:** Apply `1.00 -> 1.04x` slow handheld breathing drift on `i2v` plates and keep every beat between `2.2s` and `6.0s`.
5. **Instagram Reels Safe-Zone Discipline:** Keep all titles, framed plates, and captions strictly inside `x in [68, 884]`, `y in [276, 1365]`, reserving `y in [1292, 1358]` for quiet editorial subtitles when captions are enabled.

## 2. Proven Blender Camera Rigs (`scripts/blender_rigs.py`)
- **`window_dive` (26mm, `bank_deg=5.5`):** Rainy exterior facade -> dives through open arched French window -> glides toward interior workbench. Ideal `3D title plane`: `plane_y=0.58, plane_cz=1.56, half_w=1.06, half_h=0.50`. Best match-cut exit frame for tabletop macro: `t ~ 0.56` (`frame 68` of `121` @ 30fps) where lamp is left, centerpiece is center, prop is right.
- **`bullet_orbit_180` (35mm, `bank_deg=2.5`):** Smooth 180° parallax hero orbit around a tabletop centerpiece (`Y=2.85m`). Great for product reveals, luxury teardowns, and finance/craft analogies.
- **`subtle_dolly_push` (35mm, `bank_deg=0.8`):** Slow intimate forward push toward an interior focal object. High retention under voiceover storytelling.
- **`gods_eye_pullback` (28mm, `bank_deg=0.0`):** Vertical overhead reveal pulling upward from a desk/artifact to show full context.

## 3. Film Stock Prompt Suffixes
- **Warm Editorial Noir (`Kodak Vision3 500T` — default):**
  > `Shot on Kodak Vision3 500T 35mm cinema film, warm amber tungsten highlights contrasting deep Prussian-slate shadows, rich readable shadow detail with zero crushed blacks, natural 35mm grain, subtle optical halation, authentic live-action documentary cinematography.`
- **Daylight Archival (`Kodak Portra 400`):**
  > `Shot on Kodak Portra 400 35mm film, soft overcast architectural window light, natural muted earthy tones, delicate highlight roll-off, authentic live-action documentary cinematography.`

## 4. `v3.0` Editorial Companion & Modal Efficiency Rules
1. **Default `role: "framed_plate"` (`~$0.03/shot`):** Omitting `role` automatically renders `480×832` -> upscaled via RealESRGAN_x2plus to `1080×1920` (~60% lower H100 spend). Only set `"role": "hero_full"` on full-bleed 2–3s opening hooks.
2. **Frame-Synced Hook Foley (`MMAudio` ON, `ACE-Step` Opt-In):** Run `MMAudio` (`reel-cinema-audio-cache`, `~$0.01/run`) on the opening cinema hook (and tactile action beats) with `lead_s: 0.45–0.60` J-cut pre-roll; let `editorial-dossier-studio` own voiceover and the music bed.
3. **Universal `$0.00` 3D Depth-Occluded Hook Titles (`scripts/depth_title.py --mode video_depth`):** Use `Apache-2.0` `Depth-Anything-V2-Small` INT8 ONNX on local CPU to tuck opening headlines physically behind foreground subjects on *any* shot without Blender. Inspect the contact strip and tune `--depth-cutoff` (`0.30–0.62`).
4. **Physical 35mm Finishing (`scripts/film_emulsion.py`):** Keep `midtone_grain=True`, `gate_weave=True`, and `edge_ca=True` enabled (`$0.00` local CPU) so live-action plates look like real Panavision 35mm Kodak 2383 film inside Swiss-paper cards.

## 5. Planned Next Evolutions (Editorial-First Only)
- New Blender hook rigs: `keyhole_dive`, `mirror_portal`, `tabletop_macro_glide`, `elevator_rise`.
- Optional beat-synced speed-ramp curves in `composite_helpers.py`.
