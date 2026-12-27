#!/usr/bin/env python3
"""Host-Agnostic Directed Hero Cinema Worker v7.0 (Colab T4/L4/A100 OR Modal H100 — 1080x1920 @ 30/60fps CFR BT.709).

Supports 5 SPDX-clean (Apache-2.0 / MIT) video engines:
  1. `i2v_a14b`: Wan2.2-I2V-A14B (27B MoE) with Apache-2.0 Slow-Mo Fix 4-step LoRA, LightX2V 1022, or un-distilled 20-step `base_hq` (CFG 3.5)
  2. `i2v_ttm`: Training-free ICLR 2026 Time-to-Move Dual-Clock Denoising (Apache-2.0, 0.00 GB extra weights) bridging real 3D Blender physics + masks into Wan2.2-I2V-A14B handcrafted aesthetics
  3. `i2v_ti2v_5b`: Wan2.2-TI2V-5B (Apache-2.0, 5B dense, 8-10 GB VRAM with offload — T4 16GB native 720p friendly!)
  4. `vace_depth_style`: Blender 4.5 3D Mist depth video + stylized Frame-1 ref -> Wan2.1-VACE-14B + LightX2V 6-step + MIT NAG
  5. `vace_matchcut`: Paint-locked First+Last keyframe portal bridge -> Wan2.1-VACE-14B + LightX2V 6-step + MIT NAG

All shots finish on GPU via TF32 + MIT RIFE v4.26 (30/60fps) + antialias bicubic 1080x1920
+ non-destructive PyTorch GPU look finish & subtle luma-weighted organic paper/film micro-grain (<2ms/frame).
SHA-256 cached locally in `<out_dir>/cinema_manifest.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

try:
    import modal  # type: ignore
except ImportError:
    modal = None  # Allows running cinema_worker.py directly on Google Colab T4/L4/A100 without Modal installed

APP_NAME = "reel-cinema-plates-worker"
VOLUME_NAME = "blender-vace-model-cache"
CACHE_MOUNT = "/cache/vace"

VACE_MODEL_ID = "Wan-AI/Wan2.1-VACE-14B-diffusers"
VACE_MODEL_1_3B_ID = "Wan-AI/Wan2.1-VACE-1.3B-diffusers"
WAN22_A14B_ID = "Wan-AI/Wan2.2-I2V-A14B-Diffusers"
WAN22_TI2V_5B_ID = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
LTX25_REPO = "Lightricks/LTX-2.5"
LTX25_LAYOUT_LORA_REPO = "Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render"
LTX25_LAYOUT_LORA_FILE = "ltx-2.5-22b-ic-lora-layout-to-render-1.0.safetensors"
WANGP_REPO_URL = "https://github.com/deepbeepmeep/WanGP.git"
# The last version proven on a T4 (24.01). 24.02 crashes there with cudaErrorStreamCaptureInvalidated. Move it only after a real render.
WANGP_COMMIT = "339dd1d7e6927d17ec4f2ef5838bf043996b3b58"
WANGP_TORCH_PINS = ("2.10.0", "torch==2.10.0", "torchvision==0.25.0", "torchaudio==2.10.0")
WGPKERNELS_VERSION = "1.8.0"
LIGHTX2V_VACE_REPO = "Kijai/WanVideo_comfy"
LIGHTX2V_VACE_FILE = "Lightx2v/lightx2v_T2V_14B_cfg_step_distill_v2_lora_rank64_bf16.safetensors"
LIGHTX2V_A14B_REPO = "lightx2v/Wan2.2-Distill-Loras"
LIGHTX2V_A14B_HIGH = "wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors"
LIGHTX2V_A14B_LOW = "wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors"
SLOWMO_FIX_REPO = "rzgar/Wan2.2_I2V_LightX2V_Slow-Mo_Fix"
SLOWMO_FIX_HIGH = "wan2.2_i2v_lightx2v_motion_fix_high.safetensors"
SLOWMO_FIX_LOW = "wan2.2_i2v_lightx2v_motion_fix_low.safetensors"
RIFE_ZIP_URL = "https://huggingface.co/hzwer/RIFE/resolve/main/RIFEv4.26_0921.zip"

ALLOWED_MODES = frozenset({"i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_depth_style", "vace_matchcut", "ltx25_layout"})
ALLOWED_LORA_PRESETS = frozenset({"slowmo_fix", "lightx2v_1022", "base_hq"})
ALLOWED_SCHEDULERS = frozenset({"auto", "euler", "unipc"})
ALLOWED_ROLES = frozenset({"framed_plate", "hero_full"})
ALLOWED_LOOKS = frozenset({"graphic_twilight", "optical_nocturne", "noir_painted", "custom"})
DEFAULT_LOOK = "graphic_twilight"

PAINTED_STYLE_SUFFIX = (
    " Authentic hand-painted noir bohemian fine-art painting in matte opaque gouache with touches of dry oil "
    "paint on rough unprimed woven linen canvas, visible flat hog-bristle brushstrokes and dry-brush scumbling "
    "on every surface, Prussian-slate charcoal raw-umber and tarnished-ochre palette, quiet "
    "Edward Hopper nocturnal chiaroscuro solitude, completely matte non-reflective paint surfaces."
)
PAINTED_NEG = (
    "photograph, photography, photorealistic, live-action, DSLR, 35mm film, camera lens flare, heavy bokeh, "
    "glossy, shiny metal, specular reflection, plastic CGI, 3d render, smooth airbrushed, polished surface, "
    "anime, cartoon, bright neon, morphing geometry, flickering, watermark, human hands"
)

LOOK_STYLE_SUFFIXES: dict[str, str] = {
    "graphic_twilight": (
        " Luminous mid-century matte gouache and silkscreen architectural illustration in deep Prussian-slate "
        "twilight, banker's-lamp green, warm golden brass light pools, and crisp dark charcoal contours on fine "
        "archival paper, bold geometric shadows, clean blank surfaces with no text or numbers, zero glossy plastic CG."
    ),
    "optical_nocturne": (
        " Poetic nocturnal visual art with luminous stained-glass jewel light, rich emerald sapphire crimson and "
        "gold accents inside deep indigo shadow, crisp obsidian mirror reflections, clean artistic texture, "
        "never muddy brown, never flat plastic CG."
    ),
    "noir_painted": PAINTED_STYLE_SUFFIX,
    "custom": "",
}

LOOK_NEG_PROMPTS: dict[str, str] = {
    "graphic_twilight": (
        "muddy brown, glossy plastic CGI, photorealistic stock photo, venetian blind stripes, window slats, "
        "random text, gibberish letters, numbers on props, human hands, cute toys, neon cyberpunk, morphing geometry, flickering, watermark"
    ),
    "optical_nocturne": (
        "muddy brown, washed out grey, harsh midday sun, glossy plastic CGI, cheap stock photo, "
        "morphing geometry, flickering, watermark, human hands"
    ),
    "noir_painted": PAINTED_NEG,
    "custom": "morphing geometry, flickering, distorted artifacts, watermark, blurry compression",
}


def detect_gpu_tier(vram_gb: float | None = None) -> dict[str, Any]:
    """Return deterministic VRAM-tier routing config for Colab T4 (16GB), L4 (24GB), and A100/H100 (40-80GB).

    Pure-Python testable offline when `vram_gb` is supplied; auto-probes active CUDA device otherwise.
    """
    if vram_gb is None:
        try:
            import torch

            if torch.cuda.is_available():
                vram_gb = float(torch.cuda.get_device_properties(0).total_memory) / float(1024 ** 3)
            else:
                vram_gb = 0.0
        except Exception:
            vram_gb = 0.0
    gb = float(max(0.0, vram_gb))
    if gb >= 36.0:
        return {
            "tier": "a100_h100",
            "vram_gb": round(gb, 1),
            "dtype": "bfloat16",
            "offload": "none",
            "allow_direct_vram": True,
            "recommended_i2v": "i2v_a14b",
        }
    if gb >= 20.0:
        return {
            "tier": "l4_24gb",
            "vram_gb": round(gb, 1),
            "dtype": "bfloat16",
            "offload": "model_cpu",
            "allow_direct_vram": False,
            # Standard Colab L4 has ~53 GB host RAM (<67 GB needed for full BF16 A14B two-expert + UMT5-XXL); use A100 High-RAM for BF16 A14B
            "recommended_i2v": "i2v_ti2v_5b",
        }
    if gb >= 12.0:
        return {
            "tier": "t4_16gb",
            "vram_gb": round(gb, 1),
            "dtype": "float16",
            "offload": "sequential_cpu",
            "allow_direct_vram": False,
            "recommended_i2v": "i2v_ti2v_5b",
        }
    return {
        "tier": "low_vram",
        "vram_gb": round(gb, 1),
        "dtype": "float16",
        "offload": "sequential_cpu",
        "allow_direct_vram": False,
        "recommended_i2v": "i2v_ti2v_5b",
    }


if modal is not None:
    app = modal.App(APP_NAME)
    model_cache = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)
    cinema_gpu_image = (
        modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
        .env({
            "DEBIAN_FRONTEND": "noninteractive",
            "HF_HOME": f"{CACHE_MOUNT}/hf",
            "HF_XET_HIGH_PERFORMANCE": "1",
            "PYTHONUNBUFFERED": "1",
        })
        .apt_install("ffmpeg", "git")
        .pip_install("torch==2.6.0", "torchvision==0.21.0", index_url="https://download.pytorch.org/whl/cu124")
        .pip_install(
            "diffusers>=0.35.0", "transformers>=4.49.0", "accelerate>=1.3.0",
            "sentencepiece>=0.2.0", "ftfy>=6.2.0", "imageio>=2.36.0", "imageio-ffmpeg>=0.5.1",
            "Pillow>=10.4.0", "numpy>=2.0.0,<3", "hf-xet>=1.1.0",
            "einops>=0.8.0", "safetensors>=0.5.0", "tqdm>=4.66.0", "peft>=0.14.0",
        )
    )

    cpu_cache_image = (
        modal.Image.debian_slim(python_version="3.11")
        .env({"HF_HOME": f"{CACHE_MOUNT}/hf", "HF_XET_HIGH_PERFORMANCE": "1", "PYTHONUNBUFFERED": "1"})
        .pip_install("huggingface_hub>=0.30.0", "hf-xet>=1.1.0")
    )

    @app.function(
        image=cpu_cache_image,
        cpu=4.0,
        memory=8192,
        timeout=1800,
        volumes={CACHE_MOUNT: model_cache},
    )
    def warm_model_cache_cpu(modes: list[str]) -> dict[str, Any]:
        """Download/cache missing HF weights on cheap CPU (~$0.0001/s) using HF Xet before booting H100."""
        from huggingface_hub import hf_hub_download, snapshot_download

        t0 = time.perf_counter()
        model_cache.reload()
        before = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
        if any(m in modes for m in ("i2v_a14b", "i2v_ttm")):
            snapshot_download(repo_id=WAN22_A14B_ID)
            hf_hub_download(repo_id=SLOWMO_FIX_REPO, filename=SLOWMO_FIX_HIGH)
            hf_hub_download(repo_id=SLOWMO_FIX_REPO, filename=SLOWMO_FIX_LOW)
            hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_HIGH)
            hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
        if "i2v_ti2v_5b" in modes:
            snapshot_download(repo_id=WAN22_TI2V_5B_ID)
        if any(m in modes for m in ("vace_matchcut", "vace_depth_style")):
            snapshot_download(repo_id=VACE_MODEL_ID)
            hf_hub_download(repo_id=LIGHTX2V_VACE_REPO, filename=LIGHTX2V_VACE_FILE)
        after = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
        if after != before:
            model_cache.commit()
        return {"cached_files_added": after - before, "elapsed_s": round(time.perf_counter() - t0, 1)}
else:
    app = None
    model_cache = None
    cinema_gpu_image = None
    cpu_cache_image = None
    warm_model_cache_cpu = None


def default_frames_for_mode(mode: str) -> int:
    if mode == "vace_matchcut":
        return 33
    if mode in ("vace_depth_style", "i2v_ttm"):
        return 49
    if mode == "ltx25_layout":
        return 65
    return 65


def snap_ltx25_frames(num_frames: int) -> int:
    """Snap frame count to LTX-2.5's required `8*k + 1` grid (minimum 17)."""
    n = max(17, int(num_frames))
    return ((n - 1) // 8) * 8 + 1


def build_ltx25_ic_lora_cmd(
    *,
    python_exe: str,
    prompt: str,
    clay_video: Path | str,
    hero_frame: Path | str,
    out_mp4: Path | str,
    model_dir: Path | str,
    lora_path: Path | str,
    extra_keyframes: list[Path | str] | None = None,
    end_frame: Path | str | None = None,
    chunked: bool | None = None,
    num_frames: int = 65,
    width: int = 1088,
    height: int = 1920,
    fps: int = 24,
    seed: int = 42,
    vram_gb: float = 40.0,
    host_ram_gb: float = 80.0,
) -> list[str]:
    """Build Lightricks `ltx_pipelines.ic_lora` CLI invocation (pure-Python offline testable)."""
    n_f = snap_ltx25_frames(num_frames)
    # Round dimensions cleanly to multiples of 64 as required by LTX-2.5
    w64 = max(512, (int(width) // 64) * 64)
    h64 = max(512, (int(height) // 64) * 64)
    mdir = Path(model_dir)
    cmd = [
        str(python_exe), "-m", "ltx_pipelines.ic_lora",
        "--transformer-path", str(mdir / "diffusion_models" / "ltx-2.5-22b-distilled-transformer-bf16.safetensors"),
        "--text-encoder-path", str(mdir / "text_encoders" / "gemma4-12b-with-proj-ltx-2.5-bf16.safetensors"),
        "--video-vae-path", str(mdir / "vae" / "ltx-2.5-video-vae-bf16.safetensors"),
        "--audio-vae-path", str(mdir / "vae" / "ltx-2.5-audio-vae-bf16.safetensors"),
        "--spatial-upsampler-path", str(mdir / "latent_upscale_models" / "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"),
        "--lora", str(lora_path),
        "--stage-2-ic-lora",
        "--video-conditioning", str(clay_video), "1.0",
        "--image", str(hero_frame), "-1", "1.0",
    ]
    extras = [str(p) for p in (extra_keyframes or []) if p]
    if len(extras) == 1:
        cmd.extend(["--image", extras[0], str(n_f // 2), "1.0"])
        if end_frame:
            cmd.extend(["--image", str(end_frame), str(n_f - 1), "1.0"])
    elif len(extras) >= 2:
        cmd.extend(["--image", extras[0], str(n_f // 2), "1.0"])
        cmd.extend(["--image", str(end_frame or extras[1]), str(n_f - 1), "1.0"])
    elif end_frame:
        cmd.extend(["--image", str(end_frame), str(n_f - 1), "1.0"])
    cmd.extend([
        "--prompt", str(prompt),
        "--height", str(h64),
        "--width", str(w64),
        "--num-frames", str(n_f),
        "--frame-rate", str(int(fps)),
        "--seed", str(int(seed)),
        "--output-path", str(out_mp4),
    ])
    use_chunked = (n_f > 121) if chunked is None else bool(chunked)
    if use_chunked:
        cmd.extend([
            "--chunked",
            "--chunk-pixel-frames", "97",
            "--chunk-carry-frames", "25",
            "--chunk-blend-frames", "25",
        ])
    if float(vram_gb) < 70.0:
        offload_mode = "disk" if float(host_ram_gb) < 72.0 else "cpu"
        cmd.extend(["--quantization", "fp8-cast", "--offload", offload_mode])
    if float(vram_gb) < 28.0:
        cmd.append("--tile")
    return cmd


def ensure_wangp_env(wangp_dir: Path | str, *, python_exe: str | None = None) -> str:
    """Clone WanGP and install it into its own Python 3.11 venv; return that venv's python.

    WanGP pins packages for Python 3.11 / torch 2.10, while Colab's own Python moves on (3.13 as of Dec 2026), so it
    never installs into the host Python. A marker is written only after the last step, so an interrupted install is
    finished on the next run. Pass `python_exe` (`RCP_LTX25_PYTHON`) to use an environment you manage yourself.
    """
    import subprocess

    wangp_dir = Path(wangp_dir)
    if not (wangp_dir / "wgp.py").is_file():
        wangp_dir.parent.mkdir(parents=True, exist_ok=True)
        if not (wangp_dir / ".git").exists():
            subprocess.run(["git", "clone", "--no-checkout", "--depth", "1", WANGP_REPO_URL, str(wangp_dir)], check=True)
        subprocess.run(["git", "-C", str(wangp_dir), "fetch", "--depth", "1", "origin", WANGP_COMMIT], check=True)
        subprocess.run(["git", "-C", str(wangp_dir), "checkout", "-q", WANGP_COMMIT], check=True)
    if python_exe:
        return str(python_exe)
    venv = wangp_dir.parent / "wangp-py311"
    py = venv / "bin" / "python"
    marker = venv / ".rcp_installed"
    stamp = f"torch{WANGP_TORCH_PINS[0]}|kernels{WGPKERNELS_VERSION}"
    if py.is_file() and marker.is_file() and marker.read_text(encoding="utf-8") == stamp:
        return str(py)
    uv = shutil.which("uv")
    if not uv:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv"], check=True)
        uv = shutil.which("uv") or str(Path(sys.executable).with_name("uv"))
    whl = (
        f"https://github.com/deepbeepmeep/WGPKernels/releases/download/"
        f"v{WGPKERNELS_VERSION}/wgpkernels-{WGPKERNELS_VERSION}%2Bcu130-py3-none-linux_x86_64.whl"
    )
    subprocess.run([uv, "venv", "-q", "--clear", "--seed", "--python", "3.11", str(venv)], check=True)
    pip = [uv, "pip", "install", "-q", "--python", str(py)]
    subprocess.run([*pip, *WANGP_TORCH_PINS[1:], "--index-url", "https://download.pytorch.org/whl/cu130"], check=True)
    subprocess.run([*pip, "-r", str(wangp_dir / "requirements.txt"), "hf-xet"], check=True)
    subprocess.run([*pip, whl], check=True)
    marker.write_text(stamp, encoding="utf-8")
    return str(py)


def build_wangp_ltx25_job(
    *,
    prompt: str,
    clay_video: Path | str,
    hero_frame: Path | str,
    extra_keyframes: list[Path | str] | None = None,
    end_frame: Path | str | None = None,
    audio_guide: Path | str | None = None,
    guidance_phases: int = 2,
    tiled_phase2: bool | None = None,
    num_frames: int = 73,
    width: int | None = None,
    height: int | None = None,
    seed: int = 42,
    vram_gb: float = 16.0,
) -> dict[str, Any]:
    """Build validated WanGP headless settings JSON for LTX-2.5 22B INT8 ConvRot Layout-To-Render (T4/L4/A100)."""
    n_f = snap_ltx25_frames(num_frames)
    # Default 768x1344 on 16GB T4 (~7 min/beat, proven crisp after 1080x1920 Lanczos finish); 1088x1920 on >=22GB
    def_w, def_h = (768, 1344) if float(vram_gb) < 22.0 else (1088, 1920)
    w64 = max(512, (int(width or def_w) // 64) * 64)
    h64 = max(512, (int(height or def_h) // 64) * 64)
    # WanGP v22 `ltx2_25_22B_layout_to_render` rejects >1 `image_refs` entry with `[ERROR] Only one Image Reference is supported`.
    # Multi-keyframe (`f0` + `fmid`) conditioning stays active on native `ltx_pipelines.ic_lora`; WanGP uses `hero_frame` + optional `end_frame` (TE).
    refs = [str(hero_frame)]
    prompt_s = str(prompt).strip()
    if not prompt_s.lower().startswith("match the appearance reference"):
        prompt_s = f"Match the appearance reference: {prompt_s}"
    phases = max(1, min(3, int(guidance_phases)))
    use_tiled = (float(vram_gb) < 22.0 and n_f >= 145 and phases >= 2) if tiled_phase2 is None else bool(tiled_phase2)
    vpt = ("VGIA" if audio_guide else "VGI") + ("~" if (use_tiled and phases >= 2) else "")
    job: dict[str, Any] = {
        "model_type": "ltx2_25_22B_layout_to_render",
        "video_prompt_type": vpt,
        "video_guide": str(clay_video),
        "image_refs": refs,
        "prompt": prompt_s,
        "num_inference_steps": 8,
        "guidance_phases": phases,
        "video_length": n_f,
        "resolution": f"{w64}x{h64}",
        "denoising_strength": 1.0,
        "masking_strength": 0.0,
        "input_video_strength": 1.0,
        "remove_background_images_ref": 0,
        "prompt_enhancer": "",
        "force_fps": "control",
        "seed": int(seed),
    }
    if end_frame:
        job["image_prompt_type"] = "TE"
        job["image_end"] = str(end_frame)
    if audio_guide:
        job["audio_guide"] = str(audio_guide)
    return job


def build_wangp_ltx25_cmd(
    *,
    python_exe: str,
    wangp_dir: Path | str,
    settings_json: Path | str,
    out_dir: Path | str,
    attention: str = "sdpa",
    profile: int = 4,
    dry_run: bool = False,
) -> list[str]:
    """Build WanGP headless CLI command (`--attention sdpa` avoids Triton/Sage sm_75 compile errors on Colab T4)."""
    cmd = [
        str(python_exe), "-u", str(Path(wangp_dir) / "wgp.py"),
        "--process", str(settings_json),
        "--output-dir", str(out_dir),
        "--fp16",
        "--profile", str(int(profile)),
        "--attention", str(attention or "sdpa"),
        "--verbose", "1",
    ]
    if dry_run:
        cmd.append("--dry-run")
    return cmd


def resolve_look(shot: dict[str, Any]) -> str:
    return str(shot.get("look") or DEFAULT_LOOK).strip()


def resolve_exhibit_b_safe(shot: dict[str, Any]) -> bool:
    if "exhibit_b_safe" in shot and shot["exhibit_b_safe"] is not None:
        return bool(shot["exhibit_b_safe"])
    return resolve_look(shot) == "graphic_twilight"


def resolve_style_suffix(shot: dict[str, Any]) -> str | None:
    if "style_suffix" in shot:
        return shot["style_suffix"]
    if str(shot.get("mode") or "").strip() == "ltx25_layout":
        return ""  # Painted Stage 0 hero frame defines the exact visual style; appending a preset suffix fights it
    return LOOK_STYLE_SUFFIXES.get(resolve_look(shot), "")


def resolve_negative_prompt(shot: dict[str, Any]) -> str:
    if shot.get("negative_prompt"):
        return str(shot["negative_prompt"])
    return LOOK_NEG_PROMPTS.get(resolve_look(shot), LOOK_NEG_PROMPTS["custom"])


def resolve_native_720p(shot: dict[str, Any]) -> bool:
    if "native_720p" in shot and shot["native_720p"] is not None:
        return bool(shot["native_720p"])
    role = str(shot.get("role") or "framed_plate").strip()
    if role != "hero_full":
        return False
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    return mode in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "ltx25_layout")


def resolve_lora_preset(shot: dict[str, Any]) -> str:
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("lora_preset"):
        return str(shot["lora_preset"]).strip()
    if mode in ("vace_depth_style", "vace_matchcut"):
        return "lightx2v_1022"
    return "base_hq" if mode in ("i2v_ttm", "i2v_ti2v_5b") else "slowmo_fix"


def resolve_steps(shot: dict[str, Any]) -> int:
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("steps") is not None:
        return max(4, min(50, int(shot["steps"])))
    if mode == "i2v_ti2v_5b":
        return 32
    if mode == "ltx25_layout":
        return 8
    if mode in ("i2v_a14b", "i2v_ttm"):
        lp = resolve_lora_preset(shot)
        if lp == "base_hq":
            return 24
        return 8 if mode == "i2v_ttm" else 6
    if mode in ("vace_depth_style", "vace_matchcut") and resolve_lora_preset(shot) == "base_hq":
        return 20
    return 6


def resolve_flow_shift(shot: dict[str, Any]) -> float:
    if shot.get("flow_shift") is not None:
        return float(shot["flow_shift"])
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    is_720p = resolve_native_720p(shot)
    if mode == "i2v_ti2v_5b":
        return 5.0 if is_720p else 3.0
    if mode in ("vace_depth_style", "vace_matchcut"):
        return 5.0
    if mode in ("i2v_a14b", "i2v_ttm") and resolve_lora_preset(shot) == "base_hq":
        return 5.0 if is_720p else 3.5
    return 5.0 if is_720p else 8.0


def resolve_scheduler(shot: dict[str, Any]) -> str:
    """Resolve diffusion scheduler: Euler for distilled 4-8st LoRAs (cleaner motion), UniPC for base_hq/TI2V-5B/VACE."""
    raw = str(shot.get("scheduler") or "auto").strip().lower()
    if raw in ("euler", "unipc"):
        return raw
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if mode in ("i2v_a14b", "i2v_ttm") and resolve_lora_preset(shot) != "base_hq":
        return "euler"
    return "unipc"


def resolve_high_lora_weight(shot: dict[str, Any]) -> float:
    """High-noise expert LoRA weight (default 0.75 per Kijai/SVI 2.2 ablations to prevent end-of-clip snap-back)."""
    if shot.get("high_lora_weight") is not None:
        return float(shot["high_lora_weight"])
    return 0.75


def resolve_out_fps(shot: dict[str, Any]) -> int:
    """Resolve delivery FPS: native 24fps bypass for TI2V-5B and LTX-2.5 unless explicitly overridden, 30fps otherwise."""
    if shot.get("out_fps") is not None:
        raw = int(shot["out_fps"])
        if raw >= 60:
            return 60
        return 24 if raw <= 24 else 30
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    return 24 if mode in ("i2v_ti2v_5b", "ltx25_layout") else 30


def resolve_ttm_indices(shot: dict[str, Any]) -> tuple[int, int]:
    """Return step-proportional (tweak_index, tstrong_index) for ICLR 2026 Time-to-Move Dual-Clock Denoising."""
    n_steps = resolve_steps(shot)
    default_weak = max(1, int(round(n_steps * 0.05)))
    default_strong = max(default_weak + 1, min(max(default_weak + 1, n_steps - 2), int(round(n_steps * 0.18))))
    tw = int(shot.get("tweak_index") if shot.get("tweak_index") is not None else default_weak)
    ts = int(shot.get("tstrong_index") if shot.get("tstrong_index") is not None else default_strong)
    tw = max(0, min(n_steps - 1, tw))
    ts = max(tw, min(n_steps - 1, ts))
    return tw, ts


def plan_rife_schedule(
    n_src: int,
    src_fps: float,
    out_fps: int,
    *,
    custom_out_frames: int | None = None,
    ease_s: bool = False,
) -> list[tuple[int, int, float]]:
    """Return (i0, i1, frac) schedule using 1:1 bypass or symmetric integer-midpoint RIFE to avoid cadence judder."""
    if n_src <= 1:
        return [(0, 0, 0.0)]
    if not ease_s and custom_out_frames is None:
        # Native 1:1 bypass (e.g. TI2V-5B 24fps -> 24fps): zero optical-flow warping on glass/water/caustics
        if abs(src_fps - float(out_fps)) < 0.25:
            return [(i, i, 0.0) for i in range(n_src)]
        # Symmetric 2x midpoint RIFE (16fps -> 32 frames/src-sec stamped at 30fps = clean 1.067x tempo lift, 0 judder)
        if abs(src_fps - 16.0) < 0.25 and out_fps == 30:
            out: list[tuple[int, int, float]] = []
            for i in range(n_src - 1):
                out.append((i, i, 0.0))
                out.append((i, i + 1, 0.5))
            out.append((n_src - 1, n_src - 1, 0.0))
            return out
        # Symmetric 4x RIFE (16fps -> 60fps slow-mo beats)
        if abs(src_fps - 16.0) < 0.25 and out_fps == 60:
            out = []
            for i in range(n_src - 1):
                for q in (0.0, 0.25, 0.5, 0.75):
                    out.append((i, i if q == 0.0 else i + 1, q))
            out.append((n_src - 1, n_src - 1, 0.0))
            return out
    n_out = int(custom_out_frames) if custom_out_frames else (int(round(((n_src - 1) / src_fps) * float(out_fps))) + 1)
    sched: list[tuple[int, int, float]] = []
    for k_i in range(max(1, n_out)):
        if ease_s:
            u = k_i / max(1, n_out - 1)
            pos = (u * u * (3.0 - 2.0 * u)) * (n_src - 1)
        else:
            pos = (k_i / float(out_fps)) * src_fps
        i0 = min(n_src - 1, int(pos))
        i1 = min(n_src - 1, i0 + 1)
        sched.append((i0, i1, 0.0 if i0 == i1 else max(0.0, min(1.0, pos - i0))))
    return sched


def build_ttm_latent_mask_np(
    m_frames_01: Any,
    t_lat: int,
    h_lat: int,
    w_lat: int,
    *,
    union_frame0: bool = True,
    dilate_cells: int = 1,
) -> Any:
    """Build causal Wan-VAE latent mask (1,1,T_lat,H_lat,W_lat) with Frame-0 footprint union & halo dilation.

    Unions `M_eff(t) = max(M_0, M_t)` so pixels vacated when a 3D object rotates or translates stay inside the
    strong-clock region (repainted cleanly from the guide's clean background instead of ghosting Frame 0's silhouette).
    """
    import numpy as np
    from PIL import Image

    arr = np.clip(np.asarray(m_frames_01, dtype=np.float32), 0.0, 1.0)
    if arr.ndim != 3 or arr.shape[0] < 1:
        raise ValueError(f"Expected (F, H, W) mask array, got shape {arr.shape}")
    n_f = arr.shape[0]

    # Exact causal temporal alignment matching Wan-VAE (frame 0 -> t=0, groups of 4 -> t=1..T_lat-1)
    blocks = [arr[0]]
    for k_t in range(1, int(t_lat)):
        f_a = 1 + (k_t - 1) * 4
        f_b = min(n_f, f_a + 4)
        blk = arr[f_a:f_b].max(axis=0) if f_a < n_f else arr[-1]
        if union_frame0:
            blk = np.maximum(blocks[0], blk)
        blocks.append(blk)

    out = np.zeros((int(t_lat), int(h_lat), int(w_lat)), dtype=np.float32)
    for k_t, blk in enumerate(blocks):
        im = Image.fromarray(np.clip(blk * 255.0, 0, 255).astype(np.uint8), mode="L")
        rs = np.asarray(im.resize((int(w_lat), int(h_lat)), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        for _ in range(max(0, int(dilate_cells))):
            pad = np.pad(rs, 1, mode="edge")
            rs = np.maximum.reduce([
                pad[dy : dy + int(h_lat), dx : dx + int(w_lat)]
                for dy in range(3) for dx in range(3)
            ])
        out[k_t] = np.clip(rs, 0.0, 1.0)
    return out[None, None, :, :, :]


def resolve_conditioning_scale(shot: dict[str, Any]) -> float:
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("conditioning_scale") is not None:
        return float(shot["conditioning_scale"])
    return 0.88 if mode == "vace_depth_style" else 1.0


def resolve_nag_scale(shot: dict[str, Any]) -> float:
    if shot.get("nag_scale") is not None:
        return float(shot["nag_scale"])
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if mode in ("i2v_ti2v_5b", "ltx25_layout"):
        return 0.0  # Native CFG / LTX-2.5 distilled schedule
    if mode in ("i2v_a14b", "i2v_ttm", "vace_depth_style", "vace_matchcut") and resolve_lora_preset(shot) == "base_hq":
        return 0.0  # Native CFG handles negative steering on un-distilled base_hq
    return 3.5


def resolve_motion_amplitude(shot: dict[str, Any]) -> float:
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("motion_amplitude") is not None:
        return float(shot["motion_amplitude"])
    if mode == "i2v_a14b":
        lp = resolve_lora_preset(shot)
        if lp == "base_hq":
            return 1.0
        return 1.08 if lp == "slowmo_fix" else 1.18
    return 1.0


def _get_look_preset(look: str) -> dict[str, float]:
    """Load SSOT preset from cinema_optics.LOOK_PRESETS (with safe self-contained fallback inside remote Modal container)."""
    try:
        root = Path(__file__).resolve().parent.parent
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from scripts.cinema_optics import LOOK_PRESETS

        raw = LOOK_PRESETS.get(str(look or "custom").strip(), LOOK_PRESETS["custom"])
        return {k: float(v) for k, v in raw.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    except Exception:
        fallback = {
            "graphic_twilight": {"blue_restraint": 0.0, "sat_scale": 1.02, "black_floor": 0.012, "white_scale": 0.968, "gamma": 1.02, "halation": 0.04, "vignette_strength": 0.12, "grain_strength": 0.008},
            "optical_nocturne": {"blue_restraint": 0.0, "sat_scale": 1.04, "black_floor": 0.008, "white_scale": 0.980, "gamma": 1.00, "halation": 0.07, "vignette_strength": 0.14, "grain_strength": 0.007},
            "noir_painted": {"blue_restraint": 0.08, "sat_scale": 0.95, "black_floor": 0.016, "white_scale": 0.900, "gamma": 1.04, "halation": 0.03, "vignette_strength": 0.16, "grain_strength": 0.012},
            "custom": {"blue_restraint": 0.0, "sat_scale": 1.00, "black_floor": 0.000, "white_scale": 1.000, "gamma": 1.00, "halation": 0.02, "vignette_strength": 0.08, "grain_strength": 0.000},
        }
        return fallback.get(str(look or "custom").strip(), fallback["custom"])


_VIGNETTE_CACHE: dict[tuple[int, int, str, float], Any] = {}


def apply_gpu_look_finish_torch(
    frame_bchw,
    *,
    look: str = DEFAULT_LOOK,
    preset: dict[str, float] | None = None,
    frame_idx: int = 0,
    seed: int = 42,
):
    """Fast vectorized PyTorch GPU/CPU non-destructive v6.1 look finish + cached vignette + subtle luma-weighted micro-grain."""
    import torch
    import torch.nn.functional as F

    p = preset if preset is not None else _get_look_preset(look)
    blue_r = float(p.get("blue_restraint", 0.0))
    sat_s = float(p.get("sat_scale", 1.0))
    b_fl = float(p.get("black_floor", 0.0))
    w_sc = float(p.get("white_scale", 1.0))
    gam = float(p.get("gamma", 1.0))
    hal = float(p.get("halation", 0.0))
    vig_s = float(p.get("vignette_strength", 0.0))
    grain_s = float(p.get("grain_strength", 0.0))

    x = frame_bchw.float().clamp_(0.0, 1.0)
    if blue_r > 1e-4:
        max_rg = torch.maximum(x[:, 0:1], x[:, 1:2])
        ex_b = (x[:, 2:3] - max_rg).clamp_(0.0, 1.0)
        x = torch.cat([
            x[:, 0:1] + ex_b * (blue_r * 0.22),
            x[:, 1:2] + ex_b * (blue_r * 0.25),
            x[:, 2:3] - ex_b * blue_r,
        ], dim=1)
    if abs(sat_s - 1.0) > 1e-4:
        lum = 0.2126 * x[:, 0:1] + 0.7152 * x[:, 1:2] + 0.0722 * x[:, 2:3]
        x = (lum + (x - lum) * sat_s).clamp_(0.0, 1.0)
    if abs(gam - 1.0) > 1e-4:
        x = x.clamp_(1e-6, 1.0).pow(gam)
    x = (b_fl + w_sc * x).clamp_(0.0, 1.0)
    if hal > 1e-4 and min(x.shape[2], x.shape[3]) >= 32:
        lum_h = 0.2126 * x[:, 0:1] + 0.7152 * x[:, 1:2] + 0.0722 * x[:, 2:3]
        hi = ((lum_h - 0.72) / 0.28).clamp_(0.0, 1.0) * x
        glow = F.avg_pool2d(F.avg_pool2d(hi, kernel_size=7, stride=1, padding=3), kernel_size=7, stride=1, padding=3)
        x = (x + glow * hal).clamp_(0.0, 1.0)
    if vig_s > 1e-4:
        h, w = x.shape[2], x.shape[3]
        vk = (h, w, str(x.device), round(vig_s, 4))
        vig = _VIGNETTE_CACHE.get(vk)
        if vig is None:
            yy = torch.linspace(0.0, 1.0, h, device=x.device).view(1, 1, h, 1)
            xx = torch.linspace(0.0, 1.0, w, device=x.device).view(1, 1, 1, w)
            rad2 = ((xx - 0.50) / 0.58) ** 2 + ((yy - 0.48) / 0.62) ** 2
            vig = 1.0 - vig_s * rad2.clamp_(0.0, 1.4) / 1.4
            _VIGNETTE_CACHE[vk] = vig
        x = (x * vig).clamp_(0.0, 1.0)
    if grain_s > 1e-4:
        # Subtle luma-weighted monochromatic organic paper/film micro-grain (strongest in midtones, quiet in blacks & highlights)
        lum_g = 0.2126 * x[:, 0:1] + 0.7152 * x[:, 1:2] + 0.0722 * x[:, 2:3]
        mid_w = (4.0 * lum_g * (1.0 - lum_g)).clamp_(0.15, 1.0)
        gen = torch.Generator(device=x.device).manual_seed(int(seed) * 1009 + int(frame_idx) * 37)
        noise = torch.randn((x.shape[0], 1, x.shape[2], x.shape[3]), generator=gen, device=x.device, dtype=torch.float32)
        x = (x + noise * (grain_s * mid_w)).clamp_(0.0, 1.0)
    return x


def validate_shots(shots: list[dict[str, Any]]) -> list[str]:
    """Validate shots.json manifest offline ($0.00) before touching any GPU."""
    errors: list[str] = []
    seen: set[str] = set()
    for i, s in enumerate(shots):
        if not isinstance(s, dict):
            errors.append(f"shots[{i}]: must be an object")
            continue
        key = str(s.get("key") or "").strip()
        mode = str(s.get("mode") or "i2v_a14b").strip()
        if not key or not all(c.isalnum() or c == "_" for c in key):
            errors.append(f"shots[{i}]: invalid alphanumeric/underscore key {key!r}")
        elif key in seen:
            errors.append(f"shots[{i}]: duplicate key {key!r}")
        seen.add(key)
        if mode not in ALLOWED_MODES:
            errors.append(f"shots[{i}] ({key}): invalid mode {mode!r}; allowed={sorted(ALLOWED_MODES)}")
        lp = s.get("lora_preset")
        if lp is not None and str(lp).strip() not in ALLOWED_LORA_PRESETS:
            errors.append(f"shots[{i}] ({key}): invalid lora_preset {lp!r}; allowed={sorted(ALLOWED_LORA_PRESETS)}")
        look = s.get("look")
        if look is not None and str(look).strip() not in ALLOWED_LOOKS:
            errors.append(f"shots[{i}] ({key}): invalid look {look!r}; allowed={sorted(ALLOWED_LOOKS)}")
        role = s.get("role")
        if role is not None and str(role).strip() not in ALLOWED_ROLES:
            errors.append(f"shots[{i}] ({key}): invalid role {role!r}; allowed={sorted(ALLOWED_ROLES)}")
        steps = s.get("steps")
        if steps is not None and (not isinstance(steps, int) or steps < 4 or steps > 50):
            errors.append(f"shots[{i}] ({key}): steps must be an integer in [4, 50], got {steps!r}")
        sched = s.get("scheduler")
        if sched is not None and str(sched).strip().lower() not in ALLOWED_SCHEDULERS:
            errors.append(f"shots[{i}] ({key}): invalid scheduler {sched!r}; allowed={sorted(ALLOWED_SCHEDULERS)}")
        hlw = s.get("high_lora_weight")
        if hlw is not None and (not isinstance(hlw, (int, float)) or not (0.2 <= float(hlw) <= 1.5)):
            errors.append(f"shots[{i}] ({key}): high_lora_weight must be in [0.2, 1.5], got {hlw!r}")
        if s.get("tweak_index") is not None and s.get("tstrong_index") is not None:
            if int(s["tweak_index"]) > int(s["tstrong_index"]):
                errors.append(f"shots[{i}] ({key}): tweak_index ({s['tweak_index']}) must be <= tstrong_index ({s['tstrong_index']})")
        cs = s.get("conditioning_scale")
        if cs is not None and (not isinstance(cs, (int, float)) or not (0.2 <= float(cs) <= 1.5)):
            errors.append(f"shots[{i}] ({key}): conditioning_scale must be in [0.2, 1.5], got {cs!r}")
        ns = s.get("nag_scale")
        if ns is not None and (not isinstance(ns, (int, float)) or not (0.0 <= float(ns) <= 12.0)):
            errors.append(f"shots[{i}] ({key}): nag_scale must be in [0.0, 12.0], got {ns!r}")
        ma = s.get("motion_amplitude")
        if ma is not None and (not isinstance(ma, (int, float)) or not (0.5 <= float(ma) <= 2.0)):
            errors.append(f"shots[{i}] ({key}): motion_amplitude must be in [0.5, 2.0], got {ma!r}")
        if s.get("light_event") is not None:
            from scripts.cinema_optics import ALLOWED_PAINTED_LIGHT_EVENTS, EXHIBIT_B_BANNED_LIGHT_EVENTS

            le = str(s["light_event"]).strip()
            if le not in ALLOWED_PAINTED_LIGHT_EVENTS:
                errors.append(f"shots[{i}] ({key}): invalid light_event {le!r}; allowed={sorted(ALLOWED_PAINTED_LIGHT_EVENTS)}")
            elif resolve_exhibit_b_safe(s) and le in EXHIBIT_B_BANNED_LIGHT_EVENTS:
                errors.append(f"shots[{i}] ({key}): light_event {le!r} is banned when exhibit_b_safe=True")
        if not str(s.get("prompt") or "").strip():
            errors.append(f"shots[{i}] ({key}): non-empty prompt required")
        if mode == "vace_depth_style" and not (s.get("control_video_mp4") and s.get("hero_image")):
            errors.append(f"shots[{i}] ({key}): mode='vace_depth_style' requires 'control_video_mp4' and 'hero_image'")
        if mode == "ltx25_layout":
            if not (s.get("control_video_mp4") and s.get("hero_image")):
                errors.append(f"shots[{i}] ({key}): mode='ltx25_layout' requires 'control_video_mp4' (clay layout) and 'hero_image'")
            elif str(s.get("hero_image")).strip() == "chain_prev_last" and i == 0:
                errors.append(f"shots[{i}] ({key}): hero_image='chain_prev_last' requires a previous shot (cannot be used on shots[0])")
        if mode == "vace_matchcut" and not (s.get("frame_start") and s.get("frame_end")):
            errors.append(f"shots[{i}] ({key}): mode='vace_matchcut' requires 'frame_start' and 'frame_end'")
        if mode in ("i2v_a14b", "i2v_ti2v_5b") and not s.get("hero_image"):
            errors.append(f"shots[{i}] ({key}): mode={mode!r} requires 'hero_image'")
        if mode == "i2v_ti2v_5b" and s.get("last_image"):
            errors.append(
                f"shots[{i}] ({key}): mode='i2v_ti2v_5b' ignores 'last_image' (expand_timesteps=True in Diffusers); "
                "use mode='i2v_a14b' or 'vace_matchcut' for first+last frame anchoring."
            )
        ofps = s.get("out_fps")
        if ofps is not None and int(ofps) not in (24, 30, 60):
            errors.append(f"shots[{i}] ({key}): out_fps must be 24, 30, or 60, got {ofps!r}")
        gp = s.get("guidance_phases")
        if gp is not None and (not isinstance(gp, int) or gp < 1 or gp > 3):
            errors.append(f"shots[{i}] ({key}): guidance_phases must be an integer in [1, 3], got {gp!r}")
        if mode == "i2v_ttm" and not (s.get("hero_image") and s.get("guide_video_mp4")):
            errors.append(f"shots[{i}] ({key}): mode='i2v_ttm' requires 'hero_image' and a real 3D 'guide_video_mp4'")
    return errors


def shot_sha256(shot: dict[str, Any], asset_hashes: list[str]) -> str:
    mode = str(shot.get("mode") or "i2v_a14b")
    look = resolve_look(shot)
    has_ttm = (mode == "i2v_ttm") or (mode == "i2v_ti2v_5b" and bool(shot.get("guide_video_mp4")))
    tw, ts = resolve_ttm_indices(shot) if has_ttm else (None, None)
    payload = {
        "key": shot["key"],
        "mode": mode,
        "lora_preset": resolve_lora_preset(shot) if mode in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_depth_style", "vace_matchcut") else None,
        "scheduler": resolve_scheduler(shot) if mode in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b") else "unipc",
        "high_lora_weight": resolve_high_lora_weight(shot) if mode in ("i2v_a14b", "i2v_ttm") else None,
        "flow_shift": resolve_flow_shift(shot) if mode in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_depth_style", "vace_matchcut") else 5.0,
        "tweak_index": tw,
        "tstrong_index": ts,
        "ttm_union_frame0": bool(shot.get("ttm_union_frame0", True)) if has_ttm else None,
        "ttm_mask_dilate": int(shot.get("ttm_mask_dilate", 1)) if has_ttm else None,
        "guidance_phases": int(shot.get("guidance_phases", 2)) if mode == "ltx25_layout" else None,
        "tiled_phase2": shot.get("tiled_phase2") if mode == "ltx25_layout" else None,
        "look": look,
        "look_preset": _get_look_preset(look),
        "exhibit_b_safe": resolve_exhibit_b_safe(shot),
        "role": str(shot.get("role") or "framed_plate").strip(),
        "prompt": str(shot["prompt"]).strip(),
        "style_suffix": resolve_style_suffix(shot),
        "negative_prompt": resolve_negative_prompt(shot),
        "native_720p": resolve_native_720p(shot),
        "steps": resolve_steps(shot),
        "conditioning_scale": resolve_conditioning_scale(shot),
        "nag_scale": resolve_nag_scale(shot),
        "motion_amplitude": resolve_motion_amplitude(shot),
        "gpu_finish": bool(shot.get("gpu_finish", True)),
        "frames": int(shot.get("frames", default_frames_for_mode(mode))),
        "out_frames": shot.get("out_frames"),
        "out_fps": resolve_out_fps(shot),
        "seed": int(shot.get("seed", 42)),
        "asset_hashes": asset_hashes,
        "pipeline_ver": "rcp-v8.2-3d-directed-cinema",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def build_prompt(prompt: str, style_suffix: str | None = PAINTED_STYLE_SUFFIX) -> str:
    clean = str(prompt).strip().rstrip(".")
    return f"{clean}.{style_suffix}" if style_suffix else f"{clean}."


if app is not None:
    @app.cls(
        image=cinema_gpu_image,
        gpu="H100",
        timeout=1200,
        retries=0,
        scaledown_window=2,
        enable_memory_snapshot=True,
        volumes={CACHE_MOUNT: model_cache},
    )
    class CinemaH100Worker:
        """Memory-snapshotted H100 worker (deploy once via `modal deploy scripts/cinema_worker.py`)."""

        @modal.enter(snap=True)
        def _snapshot_imports(self) -> None:
            import imageio.v3  # noqa: F401
            import numpy  # noqa: F401
            import torch  # noqa: F401
            import torch.nn.functional  # noqa: F401
            from huggingface_hub import hf_hub_download  # noqa: F401
            from PIL import Image, ImageOps  # noqa: F401

            self._snapshotted = True

        @modal.enter(snap=False)
        def _post_snapshot_gpu_imports(self) -> None:
            from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanVACEPipeline  # noqa: F401
            from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler  # noqa: F401

        @modal.method()
        def render_batch(self, jobs: list[dict[str, Any]]) -> dict[str, Any]:
            return _run_batch_h100_impl(jobs, use_modal_volume=True)
else:
    CinemaH100Worker = None


def build_plate_encode_cmd(out_mp4: Path, fps: int, *, audio_src: Path | None = None, size: str = "1080x1920") -> list[str]:
    """FFmpeg command turning raw RGB frames on stdin (+ optional native LTX audio) into a delivery plate."""
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", size, "-r", str(fps), "-i", "-",
    ]
    has_audio = audio_src is not None and audio_src.is_file()
    if has_audio:
        cmd += ["-i", str(audio_src), "-map", "0:v:0", "-map", "1:a:0?"]
    cmd += [
        # Real bt709 conversion, not just the tag: untouched, FFmpeg encodes RGB as bt601 and every hue shifts
        "-vf", "scale=out_color_matrix=bt709:out_range=tv",
        "-c:v", "libx264", "-preset", "fast", "-crf", "15",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    ]
    if has_audio:
        # Pad short native audio with silence: bare -shortest would cut the picture's last frames instead
        cmd += ["-af", "apad", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest"]
    return [*cmd, "-movflags", "+faststart", str(out_mp4)]


def _run_batch_h100_impl(
    jobs: list[dict[str, Any]],
    *,
    cache_dir: str | None = None,
    use_modal_volume: bool = True,
) -> dict[str, Any]:
    """Host-agnostic Wan2.2 (A14B / TTM / TI2V-5B) + Wan2.1-VACE + MIT NAG + RIFE 30/60fps + GPU Look Finish."""
    import gc, subprocess, tempfile, types, urllib.request, zipfile
    import imageio.v3 as iio
    import numpy as np
    import torch
    import torch.nn.functional as F
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanVACEPipeline
    from diffusers.schedulers.scheduling_flow_match_euler_discrete import FlowMatchEulerDiscreteScheduler
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from huggingface_hub import hf_hub_download
    from PIL import Image, ImageOps

    t0 = time.perf_counter()
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    gpu_tier = detect_gpu_tier()
    bf16_ok = bool(torch.cuda.is_available() and torch.cuda.is_bf16_supported() and gpu_tier["dtype"] == "bfloat16")
    model_dtype = torch.bfloat16 if bf16_ok else torch.float16
    print(f"[cinema-gpu] tier={gpu_tier['tier']} vram={gpu_tier['vram_gb']}GB dtype={model_dtype} offload={gpu_tier['offload']}", flush=True)

    active_modal_vol = bool(use_modal_volume and modal is not None and model_cache is not None)
    cache_root = Path(cache_dir or (CACHE_MOUNT if active_modal_vol else (os.environ.get("RCP_CACHE_DIR") or str(Path.home() / ".cache" / "rcp_cinema"))))
    cache_root.mkdir(parents=True, exist_ok=True)
    if active_modal_vol:
        model_cache.reload()
    before_count = sum(1 for _ in cache_root.rglob("*") if _.is_file()) if cache_root.exists() else 0

    class _NAGCrossAttnProcessor:
        """MIT Normalized Attention Guidance (arXiv:2505.21179) for CFG-free 4-6 step LightX2V models."""

        def __init__(self, neg_embeds: torch.Tensor | None = None, nag_scale: float = 3.5, nag_tau: float = 2.5, nag_alpha: float = 0.25):
            self.neg_embeds = neg_embeds
            self.nag_scale = float(nag_scale)
            self.nag_tau = float(nag_tau)
            self.nag_alpha = float(nag_alpha)

        def __call__(self, attn, hidden_states, encoder_hidden_states=None, attention_mask=None, rotary_emb=None):
            if encoder_hidden_states is None:
                encoder_hidden_states = hidden_states
            encoder_hidden_states_img = None
            if getattr(attn, "add_k_proj", None) is not None and encoder_hidden_states.shape[1] > 512:
                img_len = encoder_hidden_states.shape[1] - 512
                encoder_hidden_states_img = encoder_hidden_states[:, :img_len]
                encoder_hidden_states = encoder_hidden_states[:, img_len:]

            q = attn.to_q(hidden_states)
            k = attn.to_k(encoder_hidden_states)
            v = attn.to_v(encoder_hidden_states)
            if getattr(attn, "norm_q", None) is not None:
                q = attn.norm_q(q)
            if getattr(attn, "norm_k", None) is not None:
                k = attn.norm_k(k)
            qh = q.unflatten(2, (attn.heads, -1)).transpose(1, 2)
            kh = k.unflatten(2, (attn.heads, -1)).transpose(1, 2)
            vh = v.unflatten(2, (attn.heads, -1)).transpose(1, 2)

            hidden_states_img = None
            if encoder_hidden_states_img is not None:
                ki = attn.add_k_proj(encoder_hidden_states_img)
                if getattr(attn, "norm_added_k", None) is not None:
                    ki = attn.norm_added_k(ki)
                vi = attn.add_v_proj(encoder_hidden_states_img)
                ki = ki.unflatten(2, (attn.heads, -1)).transpose(1, 2)
                vi = vi.unflatten(2, (attn.heads, -1)).transpose(1, 2)
                hidden_states_img = F.scaled_dot_product_attention(qh, ki, vi, attn_mask=None, dropout_p=0.0, is_causal=False)
                hidden_states_img = hidden_states_img.transpose(1, 2).flatten(2, 3).type_as(q)

            out_pos = F.scaled_dot_product_attention(qh, kh, vh, attn_mask=attention_mask, dropout_p=0.0, is_causal=False)
            out_pos = out_pos.transpose(1, 2).flatten(2, 3).type_as(q)

            if self.neg_embeds is not None and self.nag_scale > 1.0 and self.neg_embeds.shape[-1] == encoder_hidden_states.shape[-1]:
                neg = self.neg_embeds.to(device=encoder_hidden_states.device, dtype=encoder_hidden_states.dtype)
                if neg.shape[0] != encoder_hidden_states.shape[0]:
                    neg = neg.expand(encoder_hidden_states.shape[0], -1, -1)
                kn = attn.to_k(neg)
                if getattr(attn, "norm_k", None) is not None:
                    kn = attn.norm_k(kn)
                vn = attn.to_v(neg)
                knh = kn.unflatten(2, (attn.heads, -1)).transpose(1, 2)
                vnh = vn.unflatten(2, (attn.heads, -1)).transpose(1, 2)
                out_neg = F.scaled_dot_product_attention(qh, knh, vnh, attn_mask=attention_mask, dropout_p=0.0, is_causal=False)
                out_neg = out_neg.transpose(1, 2).flatten(2, 3).type_as(out_pos)

                g = out_pos * self.nag_scale - out_neg * (self.nag_scale - 1.0)
                np_norm = torch.norm(out_pos.float(), p=1, dim=-1, keepdim=True)
                ng_norm = torch.norm(g.float(), p=1, dim=-1, keepdim=True)
                ratio = torch.nan_to_num(ng_norm / (np_norm + 1e-7), nan=10.0)
                clamped = torch.where(ratio > self.nag_tau, (g.float() / (ng_norm + 1e-7)) * np_norm * self.nag_tau, g.float()).type_as(out_pos)
                out = clamped * self.nag_alpha + out_pos * (1.0 - self.nag_alpha)
            else:
                out = out_pos

            if hidden_states_img is not None:
                out = out + hidden_states_img
            out = attn.to_out[0](out)
            out = attn.to_out[1](out)
            return out

    def _install_nag(pipe, neg_text: str, raw_neg: Any = None) -> list[_NAGCrossAttnProcessor]:
        procs: list[_NAGCrossAttnProcessor] = []
        try:
            if raw_neg is None:
                with torch.no_grad():
                    raw_neg = pipe.encode_prompt(
                        prompt=neg_text, do_classifier_free_guidance=False,
                        num_videos_per_prompt=1, max_sequence_length=512,
                    )[0].detach()
            else:
                raw_neg = raw_neg.detach()
            for tr in (getattr(pipe, "transformer", None), getattr(pipe, "transformer_2", None)):
                if tr is None:
                    continue
                ce = getattr(tr, "condition_embedder", None)
                te = getattr(ce, "text_embedder", None) if ce is not None else None
                if te is None:
                    continue
                with torch.no_grad():
                    p0 = next(te.parameters())
                    proj_neg = te(raw_neg.to(device=p0.device, dtype=p0.dtype)).detach().to("cpu")
                proc = _NAGCrossAttnProcessor(neg_embeds=proj_neg, nag_scale=0.0)
                attached = 0
                for name, mod in tr.named_modules():
                    if name.endswith(".attn2") and hasattr(mod, "set_processor"):
                        mod.set_processor(proc)
                        attached += 1
                if attached:
                    procs.append(proc)
        except Exception as exc:
            print(f"[nag] skipped gracefully ({exc})")
        return procs

    def _place_pipe(pipe, *, allow_direct: bool) -> bool:
        """Place pipeline on CUDA or enable proven VRAM-tier offload; returns True if fully resident on CUDA.

        UMT5-XXL (~11.5 GB) requires leaf-level offloading (~0.6 GB peak VRAM) on 16 GB T4, while Wan
        transformers stream asynchronously at block level (~2-5 GB peak VRAM, 5-10x faster than sequential offload).
        """
        os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
        if allow_direct and gpu_tier["allow_direct_vram"]:
            try:
                pipe.to("cuda")
                return True
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
        if gpu_tier["tier"] in ("l4_24gb", "t4_16gb", "low_vram"):
            try:
                from diffusers.hooks import apply_group_offloading

                # Diffusers async CUDA streams require num_blocks_per_group=1 and pin full transformer weights
                # in host RAM (~2x peak RAM). Disable use_stream on <72 GiB RAM VMs (e.g. 50 GiB Colab T4/L4)
                # so 14B/VACE models never trigger the Linux cgroup OOM killer.
                host_ram_gb = 0.0
                try:
                    for ln in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                        if ln.startswith("MemTotal:"):
                            host_ram_gb = float(ln.split()[1]) / (1024.0 * 1024.0)
                            break
                except OSError:
                    host_ram_gb = 128.0
                use_async_stream = bool(host_ram_gb >= 72.0)
                n_blk = 1
                te = getattr(pipe, "text_encoder", None)
                if te is not None:
                    apply_group_offloading(
                        te,
                        onload_device=torch.device("cuda"),
                        offload_device=torch.device("cpu"),
                        offload_type="leaf_level",
                    )
                for tr_attr in ("transformer", "transformer_2"):
                    tr = getattr(pipe, tr_attr, None)
                    if tr is not None:
                        apply_group_offloading(
                            tr,
                            onload_device=torch.device("cuda"),
                            offload_device=torch.device("cpu"),
                            offload_type="block_level",
                            num_blocks_per_group=n_blk,
                            use_stream=use_async_stream,
                        )
                if getattr(pipe, "vae", None) is not None:
                    pipe.vae.to("cuda")
                print(
                    f"[cinema-gpu] enabled leaf-level text_encoder + block-level transformer offload "
                    f"(blocks/group={n_blk}, use_stream={use_async_stream}, host_ram={host_ram_gb:.0f}GB)",
                    flush=True,
                )
                return False
            except Exception as exc:
                print(f"[cinema-gpu] group_offload fallback ({exc})", flush=True)
        if gpu_tier["offload"] == "sequential_cpu" and hasattr(pipe, "enable_sequential_cpu_offload"):
            pipe.enable_sequential_cpu_offload()
            return False
        pipe.enable_model_cpu_offload()
        return False

    raw_clips: dict[str, tuple[list[np.ndarray], float, int | None, bool]] = {}
    raw_audio_sources: dict[str, Path] = {}
    timings: dict[str, float] = {}
    vace_jobs = [j for j in jobs if j["mode"] in ("vace_matchcut", "vace_depth_style")]
    a14b_jobs = [j for j in jobs if j["mode"] in ("i2v_a14b", "i2v_ttm")]
    ti2v_5b_jobs = [j for j in jobs if j["mode"] == "i2v_ti2v_5b"]
    ltx25_jobs = [j for j in jobs if j["mode"] == "ltx25_layout"]

    def _to_u8(frames_seq) -> list[np.ndarray]:
        return [
            f if isinstance(f, np.ndarray) and f.dtype == np.uint8
            else np.clip(np.asarray(f) * 255.0, 0, 255).astype(np.uint8)
            for f in frames_seq
        ]

    def _sample_video_frames(mp4_bytes: bytes, tag: str, n_f: int, w: int, h: int, *, gray: bool = False) -> list[np.ndarray]:
        vp = tmp / f"{tag}.mp4"
        vp.write_bytes(mp4_bytes)
        src = [Image.fromarray(f).convert("L" if gray else "RGB") for f in iio.imiter(str(vp), plugin="FFMPEG")]
        if not src:
            raise RuntimeError(f"Empty video decoded for {tag}")
        idxs = [int(round(i * (len(src) - 1) / max(1, n_f - 1))) for i in range(n_f)]
        return [np.asarray(src[i].resize((w, h), Image.Resampling.BILINEAR if gray else Image.Resampling.LANCZOS)) for i in idxs]

    def _attach_ttm_guidance(
        pipe,
        job: dict[str, Any],
        call_kw: dict[str, Any],
        *,
        n_f: int,
        w: int,
        h: int,
        direct_vram: bool,
        lock_frame0: bool = False,
    ) -> None:
        """Attach training-free ICLR 2026 Time-to-Move Dual-Clock Denoising latents & callback (shared by i2v_ttm & i2v_ti2v_5b)."""
        g_frames = _sample_video_frames(job["guide_bytes"], f"{job['key']}_guide", n_f, w, h, gray=False)
        vid_np = np.stack(g_frames, axis=0).astype(np.float32) / 127.5 - 1.0  # (F, H, W, 3) in [-1, 1]
        vid_t = torch.from_numpy(vid_np).permute(3, 0, 1, 2).unsqueeze(0).to(device="cuda", dtype=torch.float32)
        pipe.vae.to("cuda")
        with torch.no_grad():
            z_raw = pipe.vae.encode(vid_t).latent_dist.mode().float()
        del vid_t
        if not direct_vram and not lock_frame0:
            pipe.vae.to("cpu")
        torch.cuda.empty_cache()
        l_mean = torch.tensor(pipe.vae.config.latents_mean, device="cuda", dtype=torch.float32).view(1, z_raw.shape[1], 1, 1, 1)
        l_std = (1.0 / torch.tensor(pipe.vae.config.latents_std, device="cuda", dtype=torch.float32)).view(1, z_raw.shape[1], 1, 1, 1)
        z_w_f32 = (z_raw - l_mean) * l_std
        _, _, t_lat, h_lat, w_lat = z_w_f32.shape

        if job.get("mask_bytes"):
            m_frames = _sample_video_frames(job["mask_bytes"], f"{job['key']}_mask", n_f, w, h, gray=True)
            m_np = np.stack(m_frames, axis=0).astype(np.float32) / 255.0
            mask_np = build_ttm_latent_mask_np(
                m_np, t_lat, h_lat, w_lat,
                union_frame0=bool(job.get("ttm_union_frame0", True)),
                dilate_cells=int(job.get("ttm_mask_dilate", 1)),
            )
            mask_lat = torch.from_numpy(mask_np).to(device="cuda", dtype=torch.float32)
        else:
            mask_lat = torch.ones((1, 1, t_lat, h_lat, w_lat), device="cuda", dtype=torch.float32)

        eps_f32 = torch.randn(
            z_w_f32.shape, generator=torch.Generator(device="cuda").manual_seed(int(job["seed"])),
            device="cuda", dtype=torch.float32,
        )
        tw_idx = int(job.get("tweak_index", 2))
        ts_idx = int(job.get("tstrong_index", 6))

        def _ttm_step_cb(cb_pipe, step_idx, timestep, callback_kwargs):
            lat = callback_kwargs["latents"]
            sigmas = cb_pipe.scheduler.sigmas
            nxt = step_idx + 1
            if nxt < len(sigmas) and step_idx < ts_idx:
                s_next = sigmas[nxt].to(device=lat.device, dtype=torch.float32)
                z_w_next = (1.0 - s_next) * z_w_f32.to(lat.device) + s_next * eps_f32.to(lat.device)
                lat_f32 = lat.float()
                taper = 0.5 if (step_idx == ts_idx - 1 and ts_idx > tw_idx + 1) else 1.0
                if step_idx < tw_idx:
                    blended = z_w_next if taper >= 0.99 else ((1.0 - taper) * lat_f32 + taper * z_w_next)
                else:
                    m = mask_lat.to(lat.device) * taper
                    blended = (1.0 - m) * lat_f32 + m * z_w_next
                if lock_frame0:
                    blended[:, :, 0:1] = lat_f32[:, :, 0:1]
                    # Soften latent frame-1 boundary so slight hero-vs-guide offsets ease in smoothly instead of snapping
                    if blended.shape[2] > 1:
                        blended[:, :, 1:2] = 0.45 * lat_f32[:, :, 1:2] + 0.55 * blended[:, :, 1:2]
                callback_kwargs["latents"] = blended.to(lat.dtype)
                if hasattr(cb_pipe.scheduler, "lower_order_nums"):
                    cb_pipe.scheduler.lower_order_nums = 0
            return callback_kwargs

        call_kw["latents"] = eps_f32.to(model_dtype)
        call_kw["callback_on_step_end"] = _ttm_step_cb
        call_kw["callback_on_step_end_tensor_inputs"] = ["latents"]

    def _configure_scheduler(target_pipe, sched_name: str, shift_val: float) -> None:
        if str(sched_name or "unipc").strip().lower() == "euler":
            target_pipe.scheduler = FlowMatchEulerDiscreteScheduler(num_train_timesteps=1000, shift=float(shift_val))
        else:
            target_pipe.scheduler = UniPCMultistepScheduler.from_config(target_pipe.scheduler.config, flow_shift=float(shift_val))

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        # 1) Wan2.2-I2V-A14B (i2v_a14b & training-free ICLR 2026 i2v_ttm Dual-Clock Denoising)
        if a14b_jobs:
            tl = time.perf_counter()
            vae = AutoencoderKLWan.from_pretrained(WAN22_A14B_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanImageToVideoPipeline.from_pretrained(WAN22_A14B_ID, vae=vae, torch_dtype=model_dtype)
            presets_needed = {str(j.get("lora_preset") or "slowmo_fix") for j in a14b_jobs}
            loaded_presets: set[str] = set()

            def _load_wan_lora_safe(lora_path: str, *, adapter_name: str, load_into_transformer_2: bool = False) -> None:
                try:
                    pipe.load_lora_weights(lora_path, adapter_name=adapter_name, load_into_transformer_2=load_into_transformer_2)
                except ValueError as exc:
                    if "state_dict" not in str(exc):
                        raise
                    from safetensors.torch import load_file as _st_load
                    raw_sd = _st_load(lora_path)
                    clean_sd = {
                        k: v for k, v in raw_sd.items()
                        if not k.endswith((".diff", ".diff_b"))
                        and not (
                            k.endswith(".alpha")
                            and k.removeprefix("diffusion_model.").startswith(("text_embedding.", "time_embedding.", "time_projection.", "head."))
                        )
                    }
                    print(
                        f"[lora] filtered {len(raw_sd) - len(clean_sd)} non-PEFT keys from "
                        f"{Path(lora_path).name} -> loading {len(clean_sd)} PEFT keys"
                    )
                    pipe.load_lora_weights(clean_sd, adapter_name=adapter_name, load_into_transformer_2=load_into_transformer_2)

            if "slowmo_fix" in presets_needed:
                s_hi = hf_hub_download(repo_id=SLOWMO_FIX_REPO, filename=SLOWMO_FIX_HIGH)
                s_lo = hf_hub_download(repo_id=SLOWMO_FIX_REPO, filename=SLOWMO_FIX_LOW)
                _load_wan_lora_safe(s_hi, adapter_name="slowmo_high")
                _load_wan_lora_safe(s_lo, adapter_name="slowmo_low", load_into_transformer_2=True)
                loaded_presets.add("slowmo_fix")
            if "lightx2v_1022" in presets_needed:
                l_hi = hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_HIGH)
                l_lo = hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
                _load_wan_lora_safe(l_hi, adapter_name="l1022_high")
                _load_wan_lora_safe(l_lo, adapter_name="l1022_low", load_into_transformer_2=True)
                loaded_presets.add("lightx2v_1022")
            if hasattr(pipe.vae, "enable_tiling"):
                pipe.vae.enable_tiling()

            direct_vram = _place_pipe(pipe, allow_direct=all(not j.get("native_720p", False) for j in a14b_jobs))
            active_a14b_neg: str | None = None
            nag_procs: list[_NAGCrossAttnProcessor] = []
            timings["a14b_load_s"] = round(time.perf_counter() - tl, 1)

            orig_prepare_latents = pipe.prepare_latents
            active_motion_amp = [1.0]

            def _painter_prepare_latents(*args, **kwargs):
                res = orig_prepare_latents(*args, **kwargs)
                amp = float(active_motion_amp[0])
                if abs(amp - 1.0) > 1e-3 and isinstance(res, tuple) and len(res) >= 2 and torch.is_tensor(res[1]) and res[1].ndim == 5 and res[1].shape[2] > 1:
                    cond = res[1].clone()
                    c_lat = cond[:, -16:] if cond.shape[1] >= 16 else cond
                    base = c_lat[:, :, 0:1]
                    diff = c_lat[:, :, 1:] - base
                    diff_mean = diff.mean(dim=(1, 3, 4), keepdim=True)
                    scaled = (diff - diff_mean) * amp + diff_mean
                    new_sub = torch.clamp(base + scaled, -6.0, 6.0)
                    if cond.shape[1] >= 16:
                        cond[:, -16:, 1:] = new_sub
                    else:
                        cond[:, :, 1:] = new_sub
                    return (res[0], cond) + res[2:]
                return res

            pipe.prepare_latents = _painter_prepare_latents

            for j in a14b_jobs:
                tg = time.perf_counter()
                w, h = (720, 1280) if j.get("native_720p") else (480, 832)
                n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                lp = str(j.get("lora_preset") or "slowmo_fix")
                n_steps = int(j.get("steps") or (24 if lp == "base_hq" else 6))
                f_shift = float(j.get("flow_shift") or (5.0 if j.get("native_720p") else (3.5 if lp == "base_hq" else 8.0)))
                sched_name = str(j.get("scheduler") or ("unipc" if lp == "base_hq" else "euler"))
                _configure_scheduler(pipe, sched_name, f_shift)

                if lp == "base_hq":
                    if loaded_presets and hasattr(pipe, "disable_lora"):
                        pipe.disable_lora()
                    hi_w = 0.0
                    cfg_hi, cfg_lo = 3.5, 3.5
                else:
                    if hasattr(pipe, "enable_lora"):
                        pipe.enable_lora()
                    hi_w = float(j.get("high_lora_weight", 0.75))
                    if lp == "slowmo_fix":
                        pipe.set_adapters(["slowmo_high", "slowmo_low"], adapter_weights=[hi_w, 1.0])
                    else:
                        pipe.set_adapters(["l1022_high", "l1022_low"], adapter_weights=[hi_w, 1.0])
                    cfg_hi, cfg_lo = 1.0, 1.0

                active_motion_amp[0] = 1.0 if (j["mode"] == "i2v_ttm" or lp == "base_hq") else float(j.get("motion_amplitude", 1.08))
                neg_text = str(j.get("negative_prompt") or PAINTED_NEG)
                nag_s = float(j.get("nag_scale", 0.0 if lp == "base_hq" else 3.5))
                if nag_s > 1.0 and neg_text != active_a14b_neg:
                    nag_procs = _install_nag(pipe, neg_text)
                    active_a14b_neg = neg_text
                for p in nag_procs:
                    p.nag_scale = nag_s
                img = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                kw: dict[str, Any] = dict(
                    image=img, prompt=j["prompt"], negative_prompt=neg_text,
                    height=h, width=w, num_frames=n_f, num_inference_steps=n_steps,
                    guidance_scale=cfg_hi, guidance_scale_2=cfg_lo,
                    generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                )
                if j.get("last_bytes"):
                    kw["last_image"] = ImageOps.fit(Image.open(io.BytesIO(j["last_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)

                # Training-free ICLR 2026 Time-to-Move (TTM) Dual-Clock Denoising (Apache-2.0, 0.00 GB diffusion weights)
                if j["mode"] == "i2v_ttm":
                    if not j.get("guide_bytes"):
                        raise ValueError(f"i2v_ttm job {j['key']!r} missing real 3D guide_bytes")
                    _attach_ttm_guidance(pipe, j, kw, n_f=n_f, w=w, h=h, direct_vram=direct_vram, lock_frame0=False)

                try:
                    out = pipe(**kw).frames[0]
                except torch.cuda.OutOfMemoryError:
                    torch.cuda.empty_cache()
                    pipe.enable_model_cpu_offload()
                    direct_vram = False
                    kw["generator"] = torch.Generator(device="cuda").manual_seed(int(j["seed"]))
                    out = pipe(**kw).frames[0]
                dt = round(time.perf_counter() - tg, 1)
                timings[f"gen_{j['key']}_s"] = dt
                print(
                    f"[{j['mode']}] {j['key']} ({w}x{h} {n_f}f {n_steps}st lp={lp} sched={sched_name} "
                    f"hi_w={hi_w} shift={f_shift}) generated in {dt}s",
                    flush=True,
                )
                raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False)
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 1b) Wan2.2-TI2V-5B (Apache-2.0, T4-16GB friendly dense 5B native 720p I2V + optional Blender 3D TTM Dual-Clock!)
        if ti2v_5b_jobs:
            tl = time.perf_counter()
            vae = AutoencoderKLWan.from_pretrained(WAN22_TI2V_5B_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanImageToVideoPipeline.from_pretrained(WAN22_TI2V_5B_ID, vae=vae, torch_dtype=model_dtype)
            if hasattr(pipe.vae, "enable_tiling"):
                pipe.vae.enable_tiling()
            if hasattr(pipe.vae, "enable_slicing"):
                pipe.vae.enable_slicing()
            direct_5b = _place_pipe(pipe, allow_direct=True)
            timings["ti2v_5b_load_s"] = round(time.perf_counter() - tl, 1)

            for j in ti2v_5b_jobs:
                tg = time.perf_counter()
                is_720 = bool(j.get("native_720p", True))
                w, h = (704, 1280) if is_720 else (480, 832)
                n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                n_steps = int(j.get("steps") or 32)
                f_shift = float(j.get("flow_shift") or (5.0 if is_720 else 3.0))
                sched_name = str(j.get("scheduler") or "unipc")
                _configure_scheduler(pipe, sched_name, f_shift)
                neg_text = str(j.get("negative_prompt") or PAINTED_NEG)
                img = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                kw5: dict[str, Any] = dict(
                    image=img, prompt=j["prompt"], negative_prompt=neg_text,
                    height=h, width=w, num_frames=n_f, num_inference_steps=n_steps,
                    guidance_scale=5.0,
                    generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                )
                if j.get("guide_bytes"):
                    _attach_ttm_guidance(pipe, j, kw5, n_f=n_f, w=w, h=h, direct_vram=direct_5b, lock_frame0=True)

                out = pipe(**kw5).frames[0]
                dt = round(time.perf_counter() - tg, 1)
                timings[f"gen_{j['key']}_s"] = dt
                print(
                    f"[i2v_ti2v_5b] {j['key']} ({w}x{h} {n_f}f {n_steps}st sched={sched_name} "
                    f"shift={f_shift} ttm={bool(j.get('guide_bytes'))}) generated in {dt}s",
                    flush=True,
                )
                raw_clips[j["key"]] = (_to_u8(out), 24.0, j.get("out_frames"), False)
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 2) Wan2.1-VACE-14B (base_hq 20st CFG=5.0 OR LightX2V 6st CFG=1.0 + NAG) for vace_depth_style & vace_matchcut
        if vace_jobs:
            tl = time.perf_counter()
            # Phase 1: pre-encode prompts and unload UMT5-XXL (~11 GiB RAM) BEFORE loading the VACE transformer
            # so 50 GiB RAM Colab VMs (T4/L4/A100) stay cleanly under system RAM limits with zero quality loss.
            # On 16 GB T4 (vram < 22 GB), auto-select official Apache-2.0 Wan2.1-VACE-1.3B (3.3 GiB FP16, 100% GPU-resident)
            # instead of streaming 32 GiB of 14B weights across Turing PCIe (>8 min/step).
            vace_src = os.environ.get("RCP_VACE_MODEL_ID") or (
                VACE_MODEL_ID if float(gpu_tier["vram_gb"]) >= 22.0 else VACE_MODEL_1_3B_ID
            )
            vace_is_1_3b = ("1.3b" in str(vace_src).lower())
            print(f"[vace] selected model={vace_src} (1.3B={vace_is_1_3b}, vram={gpu_tier['vram_gb']}GB)", flush=True)
            vace_embeds: dict[str, tuple[Any, Any]] = {}
            te_mod = None
            if float(gpu_tier["vram_gb"]) >= 14.0:
                try:
                    from transformers import UMT5EncoderModel
                    te_mod = UMT5EncoderModel.from_pretrained(
                        vace_src, subfolder="text_encoder", torch_dtype=model_dtype,
                        device_map={"": 0}, low_cpu_mem_usage=True,
                    )
                except Exception as exc:
                    print(f"[vace] direct CUDA text_encoder fallback ({exc})", flush=True)
                    te_mod = None
            te_pipe = WanVACEPipeline.from_pretrained(
                vace_src, transformer=None, vae=None,
                **({"text_encoder": te_mod} if te_mod is not None else {}),
                torch_dtype=model_dtype,
            )
            if te_mod is None:
                _place_pipe(te_pipe, allow_direct=bool(gpu_tier["vram_gb"] >= 20.0))
            with torch.no_grad():
                for j in vace_jobs:
                    neg_t = str(j.get("negative_prompt") or PAINTED_NEG)
                    pe, ne = te_pipe.encode_prompt(
                        prompt=j["prompt"], negative_prompt=neg_t,
                        do_classifier_free_guidance=True, max_sequence_length=512,
                        device=torch.device("cuda"), dtype=model_dtype,
                    )
                    vace_embeds[j["key"]] = (pe.detach().cpu(), ne.detach().cpu())
            del te_pipe, te_mod
            gc.collect()
            torch.cuda.empty_cache()

            # Phase 2: load VAE + VACE transformer only (text_encoder=None saves ~11 GiB host RAM)
            vae = AutoencoderKLWan.from_pretrained(vace_src, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanVACEPipeline.from_pretrained(
                vace_src, vae=vae, text_encoder=None, tokenizer=None, torch_dtype=model_dtype,
            )
            needs_vace_lora = (not vace_is_1_3b) and any(str(j.get("lora_preset") or "lightx2v_1022") != "base_hq" for j in vace_jobs)
            if needs_vace_lora:
                pipe.load_lora_weights(hf_hub_download(repo_id=LIGHTX2V_VACE_REPO, filename=LIGHTX2V_VACE_FILE), adapter_name="lightx2v")
                pipe.set_adapters(["lightx2v"], adapter_weights=[1.0])
            if hasattr(pipe.vae, "enable_tiling"):
                pipe.vae.enable_tiling()
            if vace_is_1_3b:
                pipe.to("cuda")
                print("[cinema-gpu] Wan2.1-VACE-1.3B placed directly on CUDA (~3.8 GiB, zero CPU offload)", flush=True)
            else:
                _place_pipe(pipe, allow_direct=bool(gpu_tier["vram_gb"] >= 70.0))
            active_neg: str | None = None
            nag_procs = []
            timings["vace_load_s"] = round(time.perf_counter() - tl, 1)

            for j in vace_jobs:
                tg = time.perf_counter()
                w, h = (720, 1280) if (j.get("native_720p") and not vace_is_1_3b) else (480, 832)
                lp = "base_hq" if vace_is_1_3b else str(j.get("lora_preset") or "lightx2v_1022")
                is_hq = (lp == "base_hq")
                if needs_vace_lora:
                    if is_hq and hasattr(pipe, "disable_lora"):
                        pipe.disable_lora()
                    elif not is_hq and hasattr(pipe, "enable_lora"):
                        pipe.enable_lora()
                f_shift = float(j.get("flow_shift") or 5.0)
                _configure_scheduler(pipe, "unipc", f_shift)
                c_scale = float(j.get("conditioning_scale", 0.88 if j["mode"] == "vace_depth_style" else 1.0))
                n_steps = int(j.get("steps") or (20 if is_hq else 6))
                cfg_s = 5.0 if is_hq else 1.0
                neg_text = str(j.get("negative_prompt") or PAINTED_NEG)
                pe_cpu, ne_cpu = vace_embeds[j["key"]]
                pe_dev = pe_cpu.to(device="cuda", dtype=model_dtype)
                ne_dev = ne_cpu.to(device="cuda", dtype=model_dtype)
                nag_s = 0.0 if is_hq else float(j.get("nag_scale", 3.5))
                if nag_s > 1.0 and neg_text != active_neg:
                    nag_procs = _install_nag(pipe, neg_text, raw_neg=ne_cpu)
                    active_neg = neg_text
                for p in nag_procs:
                    p.nag_scale = nag_s
                if j["mode"] == "vace_matchcut":
                    n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                    img_a = ImageOps.fit(Image.open(io.BytesIO(j["frame_start_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    img_b = ImageOps.fit(Image.open(io.BytesIO(j["frame_end_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    extra_refs = [ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS) for b in (j.get("ref_bytes") or [])]
                    gray = Image.new("RGB", (w, h), (128, 128, 128))
                    bm, wm = Image.new("L", (w, h), 0), Image.new("L", (w, h), 255)
                    out = pipe(
                        video=[img_a] + [gray] * (n_f - 2) + [img_b],
                        mask=[bm] + [wm] * (n_f - 2) + [bm],
                        reference_images=([img_a, img_b] + extra_refs)[:3],
                        prompt_embeds=pe_dev,
                        negative_prompt_embeds=ne_dev if cfg_s > 1.0 else None,
                        height=h, width=w, num_frames=n_f, num_inference_steps=n_steps,
                        guidance_scale=cfg_s, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    ).frames[0]
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, int(j.get("out_frames") or 41), True)
                else:  # vace_depth_style
                    cp = tmp / f"{j['key']}_ctrl.mp4"
                    cp.write_bytes(j["control_bytes"])
                    src_c = [Image.fromarray(f).convert("RGB") for f in iio.imiter(str(cp), plugin="FFMPEG")]
                    n_f = ((min(len(src_c), int(j["frames"])) - 1) // 4) * 4 + 1
                    idxs = [int(round(i * (len(src_c) - 1) / max(1, n_f - 1))) for i in range(n_f)]
                    c_frames = [src_c[i].resize((w, h), Image.Resampling.LANCZOS) for i in idxs]
                    wm = Image.new("L", (w, h), 255)
                    hero_ref = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    extra_refs = [ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS) for b in (j.get("ref_bytes") or [])]
                    out = pipe(
                        video=c_frames, mask=[wm] * len(c_frames), reference_images=([hero_ref] + extra_refs)[:3],
                        prompt_embeds=pe_dev,
                        negative_prompt_embeds=ne_dev if cfg_s > 1.0 else None,
                        height=h, width=w, num_frames=len(c_frames), num_inference_steps=n_steps,
                        guidance_scale=cfg_s, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    ).frames[0]
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False)
                dt = round(time.perf_counter() - tg, 1)
                timings[f"gen_{j['key']}_s"] = dt
                print(
                    f"[vace] {j['key']} ({j['mode']} {w}x{h} {n_steps}st lp={lp} cfg={cfg_s} shift={f_shift} cs={c_scale}) generated in {dt}s",
                    flush=True,
                )
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 2b) Lightricks LTX-2.5 22B + IC-LoRA Layout-To-Render:
        #     - <22GB GPUs (Colab T4 --high-mem) or RCP_LTX25_BACKEND=wangp -> WanGP INT8 ConvRot (zero HF_TOKEN, ~7m/beat)
        #     - >=22GB GPUs (A100/L4/H100) -> native ltx_pipelines.ic_lora (with --offload disk / --tile RAM/VRAM guards)
        if ltx25_jobs:
            tl = time.perf_counter()
            vram_gb = float(gpu_tier["vram_gb"])
            try:
                _mem_kb = next(int(ln.split()[1]) for ln in Path("/proc/meminfo").read_text().splitlines() if ln.startswith("MemTotal:"))
                ltx_host_ram_gb = _mem_kb / (1024.0 * 1024.0)
            except Exception:
                ltx_host_ram_gb = 80.0
            ltx_backend = (os.environ.get("RCP_LTX25_BACKEND") or ("wangp" if vram_gb < 22.0 else "ltx_pipelines")).strip().lower()
            ltx_py = os.environ.get("RCP_LTX25_PYTHON") or sys.executable

            if ltx_backend == "wangp":
                wangp_dir = Path(os.environ.get("RCP_WANGP_DIR") or (cache_root / "wangp"))
                ltx_py = ensure_wangp_env(wangp_dir, python_exe=os.environ.get("RCP_LTX25_PYTHON"))
                timings["ltx25_load_s"] = round(time.perf_counter() - tl, 1)

                fit_wh = (768, 1344) if vram_gb < 22.0 else (1088, 1920)
                for j in ltx25_jobs:
                    tg = time.perf_counter()
                    cp = tmp / f"{j['key']}_clay.mp4"
                    cp.write_bytes(j["control_bytes"])
                    hp = tmp / f"{j['key']}_f0.png"
                    if j.get("chain_from"):
                        prev_k = str(j["chain_from"])
                        if prev_k in raw_clips and len(raw_clips[prev_k][0]) > 0:
                            prev_im = Image.fromarray(raw_clips[prev_k][0][-1]).convert("RGB")
                        elif j.get("hero_bytes"):
                            prev_im = Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB")
                        else:
                            raise RuntimeError(f"Shot {j['key']!r} chain_from={prev_k!r} not found in raw_clips")
                        ImageOps.fit(prev_im, fit_wh, method=Image.Resampling.LANCZOS).save(hp)
                    else:
                        ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), fit_wh, method=Image.Resampling.LANCZOS).save(hp)
                    ep: Path | None = None
                    if j.get("end_frame_bytes"):
                        ep = tmp / f"{j['key']}_fend.png"
                        ImageOps.fit(Image.open(io.BytesIO(j["end_frame_bytes"])).convert("RGB"), fit_wh, method=Image.Resampling.LANCZOS).save(ep)
                    extra_kfs: list[Path] = []
                    for ri, rb in enumerate((j.get("ref_bytes") or [])[:2]):
                        rp = tmp / f"{j['key']}_ref{ri}.jpg"
                        ImageOps.fit(Image.open(io.BytesIO(rb)).convert("RGB"), fit_wh, method=Image.Resampling.LANCZOS).save(rp, quality=95)
                        extra_kfs.append(rp)
                    ag_path: Path | None = None
                    if j.get("audio_guide_bytes"):
                        ag_path = tmp / f"{j['key']}_audio_guide.wav"
                        ag_path.write_bytes(j["audio_guide_bytes"])
                    wgp_out = tmp / f"{j['key']}_wangp_out"
                    wgp_out.mkdir(parents=True, exist_ok=True)
                    cfg_path = tmp / f"{j['key']}_wangp.json"
                    job_cfg = build_wangp_ltx25_job(
                        prompt=j["prompt"],
                        clay_video=cp,
                        hero_frame=hp,
                        extra_keyframes=extra_kfs,
                        end_frame=ep,
                        audio_guide=ag_path,
                        guidance_phases=int(j.get("guidance_phases", 2)),
                        tiled_phase2=j.get("tiled_phase2"),
                        num_frames=int(j["frames"]),
                        width=fit_wh[0],
                        height=fit_wh[1],
                        seed=int(j["seed"]),
                        vram_gb=vram_gb,
                    )
                    cfg_path.write_text(json.dumps(job_cfg, indent=2) + "\n", encoding="utf-8")
                    cmd = build_wangp_ltx25_cmd(
                        python_exe=ltx_py,
                        wangp_dir=wangp_dir,
                        settings_json=cfg_path,
                        out_dir=wgp_out,
                        attention=os.environ.get("RCP_WANGP_ATTENTION", "sdpa"),
                    )
                    if bool(j.get("warm_only")):
                        proc = subprocess.Popen(cmd, cwd=str(wangp_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
                        assert proc.stdout is not None
                        warmed = False
                        saw_error = False
                        for line in proc.stdout:
                            print(line, end="", flush=True)
                            if "[ERROR]" in line:
                                saw_error = True
                            if any(tok in line for tok in ("Encoding Text Prompt:", "Starting generation", "Denoising", "  0%|")):
                                warmed = True
                                proc.terminate()
                                try:
                                    proc.wait(timeout=15)
                                except subprocess.TimeoutExpired:
                                    proc.kill()
                                break
                        rc = proc.wait()
                        if saw_error or not warmed:
                            raise RuntimeError(f"WanGP --warm-only aborted before model weights loaded (rc={rc}, saw_error={saw_error})")
                        print(f"[ltx25_layout:wangp] Warmed weights cleanly in {round(time.perf_counter() - tl, 1)}s", flush=True)
                        return {"clips": {}, "gpu_finished_keys": [], "gpu_tier": gpu_tier["tier"], "timings": timings, "elapsed_s": round(time.perf_counter() - t0, 2)}
                    subprocess.run(cmd, cwd=str(wangp_dir), check=True)
                    mp4s = sorted(wgp_out.glob("*.mp4"), key=lambda p: p.stat().st_mtime)
                    if not mp4s:
                        raise RuntimeError(f"WanGP LTX-2.5 produced no MP4 for {j['key']!r}")
                    dec = [np.asarray(f) for f in iio.imiter(str(mp4s[-1]), plugin="FFMPEG")]
                    if not dec:
                        raise RuntimeError(f"WanGP LTX-2.5 produced empty video for {j['key']!r}")
                    dt = round(time.perf_counter() - tg, 1)
                    timings[f"gen_{j['key']}_s"] = dt
                    print(
                        f"[ltx25_layout:wangp] {j['key']} ({len(dec)}f@24fps {job_cfg['resolution']} vpt={job_cfg['video_prompt_type']} end={'yes' if ep else 'no'}) generated in {dt}s",
                        flush=True,
                    )
                    raw_clips[j["key"]] = (_to_u8(dec), 24.0, j.get("out_frames"), False)
                    raw_audio_sources[j["key"]] = mp4s[-1]
            else:
                ltx_dir = cache_root / "ltx25"
                ltx_dir.mkdir(parents=True, exist_ok=True)
                hf_tok = os.environ.get("HF_TOKEN") or None
                req_ltx_files = (
                    "diffusion_models/ltx-2.5-22b-distilled-transformer-bf16.safetensors",
                    "text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors",
                    "vae/ltx-2.5-video-vae-bf16.safetensors",
                    "vae/ltx-2.5-audio-vae-bf16.safetensors",
                    "latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors",
                )
                try:
                    for rel_f in req_ltx_files:
                        hf_hub_download(repo_id=LTX25_REPO, filename=rel_f, local_dir=str(ltx_dir), token=hf_tok)
                    lora_p = Path(
                        hf_hub_download(
                            repo_id=LTX25_LAYOUT_LORA_REPO,
                            filename=LTX25_LAYOUT_LORA_FILE,
                            local_dir=str(ltx_dir / "loras"),
                            token=hf_tok,
                        )
                    )
                except Exception as exc:
                    raise RuntimeError(
                        f"Failed to download gated LTX-2.5 weights ({exc}). Ensure HF_TOKEN is set for an account "
                        f"that accepted {LTX25_REPO} and {LTX25_LAYOUT_LORA_REPO} on Hugging Face, or set RCP_LTX25_BACKEND=wangp."
                    ) from exc
                timings["ltx25_load_s"] = round(time.perf_counter() - tl, 1)

                for j in ltx25_jobs:
                    tg = time.perf_counter()
                    cp = tmp / f"{j['key']}_clay.mp4"
                    cp.write_bytes(j["control_bytes"])
                    hp = tmp / f"{j['key']}_f0.png"
                    if j.get("chain_from"):
                        prev_k = str(j["chain_from"])
                        if prev_k in raw_clips and len(raw_clips[prev_k][0]) > 0:
                            prev_im = Image.fromarray(raw_clips[prev_k][0][-1]).convert("RGB")
                        elif j.get("hero_bytes"):
                            prev_im = Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB")
                        else:
                            raise RuntimeError(f"Shot {j['key']!r} chain_from={prev_k!r} not found in raw_clips")
                        ImageOps.fit(prev_im, (1088, 1920), method=Image.Resampling.LANCZOS).save(hp)
                    else:
                        ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (1088, 1920), method=Image.Resampling.LANCZOS).save(hp)
                    ep = None
                    if j.get("end_frame_bytes"):
                        ep = tmp / f"{j['key']}_fend.png"
                        ImageOps.fit(Image.open(io.BytesIO(j["end_frame_bytes"])).convert("RGB"), (1088, 1920), method=Image.Resampling.LANCZOS).save(ep)
                    extra_kfs: list[Path] = []
                    for ri, rb in enumerate((j.get("ref_bytes") or [])[:2]):
                        rp = tmp / f"{j['key']}_ref{ri}.png"
                        ImageOps.fit(Image.open(io.BytesIO(rb)).convert("RGB"), (1088, 1920), method=Image.Resampling.LANCZOS).save(rp)
                        extra_kfs.append(rp)
                    raw_out = tmp / f"{j['key']}_ltx_raw.mp4"
                    cmd = build_ltx25_ic_lora_cmd(
                        python_exe=ltx_py,
                        prompt=j["prompt"],
                        clay_video=cp,
                        hero_frame=hp,
                        out_mp4=raw_out,
                        model_dir=ltx_dir,
                        lora_path=lora_p,
                        extra_keyframes=extra_kfs,
                        end_frame=ep,
                        num_frames=int(j["frames"]),
                        width=1088,
                        height=1920,
                        fps=24,
                        seed=int(j["seed"]),
                        vram_gb=vram_gb,
                        host_ram_gb=ltx_host_ram_gb,
                    )
                    subprocess.run(cmd, check=True)
                    dec = [np.asarray(f) for f in iio.imiter(str(raw_out), plugin="FFMPEG")]
                    if not dec:
                        raise RuntimeError(f"LTX-2.5 produced empty video for {j['key']!r}")
                    dt = round(time.perf_counter() - tg, 1)
                    timings[f"gen_{j['key']}_s"] = dt
                    print(f"[ltx25_layout] {j['key']} ({len(dec)}f@24fps 1088x1920 refs={1 + len(extra_kfs)} end={'yes' if ep else 'no'}) generated in {dt}s", flush=True)
                    raw_clips[j["key"]] = (_to_u8(dec), 24.0, j.get("out_frames"), False)
                    raw_audio_sources[j["key"]] = raw_out

        # 3) Native 1:1 24fps bypass OR symmetric MIT RIFE v4.26 (2x/4x midpoints) + bicubic 1080x1920 + GPU Look Finish
        job_by_key = {str(j["key"]): j for j in jobs}
        schedules: dict[str, tuple[int, list[tuple[int, int, float]]]] = {}
        needs_rife = False
        for key, (frs, sfps, custom_out_f, ease_s) in raw_clips.items():
            j_meta = job_by_key.get(key, {})
            raw_ofps = int(j_meta.get("out_fps") or (24 if abs(sfps - 24.0) < 0.25 else 30))
            out_fps = 60 if raw_ofps >= 60 else (24 if raw_ofps <= 24 else 30)
            sched = plan_rife_schedule(len(frs), sfps, out_fps, custom_out_frames=custom_out_f, ease_s=ease_s)
            schedules[key] = (out_fps, sched)
            if any(1e-3 < frac < 0.999 and i0 != i1 for i0, i1, frac in sched):
                needs_rife = True

        flownet = None
        if needs_rife:
            polish_dir = cache_root / "polish"
            polish_dir.mkdir(parents=True, exist_ok=True)
            rife_dir = polish_dir / "RIFEv4.26_0921"
            if not (rife_dir / "flownet.pkl").is_file():
                zp = polish_dir / "rife426.zip"
                urllib.request.urlretrieve(RIFE_ZIP_URL, str(zp))
                with zipfile.ZipFile(zp) as zf:
                    zf.extractall(polish_dir)
                zp.unlink(missing_ok=True)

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

        clips_out: dict[str, bytes] = {}
        gpu_finished_keys: list[str] = []
        with torch.no_grad():
            for key, (frs, sfps, custom_out_f, ease_s) in raw_clips.items():
                tp = time.perf_counter()
                j_meta = job_by_key.get(key, {})
                do_gpu_fin = bool(j_meta.get("gpu_finish", True))
                look_name = str(j_meta.get("look") or DEFAULT_LOOK)
                look_preset = j_meta.get("look_preset")
                j_seed = int(j_meta.get("seed", 42))
                h0, w0 = frs[0].shape[0], frs[0].shape[1]
                out_fps, sched = schedules[key]
                clip_uses_rife = any(1e-3 < frac < 0.999 and i0 != i1 for i0, i1, frac in sched)

                rife_frames: list[torch.Tensor] = []
                if clip_uses_rife and flownet is not None:
                    ph, pw = ((h0 - 1) // 64 + 1) * 64, ((w0 - 1) // 64 + 1) * 64
                    t_src = [F.pad(torch.from_numpy(f).cuda().permute(2, 0, 1).unsqueeze(0).float().div_(255.0), (0, pw - w0, 0, ph - h0), mode="replicate") for f in frs]
                    for i0, i1, frac in sched:
                        tf = t_src[i0] if (i0 == i1 or frac < 1e-3) else (t_src[i1] if frac > 0.999 else flownet(torch.cat([t_src[i0], t_src[i1]], 1), frac, [16.0, 8.0, 4.0, 2.0, 1.0])[2][-1])
                        rife_frames.append(tf[0, :, :h0, :w0].clamp(0.0, 1.0).cpu())
                    del t_src
                    torch.cuda.empty_cache()
                else:
                    for i0, _, _ in sched:
                        rife_frames.append(torch.from_numpy(frs[i0]).permute(2, 0, 1).float().div_(255.0))

                out_mp4 = tmp / f"{key}.mp4"
                audio_src = raw_audio_sources.get(key) if (not clip_uses_rife and custom_out_f is None) else None
                ff_cmd = build_plate_encode_cmd(out_mp4, out_fps, audio_src=audio_src)
                proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
                assert proc.stdin is not None

                for f_idx, rf in enumerate(rife_frames):
                    fr = rf.unsqueeze(0).cuda().float().clamp_(0.0, 1.0)
                    sc = max(1920 / fr.shape[2], 1080 / fr.shape[3])
                    nh, nw = int(round(fr.shape[2] * sc)), int(round(fr.shape[3] * sc))
                    rs = F.interpolate(fr, size=(nh, nw), mode="bicubic", align_corners=False, antialias=True)
                    y0, x0 = (nh - 1920) // 2, (nw - 1080) // 2
                    crop = rs[:, :, y0 : y0 + 1920, x0 : x0 + 1080].clamp_(0.0, 1.0)
                    if do_gpu_fin:
                        crop = apply_gpu_look_finish_torch(crop, look=look_name, preset=look_preset, frame_idx=f_idx, seed=j_seed)
                    proc.stdin.write((crop[0].clamp_(0.0, 1.0).permute(1, 2, 0) * 255.0).round().byte().cpu().numpy().tobytes())
                if do_gpu_fin:
                    gpu_finished_keys.append(key)
                print(
                    f"[polish] {key} {len(rife_frames)}f@{out_fps}fps ({w0}x{h0} -> 1080x1920, "
                    f"rife={'on' if clip_uses_rife else 'bypass'}, gpu_finish={do_gpu_fin}, look={look_name})",
                    flush=True,
                )

                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError(f"FFmpeg encode failed for {key}")
                clips_out[key] = out_mp4.read_bytes()
                timings[f"polish_{key}_s"] = round(time.perf_counter() - tp, 1)

    if active_modal_vol:
        after_count = sum(1 for _ in cache_root.rglob("*") if _.is_file()) if cache_root.exists() else 0
        if after_count != before_count:
            model_cache.commit()
    last_frames: dict[str, bytes] = {}
    for j in ltx25_jobs:
        buf = io.BytesIO()
        Image.fromarray(raw_clips[j["key"]][0][-1]).convert("RGB").save(buf, format="PNG")
        last_frames[j["key"]] = buf.getvalue()
    return {
        "clips": clips_out,
        "last_frames": last_frames,
        "gpu_finished_keys": gpu_finished_keys,
        "gpu_tier": gpu_tier["tier"],
        "timings": timings,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def _dispatch_modal_batch(
    pending: list[dict[str, Any]],
    *,
    modes_needed: list[str],
    warm_cache: bool,
) -> dict[str, Any]:
    """Use deployed snapshotted `CinemaH100Worker` when available, falling back seamlessly to ephemeral `app.run()` or local GPU."""
    if modal is None or app is None:
        return _run_batch_h100_impl(pending, use_modal_volume=False)
    cls_ref = None
    try:
        cls_ref = modal.Cls.from_name(APP_NAME, "CinemaH100Worker")
        cls_ref.hydrate()
    except Exception as exc:
        print(f"[modal] deployed snapshot lookup fallback ({exc}); running ephemeral app...")
        cls_ref = None

    if cls_ref is not None:
        if warm_cache:
            try:
                warm_fn = modal.Function.from_name(APP_NAME, "warm_model_cache_cpu")
                print("[modal] pre-warming cache (deployed):", warm_fn.remote(modes_needed))
            except Exception:
                pass
        return cls_ref().render_batch.remote(pending)

    with modal.enable_output(), app.run():
        if warm_cache:
            print("[modal] pre-warming cache on cheap CPU:", warm_model_cache_cpu.remote(modes_needed))
        return CinemaH100Worker().render_batch.remote(pending)


def generate_plates(
    shots_json: Path,
    out_dir: Path,
    *,
    warm_cache: bool = False,
    warm_only: bool = False,
    backend: str = "modal",
) -> dict[str, Any]:
    """Generate/cache 1080x1920@30fps CFR BT.709 cinema plates from shots.json on Colab/local GPU (`backend='local'`) or Modal H100."""
    data = json.loads(shots_json.read_text(encoding="utf-8"))
    shots = data["shots"] if isinstance(data, dict) else data
    base_dir = shots_json.parent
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

    def _chain_frame(prev_key: str) -> bytes | None:
        """Last frame of a finished clip: the raw ungraded PNG when saved, else decoded from the finished MP4."""
        raw_png, prev_mp4 = out_dir / f"{prev_key}.last.png", out_dir / f"{prev_key}.mp4"
        if raw_png.is_file():
            return raw_png.read_bytes()
        if not prev_mp4.is_file():
            return None
        import imageio.v3 as iio
        from PIL import Image

        last_arr = None
        for fr in iio.imiter(str(prev_mp4), plugin="FFMPEG"):
            last_arr = fr
        if last_arr is None:
            return None
        buf = io.BytesIO()
        Image.fromarray(last_arr).convert("RGB").save(buf, format="PNG")
        return buf.getvalue()

    prev_shot_key: str | None = None
    for s in shots:
        key, mode = str(s["key"]), str(s.get("mode") or "i2v_a14b")
        look = resolve_look(s)
        is_chain_prev = (mode == "ltx25_layout" and str(s.get("hero_image") or "").strip() == "chain_prev_last")
        named_paths = [
            (field, _resolve(s.get(field)))
            for field in ("hero_image", "last_image", "end_frame", "frame_start", "frame_end", "control_video_mp4", "guide_video_mp4", "mask_video_mp4", "audio_guide")
            if s.get(field) and not (field == "hero_image" and is_chain_prev)
        ]
        ref_named = [(f"ref_images[{i}]", _resolve(r)) for i, r in enumerate(s.get("ref_images") or [])]
        for field, p in named_paths + ref_named:
            if p is None or not p.is_file():
                raise FileNotFoundError(f"Shot {key!r}: missing {field} file: {p}")
        paths = [p for _, p in named_paths if p is not None]
        ref_paths = [p for _, p in ref_named if p is not None]
        asset_hashes = [hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in paths + ref_paths]
        if is_chain_prev and prev_shot_key:
            asset_hashes.append(f"chain:{prev_shot_key}:{hashes.get(prev_shot_key, '')[:16]}")
        h = shot_sha256(s, asset_hashes)
        hashes[key] = h
        if cache.get(key) == h and (out_dir / f"{key}.mp4").is_file():
            cached.append(key)
            prev_shot_key = key
            continue

        tw_idx, ts_idx = resolve_ttm_indices(s) if (mode == "i2v_ttm" or (mode == "i2v_ti2v_5b" and s.get("guide_video_mp4"))) else (2, 6)
        job: dict[str, Any] = {
            "key": key,
            "mode": mode,
            "lora_preset": resolve_lora_preset(s) if mode in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_depth_style", "vace_matchcut") else "slowmo_fix",
            "scheduler": resolve_scheduler(s) if mode in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b") else "unipc",
            "high_lora_weight": resolve_high_lora_weight(s) if mode in ("i2v_a14b", "i2v_ttm") else 1.0,
            "flow_shift": resolve_flow_shift(s) if mode in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_depth_style", "vace_matchcut") else 5.0,
            "tweak_index": tw_idx,
            "tstrong_index": ts_idx,
            "ttm_union_frame0": bool(s.get("ttm_union_frame0", True)),
            "ttm_mask_dilate": int(s.get("ttm_mask_dilate", 1)),
            "guidance_phases": int(s.get("guidance_phases", 2)),
            "tiled_phase2": s.get("tiled_phase2"),
            "look": look,
            "look_preset": _get_look_preset(look),
            "role": str(s.get("role") or "framed_plate").strip(),
            "prompt": build_prompt(s["prompt"], resolve_style_suffix(s)),
            "negative_prompt": resolve_negative_prompt(s),
            "native_720p": resolve_native_720p(s),
            "steps": resolve_steps(s),
            "conditioning_scale": resolve_conditioning_scale(s),
            "nag_scale": resolve_nag_scale(s),
            "motion_amplitude": resolve_motion_amplitude(s),
            "frames": int(s.get("frames", default_frames_for_mode(mode))),
            "out_frames": s.get("out_frames"),
            "out_fps": resolve_out_fps(s),
            "seed": int(s.get("seed", 42)),
            "gpu_finish": bool(s.get("gpu_finish", True)),
        }
        if mode in ("i2v_a14b", "i2v_ti2v_5b", "i2v_ttm"):
            hp = _resolve(s["hero_image"])
            assert hp is not None and hp.is_file()
            job["hero_bytes"] = hp.read_bytes()
            for src_key, dst_key in (("last_image", "last_bytes"), ("guide_video_mp4", "guide_bytes"), ("mask_video_mp4", "mask_bytes")):
                if src_key == "last_image" or mode in ("i2v_ttm", "i2v_ti2v_5b"):
                    fp = _resolve(s.get(src_key))
                    if fp and fp.is_file():
                        job[dst_key] = fp.read_bytes()
        elif mode == "vace_matchcut":
            fa, fb = _resolve(s["frame_start"]), _resolve(s["frame_end"])
            assert fa and fa.is_file() and fb and fb.is_file()
            job["frame_start_bytes"] = fa.read_bytes()
            job["frame_end_bytes"] = fb.read_bytes()
            if ref_paths:
                job["ref_bytes"] = [p.read_bytes() for p in ref_paths if p.is_file()][:2]
        else:  # vace_depth_style / ltx25_layout
            cp = _resolve(s["control_video_mp4"])
            assert cp and cp.is_file()
            job["control_bytes"] = cp.read_bytes()
            if is_chain_prev:
                assert prev_shot_key is not None
                job["chain_from"] = prev_shot_key
                chain_png = _chain_frame(prev_shot_key) if prev_shot_key in cached else None
                if chain_png:
                    job["hero_bytes"] = chain_png
            else:
                hp = _resolve(s["hero_image"])
                assert hp and hp.is_file()
                job["hero_bytes"] = hp.read_bytes()
            if ref_paths:
                job["ref_bytes"] = [p.read_bytes() for p in ref_paths if p.is_file()][:2]
            if mode == "ltx25_layout":
                ef = _resolve(s.get("end_frame") or s.get("last_image"))
                if ef and ef.is_file():
                    job["end_frame_bytes"] = ef.read_bytes()
                if s.get("audio_guide"):
                    ag = _resolve(s["audio_guide"])
                    if ag and ag.is_file():
                        job["audio_guide_bytes"] = ag.read_bytes()
        if warm_only:
            job["warm_only"] = True
        pending.append(job)
        prev_shot_key = key

    if not pending:
        return {"status": "CACHE_HIT", "generated": [], "cached": cached}

    generated: list[str] = []

    def _store(batch: dict[str, Any]) -> None:
        for key, mp4_bytes in batch["clips"].items():
            (out_dir / f"{key}.mp4").write_bytes(mp4_bytes)
            last_png = out_dir / f"{key}.last.png"
            if (batch.get("last_frames") or {}).get(key):
                last_png.write_bytes(batch["last_frames"][key])
            else:
                last_png.unlink(missing_ok=True)
            cache[key] = hashes[key]
            generated.append(key)
        mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    modes_needed = sorted({str(j["mode"]) for j in pending})
    is_local = str(backend).strip().lower() == "local"
    if is_local and not warm_only:
        # LTX-2.5 reloads its model per beat anyway, so run and save one beat at a time: a crash or a dropped Colab VM
        # then costs one beat (~7-23 min), not the whole film. Other engines share one loaded model, so stay batched.
        ltx = [j for j in pending if j["mode"] == "ltx25_layout"]
        rest = [j for j in pending if j["mode"] != "ltx25_layout"]
        res = {"timings": {}, "elapsed_s": 0.0, "gpu_finished_keys": []}
        for jobs in ([rest] if rest else []) + [[j] for j in ltx]:
            if jobs[0].get("chain_from") and not jobs[0].get("hero_bytes"):
                jobs[0]["hero_bytes"] = _chain_frame(str(jobs[0]["chain_from"]))
            part = _run_batch_h100_impl(jobs, use_modal_volume=False)
            _store(part)
            res["timings"].update(part["timings"])
            res["elapsed_s"] = round(res["elapsed_s"] + part["elapsed_s"], 2)
            res["gpu_finished_keys"] += list(part.get("gpu_finished_keys") or [])
    elif is_local:
        res = _run_batch_h100_impl(pending, use_modal_volume=False)
    else:
        res = _dispatch_modal_batch(pending, modes_needed=modes_needed, warm_cache=warm_cache)

    if warm_only:
        return {
            "status": "WARMED",
            "backend": "local" if (str(backend).strip().lower() == "local" or modal is None) else "modal",
            "generated": [],
            "cached": cached,
            "elapsed_s": res["elapsed_s"],
            "timings": res["timings"],
        }

    if not is_local:
        _store(res)
    return {
        "status": "OK",
        "backend": "local" if (str(backend).strip().lower() == "local" or modal is None) else "modal",
        "generated": generated,
        "cached": cached,
        "gpu_finished": list(res.get("gpu_finished_keys") or []),
        "elapsed_s": res["elapsed_s"],
        "timings": res["timings"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Render 1080p@24/30fps hero cinema plates on Colab/local GPU or Modal (v8.2).")
    ap.add_argument("shots", type=Path, help="Path to shots.json manifest")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs/cinema"))
    ap.add_argument("--warm-cache", action="store_true", help="Pre-download missing HF weights on cheap CPU before H100")
    ap.add_argument("--warm-only", action="store_true", help="Pre-install WanGP and cache LTX-2.5 weights without running inference (prevents 10-min Colab CLI timeouts)")
    ap.add_argument("--local", action="store_true", help="Run directly on local/Colab GPU (T4/L4/A100) without Modal")
    args = ap.parse_args()
    print(
        json.dumps(
            generate_plates(
                args.shots,
                args.out_dir,
                warm_cache=args.warm_cache,
                warm_only=args.warm_only,
                backend="local" if args.local else "modal",
            ),
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
