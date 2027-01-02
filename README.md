# `reel-cinema-plates`

**Extraordinarily beautiful hero shots with awe-inspiring physics: 360° moves, slow time, bullet time.** Vertical `1080×1920`, made for the phone, ideally 10 seconds or longer.

Blender directs the camera and physics in grey clay → look frames set the style → an open-weight video model renders the film with synced sound → automatic checks and a human eye decide whether it ships. It runs on Google Colab, a local GPU or Modal, and its core is commercially clean.

## Where things are

| Read | For |
| :--- | :--- |
| [`SKILL.md`](SKILL.md) | The steps, in order. Start here to make a shot. |
| [`HANDBOOK.md`](HANDBOOK.md) | The rules: purpose, quality floor, taste, engines, checks, cloud, licences, how we work, and every tool and repo we rely on (section 10). |
| [`references/directing_playbook.md`](references/directing_playbook.md) | Planning a scene, writing prompts, Blender physics and actors. |
| [`references/history.md`](references/history.md) | Retired ideas and the version log. |
| [`references/ideas.md`](references/ideas.md) | What to try next, and craft borrowed from others. |
| [`references/film_lessons.md`](references/film_lessons.md) | What the owner's words mean; staging, fights, great moments, sound. |
| [`references/anatomy`](references/anatomy/README.md), [`references/motion`](references/motion/README.md) | True bodies and poses, measured; 45 recorded moves and hand shapes ready to use. |
| [`references/hero_shot_bottleneck.md`](references/hero_shot_bottleneck.md) | What limits our quality most. |
| [`references/what_we_miss.md`](references/what_we_miss.md) | What we skip compared with other makers, ranked. The newest advice. |
| [`references/fixing_the_faults.md`](references/fixing_the_faults.md) | How others fix those faults, and the build sheet for *Iron Kick*. Read before the next film. |
| [`references/what_ai_gets_wrong.md`](references/what_ai_gets_wrong.md) | Why small, fast and hidden things break, what we tested, and what to try next. |
| `references/taste_anchors/`, `references/floor_*.jpg` | The 20 approved looks and the two films to match or beat. |
| [`references/cinematography_patterns.json`](references/cinematography_patterns.json), [`references/license_manifest.json`](references/license_manifest.json) | 14 shot patterns; every licence. |

| Script | Job |
| :--- | :--- |
| **Build the scene** | |
| `scripts/blender_worker.py` | 3D layout, camera rigs, physics checks, native Blender beauty. |
| `scripts/shot_kit.py` | Time, travel, cloth and rigged bodies for any subject. |
| `scripts/skirt.py`, `scripts/water.py`, `scripts/street.py` | A cloth skirt, water that answers footsteps, an old street. |
| `scripts/stage_kit.py` | People, ground and props for quick first stills. |
| `scripts/blocks.py` | **People for painting:** a true body in plain colours. |
| `scripts/mocap.py` | Real recorded movement and hand shapes on our figure. |
| `scripts/human_body.py`, `scripts/posed_figure.py` | A CC0 person of any age or build, and posing by hand and foot targets. |
| `scripts/shatter.py` | Breaks any solid object, with pieces that can freeze mid-air. |
| **Paint and render** | |
| `scripts/look_frames.py` | Paints clay frames into finished look frames on Colab. |
| `scripts/close_pass.py` | Repaints a small face large and sets it back, so people look real. |
| `scripts/hero_director.py` | Validates a sequence, runs every stage, assembles the film. |
| `scripts/cinema_worker.py` | AI video engines on T4, L4, A100 or H100. |
| `scripts/fast_moment.py` | Films a fast hand, foot or face slowly and puts it back at full speed. |
| `scripts/soundstage.py` | Score, sound effects and the mix. |
| `scripts/cinema_optics.py` | Palettes, look presets, anchor comparison. |
| `scripts/lay_over.sh` | Lays small true 3D things (bullets, coins, keys) over the finished film. |
| `scripts/phone_finish.sh` | Last step for phones: 1080x1920, soft glow, right size and colour labels. |
| **Check** | |
| `scripts/staging_check.py` | Does the orbit read, does the danger come before the reaction, is the face big enough? |
| `scripts/skeleton.py` | The 3D pose as a stick figure, for painters that follow one. |
| `scripts/body_check.py` | Before painting: sizes, joints, balance, overlaps, sliding feet. |
| `scripts/limb_check.py`, `scripts/layout_fit.py`, `scripts/hand_check.py`, `scripts/strays.py` | After painting: does it match the 3D, are the hands right, what was invented. |
| `scripts/tempo_gate.py` | Motion, freezes, cadence and sound on any MP4. |
| `scripts/picture_check.py` | Sudden smearing, flicker and colour drift on any MP4. |

| Example | Shows |
| :--- | :--- |
| [`monsoon`](examples/monsoon), [`iron_kick`](examples/iron_kick), [`first_flight`](examples/first_flight) | A finished film (*Monsoon*) and two in progress. |
| [`one_mile`](examples/one_mile) | Plan for the fourth film: one bullet, a mile, many things in its way. |
| [`range`](examples/range) | Whale, floating islands, dune jump, exploded watch. |
| [`kit_demo`](examples/kit_demo), [`shatter`](examples/shatter) | The smallest starting points: no people, and a break. |

[`carry-forward`](carry-forward) holds the lessons, tool verdicts and a starter for the next repo.

## Quickstart
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest tests/ -q

# Direct a sequence (leave out --backend colab to use Modal).
# Stops before any GPU work if an input is missing, and exits non-zero (QA_FAIL) if the film fails its checks.
.venv/bin/python scripts/hero_director.py hero_sequence.json --out-dir outputs/hero --backend colab

# Re-cut in seconds after editing the timing; no GPU. --qa runs the checks again.
.venv/bin/python scripts/hero_director.py outputs/hero/edl.json --reassemble --out-dir outputs/hero --qa

# Check any MP4 on the CPU
.venv/bin/python scripts/tempo_gate.py outputs/hero/hero_master.mp4 --out-dir outputs/hero/qa --require-audio
```

**Tests:** one file per tool in `tests/`, each with a first line saying what it protects. Those that need real Blender skip themselves unless `bpy==4.5.0` is installed on Python 3.11 and `MPFB_DATA` is set.

**Licence note:** the 16 core components are `Apache-2.0`, `MIT` or `CC0-1.0`. The main engine, LTX-2.5, is optional and free only for companies under $10M a year; see handbook section 9.
