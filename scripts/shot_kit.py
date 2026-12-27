"""Building blocks for any hero shot: time, travel, cloth, rigged bodies and mesh caches ($0.00 CPU, NumPy only).

Nothing here knows what the subject is. The same parts drive a person, a creature, a machine, a flag or an empty landscape,
and they import both inside Blender and in plain Python, so a move can be tested without rendering it.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np


# --- time ---------------------------------------------------------------------------------------------------------------
def smootherstep(x: float) -> float:
    """0 to 1 with zero speed and zero acceleration at both ends."""
    u = min(1.0, max(0.0, float(x)))
    return u * u * u * (u * (6.0 * u - 15.0) + 10.0)


def keyed(frame: float, keys: Sequence[tuple[float, float]]) -> float:
    """Smooth value through (frame, value) keys, held before the first and after the last."""
    if frame <= keys[0][0]:
        return float(keys[0][1])
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if frame <= f1:
            return float(v0 + (v1 - v0) * smootherstep((frame - f0) / (f1 - f0)))
    return float(keys[-1][1])


def travel(frame: float, start: float, length: float, ease_in: float = 24.0, ease_out: float = 24.0) -> float:
    """0 to 1 at one steady speed between two eases. Use it for orbits and spins: `keyed()` stops at every key."""
    if length <= 0 or ease_in < 0 or ease_out < 0 or ease_in + ease_out > length:
        raise ValueError("travel(): length must be positive and at least ease_in + ease_out")
    g = min(float(length), max(0.0, float(frame) - start))
    v = 1.0 / (length - (ease_in + ease_out) / 2.0)
    if g < ease_in:
        return v * g * g / (2.0 * ease_in)
    if g > length - ease_out:
        return 1.0 - v * (length - g) ** 2 / (2.0 * ease_out)
    return v * (g - ease_in / 2.0)


class SceneClock:
    """One clock for everything in the shot, so rain, cloth, debris and actors all slow down together.

    `speed` holds (frame, scene seconds per film second): 1 is real time, 0.1 is ten times slower, 0 is frozen.
    The camera runs on film frames, not on this clock, which is what makes bullet time.
    """

    def __init__(self, speed: Sequence[tuple[float, float]], *, num_frames: int, fps: float = 24.0, substeps: int = 4):
        if any(v < 0 for _, v in speed):
            raise ValueError("SceneClock: speed cannot be negative")
        if [f for f, _ in speed] != sorted({f for f, _ in speed}):
            raise ValueError("SceneClock: frames must rise")
        self.fps, self._sub, total, t = float(fps), int(substeps), 0.0, [0.0]
        for i in range((int(num_frames) - 1) * self._sub):
            total += keyed(1 + (i + 0.5) / self._sub, speed) / (self._sub * self.fps)
            t.append(total)
        self._t = np.asarray(t)

    def at(self, frame: float) -> float:
        """Scene seconds that have passed by this film frame."""
        return float(np.interp((frame - 1) * self._sub, np.arange(len(self._t)), self._t))


# --- camera safety ------------------------------------------------------------------------------------------------------
def find_camera_hits(camera: np.ndarray, tracks: dict[str, np.ndarray], *, min_distance: float = 0.3) -> list[tuple[str, int, float]]:
    """List (name, frame, metres) where something passes too close to the lens. Arrays are (frames, 3); NaN means hidden."""
    cam, hits = np.asarray(camera, float), []
    for name, pos in tracks.items():
        d = np.linalg.norm(np.asarray(pos, float)[: len(cam)] - cam[: len(pos)], axis=1)
        if np.isfinite(d).any():
            i = int(np.nanargmin(d))
            if d[i] < min_distance:
                hits.append((name, i + 1, round(float(d[i]), 4)))
    return sorted(hits, key=lambda h: h[2])


# --- mesh caches --------------------------------------------------------------------------------------------------------
def write_pc2(path: Path | str, frames: Any) -> Path:
    """Save (frames, vertices, 3) as a PC2 file for Blender's Mesh Cache modifier. Refuses broken simulations."""
    a = np.asarray(frames, "<f4")
    if a.ndim != 3 or a.shape[2] != 3:
        raise ValueError(f"write_pc2: expected (frames, vertices, 3), got {a.shape}")
    if not np.isfinite(a).all():
        raise ValueError("write_pc2: the simulation blew up (NaN or infinity)")
    p = Path(path)
    p.write_bytes(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, a.shape[1], 0.0, 1.0, a.shape[0]) + a.tobytes())
    return p


# --- cloth --------------------------------------------------------------------------------------------------------------
Capsule = tuple[Sequence[float], Sequence[float], float]


class ClothSheet:
    """A light sheet pinned along its first rows: cape, coat tail, flag, curtain, sail or banner.

    `air` (about 2.4 for cotton, 1 for heavy wet cloth, 5 for silk) is air resistance: cloth billows when a body drops and fans out when it turns.
    `crisp` (0 to 1, about .8) keeps folds broad and soft instead of stringy.
    `closed=True` joins the last column to the first: a skirt, sleeve or lantern skin.
    `rest` is (rows, columns, 3). Each step takes where the pinned rows are now, and capsules to stay outside of.
    """

    def __init__(self, rest: np.ndarray, *, pinned_rows: int = 1, stiffness: float = 0.82, damping: float = 0.99, floor: float | None = None, closed: bool = False, crisp: float = 0.0,
                 air: float = 0.0):
        self.rest = np.asarray(rest, float)
        if self.rest.ndim != 3 or self.rest.shape[0] <= pinned_rows or self.rest.shape[1] < 2:
            raise ValueError("ClothSheet: rest must be (rows, columns, 3) with free rows below the pinned ones")
        self.x, self._prev = self.rest.copy(), self.rest.copy()
        self.pinned, self.stiffness, self.damping, self.floor, self._dt = pinned_rows, stiffness, damping, floor, None
        self._down = np.linalg.norm(self.rest[1:] - self.rest[:-1], axis=2)
        self._across = np.linalg.norm(self.rest[:, 1:] - self.rest[:, :-1], axis=2)
        self.closed, self._seam = closed, np.linalg.norm(self.rest[:, :1] - self.rest[:, -1:], axis=2)
        self.air = air
        self.crisp, self._wide = crisp, [np.linalg.norm(np.roll(self.rest, -k, 1) - self.rest, axis=2) for k in (2, 4)]
        self._bend = np.linalg.norm(self.rest[2:] - self.rest[:-2], axis=2)

    @staticmethod
    def _pull(a: np.ndarray, b: np.ndarray, want: np.ndarray) -> None:
        w = b - a
        n = np.linalg.norm(w, axis=2)
        c = w * ((n - want) / np.maximum(n, 1e-6) * 0.5)[..., None]
        a += c
        b -= c

    def step(self, dt: float, pins: np.ndarray, *, wind: Sequence[float] = (0.0, 0.0, 0.0), gravity: float = 9.8,
             capsules: Sequence[Capsule] = (), surface: tuple[np.ndarray, np.ndarray, float] | None = None, ceiling: tuple[Sequence[float], Sequence[float]] | None = None, passes: int = 14) -> np.ndarray:
        """Advance `dt` scene seconds (keep it under about 1/150). `surface` is (points, outward normals, gap) of a real body to stay outside of. `ceiling` is (point, up): the sheet stays below it."""
        if dt <= 0:
            return self.x
        ratio = 1.0 if self._dt is None else dt / self._dt      # keeps momentum right when the clock changes speed
        push = np.asarray(wind, float) + np.array([0.0, 0.0, -gravity])
        new = self.x + (self.x - self._prev) * ratio * self.damping + push * dt * dt
        if self.air:
            speed = (self.x - self._prev) * ratio / dt - 1.5 * np.asarray(wind, float)
            n = np.cross(np.gradient(self.x, axis=0), np.gradient(self.x, axis=1))
            n /= np.maximum(1e-9, np.linalg.norm(n, axis=2, keepdims=True))
            through = (speed * n).sum(2, keepdims=True)
            new = new - through * (1 - 1 / (1 + self.air * np.abs(through) * dt)) * n * dt
        self._prev, self._dt, x = self.x, dt, new
        who = None
        for turn in range(passes):
            x[: self.pinned] = pins
            if surface is not None and turn % 3 == 0:
                p, q, gap = surface
                flat = x.reshape(-1, 3)
                if turn % 6 == 0:                                   # the nearest skin barely changes within one step
                    who = ((flat**2).sum(1)[:, None] - 2 * flat @ p.T + (p**2).sum(1)[None]).argmin(1)
                deep = ((flat - p[who]) * q[who]).sum(1)
                close = np.linalg.norm(flat - p[who], axis=1) < .14
                x = (flat + (np.clip(gap - deep, 0, .03) * close)[:, None] * q[who]).reshape(x.shape)
            for e in (0, 1):
                self._pull(x[e:-1:2], x[e + 1::2], self._down[e::2])
                self._pull(x[:, e:-1:2], x[:, e + 1::2], self._across[:, e::2])
            if self.closed:
                self._pull(x[:, -1:], x[:, :1], self._seam)
            if len(self._bend):
                w = x[2:] - x[:-2]
                n = np.linalg.norm(w, axis=2)
                c = w * (np.minimum(0.0, n - self._bend * self.stiffness) / np.maximum(n, 1e-6) * 0.25)[..., None]
                x[:-2] += c
                x[2:] -= c
            if self.crisp:
                for k, want in zip((2, 4), self._wide):
                    m = x.shape[1] if self.closed else x.shape[1] - k
                    w = np.roll(x, -k, 1) - x
                    n = np.linalg.norm(w, axis=2)
                    c = w * (np.minimum(0.0, n - want * self.crisp) / np.maximum(n, 1e-6) * 0.25)[..., None]
                    c[:, m:] = 0
                    x = x + c - np.roll(c, k, 1)
            for a, b, r in capsules:
                a, d = np.asarray(a, float), np.asarray(b, float) - np.asarray(a, float)
                near = a + np.clip(((x - a) @ d) / max(1e-12, float(d @ d)), 0.0, 1.0)[..., None] * d
                off = x - near
                n = np.linalg.norm(off, axis=-1, keepdims=True)
                x = np.where(n < r, near + off / np.maximum(n, 1e-6) * r, x)
            if ceiling is not None:
                o, up = np.asarray(ceiling[0], float), np.asarray(ceiling[1], float)
                x = x - np.maximum(0.0, (x - o) @ up)[..., None] * up
            if self.floor is not None:
                x[..., 2] = np.maximum(x[..., 2], self.floor)
        x[: self.pinned] = pins
        self.x = x
        return x

    def faces(self) -> list[list[int]]:
        r, c = self.rest.shape[:2]
        return [[i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j] for i in range(r - 1) for j in range(c - 1)] + (
            [[i * c + c - 1, i * c, (i + 1) * c, (i + 1) * c + c - 1] for i in range(r - 1)] if self.closed else [])


# --- rigged bodies ------------------------------------------------------------------------------------------------------
def rotation(axis: Sequence[float], degrees: float) -> np.ndarray:
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t, k = math.radians(degrees), np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k


def aim(old: np.ndarray, new: np.ndarray) -> np.ndarray:
    """The smallest rotation that turns one direction into another, opposite directions included."""
    a, b = np.asarray(old, float) / np.linalg.norm(old), np.asarray(new, float) / np.linalg.norm(new)
    c, d = np.cross(a, b), float(a @ b)
    s = float(np.linalg.norm(c))
    if s < 1e-8:
        return np.eye(3) if d > 0 else rotation(np.cross(a, [1.0, 0, 0] if abs(a[0]) < 0.9 else [0, 1.0, 0]), 180.0)
    return rotation(c, math.degrees(math.atan2(s, d)))


def two_bone_reach(root: np.ndarray, target: np.ndarray, upper: float, lower: float, bend_toward: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    """Middle joint and end point of an arm, leg, wing or crane. Stops just short of straight when the target is too far."""
    d = np.asarray(target, float) - root
    dist = max(1e-9, float(np.linalg.norm(d)))
    u, reach = d / dist, min(max(dist, abs(upper - lower) * 1.005), (upper + lower) * 0.995)
    along = (upper ** 2 - lower ** 2 + reach ** 2) / (2 * reach)
    side = np.asarray(bend_toward, float) - (np.asarray(bend_toward, float) @ u) * u
    if np.linalg.norm(side) < 1e-6:
        side = np.cross(u, [1.0, 0, 0] if abs(u[0]) < 0.9 else [0, 1.0, 0])
    side = side / np.linalg.norm(side)
    return root + u * along + side * math.sqrt(max(0.0, upper ** 2 - along ** 2)), root + u * reach


class SkinnedRig:
    """Any mesh with bones: person, animal, robot, plant, tentacle.

    heads / tails: bone name -> rest position. parents: bone name -> parent or None. weights: (vertices, bones), in `order`.
    """

    def __init__(self, vertices: np.ndarray, heads: dict[str, Any], tails: dict[str, Any], parents: dict[str, str | None], weights: dict[str, Any]):
        self.v = np.asarray(vertices, float)
        self.heads = {b: np.asarray(p, float) for b, p in heads.items()}
        self.tails = {b: np.asarray(p, float) for b, p in tails.items()}
        self.parents = {b: (parents.get(b) if parents.get(b) in heads else None) for b in heads}
        self.order: list[str] = []
        while len(self.order) < len(heads):
            ready = [b for b in heads if b not in self.order and (self.parents[b] is None or self.parents[b] in self.order)]
            if not ready:
                raise ValueError("SkinnedRig: the bone parents form a loop")
            self.order += ready
        w = np.zeros((len(self.v), len(self.order)))
        for k, b in enumerate(self.order):
            for i, x in weights.get(b, ()):
                w[int(i), k] = x
        w[w.sum(1) < 1e-6, 0] = 1.0         # loose vertices follow the first root bone
        self.w = w / w.sum(1, keepdims=True)

    def solve(self, turns: dict[str, np.ndarray] | None = None, *, root_at: dict[str, Sequence[float]] | None = None,
              reach: Sequence[tuple[str, str, str, Sequence[float], Sequence[float]]] = ()) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
        """World rotation and position per bone. `turns` are relative to the parent.

        `reach` = (upper bone, lower bone, end bone, target, bend toward) puts the end bone on the target.
        """
        turns, root_at, rot, pos = turns or {}, root_at or {}, {}, {}
        ik = {r[0]: r for r in reach}
        fixed: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for b in self.order:
            p = self.parents[b]
            base = rot[p] if p else np.eye(3)
            pos[b] = np.asarray(root_at.get(b, self.heads[b]), float) if p is None else pos[p] + base @ (self.heads[b] - self.heads[p])
            if b in fixed:
                rot[b], pos[b] = fixed[b]
                continue
            rot[b] = base @ turns.get(b, np.eye(3))
            if b in ik:
                _, low, end, target, bend = ik[b]
                l1, l2 = (float(np.linalg.norm(self.heads[y] - self.heads[x])) for x, y in ((b, low), (low, end)))
                mid, tip = two_bone_reach(pos[b], np.asarray(target, float), l1, l2, bend)
                rot[b] = aim(rot[b] @ (self.heads[low] - self.heads[b]), mid - pos[b]) @ rot[b]
                fixed[low] = (aim(rot[b] @ (self.heads[end] - self.heads[low]), tip - mid) @ rot[b], mid)
        return rot, pos

    def skin(self, rot: dict[str, np.ndarray], pos: dict[str, np.ndarray], index: np.ndarray | None = None) -> np.ndarray:
        idx = np.arange(len(self.v)) if index is None else np.asarray(index)
        out, v = np.zeros((len(idx), 3)), self.v[idx]
        for k, b in enumerate(self.order):
            w = self.w[idx, k]
            m = w > 1e-5
            if m.any():
                out[m] += w[m, None] * ((v[m] - self.heads[b]) @ rot[b].T + pos[b])
        return out


def bake(num_frames: int, pose_at: Callable[[int], np.ndarray]) -> np.ndarray:
    """Collect one vertex array per film frame, ready for `write_pc2()`."""
    return np.stack([np.asarray(pose_at(f), float) for f in range(1, num_frames + 1)])
