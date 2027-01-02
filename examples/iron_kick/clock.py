"""Iron Kick: when everything happens. Plain numbers, no Blender, so timing can be checked in a second.

`w` is WORLD time in frames of 1/24 s, 0 at the instant the sole meets the ball. `f` is the FILM frame, from 1. `world(f)` joins them.
"""
import math

N = 297                                   # 12.4 s; LTX needs a multiple of 8, plus 1
G = 9.8 / 24 ** 2                         # gravity, metres per world frame squared
OFF, AIR = -9.5, 4.0 / 24              # he leaves the ground 9.5 frames before the strike; 4 m/s forward
HIT, LET_GO, TAKE = 35, 182, 31.0         # film frame of the strike; film frame time is given back; world frames from release to the broom
GOAL_Y, FLAT_Y = -44.0, -8.0             # the broom; where the ball comes down and starts to plough

sm = lambda x: (lambda u: u * u * u * (u * (6 * u - 15) + 10))(min(1, max(0, x)))


def ramp(f, K):
    if f <= K[0][0]:
        return K[0][1]
    for (a, x), (b, y) in zip(K, K[1:]):
        if f <= b:
            return x + (y - x) * sm((f - a) / (b - a))
    return K[-1][1]


# world frames per film frame: a slow breath, real speed through the strike, the drop one frame after it, then all at once back
SPEED = [(1, .28), (12, .30), (25, 1), (HIT + 1, 1), (HIT + 5, .014), (LET_GO - 3, .010), (LET_GO + 3, 1)]
_W = [0.0]
for _i in range(1, (N + 2) * 8):
    _W.append(_W[-1] + ramp(1 + _i / 8, SPEED) / 8)
_ZERO = _W[(HIT - 1) * 8]


def world(f):
    x = (f - 1) * 8
    i = min(len(_W) - 2, max(0, int(x)))
    return _W[i] + (_W[i + 1] - _W[i]) * (x - i) - _ZERO


FREE = world(LET_GO)                      # the world frame at which the ball leaves the foot
BROOM = FREE + TAKE                       # ... and at which it meets the broom
film_of = lambda w: next(f for f in range(1, N + 1) if world(f) >= w - 1e-6)


def ball_run(w):
    """How far the ball has travelled from foot to broom, 0 to 1: torn away at once, slowed by the earth it ploughs, stopped dead in two frames."""
    u = (w - FREE) / TAKE
    if u <= 0:
        return 0.0
    if u >= 1:
        return 1.0 + .0045 * sm((w - BROOM) / 2)          # the bristles give by a hand's width
    return (1.42 * u - .42 * u * u)


def squash(w):
    """How flat the ball is: 0 round, .5 pressed to half."""
    if w < 0:
        return 0.0
    if w < FREE:
        return .25 + .25 * sm(w / 1.5)
    if w < BROOM:
        return .5 * math.exp(-(w - FREE) * .9) * math.cos((w - FREE) * 1.5)
    return .30 * math.exp(-(w - BROOM) * .45) * math.cos((w - BROOM) * .9)


# the camera: degrees round him (0 is the side his chest faces, 270 is straight in front of his face, 90 behind him), from film frame to film frame
ORBIT = [(1, 122, 1.4), (HIT, 188, 1.9), (HIT + 50, 288, 1.5), (HIT + 98, 330, 1.0), (168, 416.554, 2.3597), (LET_GO - 2, 421.6, 0), (LET_GO + 8, 421.6, 0)]     # it stops early, so that his arm does not hide the ball as it leaves


def orbit(f):
    for (a, x, m), (b, y, n) in zip(ORBIT, ORBIT[1:]):
        if f <= b:
            k = b - a
            u = (f - a) / k
            return (2 * u ** 3 - 3 * u * u + 1) * x + (u ** 3 - 2 * u * u + u) * k * m + (3 * u * u - 2 * u ** 3) * y + (u ** 3 - u * u) * k * n
    return float(ORBIT[-1][1])


if __name__ == "__main__":
    print("starts at world", round(world(1), 1), "strike film", film_of(0), "hold", round(world(HIT + 6), 2), "to", round(FREE, 2), "broom film", film_of(BROOM), "of", N)
    print("fastest turn", round(max(abs(orbit(f + 1) - orbit(f)) for f in range(1, N)), 2), "deg a frame")
