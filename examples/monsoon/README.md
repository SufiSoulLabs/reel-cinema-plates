# Monsoon (work in progress)

Original 15 s vertical shot (361 frames, 24 fps). A dancer in a saffron rain cape, in a flooded lantern street, drops under a flight of bullets in a low spin, rises, and lifts an open palm. The next flight halts in the air in front of it. She lets them fall, the rain starts again, and we end on her face. One unbroken 345 degree camera move.

State: the first 5 seconds are filmed: `film/first_take_part1.mp4`. Next: a better opening picture, then the whole film in one take (`one_take.json`); section 11 of the handbook has the steps.

`film/` holds what a new session needs without rendering again: `plain_film.mp4` (the lit 3D film the video model follows, frames 4 to 356) and `mask_*.png` (her true outline at each key moment, for `limb_check.py`).

Run: `sim.py` (figure and cape), then `python scripts/blender_worker.py examples/monsoon/world.py --out-dir OUT --mode clay_layout --look custom --frames 361 --width 576 --height 1008 --samples 4` with a Python that has `bpy` 4.5.
Set `MPFB_DATA` to `src/mpfb/data` in a clone of makehumancommunity/mpfb2 (body assets CC0) and `MONSOON_DIR` to this folder. `world.py` prints whether the bullets can be made out at three moments.

Key moments: frames 4, 124, 192, 308 and 356. The video beats join at 124, 308 and 356; 192, the spin, shows the owner the look. Their wording is in `look_briefs.json`; the movement of the three video beats between them is in `film_briefs.json`.

Pictures, all painted from plain blocks: `stills/all_five.jpg` shows the five key moments together. `stills/two_painters.jpg` is why we changed painter: the same rough picture given to the old one and the new one.
