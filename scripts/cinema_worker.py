#!/usr/bin/env python3
"""Standalone Modal H100 Broadcast Cinema Plate Studio (1080x1920 @ 30fps CFR BT.709).

Supports 3 SPDX-clean (Apache-2.0 / MIT / BSD-3-Clause) shot engines in ONE warm H100 boot:
  1. `vace_depth`: Blender 3D depth rig + Dual Hero Refs -> Wan2.1-VACE-14B + LightX2V 6-step (~$0.05/shot batched)
  2. `vace_matchcut`: First+Last frame locked seamless match-cut swoop -> Wan2.1-VACE-14B + LightX2V 6-step (~$0.07/shot)
  3. `i2v`: Hero Keyframe -> Wan2.2-TI2V-5B 20-step native 704x1280 @ 24fps (~$0.07/shot batched)

All shots finish inside the container via MIT RIFE v4.26 arbitrary-timestep 30fps + BSD RealESRGAN_x2plus 1080x1920.
SHA-256 cached locally in `<out_dir>/cinema_manifest.json` ($0.00 on cache HIT).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import time
from pathlib import Path
from typing import Any

import modal

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.blender_rigs import ALLOWED_RIGS, render_blender_rig_depth

APP_NAME = "reel-cinema-plates-worker"
VOLUME_NAME = "blender-vace-model-cache"
CACHE_MOUNT = "/cache/vace"
VACE_MODEL_ID = "Wan-AI/Wan2.1-VACE-14B-diffusers"
WAN22_MODEL_ID = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
LIGHTX2V_REPO = "Kijai/WanVideo_comfy"
LIGHTX2V_FILE = "Lightx2v/lightx2v_T2V_14B_cfg_step_distill_v2_lora_rank64_bf16.safetensors"
RIFE_ZIP_URL = "https://huggingface.co/hzwer/RIFE/resolve/main/RIFEv4.26_0921.zip"
ESRGAN_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth"

ALLOWED_MODES = frozenset({"vace_depth", "vace_matchcut", "i2v"})
DEFAULT_STYLE_SUFFIX = (
    " Shot on Kodak Vision3 500T 35mm cinema film, warm amber tungsten highlights contrasting deep "
    "Prussian-slate shadows, rich readable shadow detail with zero crushed blacks, natural 35mm grain, "
    "subtle optical halation, authentic live-action documentary cinematography."
)
DEFAULT_NEG = (
    "static frozen image, blurry, warped text, melting objects, distorted hands, extra fingers, "
    "oversaturated, neon plastic CGI, 3d render, cartoon, anime, flickering, low quality, watermark"
)

app = modal.App(APP_NAME)
model_cache = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)
cinema_gpu_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
    .env({
        "DEBIAN_FRONTEND": "noninteractive",
        "HF_HOME": f"{CACHE_MOUNT}/hf",
        "HF_HUB_DISABLE_XET": "1",
        "HF_HUB_ENABLE_HF_TRANSFER": "1",
        "PYTHONUNBUFFERED": "1",
    })
    .apt_install("ffmpeg", "git")
    .pip_install("torch==2.6.0", "torchvision==0.21.0", index_url="https://download.pytorch.org/whl/cu124")
    .pip_install(
        "diffusers>=0.34.0", "transformers>=4.49.0", "accelerate>=1.3.0",
        "sentencepiece>=0.2.0", "ftfy>=6.2.0", "imageio>=2.36.0", "imageio-ffmpeg>=0.5.1",
        "Pillow>=10.4.0", "numpy>=2.0.0,<3", "hf_transfer>=0.1.9",
    )
    .pip_install("peft>=0.14.0")
    .pip_install("spandrel>=0.4.0")
)


def validate_shots(shots: list[dict[str, Any]]) -> list[str]:
    """Validate shots.json manifest offline ($0.00) before touching any GPU."""
    errors: list[str] = []
    seen: set[str] = set()
    for i, s in enumerate(shots):
        if not isinstance(s, dict):
            errors.append(f"shots[{i}]: must be an object")
            continue
        key = str(s.get("key") or "").strip()
        mode = str(s.get("mode") or "i2v").strip()
        if not key or not all(c.isalnum() or c == "_" for c in key):
            errors.append(f"shots[{i}]: invalid alphanumeric/underscore key {key!r}")
        elif key in seen:
            errors.append(f"shots[{i}]: duplicate key {key!r}")
        seen.add(key)
        if mode not in ALLOWED_MODES:
            errors.append(f"shots[{i}] ({key}): invalid mode {mode!r}; allowed={sorted(ALLOWED_MODES)}")
        if not str(s.get("prompt") or "").strip():
            errors.append(f"shots[{i}] ({key}): non-empty prompt required")
        rig = s.get("rig")
        if rig and rig not in ALLOWED_RIGS:
            errors.append(f"shots[{i}] ({key}): unknown rig {rig!r}; allowed={sorted(ALLOWED_RIGS)}")
        if mode == "vace_depth" and not (rig or s.get("depth_mp4")):
            errors.append(f"shots[{i}] ({key}): mode='vace_depth' requires 'rig' or 'depth_mp4'")
        if mode == "vace_matchcut" and not (s.get("frame_start") and s.get("frame_end")):
            errors.append(f"shots[{i}] ({key}): mode='vace_matchcut' requires 'frame_start' and 'frame_end'")
        if mode == "i2v" and not s.get("hero_image"):
            errors.append(f"shots[{i}] ({key}): mode='i2v' requires 'hero_image'")
    return errors


def shot_sha256(shot: dict[str, Any], asset_hashes: list[str]) -> str:
    payload = {
        "key": shot["key"],
        "mode": shot.get("mode", "i2v"),
        "prompt": str(shot["prompt"]).strip(),
        "style_suffix": shot.get("style_suffix", DEFAULT_STYLE_SUFFIX),
        "rig": shot.get("rig"),
        "native_720p": bool(shot.get("native_720p", False)),
        "frames": int(shot.get("frames", 33 if shot.get("mode") == "vace_matchcut" else (65 if shot.get("mode") == "vace_depth" else 97))),
        "out_frames": shot.get("out_frames"),
        "seed": int(shot.get("seed", 42)),
        "asset_hashes": asset_hashes,
        "pipeline_ver": "rcp-v1-rife426-esrgan2x",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def build_prompt(prompt: str, style_suffix: str | None = DEFAULT_STYLE_SUFFIX) -> str:
    clean = str(prompt).strip().rstrip(".")
    return f"{clean}.{style_suffix}" if style_suffix else f"{clean}."


@app.function(
    image=cinema_gpu_image,
    gpu="H100",
    timeout=900,
    retries=0,
    scaledown_window=2,
    volumes={CACHE_MOUNT: model_cache},
)
def render_batch_h100(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    """Run all VACE (depth + matchcut) and Wan2.2-TI2V jobs + RIFE 30fps + RealESRGAN 1080p in 1 GPU boot."""
    import gc, subprocess, tempfile, types, urllib.request, zipfile
    import imageio.v3 as iio
    import numpy as np
    import spandrel, torch
    import torch.nn.functional as F
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanVACEPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from huggingface_hub import hf_hub_download
    from PIL import Image, ImageOps

    t0 = time.perf_counter()
    model_cache.reload()
    before_count = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0

    raw_clips: dict[str, tuple[list[np.ndarray], float, int | None, bool]] = {}
    vace_jobs = [j for j in jobs if j["mode"] in ("vace_depth", "vace_matchcut")]
    i2v_jobs = [j for j in jobs if j["mode"] == "i2v"]

    def _to_u8(frames_seq) -> list[np.ndarray]:
        return [
            f if isinstance(f, np.ndarray) and f.dtype == np.uint8
            else np.clip(np.asarray(f) * 255.0, 0, 255).astype(np.uint8)
            for f in frames_seq
        ]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        if vace_jobs:
            vae = AutoencoderKLWan.from_pretrained(VACE_MODEL_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanVACEPipeline.from_pretrained(VACE_MODEL_ID, vae=vae, torch_dtype=torch.bfloat16)
            pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=5.0)
            pipe.load_lora_weights(hf_hub_download(repo_id=LIGHTX2V_REPO, filename=LIGHTX2V_FILE), adapter_name="lightx2v")
            pipe.set_adapters(["lightx2v"], adapter_weights=[1.0])
            pipe.to("cuda")

            for j in vace_jobs:
                w, h = (720, 1280) if j.get("native_720p") else (480, 832)
                if j["mode"] == "vace_matchcut":
                    n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                    img_a = ImageOps.fit(Image.open(io.BytesIO(j["frame_start_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    img_b = ImageOps.fit(Image.open(io.BytesIO(j["frame_end_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    gray = Image.new("RGB", (w, h), (128, 128, 128))
                    black_m, white_m = Image.new("L", (w, h), 0), Image.new("L", (w, h), 255)
                    out = pipe(
                        video=[img_a] + [gray] * (n_f - 2) + [img_b],
                        mask=[black_m] + [white_m] * (n_f - 2) + [black_m],
                        prompt=j["prompt"], negative_prompt=DEFAULT_NEG,
                        height=h, width=w, num_frames=n_f, num_inference_steps=6,
                        guidance_scale=1.0, conditioning_scale=1.0,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    ).frames[0]
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, int(j.get("out_frames") or 41), True)
                else:
                    dp = tmp / f"{j['key']}_depth.mp4"
                    dp.write_bytes(j["depth_bytes"])
                    src_f = [Image.fromarray(f).convert("RGB") for f in iio.imiter(str(dp), plugin="FFMPEG")]
                    n_f = ((min(len(src_f), int(j["frames"])) - 1) // 4) * 4 + 1
                    idxs = [int(round(i * (len(src_f) - 1) / max(1, n_f - 1))) for i in range(n_f)]
                    frames = [src_f[i].resize((w, h), Image.Resampling.LANCZOS) for i in idxs]
                    refs = [ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS) for b in (j.get("ref_bytes") or [])]
                    kw: dict[str, Any] = dict(
                        video=frames, mask=None, prompt=j["prompt"], negative_prompt=DEFAULT_NEG,
                        height=h, width=w, num_frames=len(frames), num_inference_steps=6,
                        guidance_scale=1.0, conditioning_scale=1.0,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    )
                    if refs:
                        kw["reference_images"] = refs
                    raw_clips[j["key"]] = (_to_u8(pipe(**kw).frames[0]), 16.0, j.get("out_frames"), False)
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        if i2v_jobs:
            vae = AutoencoderKLWan.from_pretrained(WAN22_MODEL_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanImageToVideoPipeline.from_pretrained(WAN22_MODEL_ID, vae=vae, torch_dtype=torch.bfloat16)
            pipe.to("cuda")
            for j in i2v_jobs:
                w, h, n_f = 704, 1280, ((int(j["frames"]) - 1) // 4) * 4 + 1
                img = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                out = pipe(
                    image=img, prompt=j["prompt"], negative_prompt=DEFAULT_NEG,
                    height=h, width=w, num_frames=n_f, num_inference_steps=20, guidance_scale=5.0,
                    generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                ).frames[0]
                raw_clips[j["key"]] = (_to_u8(out), 24.0, j.get("out_frames"), False)
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # In-container MIT RIFE v4.26 30fps + BSD RealESRGAN_x2plus 1080x1920 supersample
        polish_dir = Path(CACHE_MOUNT) / "polish"
        polish_dir.mkdir(parents=True, exist_ok=True)
        rife_dir, esr_path = polish_dir / "RIFEv4.26_0921", polish_dir / "RealESRGAN_x2plus.pth"
        if not (rife_dir / "flownet.pkl").is_file():
            zp = polish_dir / "rife426.zip"
            urllib.request.urlretrieve(RIFE_ZIP_URL, str(zp))
            with zipfile.ZipFile(zp) as zf:
                zf.extractall(polish_dir)
            zp.unlink(missing_ok=True)
        if not esr_path.is_file():
            urllib.request.urlretrieve(ESRGAN_URL, str(esr_path))

        grid_cache: dict = {}
        def _warp(ten_in, ten_flow):
            k = (str(ten_flow.device), str(ten_flow.size()))
            if k not in grid_cache:
                th = torch.linspace(-1.0, 1.0, ten_flow.shape[3], device=ten_flow.device).view(1, 1, 1, -1).expand(ten_flow.shape[0], -1, ten_flow.shape[2], -1)
                tv = torch.linspace(-1.0, 1.0, ten_flow.shape[2], device=ten_flow.device).view(1, 1, -1, 1).expand(ten_flow.shape[0], -1, -1, ten_flow.shape[3])
                grid_cache[k] = torch.cat([th, tv], 1)
            fl = torch.cat([ten_flow[:, 0:1] / ((ten_in.shape[3] - 1.0) / 2.0), ten_flow[:, 1:2] / ((ten_in.shape[2] - 1.0) / 2.0)], 1)
            return F.grid_sample(ten_in, (grid_cache[k] + fl).permute(0, 2, 3, 1), mode="bilinear", padding_mode="border", align_corners=True)

        mpkg, mwl = types.ModuleType("model"), types.ModuleType("model.warplayer")
        mwl.warp = _warp
        sys.modules["model"], sys.modules["model.warplayer"] = mpkg, mwl
        if str(rife_dir) not in sys.path:
            sys.path.insert(0, str(rife_dir))
        import IFNet_HDv3

        flownet = IFNet_HDv3.IFNet().cuda().eval()
        sd = torch.load(str(rife_dir / "flownet.pkl"), map_location="cuda")
        flownet.load_state_dict({k.replace("module.", ""): v for k, v in sd.items()}, strict=False)
        esr = spandrel.ModelLoader(device="cuda").load_from_file(str(esr_path)).model.cuda().half().eval()

        clips_out: dict[str, bytes] = {}
        with torch.no_grad():
            for key, (frs, sfps, custom_out_f, ease_s) in raw_clips.items():
                n_src, h0, w0 = len(frs), frs[0].shape[0], frs[0].shape[1]
                n_out = int(custom_out_f) if custom_out_f else (int(round(((n_src - 1) / sfps) * 30.0)) + 1)
                ph, pw = ((h0 - 1) // 64 + 1) * 64, ((w0 - 1) // 64 + 1) * 64
                t_src = [F.pad(torch.from_numpy(f).cuda().permute(2, 0, 1).unsqueeze(0).float().div_(255.0), (0, pw - w0, 0, ph - h0), mode="replicate") for f in frs]
                out_mp4 = tmp / f"{key}.mp4"
                proc = subprocess.Popen(
                    ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
                     "-s", "1080x1920", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                     "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                     "-movflags", "+faststart", str(out_mp4)],
                    stdin=subprocess.PIPE,
                )
                assert proc.stdin is not None
                for k_i in range(n_out):
                    if ease_s:
                        u = k_i / max(1, n_out - 1)
                        pos = (u * u * (3.0 - 2.0 * u)) * (n_src - 1)
                    else:
                        pos = (k_i / 30.0) * sfps
                    i0, i1 = min(n_src - 1, int(pos)), min(n_src - 1, int(pos) + 1)
                    frac = pos - i0
                    tf = t_src[i0] if (i0 == i1 or frac < 1e-3) else (t_src[i1] if frac > 0.999 else flownet(torch.cat([t_src[i0], t_src[i1]], 1), frac, [16.0, 8.0, 4.0, 2.0, 1.0])[2][-1])
                    sr = esr(tf[:, :, :h0, :w0].clamp_(0.0, 1.0).half()).float().clamp_(0.0, 1.0)
                    sc = max(1920 / sr.shape[2], 1080 / sr.shape[3])
                    nh, nw = int(round(sr.shape[2] * sc)), int(round(sr.shape[3] * sc))
                    rs = F.interpolate(sr, size=(nh, nw), mode="bicubic", align_corners=False, antialias=True)
                    y0, x0 = (nh - 1920) // 2, (nw - 1080) // 2
                    proc.stdin.write((rs[0, :, y0 : y0 + 1920, x0 : x0 + 1080].clamp_(0.0, 1.0).permute(1, 2, 0) * 255.0).round().byte().cpu().numpy().tobytes())
                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError(f"FFmpeg encode failed for {key}")
                clips_out[key] = out_mp4.read_bytes()

    after_count = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if after_count != before_count:
        model_cache.commit()
    return {"clips": clips_out, "elapsed_s": round(time.perf_counter() - t0, 2)}


def generate_plates(manifest_path: Path, out_dir: Path) -> dict[str, Any]:
    """Generate and SHA-256 cache all declared shots in one warm Modal H100 batch."""
    manifest_path = manifest_path.resolve()
    base_dir = manifest_path.parent
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    shots = raw.get("shots", raw) if isinstance(raw, dict) else raw
    errs = validate_shots(shots)
    if errs:
        raise ValueError("Invalid shots manifest:\n  - " + "\n  - ".join(errs))

    out_dir.mkdir(parents=True, exist_ok=True)
    mf_path = out_dir / "cinema_manifest.json"
    cache = json.loads(mf_path.read_text(encoding="utf-8")) if mf_path.is_file() else {}

    def _resolve(p: str | None) -> Path | None:
        if not p:
            return None
        pp = Path(p)
        return pp if pp.is_absolute() else (base_dir / pp)

    pending: list[dict[str, Any]] = []
    cached: list[str] = []
    hashes: dict[str, str] = {}

    for s in shots:
        key, mode = str(s["key"]), str(s.get("mode", "i2v"))
        paths = [p for p in [_resolve(s.get("hero_image")), _resolve(s.get("frame_start")), _resolve(s.get("frame_end")), _resolve(s.get("depth_mp4"))] if p]
        ref_paths = [p for p in (_resolve(r) for r in (s.get("ref_images") or [])) if p]
        asset_hashes = [hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in paths + ref_paths if p.is_file()]
        h = shot_sha256(s, asset_hashes)
        hashes[key] = h
        if cache.get(key) == h and (out_dir / f"{key}.mp4").is_file():
            cached.append(key)
            continue

        job: dict[str, Any] = {
            "key": key,
            "mode": mode,
            "prompt": build_prompt(s["prompt"], s.get("style_suffix", DEFAULT_STYLE_SUFFIX)),
            "native_720p": bool(s.get("native_720p", False)),
            "frames": int(s.get("frames", 33 if mode == "vace_matchcut" else (65 if mode == "vace_depth" else 97))),
            "out_frames": s.get("out_frames"),
            "seed": int(s.get("seed", 42)),
        }
        if mode == "i2v":
            hp = _resolve(s["hero_image"])
            assert hp is not None and hp.is_file(), f"Missing hero_image: {hp}"
            job["hero_bytes"] = hp.read_bytes()
        elif mode == "vace_matchcut":
            fa, fb = _resolve(s["frame_start"]), _resolve(s["frame_end"])
            assert fa and fa.is_file() and fb and fb.is_file(), f"Missing matchcut frames: {fa}, {fb}"
            job["frame_start_bytes"] = fa.read_bytes()
            job["frame_end_bytes"] = fb.read_bytes()
        else:
            dp = _resolve(s.get("depth_mp4")) or render_blender_rig_depth(str(s["rig"]), out_dir / f"_rig_{key}", num_frames=job["frames"])
            job["depth_bytes"] = dp.read_bytes()
            job["ref_bytes"] = [p.read_bytes() for p in ref_paths if p.is_file()]
        pending.append(job)

    if not pending:
        return {"status": "CACHE_HIT", "generated": [], "cached": cached}

    with modal.enable_output(), app.run():
        res = render_batch_h100.remote(pending)

    for key, mp4_bytes in res["clips"].items():
        (out_dir / f"{key}.mp4").write_bytes(mp4_bytes)
        cache[key] = hashes[key]
    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"status": "OK", "generated": sorted(res["clips"]), "cached": cached, "elapsed_s": res["elapsed_s"]}


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate & polish 1080x1920 @ 30fps cinema plates via Modal H100.")
    ap.add_argument("manifest", type=Path, help="Path to shots.json")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs"), help="Directory for MP4 plates and cache manifest")
    args = ap.parse_args()
    print(json.dumps(generate_plates(args.manifest, args.out_dir), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
