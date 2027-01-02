"""Iron Kick: the two people, moved and dressed. Run twice: WHO=cook MOCAP=<ACCAD Male2_bvh folder> and WHO=gran; needs MPFB_DATA. Writes to IRON_DIR.

The cook is two recordings joined in the air: a run and leap (ACCAD Male2_C19) into a real flying side kick (`Move("kick")`, references/motion).
His flight follows gravity. The grandmother is posed by hand, as nobody has recorded one stopping a football with a broom.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

WHO = os.environ.get("WHO", "cook")
if WHO == "cook":
    os.environ["HERO_SEX"] = "male"
else:
    os.environ["BODY_SHAPE"] = json.dumps({"macrodetails/universal-female-old-averagemuscle-averageweight": 1.0, "macrodetails/asian-female-old": 1.0})
sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
import numpy as np

import scripts.posed_figure as F
from clock import AIR, BROOM, FREE, G, N, OFF, ball_run, ramp, sm, squash, world
from scripts import blocks, body_check
from scripts.mocap import Clip, Move, _between, hands, look

OUT = Path(os.environ["IRON_DIR"])
OUT.mkdir(parents=True, exist_ok=True)
A = lambda *v: np.array(v, float)
t0 = time.time()
BALL = .115

if WHO == "cook":
    RUN, KICK = Clip(Path(os.environ["MOCAP"]) / "Male2_C19_RunToJumpToWalk.bvh"), Move("kick")
    HEAD_RUN, TOE_OFF = -36.7, .47                       # the run turned to go down the pitch (-y); seconds into it when the foot leaves

    def raw(w):
        """Turns of every bone: the run until he is up, then the kick, joined while both legs are folded."""
        a, _ = RUN.pose(F, TOE_OFF + (w - OFF) / 24, heading=HEAD_RUN)
        b, _ = KICK.pose(F, (3 + (w if w < 0 else .85 * w)) / 24)
        u = sm((w - (OFF + .5)) / 6.2)
        return {k: _between(a[k], b[k], u) for k in F.order}

    hip = lambda w: RUN.pose(F, TOE_OFF + (w - OFF) / 24, heading=HEAD_RUN)[1]["pelvis"]
    TOP = hip(OFF)[2] + .5 * G * OFF ** 2

    def place(w):
        if w < OFF:
            return hip(w) - hip(OFF) * [1, 1, 0] + A(0, -AIR * OFF, 0)
        late = max(0., w - FREE)
        return A(0, -AIR * (min(w, FREE) + 8 * (1 - math.exp(-late / 8))), max(.93, TOP - .5 * G * w * w))

    def body(w):
        R, at = raw(w), place(w)
        P = {"pelvis": at}
        for b in F.order:
            if b != "pelvis":
                q = F.PAR[b] if F.PAR[b] in P else "pelvis"
                P[b] = P[q] + R[q] @ (F.H[b] - F.H[q])
        R, P = look(F, (R, P), ball(w) if w < FREE + 1 else at + A(.2, -12, -.3), u=.85)
        return hands(F, (R, P), shape="loose")

    def sole(w):                                         # where the middle of the ball sits when the sole presses it
        R, at = raw(w), place(w)
        P = {"pelvis": at}
        for b in ("thigh_r", "calf_r", "foot_r", "ball_r"):
            P[b] = P[q] + R[q] @ (F.H[b] - F.H[q]) if (q := F.PAR[b]) in P else at + R["pelvis"] @ (F.H[b] - F.H["pelvis"])
        down = R["foot_r"] @ A(0, 0, -1)
        return (P["foot_r"] * .45 + P["ball_r"] * .55) + down * .035, down

    PUSH = sole(0)[1] * [1, 1, .35]
    PUSH = PUSH / np.linalg.norm(PUSH)

    def ball(w):
        """Tossed up, falling as he arrives; then it rides his foot; then it is gone."""
        if w < 0:
            return ball(0) + A(-.02 * w / 24, 0, 4.6 * (-w / 24) - 4.9 * (w / 24) ** 2)
        s = sole(min(w, FREE))[0] + PUSH * BALL * (1 - squash(min(w, FREE - 1e-6)))
        if w < FREE:
            return s
        from clock import FLAT_Y, GOAL_Y
        u = ball_run(w)
        y = s[1] + (GOAL_Y - s[1]) * u
        down = sm((s[1] - y) / (s[1] - FLAT_Y)) ** .8
        return A(s[0] * (1 - sm(3 * u)), y, s[2] + (BALL - .015 - s[2]) * down)

    from scripts.shot_kit import ClothSheet
    C, Rw = 21, 24                                       # a long cook's apron, swung round to his left hip: in front, the kicking knee threw it over his face
    wrap = np.radians(np.linspace(-90 - 18, -90 + 88, C))
    hip0 = F.H["pelvis"] + A(0, 0, .10)
    rest = np.array([np.stack([(.175 + .09 * r / Rw) * np.cos(wrap), (.150 + .07 * r / Rw) * np.sin(wrap), np.full(C, -.70 * r / (Rw - 1))], 1) for r in range(Rw)]) + hip0
    APRON = ClothSheet(rest, pinned_rows=2, floor=.012, crisp=.75, air=.9)

    def dress(dt, w):
        R, P = body(w)
        pins = (rest[:2] - F.H["pelvis"]) @ R["pelvis"].T + P["pelvis"]
        caps = [(P["thigh_l"], P["thigh_r"], .125), (P["pelvis"], P["spine_01"], .135)]
        for s in "lr":
            a, b, c = P["thigh_" + s], P["calf_" + s], P["foot_" + s]
            caps += [(a + (b - a) * k / 3, a + (b - a) * (k + 1) / 3, .098 - .012 * k) for k in range(3)] + [(b + (c - b) * k / 2, b + (c - b) * (k + 1) / 2, .066 - .010 * k) for k in range(2)]
        return APRON.step(dt, pins, capsules=caps, wind=(0, .5, 0), ceiling=(P["spine_02"], R["spine_02"] @ A(0, 0, 1))), (R, P)

    pose_at = body
    eyes = lambda w: ball(w) if w < FREE + 1 else None
    for i in range(260):
        cloth, _ = dress(1 / 150, world(1))
else:
    # she faces -y here and is turned to face the kick in world.py. The broom head sweeps across in front of her feet
    base = dict(pit=-14, yaw=0, roll=0, sp=-7, tw=0, hp=-14, hy=8, el=A(.8, .2, 0), er=A(-.8, .2, 0), al=A(-.5, -.6, -.1), ar=A(.5, -.6, -.1), fl=A(.12, -.03, .075, 14, 0), fr=A(-.13, .07, .075, -16, 0),
                kl=A(.1, -1, 0), kr=A(-.1, -1, 0), cl=62, cr=62)
    BEAT = 30                                            # world frames for one stroke there and back
    SWEEP = 5 * BEAT / 4

    def side(w):
        """Where the broom head is, left to right, in metres. It is already crossing when the ball arrives, holds, and goes on as if nothing had happened."""
        x = w - BROOM
        if x < -1:
            return -.02 + .34 * math.sin(2 * math.pi * (x + 1) / BEAT) * (1 if x < -BEAT / 2 else 1)
        if x < 12:
            return -.02
        return -.02 + .30 * math.sin(2 * math.pi * (x - 12) / (BEAT * 1.25))

    def tip(w):
        x, kick = side(w), (.06 * math.exp(-(w - BROOM) * .3) * math.sin((w - BROOM) * .8) if w > BROOM else 0)
        return A(x, -.93 + kick, .10 + .05 * max(0, abs(x) - .2))

    def grip(w):
        x, late = side(w), side(w - 2)
        return A(-.10 + .30 * x, -.34, .86), A(.10 + .16 * late, -.36, 1.03)     # low hand, high hand

    def body(w):
        lo, hi = grip(w)
        x = side(w - 3)
        p = {**base, "pel": A(.06 * x, 0, .52 * 1.56), "tw": 26 * x, "roll": 4 * x, "hr": lo, "hl": hi, "hy": 8 - 22 * x}
        return F.pose(p)

    pose_at, eyes = body, tip
    from scripts.skirt import Skirt
    SKIRT = Skirt(F, hem=.34, flare=.12)
    SKIRT.settle(body(world(1)))

out, faces, track = {}, {}, {k: [] for k in ("head", "pelvis", "foot", "ball", "push", "hand", "grip", "tip", "calf")}
last = world(1)
for f in range(1, N + 1):
    w = world(f)
    P_ = pose_at(w)
    if WHO == "cook":
        ns = max(1, math.ceil((w - last) / 24 * 150)) if f > 1 else 0
        for j in range(ns):
            cloth, _ = dress((w - last) / 24 / ns, last + (w - last) * (j + 1) / ns)
        out.setdefault("Apron", []).append(cloth.reshape(-1, 3).copy())
    else:
        ns = max(1, math.ceil((w - last) / 24 * 130)) if f > 1 else 0
        for j in range(ns):
            SKIRT.step((w - last) / 24 / ns, pose_at(last + (w - last) * (j + 1) / ns))
        out.setdefault("Skirt", []).append(SKIRT.sheet.x.reshape(-1, 3).copy())
    last = w
    for m, (v, fc) in blocks.person(F, P_, look=eyes(w), **(dict(under=True, bun="low") if WHO == "gran" else {})).items():
        out.setdefault(m, []).append(v)
        faces[m] = fc
    R, P = P_
    for k, v in dict(head=P["head"], pelvis=P["pelvis"], foot=P["foot_r"], hand=P["hand_r"], calf=P["calf_r"]).items():
        track[k].append(np.round(v, 4).tolist())
    if WHO == "cook":
        track["ball"].append(np.round(ball(w), 4).tolist())
        track["push"] = PUSH.tolist()
    else:
        track["grip"].append([np.round(v, 4).tolist() for v in grip(w)])
        track["tip"].append(np.round(tip(w), 4).tolist())
if WHO == "cook":
    faces["Apron"] = [[r * C + c, r * C + c + 1, (r + 1) * C + c + 1, (r + 1) * C + c] for r in range(Rw - 1) for c in range(C - 1)]
else:
    faces["Skirt"] = SKIRT.faces()
for m, v in out.items():
    F.pc2(str(OUT / f"{WHO}_{m}.pc2"), v)
json.dump(dict(mesh={m: dict(v=np.asarray(out[m][0]).tolist(), f=faces[m]) for m in out}, **track), open(OUT / f"{WHO}.json", "w"))
for w in (-18, -12, -7, -3, 0, 4, 30, 40) if WHO == "cook" else (BROOM - 20, BROOM - 8, BROOM, BROOM + 20):
    for line in body_check.joints(F, pose_at(w)):
        print("BODY CHECK world", round(w, 1), line)
if WHO == "cook":                                        # the build sheet's checks, on the numbers
    at = {round(w, 1): (sole(w)[0], ball(w)) for w in np.arange(-10, 6, .5)}
    speed = {w: np.linalg.norm(sole(w)[0] - sole(w - .5)[0]) * 48 for w in np.arange(-6, 4, .5)}
    fast = max(speed, key=speed.get)
    print("KICK top foot speed", round(speed[fast], 1), "m/s at world", fast, "| hips", round(place(OFF)[2], 2), "to", round(TOP, 2))
    print("KICK gap sole to ball surface at contact", round(float(np.linalg.norm(ball(0) - sole(0)[0]) - BALL * (1 - squash(0))) * 100, 2), "cm")
    slide = [body(w)[1]["ball_l"] for w in np.arange(OFF - 4, OFF, .5)]
    print("KICK planted foot slides", round(float(np.ptp(np.array(slide)[:, :2], 0).max()) * 100, 1), "cm")
print("OK", WHO, round(time.time() - t0), "s", "finite", all(np.isfinite(np.asarray(v)).all() for v in out.values()))
