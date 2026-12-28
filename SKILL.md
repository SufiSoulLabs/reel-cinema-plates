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
1. Read handbook sections 1 to 4 and [`references/directing_playbook.md`](references/directing_playbook.md) section 1. Open `references/taste_anchors/*.jpg` and both `references/floor_*.jpg`.
2. Name the one instant that gives chills. Tell the owner in plain words what is seen and heard, and agree it before building.
3. Pick a pattern from [`references/cinematography_patterns.json`](references/cinematography_patterns.json) and write the beat table: job, length, framing, move, direction, three details, sound.
4. **Cast the lead** (handbook section 4, *Casting*): three or four different ones, in costume and light. The owner picks.

## 2. Direct it in 3D
1. Build one continuous Blender world with real silhouettes. Take time, travel, cloth and bodies from `scripts/shot_kit.py`; [`examples/kit_demo`](examples/kit_demo) shows them together, [`examples/monsoon`](examples/monsoon) a person.
   **A person in the shot?** Follow *People* in handbook section 4, step by step.
2. Give the hero `edge_light()` and `face_light()` from `scripts/stage_kit.py`. Read the place of anything the body touches from the body.
3. Tag shades with `tag_clay_role()` in true colours, and small hard props with `mark_overlay()`. Render a few close-ups, then the whole strip (`clay_layout`, 4 samples).
4. Run the checks: `scripts/staging_check.py` (does the orbit read, cause before effect, is the face big enough), `check_props()`, `check_scene_obb_overlaps()` at frame 1, `check_screen_motion()` on fast pieces, `validate_baked_rigidbodies()` on what breaks.
5. **Show the owner the rough moving film.** Fix movement and story now, for free.

## 3. Paint the key pictures
1. Follow the recipe in handbook section 5: best view first, cut the hero out, then the other pictures from skeleton, layout and cut-out.
2. Measure with `layout_fit.py --mask` and `limb_check.py`, then look at every limb enlarged. Small faces get `close_pass.py`; invented extras go with `strays.py`.
3. Show the owner. Good enough is enough: only the film shows which faults matter.

## 4. Film it
1. One take with the pictures pinned: [`examples/monsoon/one_take.json`](examples/monsoon/one_take.json). Several beats: `hero_director.py hero_sequence.json --out-dir outputs/hero --backend colab`, after `validate_hero_sequence()`. Engines are in handbook section 6.
2. A hand, foot or face that smears: film that moment slowly and put it back with `scripts/fast_moment.py`.
3. Lay the true props over it (`scripts/lay_over.sh`), then finish for the phone (`scripts/phone_finish.sh`).
4. Build the sound with `scripts/soundstage.py`; [`examples/monsoon/mix.py`](examples/monsoon/mix.py) is a small example.

## 5. Judge and fix
1. Run `tempo_gate.py --require-audio` and `picture_check.py`, then watch it with sound and look at the fastest frames at full size.
2. Fix the worst moment first, one change per retake. Finished beats are cached and cost nothing.
3. For a film made with `hero_director.py`, trim pacing in `edl.json`, then `hero_director.py outputs/hero/edl.json --reassemble --out-dir outputs/hero --qa`.

## 6. Close down
Download the master, stop the GPU, confirm zero usage, and report honestly: what works, what is still weak, what it cost. Turn any new lesson into a check, a test or one handbook rule.
