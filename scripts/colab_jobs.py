"""Runs ON the rented GPU: paints and films whatever job lists arrive, one after another. `colab_film.py boot` puts it there.

A job list is /content/fj/<number>_<name>.json, a list of jobs; lower numbers go first. Results land in /content/fj/out/<job name>.<ending>.
  picture: {"name", "prompt", "refs": ["k1.png", ...], "seed", "size": "720x1280"}
  film:    {"kind": "video", "name", "prompt", "clay": "layout.mp4", "hero": "first.png", "end": "last.png", "frames": 145, "seed": 42, "vram": 15, "w": 576, "h": 1024}
"over" in either replaces settings of the finished WanGP job. File names are looked up in /content/fj.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT, DROP, CACHE = Path("/content/repo"), Path("/content/fj"), Path("/content/cache/wangp")
KINDS = (".png", ".jpg", ".jpeg", ".webp", ".mp4")


def build(t: dict, drop: Path) -> dict:
    """The WanGP settings for one job."""
    import scripts.cinema_worker as C
    import scripts.look_frames as L
    at = lambda x: x if str(x).startswith("/") else str(drop / x)
    if t.get("kind") == "video":
        job = C.build_wangp_ltx25_job(prompt=t["prompt"], clay_video=at(t["clay"]), hero_frame=at(t["hero"]), end_frame=at(t["end"]) if t.get("end") else None,
                                      num_frames=t["frames"], width=t.get("w"), height=t.get("h"), seed=t.get("seed", 42), vram_gb=t.get("vram", 15))
    else:
        job = L.build_look_job(t, drop, size=t.get("size", "768x1344"))
    return {**job, **t.get("over", {})}


def main() -> None:
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    import scripts.cinema_worker as C
    python = C.ensure_wangp_env(CACHE)
    print("=== ENV READY, pinned pictures", C.allow_pinned_pictures(CACHE), flush=True)
    seen: set[str] = set()
    while True:
        new = [p for p in sorted(DROP.glob("*.json")) if p.name not in seen]
        if not new:
            time.sleep(3)
            continue
        time.sleep(1)                                   # the upload may still be writing it
        seen.add(new[0].name)
        try:
            jobs = json.loads(new[0].read_text())
        except ValueError:
            print("=== FAILED", new[0].name, "is not a job list", flush=True)
            continue
        for t in jobs:
            start = time.time()
            print("=== START", t["name"], flush=True)
            try:
                room = DROP / "out" / t["name"]
                room.mkdir(parents=True, exist_ok=True)
                (room / "job.json").write_text(json.dumps(build(t, DROP)))
                subprocess.run(C.build_wangp_ltx25_cmd(python_exe=python, wangp_dir=CACHE, settings_json=room / "job.json", out_dir=room, profile=t.get("profile", 4)), cwd=str(CACHE))
                made = max((x for x in room.rglob("*") if x.suffix in KINDS), key=lambda x: x.stat().st_mtime, default=None)
                if made:
                    shutil.copy(made, DROP / "out" / (t["name"] + made.suffix))
                print("=== DONE" if made else "=== FAILED", t["name"], round(time.time() - start), flush=True)
            except Exception:
                traceback.print_exc()
                print("=== FAILED", t["name"], flush=True)


if __name__ == "__main__":
    main()
