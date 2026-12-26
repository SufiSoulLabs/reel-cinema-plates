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


def _to_scene(p: np.ndarray) -> np.ndarray:
    """MakeHuman's Y-up decimetres to Blender's Z-up metres, facing -Y."""
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1) * 0.1


def load_human(data_dir: Path | str, shape: dict[str, float]) -> tuple[SkinnedRig, dict[str, list[list[int]]]]:
    """Return the rig and its face groups. `shape` maps target files under targets/ to amounts, for example
    {"macrodetails/universal-female-old-averagemuscle-averageweight": 1.0, "macrodetails/african-female-old": 1.0}.

    Groups: "skin", plus "helper-tights", "helper-skirt" and "helper-hair", ready-made shells to turn into fitted clothes and hair.
    """
    d = Path(data_dir)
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
    return rig, {"skin": skin, **{k: groups[k] for k in ("helper-tights", "helper-skirt", "helper-hair")}}
