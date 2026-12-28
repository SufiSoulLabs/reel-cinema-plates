# Monsoon

A dancer in a saffron rain cape stands in a flooded lantern street. Bullets tear past toward her; time drops; she sinks under them and holds, and the camera circles her once while they hang above her. Time returns, she rises and lifts an open palm, and the next flight halts in the air in front of it. She lets them fall, the rain starts again, and we end on her face. One unbroken move, 14.6 s, vertical.

**State:** filmed whole: `film/monsoon_silent.mp4` (a small copy; sound is being added). The owner: "a pretty good job, not a ten". Not yet right: she is not aesthetic enough, her face goes soft where it is small, and she ducks about 0.4 s after the first bullets pass.

**How it was made, in order**
1. `sim.py` makes the body and cape. Set `MPFB_DATA` to `src/mpfb/data` in a clone of makehumancommunity/mpfb2 (body assets CC0) and `MONSOON_DIR` to this folder.
2. `python scripts/blender_worker.py examples/monsoon/world.py --out-dir OUT --mode clay_layout --look custom --frames 361 --width 576 --height 1008 --samples 4`, with a Python that has `bpy` 4.5. The result is kept as `film/plain_film.mp4` (frames 4 to 356), her outlines as `film/mask_*.png`.
3. Five key pictures, frames 4, 66, 150, 308, 356: wording, references and seeds in `look_briefs.json`. Frame 308 first; cut her out of it as `her.png`.
4. One take with those pictures pinned: `one_take.json`.
5. The ending (frames 312 to 356) filmed four times slower and put back with `scripts/fast_moment.py put --cut 319`; the last three frames trimmed to lose a blink.
6. Bullets rendered with mode `overlay` and laid on with `scripts/lay_over.sh FILM LAYER 4 OUT .7 1.7`, then `scripts/phone_finish.sh`.
7. Sound: `sound.json` holds the prompt for every effect and when it is heard; `mix.py` lays them under the film.

`stills/key_*.jpg` are the five key pictures. The others are earlier paintings worth keeping; `stills/two_painters.jpg` is why we changed painter: the same rough picture given to the old one and the new one.
