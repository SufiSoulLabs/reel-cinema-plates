"""What standing water does when something touches it: rings that spread, and a crown of drops. numpy only, works at any moment of scene time.

    hits = footfalls(track, times)                       # track: (frames, 3) of a foot; or write them by hand: [(time, x, y, strength)]
    z = ripples(xy, t, hits)                             # height of the surface at points xy, in metres
    stage.spray("Splash", crowns(t, hits, rnd))          # drops, ready for `stage_kit.spray`

Put `ripples` on a fine grid and tag the water `wet=True`: the lights break up on it, and the painter keeps the same streaks everywhere.
"""
from __future__ import annotations

import math
from typing import Any, Iterator

import numpy as np

Hit = tuple[float, float, float, float]


def footfalls(track: Any, times: Any, near: float = .055, least: float = .12) -> list[Hit]:
    """Where a foot lands or skims: it is within `near` of its lowest height and either coming down or sliding faster than `least` m/s."""
    p, t = np.asarray(track, float), np.asarray(times, float)
    v = np.diff(p, axis=0) / np.maximum(np.diff(t), 1e-6)[:, None]
    low, out, last = p[:, 2].min() + near, [], None
    for i, w in enumerate(v):
        speed = float(np.linalg.norm(w[:2]) + max(0.0, -w[2]))
        if p[i, 2] < low and speed > least and (last is None or t[i] - t[last] > .10 or np.linalg.norm(p[i, :2] - p[last, :2]) > .22):
            out.append((float(t[i]), float(p[i, 0]), float(p[i, 1]), min(1.0, speed / 2.5)))
            last = i
    return out


def ripples(xy: Any, t: float, hits: list[Hit], speed: float = .55, wave: float = .11, height: float = .012, life: float = 2.2) -> np.ndarray:
    """Rings leave each hit at `speed` m/s, `wave` metres apart, and fade with time and distance."""
    xy = np.asarray(xy, float)
    z = np.zeros(xy.shape[:-1])
    for t0, x, y, s in hits:
        age = t - t0
        if not 0 < age < 3 * life:
            continue
        r = np.hypot(xy[..., 0] - x, xy[..., 1] - y)
        front = speed * age
        band = np.exp(-((r - .6 * front) / (.12 + .42 * front)) ** 2) * (r < front + .1)
        z += height * (.35 + .65 * s) * band * np.cos(2 * math.pi * (r - front) / wave) * math.exp(-age / life) / np.sqrt(1 + 2.5 * r)
    return z


def crowns(t: float, hits: list[Hit], seed: int = 3, drops: int = 60) -> Iterator[tuple]:
    """Drops thrown up by each hit: (position, radius, direction, stretch). Strong hits throw more, higher and wider. Same drops at every moment."""
    for k, (t0, x, y, s) in enumerate(hits):
        rnd = np.random.default_rng((seed, k))
        age = t - t0
        for _ in range(int(drops * s)):
            a, up, out, size = rnd.uniform(0, 2 * math.pi), rnd.uniform(.6, 1.0) * (.7 + 1.7 * s), rnd.uniform(.25, 1.0) * (.25 + .9 * s), .0016 + .0034 * rnd.random() ** 3
            z = .01 + up * age - 4.9 * age * age
            if age > 0 and z > .004:
                way = (out * math.cos(a), out * math.sin(a), up - 9.8 * age)
                yield (x + (.06 + out * age) * math.cos(a), y + (.06 + out * age) * math.sin(a), z), size, way, 1 + .7 * min(2.0, math.dist(way, (0, 0, 0)) / 1.5)
