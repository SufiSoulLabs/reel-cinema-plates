---
name: reel-cinema-plates
description: "Create awe-inspiring vertical hero shots (1080x1920, ideally 10 seconds or longer) with real 3D camera moves and physics: 360-degree orbits, bullet time, slow motion, shatters, fly-throughs and unbroken one-takes. Blender 4.5 directs the scene in clay, look frames set the style, and LTX-2.5, VACE or Wan renders the film with synced 48 kHz sound, on Google Colab, a local GPU or Modal. Use when asked to design, plan, render, retake, re-cut or quality-check a cinematic hero shot, reel plate, bullet-time or orbit shot, or a short multi-beat film. Before designing, read HANDBOOK.md and look at the images in references/taste_anchors/."
---
# `reel-cinema-plates`: how to make a hero shot

Follow the steps in order. The reasons and exact rules are in [`HANDBOOK.md`](HANDBOOK.md); this file only says what to do and when.

## Hard stops
- **No design from memory.** Read the handbook and open the taste anchors and both floor sheets first.
- **No GPU time** until the clay strip, the look frames and `validate_hero_sequence()` are all good.
- **No delivery** until the numbers pass *and* you have watched the film with sound.
- **No GPU left running.** Confirm `Usage rate: 0.00/hr` and `Active assignments: 0`.

## 1. Find the shot
1. Read handbook sections 1–4 and [`references/directing_playbook.md`](references/directing_playbook.md) section 1.
2. Open `references/taste_anchors/*.jpg`, `references/floor_v82_celadon_orbit_sheet.jpg` and `references/floor_v84_one_take_bullet_sheet.jpg`.
3. Name the one instant that gives chills. Describe the shot in plain words (what is seen and heard) before building it.
4. Pick a pattern from [`references/cinematography_patterns.json`](references/cinematography_patterns.json) and write the beat table: job, length, framing, move, direction, three details, sound.

## 2. Direct it in 3D
1. Build one continuous Blender world with real silhouettes and an axis-breaking camera rig: `rig_bullet_time_orbit`, `rig_chase_follow`, `rig_fpv_spline`, `rig_keyhole_portal`, `rig_dolly_zoom` or `rig_pano_360_pan`.
2. Take time, travel, cloth and bodies from `scripts/shot_kit.py`; `examples/kit_demo/world.py` shows them together.
   **A person in the shot?** Follow *People* in handbook section 4, step by step, before anything is painted.
3. Tag shades with `tag_clay_role()`, render a few close-ups, then the full clay strip (`clay_layout`, `544×960`, 4 samples).
4. Run the checks from `RCP_BLENDER`:
   - `check_scene_obb_overlaps()` at frame 1
   - `validate_baked_rigidbodies()` on anything that breaks or falls
   - `check_screen_motion()` on small fast pieces
   - `export_motion_telemetry()` when sound must hit an exact frame

## 3. Set the look

Paint look frames with `scripts/look_frames.py` from `look_frame_brief()` output. Show the owner stills before any long render.

0. Put everything seen more than once in the manifest's `subjects` table (handbook section 6).
1. Paint the first frame over `[clay_f0.png]` alone, and the end frame over `[clay_fend.png, f0]`.
   Then run `scripts/layout_fit.py` on every pair with a `--hero` box, and `scripts/strays.py` where small coloured things fly.
2. Is there a person? Give the face a close pass with `scripts/close_pass.py` (handbook section 4, *People*), then compare with the anchor using `make_reference_comparison_strip()`.
3. Write the prompt in the playbook 2.2 order, sound included, and run `validate_hero_sequence()`.

## 4. Render
```bash
.venv/bin/python scripts/hero_director.py hero_sequence.json --out-dir outputs/hero --backend colab
```
The engine table is in handbook section 6. For more than 217 frames, chain beats with `chain_prev_last` and `seamless_chain`.

## 5. Judge and fix
1. Run `picture_check.py`, then check the `tempo_gate.py` verdict, `sheet_beats.png`, `qa/seams_audit.png`, and `qa/review_proxy.mp4` with sound. Look at the fastest frames at full size.
2. Fix the worst beat first, one change per retake. Finished beats are cached and cost nothing.
3. Trim pacing in `edl.json`, then `hero_director.py outputs/hero/edl.json --reassemble --out-dir outputs/hero --qa`.

## 6. Close down
Download the master, stop the GPU, confirm zero usage, and report honestly: what works, what is still weak, what it cost. Turn any new lesson into a check, a test or one handbook rule.
