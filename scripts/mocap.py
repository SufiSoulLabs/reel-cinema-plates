"""Put a real person's recorded movement on our figure. Reads BVH, the format of ACCAD, CMU, Mixamo converters and Kimodo.

    import scripts.posed_figure as F
    from scripts.mocap import Clip
    kick = Clip("Male2_G4_SpinningBackKick.bvh")
    points, R, P = F.skin(kick.pose(F, t), vertex_indices)      # t in seconds, any fraction: slow it down as far as you like
    dress(F, kick.pose(F, t), colours=...)                      # or straight into stage_kit

Bone directions come from the recording and lengths from our figure, so any body can wear any clip. numpy only; z up, facing -y, metres.
Check the licence of each clip. ACCAD is CC BY 3.0: credit "Open Motion Project by ACCAD/The Ohio State University".
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

# our bone: (recorded joint that turns it, joint at its far end)
BONES = {"pelvis": ("hips", "spine"), "spine_01": ("spine", "chest"), "spine_02": ("spine", "chest"), "spine_03": ("chest", "neck"), "neck_01": ("neck", "head"), "head": ("head", "")}
for _s, _side in (("l", "left"), ("r", "right")):
    BONES |= {f"clavicle_{_s}": (_side + "shoulder", _side + "arm"), f"upperarm_{_s}": (_side + "arm", _side + "forearm"), f"lowerarm_{_s}": (_side + "forearm", _side + "hand"),
              f"hand_{_s}": (_side + "hand", ""), f"thigh_{_s}": (_side + "upleg", _side + "leg"), f"calf_{_s}": (_side + "leg", _side + "foot"),
              f"foot_{_s}": (_side + "foot", _side + "toebase"), f"ball_{_s}": (_side + "toebase", "")}
# other spellings seen in the wild, tried in order
NAMES = {"spine": ["spine", "tospine", "spine1", "lowerback", "abdomen"], "chest": ["spine2", "spine1", "chest", "spine3"], "neck": ["neck", "neck1"], "head": ["head"], "hips": ["hips", "hip", "root", "pelvis"]}
for _side in ("left", "right"):
    NAMES |= {_side + "shoulder": [_side + "shoulder", _side + "collar"], _side + "arm": [_side + "arm", _side + "uparm", _side + "upperarm"], _side + "forearm": [_side + "forearm", _side + "lowarm", _side + "lowerarm"],
              _side + "hand": [_side + "hand"], _side + "upleg": [_side + "upleg", _side + "thigh", _side + "upperleg"], _side + "leg": [_side + "leg", _side + "shin", _side + "calf", _side + "lowerleg"],
              _side + "foot": [_side + "foot", _side + "ankle"], _side + "toebase": [_side + "toebase", _side + "toe", _side + "foot"]}
TO_Z_UP = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])        # recorded: y up, facing z. Ours: z up, facing -y


def _turn(axis: str, deg: np.ndarray) -> np.ndarray:
    a, c, s = np.radians(deg), None, None
    c, s = np.cos(a), np.sin(a)
    o, z = np.ones_like(a), np.zeros_like(a)
    m = {"X": (o, z, z, z, c, -s, z, s, c), "Y": (c, z, s, z, o, z, -s, z, c), "Z": (c, -s, z, s, c, z, z, z, o)}[axis]
    return np.stack(m, -1).reshape(*a.shape, 3, 3)


def _swing(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Shortest turn that takes direction a to direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.9999:
        raise ValueError("bone points the opposite way in the recording's rest pose")
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def _between(a: np.ndarray, b: np.ndarray, u: float) -> np.ndarray:
    """A rotation part of the way from a to b."""
    d = a.T @ b
    ang = math.acos(max(-1.0, min(1.0, (np.trace(d) - 1) / 2)))
    if ang < 1e-6 or u <= 0:
        return a
    if u >= 1:
        return b
    w = np.array([d[2, 1] - d[1, 2], d[0, 2] - d[2, 0], d[1, 0] - d[0, 1]])
    if ang > math.pi - 1e-3:                             # exactly opposite: that difference is all rounding error, and it once blew an arm up to fill the sky
        s = (d + d.T) / 2 + np.eye(3)
        axis = s[:, int(np.argmax(np.diag(s)))]
        w = axis if axis @ w >= 0 else -axis
    w = w / np.linalg.norm(w)
    k = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    return a @ (np.eye(3) + math.sin(ang * u) * k + (1 - math.cos(ang * u)) * k @ k)


class Clip:
    def __init__(self, path: str | Path):
        names, parent, offset, chans, stack = [], [], [], [], []
        lines = iter(Path(path).read_text(errors="ignore").splitlines())
        for line in lines:
            w = line.split()
            if not w:
                continue
            if w[0] in ("ROOT", "JOINT", "End"):
                names.append((w[-1] if w[0] != "End" else names[stack[-1]] + "_end").lower().split(":")[-1].replace("_", "" if w[0] != "End" else "_"))
                parent.append(stack[-1] if stack else -1)
                chans.append([])
                stack.append(len(names) - 1)
            elif w[0] == "OFFSET":
                offset.append([float(v) for v in w[1:4]])
            elif w[0] == "CHANNELS":
                chans[stack[-1]] = w[2:]
            elif w[0] == "}":
                stack.pop()
            elif w[0] == "Frames:":
                n = int(w[1])
            elif w[0] == "Frame":
                self.step = float(w[2])
                break
        data = np.array([[float(v) for v in x.split()] for x in lines if x.strip()], float)[:n]
        if len(data) != n or data.shape[1] != sum(map(len, chans)):
            raise ValueError(f"{path}: broken or cut-off BVH")
        self.names, self.parent, self.offset, self.frames = names, parent, np.array(offset), n
        self.turn, self.at = np.zeros((n, len(names), 3, 3)), np.zeros((n, len(names), 3))
        c = 0
        for j, ch in enumerate(chans):
            local, move = np.broadcast_to(np.eye(3), (n, 3, 3)), np.tile(self.offset[j], (n, 1))
            for k in ch:
                v, c = data[:, c], c + 1
                if k.lower().endswith("position"):
                    move[:, "XYZ".index(k[0].upper())] = v
                else:
                    local = local @ _turn(k[0].upper(), v)
            p = parent[j]
            self.turn[:, j] = local if p < 0 else self.turn[:, p] @ local
            self.at[:, j] = move if p < 0 else self.at[:, p] + np.einsum("nij,nj->ni", self.turn[:, p], move)
        self.seconds = (n - 1) * self.step
        self.map = {}
        for ours, tries in NAMES.items():
            hit = next((t for t in tries if t in names), None)
            if hit is None:
                raise ValueError(f"{path}: no joint for {ours!r}; found {names}")
            self.map[ours] = names.index(hit)
        rest = np.zeros((len(names), 3))
        for j, p in enumerate(parent):
            rest[j] = 0 if p < 0 else rest[p] + self.offset[j]
        self.rest = rest
        self._fits: dict[int, dict[str, np.ndarray]] = {}

    def _fit(self, F: Any) -> dict[str, np.ndarray]:
        """Once per figure: how each of our bones sits against the recorded one when both stand at rest."""
        up = TO_Z_UP @ (self.rest[self.map["neck"]] - self.rest[self.map["hips"]])
        if id(F) not in self._fits and up[2] < .7 * np.linalg.norm(up):
            self._fits[id(F)] = self._fit_from_life(F)
        if id(F) not in self._fits:
            fix = {}
            for b, (j, end) in BONES.items():
                fix[b] = np.eye(3)
                if end and b in F.H and self.map[j] != self.map[end]:
                    child = {"pelvis": "spine_01", "spine_01": "spine_03", "spine_02": "spine_03", "spine_03": "neck_01", "neck_01": "head"}.get(b)
                    far = F.H[child] if child else F.T[b] if b not in _NEXT else F.H[_NEXT[b]]
                    there = TO_Z_UP @ (self.rest[self.map[end]] - self.rest[self.map[j]])
                    fix[b] = _swing(np.asarray(far) - F.H[b], there)
            self._fits[id(F)] = fix
        return self._fits[id(F)]

    def _fit_from_life(self, F: Any) -> dict[str, np.ndarray]:
        """Some recordings (ACCAD's) do not stand in their rest pose: the spine lies flat. Direction alone then leaves each bone's twist to chance, and the hips
        came out back to front, swapping the legs. So read the twist off the moving body: hip line, shoulder line, the way knees and elbows bend."""
        at = lambda j: self.at[:, self.map[j]] @ TO_Z_UP.T
        unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
        ours: dict[str, tuple] = {}
        life: dict[str, tuple] = {}
        hips, chest = at("rightupleg") - at("leftupleg"), at("rightarm") - at("leftarm")
        spine, breast, neck = at("chest") - at("hips"), at("neck") - at("chest"), at("head") - at("neck")
        face = np.cross(unit(breast), unit(chest))
        right, front, back, top = np.array([-1., 0, 0]), np.array([0, -1., 0]), np.array([0, 1., 0]), np.array([0, 0, 1.])
        H = {b: np.asarray(v) for b, v in F.H.items()}
        ours["pelvis"], life["pelvis"] = (H["spine_01"] - H["pelvis"], right), (at("spine") - at("hips"), hips)
        for b in ("spine_01", "spine_02"):
            ours[b], life[b] = (H["spine_03"] - H[b], right), (at("chest") - at("spine"), hips + chest)
        ours["spine_03"], life["spine_03"] = (H["neck_01"] - H["spine_03"], right), (breast, chest)
        ours["neck_01"], life["neck_01"] = (H["head"] - H["neck_01"], front), (neck, face)
        ours["head"], life["head"] = (H["head"] - H["neck_01"], front), (neck, face)
        for s, side in (("_l", "left"), ("_r", "right")):
            hip, knee, ankle, toe, collar, arm, elbow, hand = (at(side + j) for j in ("upleg", "leg", "foot", "toebase", "shoulder", "arm", "forearm", "hand"))
            bend, point = knee - (hip + ankle) / 2, elbow - (arm + hand) / 2
            sole = H["ball" + s] - H["foot" + s]
            ours["thigh" + s], life["thigh" + s] = (H["calf" + s] - H["thigh" + s], front), (knee - hip, bend)
            ours["calf" + s], life["calf" + s] = (H["foot" + s] - H["calf" + s], front), (ankle - knee, toe - ankle)
            ours["foot" + s] = ours["ball" + s] = (sole, top)
            life["foot" + s] = life["ball" + s] = (toe - ankle, knee - ankle)
            ours["clavicle" + s], life["clavicle" + s] = (H["upperarm" + s] - H["clavicle" + s], top), (arm - collar, spine)
            ours["upperarm" + s], life["upperarm" + s] = (H["lowerarm" + s] - H["upperarm" + s], back), (elbow - arm, point)
            ours["lowerarm" + s] = ours["hand" + s] = (H["hand" + s] - H["lowerarm" + s], back)
            life["lowerarm" + s] = life["hand" + s] = (hand - elbow, point)

        def frame(a: np.ndarray, b: np.ndarray) -> np.ndarray:
            a = unit(np.asarray(a, float))
            b = unit(b - a * (a @ b))
            return np.stack([a, b, np.cross(a, b)], 1)

        fix = {}
        for b, (long, side_) in life.items():
            turn = TO_Z_UP @ self.turn[:, self.map[BONES[b][0]]] @ TO_Z_UP.T
            own = lambda v: np.einsum("nji,nj->i", turn, v)                 # the same direction as the bone itself sees it, summed over the clip: a straight knee says little, a bent one a lot
            fix[b] = frame(own(unit(long)), own(side_)) @ frame(*ours[b]).T
        return fix

    def pose(self, F: Any, t: float, *, heading: float = 0.0, place: tuple[float, float] = (0.0, 0.0)) -> tuple[dict, dict]:
        """Our figure's bone turns and joint positions at `t` seconds. `heading` turns the whole clip (degrees); `place` moves it."""
        x = max(0.0, min(self.frames - 1.0, t / self.step))
        i, u = int(x), x - int(x)
        k = min(i + 1, self.frames - 1)
        fix, R, P = self._fit(F), {}, {}
        h = _turn("Z", np.array(heading))
        size = (np.linalg.norm(F.H["thigh_l"] - F.H["calf_l"]) + np.linalg.norm(F.H["calf_l"] - F.H["foot_l"])) / sum(
            np.linalg.norm(self.offset[self.map[j]]) for j in ("leftleg", "leftfoot"))
        for b in F.order:
            q = F.PAR[b]
            if b in BONES:
                j = self.map[BONES[b][0]]
                R[b] = h @ TO_Z_UP @ _between(self.turn[i, j], self.turn[k, j], u) @ TO_Z_UP.T @ fix[b]
            else:
                R[b] = R[q if q in R else "pelvis"]             # fingers and helpers follow their parent
            if b == "pelvis":
                hip = self.at[i, self.map["hips"]] * (1 - u) + self.at[k, self.map["hips"]] * u
                start = self.at[0, self.map["hips"]] * [1, 0, 1]
                P[b] = h @ (TO_Z_UP @ (hip - start) * size) + [place[0], place[1], 0]
            else:
                q = q if q in P else "pelvis"
                P[b] = P[q] + R[q] @ (F.H[b] - F.H[q])
        return R, P


class Move:
    """One of the ready moves in `references/motion` (24 a second, travel removed): kicks, blows, falls, flips, vaults.

        flip = Move("back"); R, P = flip.pose(F, t)          # `moves()` lists the names; credits are in references/motion/LICENSE.txt
    """

    def __init__(self, name: str):
        for book in _books():
            if name in book["moves"]:
                break
        else:
            raise ValueError(f"no move {name!r}; there are {moves()}")
        m = book["moves"][name]
        self.at = {b.lower(): i for i, b in enumerate(book["bones"])}
        self.rest, self.up = np.array(book["rest"], float), np.array(m["up"], float)
        self.turn = np.array(m["turn"], float).reshape(len(self.up), -1, 3, 3)
        self.step, self.frames = 1 / 24, len(self.up)
        self.seconds = (self.frames - 1) * self.step
        self._floor: dict[int, float] = {}

    def pose(self, F: Any, t: float, *, heading: float = 0.0, place: tuple[float, float] = (0.0, 0.0)) -> tuple[dict, dict]:
        if id(F) not in self._floor:                                 # some cuts count height from the hit, not from the floor
            self._floor[id(F)] = 0.0
            feet = [p[b][2] - F.H[b][2] for p in (self.pose(F, n * self.step)[1] for n in range(self.frames)) for b in ("ball_l", "ball_r")]
            self._floor[id(F)] = -min(feet)
        x = max(0.0, min(self.frames - 1.0, t / self.step))
        i, u = int(x), x - int(x)
        k, h, R, P = min(i + 1, self.frames - 1), _turn("Z", np.array(heading)), {}, {}
        leg = lambda H: np.linalg.norm(H("thigh_l") - H("calf_l")) + np.linalg.norm(H("calf_l") - H("foot_l"))
        size = leg(lambda b: np.asarray(F.H[b])) / leg(lambda b: self.rest[self.at[b]])
        for b in F.order:
            q = F.PAR[b]
            if b in self.at:
                far = {"spine_03": "neck_01", "neck_01": "head", "pelvis": "spine_01"}.get(b) or next((c for c in F.order if F.PAR[c] == b and c in self.at), None)
                fix = _swing(F.H[far] - F.H[b], TO_Z_UP @ (self.rest[self.at[far]] - self.rest[self.at[b]])) if far else np.eye(3)
                if b[:-2] == "hand":                                 # no finger in the recording's rest: the hand carries on the forearm
                    arm = "lowerarm" + b[-2:]
                    fix = _swing(F.H[b] - F.H[arm], TO_Z_UP @ (self.rest[self.at[b]] - self.rest[self.at[arm]]))
                R[b] = h @ TO_Z_UP @ _between(self.turn[i, self.at[b]], self.turn[k, self.at[b]], u) @ TO_Z_UP.T @ fix
            else:
                R[b] = R[q if q in R else "pelvis"]
            q = q if q in P else "pelvis"
            P[b] = np.array([*place, F.H["pelvis"][2] + self._floor[id(F)] + size * ((1 - u) * self.up[i] + u * self.up[k])]) if b == "pelvis" else P[q] + R[q] @ (F.H[b] - F.H[q])
        return R, P


def _books() -> list[dict]:
    folder = Path(__file__).resolve().parent.parent / "references/motion"
    return [json.loads((folder / n).read_text()) for n in ("fights.json", "parkour.json")]


def _shapes() -> dict:
    return json.loads((Path(__file__).resolve().parent.parent / "references/motion/hands.json").read_text())


def moves() -> list[str]:
    return [n for b in _books() for n in b["moves"]]


def mix(F: Any, base: tuple[dict, dict], other: tuple[dict, dict], bones: tuple[str, ...], u: float = 1.0, lift: float = 0.0) -> tuple[dict, dict]:
    """`base` with the named bones (and all below them) taken from `other`, `u` of the way; `lift` raises the body by metres.
    A flying kick nobody recorded: kick for the body, `("thigh_l",)` from a leap. Limbs keep their angle to the pelvis."""
    if missing := [b for b in bones if b not in F.PAR]:
        raise ValueError(f"no such bones: {missing}")
    (Ra, Pa), (Rb, _) = base, other
    to, taken, R, P = Ra["pelvis"] @ Rb["pelvis"].T, set(), {}, {}
    for b in F.order:
        q = F.PAR[b]
        if b in bones or q in taken:
            taken.add(b)
            R[b] = _between(Ra[b], to @ Rb[b], u)
        else:
            R[b] = Ra[b]
        q = q if q in P else "pelvis"
        P[b] = Pa[b] + [0, 0, lift] if b == "pelvis" else P[q] + R[q] @ (F.H[b] - F.H[q])
    return R, P


def look(F: Any, body: tuple[dict, dict], at: Any, u: float = 0.8, limit: float = 70.0) -> tuple[dict, dict]:
    """Turn the head (and the neck by half) toward a point: recorded people look at nothing. No more than `limit` degrees off the chest."""
    R, P = dict(body[0]), dict(body[1])
    aim, face = np.asarray(at, float) - P["head"], np.array([0.0, -1.0, 0.0])
    chest = R["spine_03"] @ face
    aim = aim / np.linalg.norm(aim)
    off = math.degrees(math.acos(max(-1.0, min(1.0, float(aim @ chest)))))
    if off > 175:
        raise ValueError("the target is straight behind; turn the body first")
    if off > limit:
        aim = _between(np.eye(3), _swing(chest, aim), limit / off) @ chest
    want = _swing(chest, aim) @ R["spine_03"]          # keeps the head's own up, so it does not roll
    R["neck_01"], R["head"] = _between(R["neck_01"], want, u / 2), _between(R["head"], want, u)
    P["head"] = P["neck_01"] + R["neck_01"] @ (F.H["head"] - F.H["neck_01"])
    return R, P


def hands(F: Any, body: tuple[dict, dict], curl: float = 25.0, fan: float = 5.0, limit: float = 40.0, shape: str | None = None) -> tuple[dict, dict]:
    """Recorded hands are one stiff lump, often bent back further than any wrist goes, and the painter turns that into a broken hand.
    Keeps each wrist within `limit` degrees of its forearm and gives the fingers a pose: curl 25 is relaxed, 75 a loose fist.
    Better than `curl`: `shape` "open", "loose", "fist" or "reach", taken from animators' hands (references/motion/hands.json)."""
    book = _shapes()[shape] if shape else None
    R, P = dict(body[0]), dict(body[1])
    for b in F.order:
        s, name, q = b[-1], b.split("_")[0], F.PAR[b]
        if name not in ("hand", "thumb", "index", "middle", "ring", "pinky") or b[-2] != "_":
            continue
        P[b] = P[q] + R[q] @ (F.H[b] - F.H[q])
        if name == "hand":
            arm = R["lowerarm_" + s]
            bend = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(arm.T @ R[b]) - 1) / 2))))
            R[b] = _between(arm, R[b], min(1.0, limit / max(bend, 1e-6)))
            continue
        to = lambda f: F.H[f + "_01_" + s] - F.H["hand_" + s]
        palm = np.cross(to("index"), to("pinky"))
        if book:                                                    # every joint's direction in the hand's own frame: along it, across it, out of the palm
            unit = lambda v: v / np.linalg.norm(v)
            along = unit(to("middle"))
            across = unit((d := F.H["index_01_" + s] - F.H["pinky_01_" + s]) - along * (d @ along))
            out = np.cross(along, across) * (1 if s == "r" else -1)
            j = int(b.split("_")[1]) - 1
            want = unit(np.stack([along, across, out], 1) @ np.array(book[name.capitalize()][j]))
            was = unit((F.H[f"{name}_0{j + 2}_{s}"] if j < 2 else F.T[b]) - F.H[b])
            if name == "thumb":
                turn = _swing(was, want)
            else:                                                   # a finger is a hinge: its width stays along the width of the hand
                frame = lambda v: np.stack([v, w := unit(across - v * (across @ v)), np.cross(v, w)], 1)
                turn = frame(want) @ frame(was).T
            R[b] = R["hand_" + s] @ turn
            continue
        R[b] = R[q]
        if name != "thumb":
            R[b] = R[b] @ F.rot(np.cross(to("middle"), palm), -curl if s == "l" else curl)
        elif curl > 45:         # a closed hand lays its thumb across the fingers
            side = -1 if s == "l" else 1
            R[b] = R[b] @ F.rot(palm, curl * .45) @ (F.rot(np.cross(to("middle"), palm), side * curl * .35) if b.startswith("thumb_01") else np.eye(3))
        if (spread := fan * F.FAN.get(b[:-2], 0)):
            R[b] = R[b] @ F.rot(palm, spread)
    return R, P


_NEXT = {f"{a}_{s}": f"{b}_{s}" for s in "lr" for a, b in (("clavicle", "upperarm"), ("upperarm", "lowerarm"), ("lowerarm", "hand"), ("thigh", "calf"), ("calf", "foot"), ("foot", "ball"))}
