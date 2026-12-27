# Recorded moves

Real people, cut to the second that matters, 24 pictures a second, travel removed. Use them with our figure:

```python
from scripts.mocap import Move, moves, hands
flip = Move("back")
body = hands(F, flip.pose(F, t, heading=60))      # t in seconds, any fraction; hands() gives the lump of a recorded hand fingers
```

- **Blows and kicks** (`fights.json`, the hit is on picture 3): cross, hook, upper, straight, body, kick (flying), heel, scythe, round, side, boot (push kick), axe, spun, wheel, arc, low, high, crescent, sweep, lash. Also: block, duck, rise, guard (loops), felled, getup, whirl, and one throw recorded with two people together (`swing` throws, `swung` is thrown).
- **Parkour and flips** (`parkour.json`): vaults kong, hand, legs, dash; dive (into a roll), cart (cartwheel), over (handspring), front, turn (side flip), back, off (backflip off a wall), moon, wing, pass, bound and boundR (running leap).

Travel is removed, so move the body yourself with `place`. Raise it for a jump that goes higher than the recording. `look.py` shows other recordings as stick figures and `recordings.py` cuts new ones.

**Credit is required** and the terms are in [`LICENSE.txt`](LICENSE.txt): Carnegie Mellon (NSF EIA-0196217), hhtools Parkour Mocap (Apache 2.0), ACCAD/The Ohio State University (CC BY 3.0). For more general moves (walk, climb, sword, dance), the Universal Animation Library by Quaternius is CC0 at <https://quaternius.com>.

`hands.json`: an open hand, a loose one, a fist and a reaching one, every joint's direction, read from the clips of the Universal Animation Library (CC0). `mocap.hands(F, body, shape="fist")` puts them on.
