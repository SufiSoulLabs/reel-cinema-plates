# Monsoon (work in progress)

Original 15 s vertical shot (361 frames, 24 fps). A dancer in a saffron rain cape, in a flooded lantern street, drops under a flight of bullets in a low spin, rises, and lifts an open palm. The next flight halts in the air in front of it. She lets them fall, the rain starts again, and we end on her face. One unbroken 345 degree camera move.

State: the grey film is finished, the key pictures are being painted, the AI video is next.

Run: `sim.py` (figure and cape), then `python scripts/blender_worker.py examples/monsoon/world.py --out-dir OUT --mode clay_layout --look custom --frames 361 --width 576 --height 1008 --samples 4` with a Python that has `bpy` 4.5.
Set `MPFB_DATA` to `src/mpfb/data` in a clone of makehumancommunity/mpfb2 (body assets CC0) and `MONSOON_DIR` to this folder. `world.py` prints whether the bullets can be made out at three moments.

Key moments: frames 4, 124, 204, 308 and 356. Their wording is in `look_briefs.json`; the movement of the four video beats between them is in `film_briefs.json`.

Pictures: `stills/palm_and_bullets.jpg` is the approved framing, `stills/her_face.jpg` her settled face, `stills/stopping_the_bullets.jpg` the earlier version the owner chose before the redesign. `stills/standing_in_the_street.jpg` came from a portrait brief that named her feet: wrong shot, but a lovely wide.
