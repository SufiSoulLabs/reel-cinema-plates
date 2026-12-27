"""Paint clay frames into finished look frames on a Colab GPU with Qwen-Image-Edit (Apache-2.0) through WanGP. No token needed.

Input: a JSON list from `hero_director.look_frame_brief()`, each item with "name", "refs" (layout first, then subject sheets), "prompt"
and an optional "seed". Paths are relative to that JSON. About 4 minutes a still at 768x1344 on a T4.

    python scripts/look_frames.py briefs.json --out-dir looks [--wangp-dir /content/cache/wangp]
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
    """WanGP settings for one still. The first reference is the layout to repaint; the rest show subjects."""
    refs = [str(p if Path(p).is_absolute() else base / p) for p in brief["refs"]]
    missing = [r for r in refs if not Path(r).is_file()]
    if missing or not refs:
        raise FileNotFoundError(f"{brief.get('name')}: missing reference image(s) {missing or '(none given)'}")
    painter = brief.get("painter", "klein")
    if painter not in PAINTERS:
        raise ValueError(f"{brief.get('name')}: painter {painter!r} is not one of {sorted(PAINTERS)}")
    words = len(brief["prompt"].split())
    if painter == "klein" and words > KLEIN_WORDS:
        raise ValueError(f"{brief.get('name')}: {words} words. This painter stops reading at about {KLEIN_WORDS}, so the end is silently ignored. Shorten it and put the light first.")
    return {**PAINTERS[painter], "image_mode": 1, "resolution": size, "video_prompt_type": "KI", "prompt_enhancer": "",
            "seed": int(brief.get("seed", 7)), "image_refs": refs, "prompt": brief["prompt"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("briefs", type=Path)
    ap.add_argument("--out-dir", type=Path, default=Path("looks"))
    ap.add_argument("--wangp-dir", type=Path, default=Path("/content/cache/wangp"))
    ap.add_argument("--size", default="768x1344")
    a = ap.parse_args(argv)
    briefs = json.loads(a.briefs.read_text(encoding="utf-8"))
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
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
