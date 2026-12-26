# Monsoon (work in progress)

Original 15 s vertical shot (361 frames, 24 fps). A dancer in a saffron rain cape, in a flooded lantern street, slips a flight of bullets with a low spin. The spin sweeps the hanging rain into a ring of water, and the next bullets dive into it and stop. One unbroken 345 degree camera move.

State: grey stills only (`grey_stills.png`, frames 1, 60, 110, 205, 225, 240, 260, 285, 310, 328, 345, 361). No moving preview, look frames or AI render yet.

Run: `sim.py` (figure, cape and water ring), then `r.py clay_layout 360 640 4 1-361:2 OUT` with a Python that has `bpy` 4.5.
Before running, fix the absolute paths: `HERE` in `world.py`, `D` in `figure.py` (a clone of makehumancommunity/mpfb2, body assets CC0) and the repo path in `r.py`.

Fixed after the first stills: the cape stays below the collar, the ring is a thin main stream with two coiling strands, the opening is closer and the ending faces the dancer.

Next: judge the moving grey preview, then look frames and the AI render.
