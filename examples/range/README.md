# Range test: four unlike subjects, one method

Grey scenes for a whale over a city, floating islands, a dune jump and an exploded watch, all in [`world.py`](world.py), with the first painted stills in [`stills`](stills). Use them as starting points for new shots.

```bash
SHOT=creature python scripts/blender_worker.py examples/range/world.py --out-dir outputs/whale --mode clay_layout --look custom --frames 1 --chunk-size 1 --width 768 --height 1344 --samples 8 --local
```

Then paint the grey frame with `scripts/look_frames.py`. `SHOT` is `product`, `creature`, `vehicle` or `place`.
