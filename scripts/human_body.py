"""Load the CC0 MakeHuman body as a `SkinnedRig` ($0.00 CPU). Any mix of ages, builds and sexes, posed like any other rig.

The files come from https://github.com/makehumancommunity/mpfb2 (assets are CC0-1.0). Clone it and pass `<clone>/src/mpfb/data`.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np

from scripts.shot_kit import SkinnedRig

SKIN = ("body", "helper-l-eye", "helper-r-eye")     # the raw file also holds guide cubes that ruin a render


def hero_shape(sex: str = "female", *, features: float = 1.0) -> dict[str, float]:
    """Default casting: a fit adult with clear, expressive, camera-friendly features. The painted face follows this one,
    so a bland or in-between model gives a bland face whatever the prompt says. `features=0` gives the plain average adult."""
    if sex not in ("female", "male"):
        raise ValueError("sex must be 'female' or 'male'; for anyone else pass your own shape to load_human")
    shape = {f"macrodetails/universal-{sex}-young-averagemuscle-averageweight": 1.0}
    shape |= {f"macrodetails/{e}-{sex}-young": 1 / 3 for e in ("african", "asian", "caucasian")}
    shape[f"macrodetails/proportions/{sex}-young-averagemuscle-averageweight-idealproportions"] = 0.8 * features
    shape[f"macrodetails/height/{sex}-young-averagemuscle-averageweight-maxheight"] = 0.12 * features
    face = {"head/head-oval": 0.4, "eyes/{side}-eye-scale-incr": 0.35, "cheek/{side}-cheek-bones-incr": 0.35, "mouth/mouth-angles-up": 0.25}
    face |= {
        "female": {"chin/chin-width-decr": 0.4, "chin/chin-jaw-drop-decr": 0.2, "eyes/{side}-eye-corner2-up": 0.3, "nose/nose-scale-horiz-decr": 0.35,
                   "nose/nose-point-width-decr": 0.3, "mouth/mouth-upperlip-volume-incr": 0.4, "mouth/mouth-lowerlip-volume-incr": 0.4,
                   "neck/neck-scale-horiz-decr": 0.35, "neck/neck-scale-depth-decr": 0.25},
        "male": {"chin/chin-bones-incr": 0.35, "chin/chin-prominent-incr": 0.2, "nose/nose-scale-horiz-decr": 0.15},
    }[sex]
    for name, amount in face.items():
        for side in ("l", "r") if "{side}" in name else ("",):
            shape[name.replace("{side}", side)] = amount * features
    return shape


def _to_scene(p: np.ndarray) -> np.ndarray:
    """MakeHuman's Y-up decimetres to Blender's Z-up metres, facing -Y."""
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1) * 0.1


def load_human(data_dir: Path | str, shape: dict[str, float] | None = None) -> tuple[SkinnedRig, dict[str, list[list[int]]]]:
    """Return the rig and its face groups. `shape` (default: `hero_shape()`) maps target files under targets/ to amounts, for example
    {"macrodetails/universal-female-old-averagemuscle-averageweight": 1.0, "macrodetails/african-female-old": 1.0}.

    Groups: "skin" (body and eyes), "body", "helper-l-eye", plus "helper-tights", "helper-skirt" and "helper-hair", ready-made shells to turn into fitted clothes and hair.
    """
    d = Path(data_dir)
    shape = hero_shape() if shape is None else shape
    verts, groups, g = [], {}, ""
    for line in (d / "3dobjs/base.obj").read_text().splitlines():
        if line.startswith("v "):
            verts.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("g "):
            g = line[2:].strip()
        elif line.startswith("f "):
            groups.setdefault(g, []).append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])
    v = np.array(verts)
    for name, amount in shape.items():
        f = d / "targets" / f"{name}.target.gz"
        if not f.is_file():
            raise FileNotFoundError(f"No body shape {name!r} in {d / 'targets'}")
        with gzip.open(f, "rt") as fh:
            for line in fh:
                p = line.split()
                if len(p) == 4 and p[0].isdigit():
                    v[int(p[0])] += amount * np.array([float(x) for x in p[1:]])
    v = _to_scene(v)
    skin = [f for k in SKIN for f in groups[k]]
    v[:, 2] -= min(v[i][2] for f in groups["body"] for i in f)      # stand on the ground
    cubes = {k: v[sorted({i for f in fs for i in f})].mean(0) for k, fs in groups.items() if k.startswith("joint")}
    bones = json.loads((d / "rigs/standard/rig.game_engine.json").read_text())
    weights = json.loads((d / "rigs/standard/weights.game_engine.json").read_text())["weights"]

    def joint(e: dict) -> np.ndarray:
        if e.get("strategy") == "MEAN":
            return v[e["vertex_indices"]].mean(0)
        if e.get("strategy") == "VERTEX":
            return v[e["vertex_index"]]
        return cubes[e["cube_name"]]

    used = {b: r for b, r in bones.items() if b != "Root"}
    rig = SkinnedRig(v, {b: joint(r["head"]) for b, r in used.items()}, {b: joint(r["tail"]) for b, r in used.items()},
                     {b: r.get("parent") for b, r in used.items()}, weights)
    return rig, {"skin": skin, **{k: groups[k] for k in ("body", "helper-l-eye", "helper-r-eye", "helper-tights", "helper-skirt", "helper-hair")}}
