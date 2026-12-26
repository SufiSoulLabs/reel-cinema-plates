# Monsoon (work in progress)

Original 15 s vertical shot (361 frames, 24 fps). A dancer in a saffron rain cape, in a flooded lantern street, slips a flight of bullets with a low spin. The spin sweeps the hanging rain into a ring of water, and the next bullets dive into it and stop. One unbroken 345 degree camera move.

State: the moving grey film and the chosen colour still are done; the AI video is next.

Run: `sim.py` (figure, cape and water ring), then `python scripts/blender_worker.py examples/monsoon/world.py --out-dir OUT --mode clay_layout --look custom --frames 361 --width 576 --height 1008 --samples 4` with a Python that has `bpy` 4.5.
Set `MPFB_DATA` to `src/mpfb/data` in a clone of makehumancommunity/mpfb2 (body assets CC0) and `MONSOON_DIR` to this folder.

Fixed after the first stills: the cape stays below the collar, the ring is a thin main stream with two coiling strands, the opening is closer and the ending faces the dancer. After the first colour still: rain is beads or threads, never bullet-shaped, and the cape no longer cuts through the hips.

After the second: a dancer's stance, knee-length cape, wrap dress, bullets at life size (3.4 cm) and nose-first in the water. Her settled face is in `stills/her_face.jpg`; wording is in `look_briefs.json`.

Next: choose the look frames, then the AI render.
