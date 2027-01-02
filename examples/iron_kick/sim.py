"""Iron Kick: the two people, moved and dressed. Run twice: WHO=cook MOCAP=<ACCAD Male2_bvh folder> and WHO=gran; needs MPFB_DATA. Writes to IRON_DIR.

The cook is two recordings joined in the air: a run and leap (ACCAD Male2_C19) into a real flying side kick (`Move("kick")`, references/motion).
His flight follows gravity. The grandmother is posed by hand, as nobody has recorded one stopping a football with a broom.
"""
import json
import math
import multiprocessing
import os
import pickle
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
from scripts.movement_check import review

OUT = Path(os.environ["IRON_DIR"])
OUT.mkdir(parents=True, exist_ok=True)
A = lambda *v: np.array(v, float)
t0 = time.time()
BALL = .115

if WHO == "cook":
    RUN, KICK = Clip(Path(os.environ["MOCAP"]) / "Male2_C19_RunToJumpToWalk.bvh"), Move("kick")
    HEAD_RUN, TOE_OFF = -36.7, .47                       # the run turned to go down the pitch (-y); seconds into it when the foot leaves

    def turn_about(axis, deg):
        k, a = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]]), math.radians(deg)
        return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k

    def chain(R, at):
        P = {"pelvis": at}
        for b in F.order:
            if b != "pelvis":
                q = F.PAR[b] if F.PAR[b] in P else "pelvis"
                P[b] = P[q] + R[q] @ (F.H[b] - F.H[q])
        return P

    LIFT, SWING = -50, -100                                  # degrees: front arm up, and round to the side

    def raw(w):
        """Turns of every bone: the run until he is up, then the kick, joined while both legs are folded."""
        a, _ = RUN.pose(F, TOE_OFF + (w - OFF) / 24, heading=HEAD_RUN)
        b, _ = KICK.pose(F, (3 + (w if w < 0 else .85 * w)) / 24)
        u = sm((w - (OFF + .5)) / 6.2)
        R = {k: _between(a[k], b[k], u) for k in F.order}
        if OFF < w < 0:                                   # the leg he pushed off with folds once, from take-off to strike. The two recordings together bent, opened, folded and opened it in half a second
            x = w - OFF
            c, d, v = RUN.pose(F, TOE_OFF + min(x, 2.5 * (1 - math.exp(-x / 2.5))) / 24, heading=HEAD_RUN)[0], KICK.pose(F, 3 / 24)[0], sm(x / -OFF)
            for b in ("thigh_l", "calf_l", "foot_l", "ball_l"):
                q = F.PAR[b]
                R[b] = R[q] @ _between(c[q].T @ c[b], d[q].T @ d[b], v)
        arm = R["upperarm_r"] @ (F.H["lowerarm_r"] - F.H["upperarm_r"])
        side_ = np.cross(arm, A(0, 0, 1))                 # open the front arm like a wing: as recorded, it crossed his face from the side and seemed to hold the ball from the front
        lift = turn_about(A(0, 0, 1), SWING * u) @ turn_about(side_ / np.linalg.norm(side_), LIFT * u)
        for b in F.order:
            if b.endswith("_r") and b.split("_")[0] in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"):
                R[b] = lift @ R[b]
        for s in ("_l", "_r") if w > OFF + 1 else ():     # in the air nothing holds the toes up this far; the recording's ankles read as broken
            far = body_check.angles(F, (R, chain(R, A(0, 0, 1))))["toes up" + s] - 12
            if far > 0:
                side_ = R["calf" + s] @ A(1, 0, 0)
                R["foot" + s], R["ball" + s] = (turn_about(side_, far) @ R[b + s] for b in ("foot", "ball"))
        return R

    hip = lambda w: RUN.pose(F, TOE_OFF + (w - OFF) / 24, heading=HEAD_RUN)[1]["pelvis"]
    TOP = hip(OFF)[2] + .5 * G * OFF ** 2

    def place(w):
        if w < OFF:
            return hip(w) - hip(OFF) * [1, 1, 0] + A(0, -AIR * OFF, 0)
        late = max(0., w - FREE)
        return A(0, -AIR * (min(w, FREE) + 8 * (1 - math.exp(-late / 8))), max(.93, TOP - .5 * G * w * w))

    # An arm that points at the lens, or a sleeve whose hand is hidden, cannot be read from one picture: painted, a second arm came out of his ribs and later a third hand.
    # So for each stretch of the orbit the near arm lies across the view and the far one behind his body. They move while out of view, or in the rush of the kick.
    # side, film frames over which it goes there, film frames over which it goes back, upper arm, forearm
    ARMS = (("r", (30, 36), (50, 64), A(-.27, .76, -.58), A(-.31, .85, -.42)), ("l", (28, 37), (50, 62), A(.50, -.30, -.81), A(.84, -.10, .30)),
            ("l", (141, 155), None, A(-.56, .37, -.62), A(-.62, .55, -.42)), ("r", (143, 156), None, A(-.40, -.35, -.75), A(-.25, -.10, -.95)))

    def rearm(R, w):
        for s, go, back, upper, fore in ARMS:
            u = sm((w - world(go[0])) / (world(go[1]) - world(go[0]))) * (1 - (sm((w - world(back[0])) / (world(back[1]) - world(back[0]))) if back else 0))
            if u <= 0:
                continue
            for moved, part, child, to in ((("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"), "upperarm_", "lowerarm_", upper),
                                           (("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"), "lowerarm_", "hand_", fore)):
                v = R[part + s] @ (F.H[child + s] - F.H[part + s])
                v, to = v / np.linalg.norm(v), to / np.linalg.norm(to)
                axis = np.cross(v, to)
                T = turn_about(axis / np.linalg.norm(axis), u * math.degrees(math.acos(np.clip(v @ to, -1, 1))))
                for k in F.order:
                    if k.endswith("_" + s) and k.split("_")[0] in moved:
                        R[k] = T @ R[k]
        return R

    def body(w):
        R, at = rearm(raw(w), w), place(w)
        P = chain(R, at)
        R, P = look(F, (R, P), ball(w) if w < FREE + 1 else at + A(.2, -12, -.3), u=.85)
        return hands(F, (R, P), shape="fist", limit=20)      # closed fists: open hands came edge-on to the camera, so the painter guessed the fingers, wrongly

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
    C, Rw = 6, 26                                        # a long sash tied at the left hip, two free tails that fly out behind him
    TAILS = []
    for x, wide, long in ((.10, .15, 1.30), (-.02, .13, 1.05)):
        knot = F.H["pelvis"] + A(x, .135, .085)
        rest = np.array([np.stack([np.linspace(-wide / 2, wide / 2, C) * (.35 + .65 * min(1, r / 5)), np.full(C, .012 * r / Rw), np.full(C, -long * r / (Rw - 1))], 1) for r in range(Rw)]) + knot
        TAILS.append((rest, ClothSheet(rest, pinned_rows=2, floor=.012, crisp=.92, air=2.6)))

    def dress(dt, w):
        R, P = body(w)
        caps = [(P["thigh_l"], P["thigh_r"], .125), (P["pelvis"], P["spine_01"], .140)]
        for s in "lr":
            a, b, c = P["thigh_" + s], P["calf_" + s], P["foot_" + s]
            caps += [(a + (b - a) * k / 3, a + (b - a) * (k + 1) / 3, .112 - .012 * k) for k in range(3)] + [(b + (c - b) * k / 2, b + (c - b) * (k + 1) / 2, .085 - .010 * k) for k in range(2)]
        return [t.step(dt, (rest[:2] - F.H["pelvis"]) @ R["pelvis"].T + P["pelvis"], capsules=caps, wind=(0, .5, 0), ceiling=(P["spine_02"], R["spine_02"] @ A(0, 0, 1))) for rest, t in TAILS], (R, P)

    pose_at = body
    eyes = lambda w: ball(w) if w < FREE + 1 else None
    for i in range(260):
        cloth, _ = dress(1 / 150, world(1))
else:
    # she faces -y here and is turned to face the kick in world.py. The broom head sweeps across in front of her feet
    base = dict(pit=-9, yaw=0, roll=0, sp=-5, tw=0, hp=-16, hy=8, el=A(.8, .2, 0), er=A(-.8, .2, 0), al=A(-.5, -.6, -.1), ar=A(.5, -.6, -.1), fl=A(.12, -.03, .075, 14, 0), fr=A(-.13, .07, .075, -16, 0),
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

    TOP, LOW = A(-.02, -.30, 1.01), .82                   # where the top hand is, and how far up the stick the low hand is

    def grip(w):
        top, end = TOP + A(.14 * side(w - 2), 0, 0), tip(w)                # one straight stick: both hands lie on the line from the twigs to its top
        return end + (top - end) * LOW, top                                      # low hand, high hand

    def body(w):
        lo, hi = grip(w)
        x = side(w - 3)
        p = {**base, "pel": A(.06 * x, 0, .52 * 1.56), "tw": 26 * x, "roll": 4 * x, "hr": lo, "hl": hi, "hy": 8 - 22 * x}
        for _ in range(6 if not NUDGE else 1):           # move the wrists until the palms, not the wrists, are on the stick; she moves slowly, so the last answer nearly fits
            R, P = hands(F, F.pose({**p, **{k: p[k] + v for k, v in NUDGE.items()}}), shape="fist", limit=75)
            for key, s, want in (("hr", "r", lo), ("hl", "l", hi)):
                palm = .5 * (P["hand_" + s] + P["middle_01_" + s]) + R["hand_" + s] @ PALM[s]
                NUDGE[key] = NUDGE.get(key, 0) + .8 * (want - palm)
        MISS[:] = [float(np.linalg.norm(v)) for v in (want - palm,)]
        return R, P

    NUDGE, MISS = {}, [0.]
    PALM = {s: .030 * (lambda n: n / np.linalg.norm(n))(np.cross(F.H["middle_01_" + s] - F.H["hand_" + s], F.H["index_01_" + s] - F.H["pinky_01_" + s]) * (1 if s == "l" else -1)) for s in "lr"}
    pose_at, eyes = body, tip
    from scripts.skirt import Skirt
    SKIRT = Skirt(F, hem=.34, flare=.12)
    SKIRT.settle(body(world(1)))

out, faces, track = {}, {}, {k: [] for k in ("head", "pelvis", "foot", "ball", "push", "hand", "grip", "tip", "calf", "facing")}
last, poses, cloths = world(1), [], []
GONE = 192                                               # film frame after which the cook is out of sight and need not be worked out
for f in range(1, N + 1):
    w = world(f)
    if WHO == "cook" and f > GONE:
        poses.append(poses[-1])
        cloths.append(cloths[-1])
    else:
        poses.append(pose_at(w))
        ns = max(1, math.ceil((w - last) / 24 * (150 if WHO == "cook" else 130))) if f > 1 else 0
        for j in range(ns):
            at_, dt = last + (w - last) * (j + 1) / ns, (w - last) / 24 / ns
            if WHO == "cook":
                cloth, _ = dress(dt, at_)
            else:
                SKIRT.step(dt, pose_at(at_))
        cloths.append(np.concatenate([c.reshape(-1, 3) for c in cloth]) if WHO == "cook" else SKIRT.sheet.x.reshape(-1, 3).copy())
    last = w


def clothe(f):
    w, P_ = world(f), poses[f - 1]
    got = blocks.person(F, P_, look=eyes(w), **(dict(under=True, bun="low") if WHO == "gran" else dict(loose=.045, hang=A(0, .5 if w < FREE else 0, -1))))
    if WHO == "cook":
        belt = F.H["spine_01"][2]
        got["Belt"] = blocks.band(F, P_, belt - .055, belt + .050, .032)
    return got


if __name__ == "__main__":
    show = GONE if WHO == "cook" else N
    with multiprocessing.get_context("fork").Pool(int(os.environ.get("JOBS", 4))) as pool:
        drawn = pool.map(clothe, range(1, show + 1), chunksize=6)
drawn += [drawn[-1]] * (N - len(drawn))
pickle.dump(poses, open(OUT / f"{WHO}_poses.pkl", "wb"))                                   # for skeleton.py
out["Sash" if WHO == "cook" else "Skirt"] = cloths
for f in range(1, N + 1):
    w, P_ = world(f), poses[f - 1]
    for m, (v, fc) in drawn[f - 1].items():
        out.setdefault(m, []).append(v)
        faces[m] = fc
    R, P = P_
    for k, v in dict(head=P["head"], pelvis=P["pelvis"], foot=P["foot_r"], hand=P["hand_r"], calf=P["calf_r"]).items():
        track[k].append(np.round(v, 4).tolist())
    if WHO == "cook":
        way = body(w)[0]["pelvis"] @ A(0, -1, 0)
        track["facing"].append(round(math.degrees(math.atan2(way[1], way[0])), 2))
        track["ball"].append(np.round(ball(w), 4).tolist())
        track["push"] = PUSH.tolist()
    else:
        track["grip"].append([np.round(v, 4).tolist() for v in grip(w)])
        track["tip"].append(np.round(tip(w), 4).tolist())
if WHO == "cook":
    faces["Sash"] = [[k * C * Rw + i for i in (r * C + c, r * C + c + 1, (r + 1) * C + c + 1, (r + 1) * C + c)] for k in (0, 1) for r in range(Rw - 1) for c in range(C - 1)]
else:
    faces["Skirt"] = SKIRT.faces()
for m, v in out.items():
    F.pc2(str(OUT / f"{WHO}_{m}.pc2"), v)
json.dump(dict(mesh={m: dict(v=np.asarray(out[m][0]).tolist(), f=faces[m]) for m in out}, **track), open(OUT / f"{WHO}.json", "w"))
START, END = (-19, 41) if WHO == "cook" else (int(BROOM) - 20, int(BROOM) + 20)
for line in review(F, [pose_at(w) for w in range(START, END)]):
    print("BODY CHECK step 0 is world", START, "|", line)
if WHO == "cook":                                        # the build sheet's checks, on the numbers
    at = {round(w, 1): (sole(w)[0], ball(w)) for w in np.arange(-10, 6, .5)}
    speed = {w: np.linalg.norm(sole(w)[0] - sole(w - .5)[0]) * 48 for w in np.arange(-6, 4, .5)}
    fast = max(speed, key=speed.get)
    print("KICK top foot speed", round(speed[fast], 1), "m/s at world", fast, "| hips", round(place(OFF)[2], 2), "to", round(TOP, 2))
    print("KICK gap sole to ball surface at contact", round(float(np.linalg.norm(ball(0) - sole(0)[0]) - BALL * (1 - squash(0))) * 100, 2), "cm")
    slide = [body(w)[1]["ball_l"] for w in np.arange(OFF - 4, OFF, .5)]
    print("KICK planted foot slides", round(float(np.ptp(np.array(slide)[:, :2], 0).max()) * 100, 1), "cm")
    if (OUT / "camera.json").exists():                   # world.py writes it, so from the second round on
        from scripts.skeleton import arms_hard_to_read
        cam = json.loads((OUT / "camera.json").read_text())
        for part, fs in arms_hard_to_read(F, poses[:GONE], *zip(*cam["at"][:GONE]), cam["lens"], (576, 1024)).items():
            print("ARMS", part, "points at or away from the camera: look at film frames", fs)
print("OK", WHO, round(time.time() - t0), "s", "finite", all(np.isfinite(np.asarray(v)).all() for v in out.values()))
