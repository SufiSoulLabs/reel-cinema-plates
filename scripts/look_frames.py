"""Paint clay frames into finished look frames on a Colab GPU with Qwen-Image-Edit (Apache-2.0) through WanGP. No token needed.

Input: a JSON list from `hero_director.look_frame_brief()`, each item with "name", "refs" (layout first, then subject sheets), "prompt"
and an optional "seed". Paths are relative to that JSON. About 4 minutes a still at 768x1344 on a T4.

    python scripts/look_frames.py briefs.json --out-dir looks [--wangp-dir /content/cache/wangp] [--takes 4]

`--takes 4` paints every brief four times with different seeds. If a brief also has "mask" (her true outline, see `limb_check.py`), the paintings are
ranked by it and `best.json` names the best one, or null when all were broken. Paint several and let the program reject: every free painter adds a limb sometimes.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FAST_LORA = "https://huggingface.co/DeepBeepMeep/Qwen_image/resolve/main/loras_accelerators/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors"


# klein is the default: on the same layout and words it made a real woman, hand and street in one minute where qwen made a doll in six and
# invented bullets. Its text encoder holds 512 tokens. Both weights are Apache-2.0.
KLEIN_WORDS = 360
PAINTERS = {
    "klein": {"model_type": "flux2_klein_4b", "num_inference_steps": 4, "embedded_guidance_scale": 1, "activated_loras": [], "loras_multipliers": "", "settings_version": 2.8},
    "qwen": {"model_type": "qwen_image_edit_plus2_20B", "num_inference_steps": 4, "guidance_scale": 1, "activated_loras": [FAST_LORA], "loras_multipliers": "1", "settings_version": 2.55},
}


def build_look_job(brief: dict[str, Any], base: Path, *, size: str = "768x1344") -> dict[str, Any]:
    """WanGP settings for one still. The first reference is the layout to repaint; the rest show subjects. Leave `refs` out to cast a new face from words alone."""
    refs = [str(p if Path(p).is_absolute() else base / p) for p in brief.get("refs", [])]
    missing = [r for r in refs if not Path(r).is_file()]
    if missing or ("refs" in brief and not refs):
        raise FileNotFoundError(f"{brief.get('name')}: missing reference image(s) {missing or '(none given)'}")
    painter = brief.get("painter", "klein")
    if painter not in PAINTERS:
        raise ValueError(f"{brief.get('name')}: painter {painter!r} is not one of {sorted(PAINTERS)}")
    words = len(brief["prompt"].split())
    if painter == "klein" and words > KLEIN_WORDS:
        raise ValueError(f"{brief.get('name')}: {words} words. This painter stops reading at about {KLEIN_WORDS}, so the end is silently ignored. Shorten it and put the light first.")
    return {**PAINTERS[painter], "image_mode": 1, "resolution": size, "prompt_enhancer": "",
            "seed": int(brief.get("seed", 7)), "prompt": brief["prompt"], **({"video_prompt_type": "KI", "image_refs": refs} if refs else {"video_prompt_type": ""})}


def takes(briefs: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    """Each brief `count` times, with seeds 21, 3, 7, 11... after its own, named `<name>_s<seed>`."""
    if count <= 1:
        return briefs
    out = []
    for b in briefs:
        own = int(b.get("seed", 7))
        seeds = [own] + [s for s in (21, 3, 7, 11, 42, 5, 13, 17, 29, 31, 37, 41) if s != own]
        out += [{**b, "name": f"{b['name']}_s{s}", "seed": s, "of": b["name"]} for s in seeds[:count]]
    return out


def choose(found: dict[str, dict[str, Any]]) -> str | None:
    """The unbroken painting that stands closest to the layout, or None. `found` maps a name to its `limb_check.check` result."""
    from scripts.limb_check import MOVED
    whole = [n for n, r in found.items() if not r["rows"] and not r["columns"] and r["moved"] <= MOVED]
    return min(whole, key=lambda n: found[n]["moved"]) if whole else None


def rank(briefs: list[dict[str, Any]], base: Path, out_dir: Path) -> dict[str, str | None]:
    """Check every painting that has a true outline to be compared with, and write `best.json`."""
    if not any(b.get("mask") for b in briefs):
        return {}
    try:
        import rembg  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rembg", "onnxruntime"], check=True)
    from PIL import Image
    from rembg import new_session
    from scripts.layout_fit import crop_to
    from scripts.limb_check import check, outline
    session, groups = new_session("u2net_human_seg"), {}
    for b in (b for b in briefs if b.get("mask")):
        made = sorted(p for p in (out_dir / b["name"]).rglob("*") if p.suffix in (".png", ".jpg", ".jpeg", ".webp"))
        if made:
            truth = Image.open(b["mask"] if Path(b["mask"]).is_absolute() else base / b["mask"]).convert("L")
            try:
                found = check(truth, crop_to(outline(Image.open(made[-1]), session), *truth.size).convert("L"))
            except ValueError as e:
                print("CHECK", b["name"], e, flush=True)
                found = {"rows": [], "columns": [], "moved": 9.0}
            print("CHECK", b["name"], found, flush=True)
            groups.setdefault(b.get("of", b["name"]), {})[b["name"]] = found
    best = {k: choose(v) for k, v in groups.items()}
    (out_dir / "best.json").write_text(json.dumps(best, indent=1), encoding="utf-8")
    return best


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("briefs", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("looks"))
    ap.add_argument("--wangp-dir", type=Path, default=Path("/content/cache/wangp"))
    ap.add_argument("--size", default="768x1344")
    ap.add_argument("--takes", type=int, default=1, help="paint each brief this many times with different seeds")
    a = ap.parse_args(argv)
    briefs = takes(json.loads(a.briefs.read_text(encoding="utf-8")), a.takes)
    jobs = [(b["name"], build_look_job(b, a.briefs.resolve().parent, size=a.size)) for b in briefs]     # fail before the GPU is set up
    import scripts.cinema_worker as cw

    py, failed = cw.ensure_wangp_env(a.wangp_dir), []
    for name, job in jobs:
        out = a.out_dir.resolve() / name
        out.mkdir(parents=True, exist_ok=True)
        settings = out / "job.json"
        settings.write_text(json.dumps(job), encoding="utf-8")
        subprocess.run(cw.build_wangp_ltx25_cmd(python_exe=py, wangp_dir=a.wangp_dir, settings_json=settings, out_dir=out), cwd=str(a.wangp_dir))
        made = [p.name for p in out.rglob("*") if p.suffix in (".png", ".jpg", ".jpeg", ".webp")]
        print("DONE" if made else "FAILED", name, made, flush=True)
        failed += [] if made else [name]
    print("BEST", rank(briefs, a.briefs.resolve().parent, a.out_dir.resolve()), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
