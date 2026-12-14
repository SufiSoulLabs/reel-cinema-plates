#!/usr/bin/env python3
"""CC0-1.0 Poly Haven Photogrammetry 3D Prop Cache ($0.00 CPU, zero attribution required).

Provides live search across Poly Haven's 500+ public-domain 3D photogrammetry models and
caches self-contained 1k/2k GLTF bundles (.gltf + .bin + PBR textures) locally for headless Blender.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

USER_AGENT = "reel-cinema-plates/3.4"
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "reel-cinema-plates" / "polyhaven"

# Curated editorial/museum CC0-1.0 catalog (strictly architectural/tactile: no hands, no cute props)
EDITORIAL_CC0_PROPS: dict[str, str] = {
    "Camera_01": "Vintage 35mm SLR film camera with metallic lens barrel",
    "Lantern_01": "Weathered antique brass and glass lantern",
    "alarm_clock_01": "Classic twin-bell mechanical alarm clock",
    "book_encyclopedia_set_01": "Antique leather-bound encyclopedia set",
    "brass_candleholders": "Turned antique brass candlesticks",
    "brass_goblets": "Engraved antique brass goblets",
    "brass_vase_01": "Sculpted hammered brass vessel",
    "brass_blowtorch": "Industrial vintage brass workshop torch",
    "SchoolDesk_01": "Weathered dark timber and iron desk",
    "binder_notebook": "Archival ledger notebook",
}


def _fetch_json(url: str, timeout: int = 20) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _download_file(url: str, dst: Path, timeout: int = 30) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and dst.stat().st_size > 0:
        return dst
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        tmp.write_bytes(r.read())
    tmp.replace(dst)
    return dst


def search_cc0_models(query: str, *, limit: int = 8, cache_dir: Path = DEFAULT_CACHE_DIR) -> list[dict[str, Any]]:
    """Search Poly Haven's CC0-1.0 3D models catalog by keyword (caches catalog JSON locally)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cat_path = cache_dir / "_models_catalog.json"
    if cat_path.is_file():
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    else:
        catalog = _fetch_json("https://api.polyhaven.com/assets?t=models")
        cat_path.write_text(json.dumps(catalog), encoding="utf-8")

    terms = [t.lower() for t in str(query).strip().split() if t.strip()]
    hits: list[tuple[int, str, dict[str, Any]]] = []
    for asset_id, meta in catalog.items():
        hay = " ".join([
            asset_id,
            str(meta.get("name", "")),
            " ".join(meta.get("tags") or []),
            " ".join(meta.get("categories") or []),
        ]).lower()
        score = sum(2 if t in asset_id.lower() else (1 if t in hay else 0) for t in terms)
        if not terms or score > 0:
            hits.append((score, asset_id, meta))
    hits.sort(key=lambda x: (-x[0], -int(x[2].get("download_count", 0)), x[1]))
    return [
        {
            "id": aid,
            "name": str(m.get("name", aid)),
            "tags": list(m.get("tags") or [])[:8],
            "downloads": int(m.get("download_count", 0)),
            "spdx": "CC0-1.0",
        }
        for _, aid, m in hits[: max(1, int(limit))]
    ]


def ensure_cc0_gltf(
    asset_id: str,
    *,
    resolution: str = "1k",
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> Path:
    """Download and cache a Poly Haven CC0-1.0 GLTF asset (+ .bin & PBR textures) and return the .gltf path."""
    aid = str(asset_id).strip()
    if not aid or not all(c.isalnum() or c in "_-" for c in aid):
        raise ValueError(f"Invalid Poly Haven asset_id: {asset_id!r}")
    asset_dir = cache_dir / f"{aid}_{resolution}"
    marker = asset_dir / ".complete"
    if marker.is_file():
        gltfs = sorted(asset_dir.glob("*.gltf"))
        if gltfs:
            return gltfs[0]

    files = _fetch_json(f"https://api.polyhaven.com/files/{aid}")
    gltf_map = files.get("gltf") or {}
    gltf_res = next((gltf_map[r] for r in (resolution, "1k", "2k", "4k") if isinstance(gltf_map.get(r), dict) and "gltf" in gltf_map[r]), None)
    if not gltf_res:
        raise RuntimeError(f"Poly Haven asset {aid!r} has no GLTF entry (available={sorted(gltf_map.keys())})")
    entry = gltf_res["gltf"]
    main_url = str(entry["url"])
    main_name = main_url.rsplit("/", 1)[-1]
    main_path = _download_file(main_url, asset_dir / main_name)

    for rel_path, inc_meta in (entry.get("include") or {}).items():
        rel_clean = Path(rel_path)
        if rel_clean.is_absolute() or ".." in rel_clean.parts:
            continue
        _download_file(str(inc_meta["url"]), asset_dir / rel_clean)

    marker.write_text("ok\n", encoding="utf-8")
    return main_path
