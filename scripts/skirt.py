"""A skirt, tunic or coat tail that hangs, swings and folds: real cloth round the real body. numpy only.

    s = Skirt(F, hem=.66)
    v = s.settle(F.pose(p))                      # one still picture
    v = s.step(dt, F.pose(p), turn)              # film: call with small steps of scene time (under 1/150 s)
    mesh("Skirt", v, s.faces())

Why: a skirt drawn as a stiff cone let the legs poke through, and the painter copied the patch and the cone.
"""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from scripts.shot_kit import ClothSheet

BODY = ("pelvis", "spine", "thigh", "calf")


class Skirt:
    def __init__(self, F: Any, hem: float = .66, flare: float = .14, columns: int = 64, rows: int = 18, folds: int = 8, air: float = 1.6):
        """`hem` is the height of the hem above the ground when she stands, `flare` how much wider than the hips it falls there."""
        own = np.array([b.split("_")[0] in BODY for b in F.order])
        idx = np.array(sorted({i for f in F.keep["body"] for i in f}))
        self.F, v = F, F.V[idx[own[F.Wm[idx].argmax(1)]]]
        cut = lambda z: v[abs(v[:, 2] - z) < .02]
        heights = np.linspace(F.H["spine_01"][2], F.H["spine_03"][2], 12)
        self.waist = float(heights[np.argmin([np.ptp(cut(z)[:, 0]) for z in heights])])
        self.bone = max((b for b in F.order if b == "pelvis" or b.startswith("spine")), key=lambda b: F.H[b][2] if F.H[b][2] <= self.waist else -1)
        q = np.linspace(0, 2 * np.pi, columns, endpoint=False)
        rest, wide, front, back, hips = [], 0.0, 0.0, 0.0, F.H["thigh_l"][2]
        for z in np.linspace(self.waist, hem, rows):
            c = cut(max(z, hips - .06))
            wide, front, back = (max(a, b) for a, b in ((wide, abs(c[:, 0]).max()), (front, -c[:, 1].min()), (back, c[:, 1].max())))
            t = (self.waist - z) / (self.waist - hem)
            out = .007 + flare * t ** 1.3 + .010 * t * np.cos(folds * q)
            rest.append(np.stack([(wide + out) * np.cos(q), np.where(np.sin(q) < 0, front, back) * np.sin(q) + out * np.sin(q), np.full(columns, z)], 1))
        self.sheet = ClothSheet(np.array(rest), pinned_rows=2, damping=.985, floor=.012, closed=True, crisp=.8, air=air)
        near = lambda b: b.split("_")[0] in BODY and b not in ("spine_03",)
        mine = np.array([near(b) for b in F.order])
        faces = [f for f in F.keep["body"] if mine[F.Wm[list(f)].sum(0).argmax()]]
        self.idx = np.array(sorted({i for f in faces for i in f}))
        at = {x: k for k, x in enumerate(self.idx)}
        self.quads = np.array([[at[i] for i in (f[0], f[1], f[2], f[-1])] for f in faces])
        self.pick = np.arange(0, len(self.idx), max(1, len(self.idx) // 900))

    def _surface(self, pose: tuple[dict, dict], turn: np.ndarray, u: float) -> tuple[np.ndarray, np.ndarray, float]:
        """The real skin the cloth must stay outside of. `u` below 1 eases the legs out from standing."""
        F, (R, P) = self.F, pose
        w = F.skin(pose, self.idx)[0]
        if u < 1:
            w = u * w + (1 - u) * (P["pelvis"] + (F.V[self.idx] - F.H["pelvis"]) @ R["pelvis"].T)
        q, n = self.quads, np.zeros_like(w)
        each = np.cross(w[q[:, 2]] - w[q[:, 0]], w[q[:, 3]] - w[q[:, 1]])
        for c in range(4):
            np.add.at(n, q[:, c], each)
        n /= np.maximum(1e-9, np.linalg.norm(n, axis=1, keepdims=True))
        return w[self.pick] @ turn.T, n[self.pick] @ turn.T, .014

    def _pins(self, P: dict, R: dict, turn: np.ndarray, rows: int = 2) -> np.ndarray:
        return (P[self.bone] + (self.sheet.rest[:rows] - self.F.H[self.bone]) @ R[self.bone].T) @ turn.T

    def step(self, dt: float, pose: tuple[dict, dict], turn: Any = None, wind: Sequence[float] = (0, 0, 0), ease: float = 1.0) -> np.ndarray:
        (R, P), turn = pose, np.eye(3) if turn is None else np.asarray(turn, float)
        return self.sheet.step(dt, self._pins(P, R, turn), wind=wind, surface=self._surface(pose, turn, ease), passes=12).reshape(-1, 3)

    def settle(self, pose: tuple[dict, dict], turn: Any = None, steps: int = 300) -> np.ndarray:
        """Let it fall into place on a held pose: the start of a film, or a single picture."""
        R, P = pose
        t = np.eye(3) if turn is None else np.asarray(turn, float)
        self.sheet.x = self._pins(P, R, t, len(self.sheet.rest)).copy()
        self.sheet._prev, self.sheet._dt = self.sheet.x.copy(), None
        for i in range(steps):
            v = self.step(1 / 130, pose, t, ease=min(1.0, i / (.5 * steps)))
        return v

    def faces(self) -> list[list[int]]:
        return [f[::-1] for f in self.sheet.faces()]
