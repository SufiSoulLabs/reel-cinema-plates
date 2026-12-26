# Monsoon (work in progress)

Original 15 s vertical shot (361 frames, 24 fps). A dancer in a saffron rain cape, in a flooded lantern street, slips a flight of bullets with a low spin. The spin sweeps the hanging rain into a ring of water, and the next bullets dive into it and stop. One unbroken 400 degree camera move.

State: grey stills only (`grey_stills.png`, frames 1, 45, 70, 95, 125, 160, 195, 225, 250, 285, 330, 361). No moving preview, look frames or AI render yet.

Run: `sim.py` (figure, cape and water ring), then `r.py clay_layout 360 640 4 1-361:2 OUT` with a Python that has `bpy` 4.5.
Before running, fix the absolute paths: `HERE` in `world.py`, `D` in `figure.py` (a clone of makehumancommunity/mpfb2, body assets CC0) and the repo path in `r.py`.

To fix next:
- the cape rides up over the face around frame 225
- the water ring is too thick and smooth, and the hands touch it
- the ending drifts to a side view; bring the camera round to the face
- the opening figure is small in frame
