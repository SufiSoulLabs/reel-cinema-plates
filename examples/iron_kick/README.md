# Iron Kick (work in progress)

Kung fu football with original people, place and story. A noodle cook leaps on a village pitch and strikes the ball. Time stops while it is pressed flat against the foot and the dust jumps off the whole pitch. It tears a furrow to the goal, where a tiny grandmother stops it dead with her broom and goes on sweeping. Awe first, then the laugh.

State: the owner approved the timing of the rough moving 3D film (12.4 s, one unbroken camera) and dropped the casting shortlist for now, so one cook is taken all the way to a finished film. Key pictures are in `stills/` (`f1` to `f297`, named by film frame). The whole film has been taken once; the fast stretches are being refilmed four times slower and put back. The 24 cooks stay in `cast_briefs.json` for later. The strike was painted earlier as a test (`stills/the_strike.jpg`, made by `stills/first_stills.py`). Follow the build sheet in [`fixing_the_faults.md`](../../references/fixing_the_faults.md).

| File | What it does |
| :--- | :--- |
| `clock.py` | All the timing: when he leaves the ground, when he hits, how slowly time runs, where the camera is on its circle. Change the rhythm here |
| `sim.py` | Moves the cook (`WHO=cook`) and the grandmother (`WHO=gran`), with sash and skirt. About 1 minute each |
| `world.py` | The pitch, village, ball, dust, broom, light and camera. Loads what `sim.py` saved |
| `briefs.py` | Writes the words for the key pictures to `look_briefs.json` |
| `casting.py` | Writes the 24 cooks to `cast_briefs.json` |

```bash
export IRON_DIR=/tmp/iron MPFB_DATA=... MOCAP=...     # MPFB_DATA as in ../monsoon; MOCAP is the unpacked ACCAD Male2_bvh.zip
WHO=cook python sim.py & WHO=gran python sim.py & wait
```

Then render `world.py` the way [`examples/monsoon`](../monsoon) does. Movement credit: Open Motion Project by ACCAD/The Ohio State University, CC BY 3.0.

**How it was built.** The run and leap are a real recording. In the air it blends into a real recorded flying side kick, timed so the foot lands at full speed. The flight follows gravity. Time slows at the instant of contact, not before.
