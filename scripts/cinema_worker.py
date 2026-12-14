#!/usr/bin/env python3
"""Standalone Modal H100 Broadcast Cinema Plate Studio v3.4 (1080x1920 @ 30fps CFR BT.709).

Supports 5 SPDX-clean (Apache-2.0 / MIT / BSD-3-Clause / CC0-1.0) shot engines in ONE warm H100 boot:
  1. `i2v_a14b` (Flagship I2V): Wan2.2-I2V-A14B (27B MoE) + LightX2V 4-step + HPS2.1/MPS Reward LoRAs + PainterI2V
  2. `vace_depth`: Universal Composable Blender Scene Engine (`scene_spec`) OR Preset Rig + Frame-0 Pixel-Lock
                   -> Wan2.1-VACE-14B + LightX2V 6-step -> Zero-Weight Wan2.2 Low-Noise Expert 2-step SDEdit Refiner
  3. `vace_3d_photo`: Single-Photo-to-3D Impossible Camera (`photo_rig`) -> Wan2.1-VACE-14B inpaint -> Wan2.2 Refiner
  4. `vace_matchcut`: First+Last frame locked seamless match-cut swoop -> Wan2.1-VACE-14B + LightX2V 6-step
  5. `i2v` (Lightweight I2V): Wan2.2-TI2V-5B 20-step native 704x1280 @ 24fps

All hero shots finish inside the container via MIT RIFE v4.26 arbitrary-timestep 30fps + Apache-2.0 FlashVSR+ 1-step RY-DMD
(native Triton block-sparse) or BSD RealESRGAN_x2plus 1080x1920. SHA-256 cached locally in `<out_dir>/cinema_manifest.json`.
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

ALLOWED_RIGS = frozenset({
    "window_dive",
    "bullet_orbit_180",
    "subtle_dolly_push",
    "gods_eye_pullback",
    "desk_macro_push",
    "archival_flyover",
    "vault_breach",
    "probe_slalom",
    "vertigo_dolly_zoom",
    "cinebot_plunge",
})
ALLOWED_PHOTO_RIGS = frozenset({
    "dolly_push_3d",
    "parallax_orbit_35",
    "vertigo_warp_3d",
    "crane_plunge_3d",
    "whip_surge_3d",
})

APP_NAME = "reel-cinema-plates-worker"
VOLUME_NAME = "blender-vace-model-cache"
CACHE_MOUNT = "/cache/vace"

VACE_MODEL_ID = "Wan-AI/Wan2.1-VACE-14B-diffusers"
WAN22_5B_ID = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
WAN22_A14B_ID = "Wan-AI/Wan2.2-I2V-A14B-Diffusers"
LIGHTX2V_VACE_REPO = "Kijai/WanVideo_comfy"
LIGHTX2V_VACE_FILE = "Lightx2v/lightx2v_T2V_14B_cfg_step_distill_v2_lora_rank64_bf16.safetensors"
LIGHTX2V_A14B_REPO = "lightx2v/Wan2.2-Distill-Loras"
LIGHTX2V_A14B_HIGH = "wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors"
LIGHTX2V_A14B_LOW = "wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors"
REWARD_LORA_REPO = "alibaba-pai/Wan2.2-Fun-Reward-LoRAs"
REWARD_LORA_HIGH = "Wan2.2-Fun-A14B-InP-high-noise-HPS2.1.safetensors"
REWARD_LORA_LOW = "Wan2.2-Fun-A14B-InP-low-noise-MPS.safetensors"
FLASHVSR_PLUS_REPO = "ruchangyao/FlashVSR_plus"
FLASHVSR_PLUS_FILES = (
    "turbo/dit.safetensors",
    "turbo/lq_proj_in.safetensors",
    "TCDecoder.ckpt",
)
RIFE_ZIP_URL = "https://huggingface.co/hzwer/RIFE/resolve/main/RIFEv4.26_0921.zip"
ESRGAN_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth"

ALLOWED_MODES = frozenset({"i2v_a14b", "i2v", "vace_depth", "vace_matchcut", "vace_3d_photo", "vace_3d_project"})
ALLOWED_ROLES = frozenset({"framed_plate", "hero_full"})
ALLOWED_LOOKS = frozenset({"noir_painted", "cinema_35mm"})
DEFAULT_LOOK = "noir_painted"
ALLOWED_UPSCALERS = frozenset({"flashvsr_plus", "esrgan", "bicubic"})
PAINTED_STYLE_SUFFIX = (
    " Authentic hand-painted noir bohemian fine-art painting in matte opaque gouache with touches of dry oil "
    "paint on rough unprimed woven linen canvas, visible flat hog-bristle brushstrokes and dry-brush scumbling "
    "on every surface, severely muted Prussian-slate charcoal raw-umber and tarnished-ochre palette, quiet "
    "Edward Hopper nocturnal chiaroscuro solitude, completely matte non-reflective paint surfaces."
)
PAINTED_NEG = (
    "photograph, photography, photorealistic, live-action, DSLR, 35mm film, camera lens flare, heavy bokeh, "
    "glossy, shiny metal, specular reflection, plastic CGI, 3d render, smooth airbrushed, polished surface, "
    "anime, cartoon, cel-shaded, comic outlines, bright neon, oversaturated, morphing geometry, flickering, watermark"
)
DEFAULT_STYLE_SUFFIX = (
    " Shot on Kodak Vision3 500T 35mm cinema film, warm amber tungsten highlights contrasting deep "
    "Prussian-slate shadows, rich readable shadow detail with zero crushed blacks, natural 35mm grain, "
    "subtle optical halation, authentic live-action documentary cinematography."
)
DEFAULT_NEG = (
    "static frozen image, blurry, fast frantic motion, erratic whip blur, morphing geometry, melting edges, "
    "warped text, melting objects, distorted hands, extra fingers, oversaturated, neon plastic CGI, "
    "3d render, cartoon, anime, flickering, low quality, watermark"
)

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
    .apt_install("ffmpeg", "git", "gcc")
    .pip_install("torch==2.6.0", "torchvision==0.21.0", index_url="https://download.pytorch.org/whl/cu124")
    .pip_install(
        "diffusers>=0.35.0", "transformers>=4.49.0", "accelerate>=1.3.0",
        "sentencepiece>=0.2.0", "ftfy>=6.2.0", "imageio>=2.36.0", "imageio-ffmpeg>=0.5.1",
        "Pillow>=10.4.0", "numpy>=2.0.0,<3", "hf-xet>=1.1.0",
        "einops>=0.8.0", "opencv-python-headless>=4.10.0", "safetensors>=0.5.0", "tqdm>=4.66.0",
    )
    .pip_install("peft>=0.14.0")
    .pip_install("spandrel>=0.4.0")
    .run_commands("git clone --depth 1 https://github.com/OpenImagingLab/FlashVSR_Plus.git /opt/FlashVSR_Plus")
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
def warm_model_cache_cpu(
    modes: list[str],
    upscalers: list[str] | None = None,
    use_reward_lora: bool = False,
    use_wan22_refine: bool = False,
) -> dict[str, Any]:
    """Download/cache missing HF weights on cheap CPU (~$0.0001/s) using HF Xet before booting H100!"""
    from huggingface_hub import hf_hub_download, snapshot_download

    t0 = time.perf_counter()
    model_cache.reload()
    before = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if "i2v_a14b" in modes or use_wan22_refine:
        snapshot_download(repo_id=WAN22_A14B_ID)
        hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
        if "i2v_a14b" in modes:
            hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_HIGH)
        if use_reward_lora or use_wan22_refine:
            hf_hub_download(repo_id=REWARD_LORA_REPO, filename=REWARD_LORA_LOW)
            if "i2v_a14b" in modes and use_reward_lora:
                hf_hub_download(repo_id=REWARD_LORA_REPO, filename=REWARD_LORA_HIGH)
    if any(m in modes for m in ("vace_depth", "vace_matchcut", "vace_3d_photo", "vace_3d_project")):
        snapshot_download(repo_id=VACE_MODEL_ID)
        hf_hub_download(repo_id=LIGHTX2V_VACE_REPO, filename=LIGHTX2V_VACE_FILE)
    if "i2v" in modes:
        snapshot_download(repo_id=WAN22_5B_ID)
    if upscalers and "flashvsr_plus" in upscalers:
        for fn in FLASHVSR_PLUS_FILES:
            hf_hub_download(repo_id=FLASHVSR_PLUS_REPO, filename=fn)
    after = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if after != before:
        model_cache.commit()
    return {"cached_files_added": after - before, "elapsed_s": round(time.perf_counter() - t0, 1)}


def default_frames_for_mode(mode: str) -> int:
    if mode == "vace_matchcut":
        return 33
    if mode == "vace_3d_project":
        return 49
    if mode in ("vace_depth", "vace_3d_photo"):
        return 65
    if mode == "i2v_a14b":
        return 81  # 5.0s @ 16fps native
    return 97      # 4.0s @ 24fps native (i2v 5B)


def resolve_look(shot: dict[str, Any]) -> str:
    """Resolve visual look preset: 'noir_painted' (default matte gouache & oil on linen) or 'cinema_35mm'."""
    return str(shot.get("look") or DEFAULT_LOOK).strip()


def resolve_style_suffix(shot: dict[str, Any]) -> str | None:
    """Resolve prompt style suffix respecting explicit override (including empty/None) and look preset."""
    if "style_suffix" in shot:
        return shot["style_suffix"]
    return PAINTED_STYLE_SUFFIX if resolve_look(shot) == "noir_painted" else DEFAULT_STYLE_SUFFIX


def resolve_negative_prompt(shot: dict[str, Any]) -> str:
    """Resolve negative prompt fed into MIT NAG & diffusion pipeline."""
    if shot.get("negative_prompt"):
        return str(shot["negative_prompt"])
    return PAINTED_NEG if resolve_look(shot) == "noir_painted" else DEFAULT_NEG


def resolve_native_720p(shot: dict[str, Any]) -> bool:
    """Smart Modal H100 cost routing: framed plates stay at 480x832 (~$0.03/shot).

    For role='hero_full':
      - look='noir_painted': renders native 720x1280 for vace_3d_project, vace_depth, vace_3d_photo, and i2v_a14b so
        brushstrokes stay crisp without photo-trained ESRGAN hallucination (~$0.05-$0.07/shot).
      - look='cinema_35mm': renders native 720x1280 for i2v_a14b.
    """
    if "native_720p" in shot and shot["native_720p"] is not None:
        return bool(shot["native_720p"])
    role = str(shot.get("role") or "framed_plate").strip()
    if role != "hero_full":
        return False
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if resolve_look(shot) == "noir_painted":
        return mode in ("vace_3d_project", "vace_depth", "vace_3d_photo", "i2v_a14b")
    return mode == "i2v_a14b"


def resolve_steps(shot: dict[str, Any]) -> int:
    """Resolve diffusion steps (CVPR 2026 IdentityFlow: 4 steps fast default, optional 6 steps for fine close-up detail)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("steps") is not None:
        return max(4, min(20, int(shot["steps"])))
    if mode == "i2v_a14b":
        return 4
    if mode in ("vace_3d_project", "vace_depth", "vace_matchcut", "vace_3d_photo"):
        return 6
    return 20


def resolve_conditioning_scale(shot: dict[str, Any]) -> float:
    """Resolve VACE control conditioning scale (0.95 on vace_3d_project preserves projected painting pixels!)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("conditioning_scale") is not None:
        return float(shot["conditioning_scale"])
    if mode == "vace_3d_project":
        return 0.95
    if mode == "vace_depth":
        return 0.68 if resolve_look(shot) == "noir_painted" else 0.85
    if mode == "vace_3d_photo":
        return 0.92
    return 1.0


def resolve_nag_scale(shot: dict[str, Any]) -> float:
    """Resolve MIT Normalized Attention Guidance scale (3.5 on noir_painted suppresses photo/CG drift without 6-step lint/oversat)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("nag_scale") is not None:
        return float(shot["nag_scale"])
    if mode not in ("vace_3d_project", "vace_depth", "vace_matchcut", "vace_3d_photo", "i2v_a14b"):
        return 0.0
    return 3.5 if resolve_look(shot) == "noir_painted" else 4.0


def resolve_painted_finish(shot: dict[str, Any]) -> bool:
    """Auto-apply $0.00 CPU apply_painted_canvas_finish() after Modal render for all look='noir_painted' shots."""
    if "painted_finish" in shot and shot["painted_finish"] is not None:
        return bool(shot["painted_finish"])
    return resolve_look(shot) == "noir_painted"


def resolve_brush_strength(shot: dict[str, Any]) -> float:
    """Mode-aware Kuwahara gouache strength: 0.0 on vace_3d_project (preserves projected brushwork) vs 0.42 on depth/I2V."""
    if shot.get("brush_strength") is not None:
        return max(0.0, min(0.85, float(shot["brush_strength"])))
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    return 0.0 if mode == "vace_3d_project" else 0.42


def resolve_upscaler(shot: dict[str, Any]) -> str:
    """Resolve 1080p upscaler: 'bicubic' on noir_painted (zero ESRGAN/FlashVSR+ photo artifacts); FlashVSR+/ESRGAN on cinema_35mm."""
    if shot.get("upscaler") is not None:
        return str(shot["upscaler"]).strip()
    if resolve_look(shot) == "noir_painted":
        return "bicubic"
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    role = str(shot.get("role") or "framed_plate").strip()
    if mode in ("vace_3d_project", "vace_depth", "vace_matchcut", "vace_3d_photo") or role == "hero_full":
        return "flashvsr_plus"
    return "esrgan"


def resolve_motion_amplitude(shot: dict[str, Any]) -> float:
    """Resolve PainterI2V latent motion-amplitude boost (1.15 default on i2v_a14b eliminates 4-step slow-motion damping)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("motion_amplitude") is not None:
        return float(shot["motion_amplitude"])
    return 1.15 if mode == "i2v_a14b" else 1.0


def resolve_reward_lora_weight(shot: dict[str, Any]) -> float:
    """Resolve Apache-2.0 Alibaba PAI HPS2.1/MPS aesthetic reward LoRA weight (0.0 on noir_painted to avoid photo bias)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("reward_lora_weight") is not None:
        return float(shot["reward_lora_weight"])
    if resolve_look(shot) == "noir_painted":
        return 0.0
    return 0.35 if mode == "i2v_a14b" else 0.0


def resolve_refine_wan22(shot: dict[str, Any]) -> bool:
    """Resolve zero-weight Wan2.2 Low-Noise Expert refiner (disabled on noir_painted to prevent photographic drift)."""
    if "refine_wan22" in shot and shot["refine_wan22"] is not None:
        return bool(shot["refine_wan22"])
    if resolve_look(shot) == "noir_painted":
        return False
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    role = str(shot.get("role") or "framed_plate").strip()
    return mode in ("vace_depth", "vace_3d_photo") and role == "hero_full"


def resolve_keyframe_indices(kf_keys: list[int | str], num_frames: int) -> list[int]:
    """Normalize keyframe frame indices (0-based or negative like -1 for last frame) into valid [0, num_frames-1]."""
    out: list[int] = []
    n = max(1, int(num_frames))
    for k in kf_keys:
        idx = int(k)
        if idx < 0:
            idx = n + idx
        idx = max(0, min(n - 1, idx))
        if idx not in out:
            out.append(idx)
    return sorted(out)


def resolve_refine_strength(shot: dict[str, Any]) -> float:
    """Resolve flow-matching starting sigma for the Wan2.2 Low-Noise 2-step refiner (0.28 preserves 3D geometry)."""
    if shot.get("refine_strength") is not None:
        return float(shot["refine_strength"])
    return 0.28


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
        look = s.get("look")
        if look is not None and str(look).strip() not in ALLOWED_LOOKS:
            errors.append(f"shots[{i}] ({key}): invalid look {look!r}; allowed={sorted(ALLOWED_LOOKS)}")
        role = s.get("role")
        if role is not None and str(role).strip() not in ALLOWED_ROLES:
            errors.append(f"shots[{i}] ({key}): invalid role {role!r}; allowed={sorted(ALLOWED_ROLES)}")
        upscaler = s.get("upscaler")
        if upscaler is not None and str(upscaler).strip() not in ALLOWED_UPSCALERS:
            errors.append(f"shots[{i}] ({key}): invalid upscaler {upscaler!r}; allowed={sorted(ALLOWED_UPSCALERS)}")
        steps = s.get("steps")
        if steps is not None and (not isinstance(steps, int) or steps < 4 or steps > 20):
            errors.append(f"shots[{i}] ({key}): steps must be an integer in [4, 20], got {steps!r}")
        cs = s.get("conditioning_scale")
        if cs is not None and (not isinstance(cs, (int, float)) or not (0.2 <= float(cs) <= 1.5)):
            errors.append(f"shots[{i}] ({key}): conditioning_scale must be in [0.2, 1.5], got {cs!r}")
        ns = s.get("nag_scale")
        if ns is not None and (not isinstance(ns, (int, float)) or not (0.0 <= float(ns) <= 12.0)):
            errors.append(f"shots[{i}] ({key}): nag_scale must be in [0.0, 12.0], got {ns!r}")
        ma = s.get("motion_amplitude")
        if ma is not None and (not isinstance(ma, (int, float)) or not (0.5 <= float(ma) <= 2.0)):
            errors.append(f"shots[{i}] ({key}): motion_amplitude must be in [0.5, 2.0], got {ma!r}")
        rw = s.get("reward_lora_weight")
        if rw is not None and (not isinstance(rw, (int, float)) or not (0.0 <= float(rw) <= 1.0)):
            errors.append(f"shots[{i}] ({key}): reward_lora_weight must be in [0.0, 1.0], got {rw!r}")
        rs = s.get("refine_strength")
        if rs is not None and (not isinstance(rs, (int, float)) or not (0.12 <= float(rs) <= 0.50)):
            errors.append(f"shots[{i}] ({key}): refine_strength must be in [0.12, 0.50], got {rs!r}")
        if s.get("light_event") is not None or s.get("atmosphere") is not None:
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            from scripts.cinema_optics import ALLOWED_PAINTED_ATMOSPHERES, ALLOWED_PAINTED_LIGHT_EVENTS
            le = s.get("light_event")
            if le is not None and str(le).strip() not in ALLOWED_PAINTED_LIGHT_EVENTS:
                errors.append(f"shots[{i}] ({key}): invalid light_event {le!r}; allowed={sorted(ALLOWED_PAINTED_LIGHT_EVENTS)}")
            atm = s.get("atmosphere")
            if atm is not None and str(atm).strip() not in ALLOWED_PAINTED_ATMOSPHERES:
                errors.append(f"shots[{i}] ({key}): invalid atmosphere {atm!r}; allowed={sorted(ALLOWED_PAINTED_ATMOSPHERES)}")
        if not str(s.get("prompt") or "").strip():
            errors.append(f"shots[{i}] ({key}): non-empty prompt required")
        rig = s.get("rig")
        if rig and rig not in ALLOWED_RIGS:
            errors.append(f"shots[{i}] ({key}): unknown rig {rig!r}; allowed={sorted(ALLOWED_RIGS)}")
        photo_rig = s.get("photo_rig")
        if photo_rig and photo_rig not in ALLOWED_PHOTO_RIGS:
            errors.append(f"shots[{i}] ({key}): unknown photo_rig {photo_rig!r}; allowed={sorted(ALLOWED_PHOTO_RIGS)}")
        if s.get("scene_spec") is not None:
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            from scripts.scene_composer import validate_scene_spec
            for se in validate_scene_spec(s["scene_spec"]):
                errors.append(f"shots[{i}] ({key}): scene_spec: {se}")
        if mode == "vace_depth" and not (rig or s.get("scene_spec") or s.get("depth_mp4")):
            errors.append(f"shots[{i}] ({key}): mode='vace_depth' requires 'rig', 'scene_spec', or 'depth_mp4'")
        if mode == "vace_3d_project":
            has_pre = bool(s.get("projected_rgb_mp4") and s.get("disocclusion_mask_mp4"))
            has_auto = bool(s.get("scene_spec") and isinstance(s.get("keyframes"), dict) and len(s["keyframes"]) >= 1)
            if not (has_pre or has_auto):
                errors.append(
                    f"shots[{i}] ({key}): mode='vace_3d_project' requires ('projected_rgb_mp4' + 'disocclusion_mask_mp4') "
                    "or ('scene_spec' + non-empty 'keyframes' dict)"
                )
        if s.get("keyframes") is not None:
            if not isinstance(s["keyframes"], dict):
                errors.append(f"shots[{i}] ({key}): keyframes must be a dict mapping frame index -> image path")
            else:
                for kf_k, kf_v in s["keyframes"].items():
                    try:
                        int(kf_k)
                    except (TypeError, ValueError):
                        errors.append(f"shots[{i}] ({key}): invalid keyframe index {kf_k!r}")
                    if not str(kf_v or "").strip():
                        errors.append(f"shots[{i}] ({key}): empty path for keyframe {kf_k!r}")
        if mode == "vace_3d_photo" and not s.get("hero_image"):
            errors.append(f"shots[{i}] ({key}): mode='vace_3d_photo' requires 'hero_image'")
        if mode == "vace_matchcut" and not (s.get("frame_start") and s.get("frame_end")):
            errors.append(f"shots[{i}] ({key}): mode='vace_matchcut' requires 'frame_start' and 'frame_end'")
        if mode in ("i2v", "i2v_a14b") and not s.get("hero_image"):
            errors.append(f"shots[{i}] ({key}): mode={mode!r} requires 'hero_image'")
    return errors


def shot_sha256(shot: dict[str, Any], asset_hashes: list[str]) -> str:
    mode = str(shot.get("mode") or "i2v_a14b")
    payload = {
        "key": shot["key"],
        "mode": mode,
        "look": resolve_look(shot),
        "role": str(shot.get("role") or "framed_plate").strip(),
        "prompt": str(shot["prompt"]).strip(),
        "style_suffix": resolve_style_suffix(shot),
        "negative_prompt": resolve_negative_prompt(shot),
        "rig": shot.get("rig"),
        "photo_rig": shot.get("photo_rig"),
        "scene_spec": shot.get("scene_spec"),
        "keyframes": sorted(str(k) for k in (shot.get("keyframes") or {}).keys()),
        "living_mask_boxes": shot.get("living_mask_boxes"),
        "native_720p": resolve_native_720p(shot),
        "steps": resolve_steps(shot),
        "conditioning_scale": resolve_conditioning_scale(shot),
        "nag_scale": resolve_nag_scale(shot),
        "painted_finish": resolve_painted_finish(shot),
        "brush_strength": resolve_brush_strength(shot) if resolve_painted_finish(shot) else 0.0,
        "upscaler": resolve_upscaler(shot),
        "motion_amplitude": resolve_motion_amplitude(shot),
        "reward_lora_weight": resolve_reward_lora_weight(shot),
        "refine_wan22": resolve_refine_wan22(shot),
        "refine_strength": resolve_refine_strength(shot),
        "isolate_ref_bg": bool(shot.get("isolate_ref_bg", False)),
        "frames": int(shot.get("frames", default_frames_for_mode(mode))),
        "out_frames": shot.get("out_frames"),
        "seed": int(shot.get("seed", 42)),
        "keyframe_overscans": shot.get("keyframe_overscans"),
        "bleed_guard_px": shot.get("bleed_guard_px", 5),
        "feather_mask_px": shot.get("feather_mask_px", 2.5),
        "apply_shadow_gobo": bool(shot.get("apply_shadow_gobo", False)),
        "light_event": str(shot.get("light_event", "passing_lantern")),
        "event_strength": float(shot.get("event_strength", 0.24)),
        "facet_normals": bool(shot.get("facet_normals", True)),
        "edge_breakup": float(shot.get("edge_breakup", 0.26)),
        "step_cadence": int(shot.get("step_cadence", 2)),
        "atmosphere": str(shot.get("atmosphere", "dust_motes")),
        "asset_hashes": asset_hashes,
        "pipeline_ver": "rcp-v4.2-living-brushstroke-cinema",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def build_prompt(prompt: str, style_suffix: str | None = DEFAULT_STYLE_SUFFIX) -> str:
    clean = str(prompt).strip().rstrip(".")
    return f"{clean}.{style_suffix}" if style_suffix else f"{clean}."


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
    """Memory-snapshotted H100 worker (deploy once via `modal deploy scripts/cinema_worker.py` to activate CPU snapshots)."""

    @modal.enter(snap=True)
    def _snapshot_imports(self) -> None:
        """Pre-import heavy CUDA-safe Python/PyTorch runtime BEFORE Modal takes the CPU memory snapshot."""
        import imageio.v3  # noqa: F401
        import numpy  # noqa: F401
        import torch  # noqa: F401
        import torch.nn.functional  # noqa: F401
        from huggingface_hub import hf_hub_download  # noqa: F401
        from PIL import Image, ImageOps  # noqa: F401

        self._snapshotted = True

    @modal.enter(snap=False)
    def _post_snapshot_gpu_imports(self) -> None:
        """Import CUDA-probing libraries (diffusers/spandrel) only after restoring onto the live H100 GPU."""
        import spandrel  # noqa: F401
        from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanVACEPipeline  # noqa: F401
        from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler  # noqa: F401

    @modal.method()
    def render_batch(self, jobs: list[dict[str, Any]]) -> dict[str, Any]:
        return _run_batch_h100_impl(jobs)


def _run_batch_h100_impl(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    """Run all VACE + Wan2.2-I2V-A14B (MIT NAG + direct-VRAM 480p fast path) + RIFE 30fps + upscaler in 1 GPU boot."""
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

    class _NAGCrossAttnProcessor:
        """MIT Normalized Attention Guidance (arXiv:2505.21179) for Wan attn2 cross-attention on CFG-free 4-6 step models."""

        def __init__(self, neg_embeds: torch.Tensor | None = None, nag_scale: float = 4.0, nag_tau: float = 2.5, nag_alpha: float = 0.25):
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

    def _install_nag(pipe, neg_text: str) -> list[_NAGCrossAttnProcessor]:
        """Attach _NAGCrossAttnProcessor strictly to attn2 cross-attention layers; return handle list."""
        procs: list[_NAGCrossAttnProcessor] = []
        try:
            with torch.no_grad():
                raw_neg = pipe.encode_prompt(
                    prompt=neg_text, do_classifier_free_guidance=False,
                    num_videos_per_prompt=1, max_sequence_length=512,
                )[0].detach()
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
                    print(f"[nag] attached MIT NAG processor to {attached} attn2 cross-attention blocks")
        except Exception as exc:
            print(f"[nag] skipped gracefully ({exc})")
        return procs

    raw_clips: dict[str, tuple[list[np.ndarray], float, int | None, bool, str]] = {}
    timings: dict[str, float] = {}
    vace_jobs = [j for j in jobs if j["mode"] in ("vace_3d_project", "vace_depth", "vace_matchcut", "vace_3d_photo")]
    a14b_jobs = [j for j in jobs if j["mode"] == "i2v_a14b"]
    i2v5b_jobs = [j for j in jobs if j["mode"] == "i2v"]

    def _to_u8(frames_seq) -> list[np.ndarray]:
        return [
            f if isinstance(f, np.ndarray) and f.dtype == np.uint8
            else np.clip(np.asarray(f) * 255.0, 0, 255).astype(np.uint8)
            for f in frames_seq
        ]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        # 1) Wan2.2-I2V-A14B (27B MoE, 14B active) + LightX2V + Alibaba PAI Reward LoRAs + PainterI2V motion boost
        if a14b_jobs:
            tl = time.perf_counter()
            vae = AutoencoderKLWan.from_pretrained(WAN22_A14B_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanImageToVideoPipeline.from_pretrained(WAN22_A14B_ID, vae=vae, torch_dtype=torch.bfloat16)
            pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=5.0)
            hi_p = hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_HIGH)
            lo_p = hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
            pipe.load_lora_weights(hi_p, adapter_name="high")
            pipe.load_lora_weights(lo_p, adapter_name="low", load_into_transformer_2=True)
            has_reward = any(float(j.get("reward_lora_weight", 0.0)) > 0.0 for j in a14b_jobs)
            if has_reward:
                try:
                    rhi_p = hf_hub_download(repo_id=REWARD_LORA_REPO, filename=REWARD_LORA_HIGH)
                    rlo_p = hf_hub_download(repo_id=REWARD_LORA_REPO, filename=REWARD_LORA_LOW)
                    pipe.load_lora_weights(rhi_p, adapter_name="reward_hi")
                    pipe.load_lora_weights(rlo_p, adapter_name="reward_lo", load_into_transformer_2=True)
                    print("[a14b] loaded Apache-2.0 Alibaba PAI HPS2.1 + MPS Reward LoRAs")
                except Exception as exc:
                    print(f"[a14b] reward LoRA skipped gracefully ({exc})")
                    has_reward = False
            pipe.set_adapters(["high", "low"], adapter_weights=[1.0, 1.0])
            if hasattr(pipe.vae, "enable_tiling"):
                pipe.vae.enable_tiling()

            # Direct-VRAM H100 fast path for 480x832 framed_plate batches (eliminates PCIe CPU<->GPU shuffling!)
            direct_vram = all(not j.get("native_720p", False) for j in a14b_jobs)
            if direct_vram:
                try:
                    pipe.to("cuda")
                    timings["a14b_placement"] = 1.0  # direct_cuda
                except torch.cuda.OutOfMemoryError:
                    torch.cuda.empty_cache()
                    pipe.enable_model_cpu_offload()
                    direct_vram = False
                    timings["a14b_placement"] = 0.0
            else:
                pipe.enable_model_cpu_offload()
                timings["a14b_placement"] = 0.0
            active_a14b_neg: str | None = None
            nag_procs: list[_NAGCrossAttnProcessor] = []
            timings["a14b_load_s"] = round(time.perf_counter() - tl, 1)
            print(f"[a14b] loaded Wan2.2-I2V-A14B ({'direct_cuda' if direct_vram else 'cpu_offload'}) in {timings['a14b_load_s']}s")

            # PainterI2V mean-centered latent motion-amplitude wrapper (fixes 4-step LightX2V slow-motion damping)
            orig_prepare_latents = pipe.prepare_latents
            active_motion_amp = [1.0]

            def _painter_prepare_latents(*args, **kwargs):
                res = orig_prepare_latents(*args, **kwargs)
                amp = float(active_motion_amp[0])
                if abs(amp - 1.0) > 1e-3 and isinstance(res, tuple) and len(res) >= 2 and torch.is_tensor(res[1]) and res[1].ndim == 5 and res[1].shape[2] > 1:
                    cond = res[1].clone()
                    # Wan I2V condition layout: [mask_ch..., vae_latent_ch(16)]; scale mean-centered delta of latent channels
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
                    return (res[0], cond, *res[2:])
                return res

            pipe.prepare_latents = _painter_prepare_latents

            for j in a14b_jobs:
                tg = time.perf_counter()
                w, h = (720, 1280) if j.get("native_720p", False) else (480, 832)
                n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                n_steps = int(j.get("steps") or 4)
                role = str(j.get("role") or "framed_plate")
                hi_w = 1.35 if (role == "hero_full" and n_steps >= 6) else 1.0
                rw = float(j.get("reward_lora_weight", 0.0)) if has_reward else 0.0
                if has_reward and rw > 0.0:
                    pipe.set_adapters(["high", "reward_hi", "low", "reward_lo"], adapter_weights=[hi_w, rw, 1.0, rw])
                else:
                    pipe.set_adapters(["high", "low"], adapter_weights=[hi_w, 1.0])
                active_motion_amp[0] = float(j.get("motion_amplitude", 1.15))
                neg_text = str(j.get("negative_prompt") or DEFAULT_NEG)
                if float(j.get("nag_scale", 4.0)) > 1.0 and neg_text != active_a14b_neg:
                    nag_procs = _install_nag(pipe, neg_text)
                    active_a14b_neg = neg_text
                for p in nag_procs:
                    p.nag_scale = float(j.get("nag_scale", 4.0))
                img = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                kw: dict[str, Any] = dict(
                    image=img, prompt=j["prompt"], negative_prompt=neg_text,
                    height=h, width=w, num_frames=n_f, num_inference_steps=n_steps,
                    guidance_scale=1.0, guidance_scale_2=1.0,
                    generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                )
                if j.get("last_bytes"):
                    kw["last_image"] = ImageOps.fit(Image.open(io.BytesIO(j["last_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                try:
                    out = pipe(**kw).frames[0]
                except torch.cuda.OutOfMemoryError:
                    torch.cuda.empty_cache()
                    pipe.enable_model_cpu_offload()
                    kw["generator"] = torch.Generator(device="cuda").manual_seed(int(j["seed"]))
                    out = pipe(**kw).frames[0]
                dt = round(time.perf_counter() - tg, 1)
                timings[f"gen_{j['key']}_s"] = dt
                print(
                    f"[a14b] {j['key']} ({w}x{h} {n_f}f {n_steps}st hi={hi_w} rw={rw} ma={active_motion_amp[0]} "
                    f"nag={j.get('nag_scale', 4.0)}) generated in {dt}s"
                )
                raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False, str(j.get("upscaler") or "esrgan"))
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 2) Wan2.1-VACE-14B + LightX2V 6-step LoRA (Depth Rigs & First+Last Match-Cut Bridges)
        if vace_jobs:
            tl = time.perf_counter()
            vae = AutoencoderKLWan.from_pretrained(VACE_MODEL_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanVACEPipeline.from_pretrained(VACE_MODEL_ID, vae=vae, torch_dtype=torch.bfloat16)
            pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=5.0)
            pipe.load_lora_weights(hf_hub_download(repo_id=LIGHTX2V_VACE_REPO, filename=LIGHTX2V_VACE_FILE), adapter_name="lightx2v")
            pipe.set_adapters(["lightx2v"], adapter_weights=[1.0])
            pipe.to("cuda")
            active_neg: str | None = None
            nag_procs: list[_NAGCrossAttnProcessor] = []
            timings["vace_load_s"] = round(time.perf_counter() - tl, 1)

            for j in vace_jobs:
                tg = time.perf_counter()
                w, h = (720, 1280) if j.get("native_720p") else (480, 832)
                c_scale = float(j.get("conditioning_scale", 0.92 if j["mode"] == "vace_3d_photo" else (0.85 if j["mode"] == "vace_depth" else 1.0)))
                n_steps = int(j.get("steps") or 6)
                upscaler = str(j.get("upscaler") or "flashvsr_plus")
                neg_text = str(j.get("negative_prompt") or DEFAULT_NEG)
                if float(j.get("nag_scale", 4.0)) > 1.0 and neg_text != active_neg:
                    nag_procs = _install_nag(pipe, neg_text)
                    active_neg = neg_text
                for p in nag_procs:
                    p.nag_scale = float(j.get("nag_scale", 4.0))
                if j["mode"] == "vace_matchcut":
                    n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                    img_a = ImageOps.fit(Image.open(io.BytesIO(j["frame_start_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    img_b = ImageOps.fit(Image.open(io.BytesIO(j["frame_end_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    extra_refs = [
                        ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                        for b in (j.get("ref_bytes") or [])
                    ]
                    gray = Image.new("RGB", (w, h), (128, 128, 128))
                    bm, wm = Image.new("L", (w, h), 0), Image.new("L", (w, h), 255)
                    out = pipe(
                        video=[img_a] + [gray] * (n_f - 2) + [img_b],
                        mask=[bm] + [wm] * (n_f - 2) + [bm],
                        reference_images=([img_a, img_b] + extra_refs)[:3],
                        prompt=j["prompt"], negative_prompt=neg_text,
                        height=h, width=w, num_frames=n_f, num_inference_steps=n_steps,
                        guidance_scale=1.0, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    ).frames[0]
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, int(j.get("out_frames") or 41), True, upscaler)
                elif j["mode"] == "vace_3d_project":
                    pp = tmp / f"{j['key']}_proj.mp4"
                    mp = tmp / f"{j['key']}_proj_mask.mp4"
                    pp.write_bytes(j["projected_bytes"])
                    mp.write_bytes(j["mask_bytes"])
                    src_p = [Image.fromarray(f).convert("RGB") for f in iio.imiter(str(pp), plugin="FFMPEG")]
                    src_m = [Image.fromarray(f).convert("L") for f in iio.imiter(str(mp), plugin="FFMPEG")]
                    n_f = ((min(len(src_p), len(src_m), int(j["frames"])) - 1) // 4) * 4 + 1
                    idxs = [int(round(i * (len(src_p) - 1) / max(1, n_f - 1))) for i in range(n_f)]
                    p_frames = [src_p[i].resize((w, h), Image.Resampling.LANCZOS) for i in idxs]
                    m_frames = [src_m[i].resize((w, h), Image.Resampling.NEAREST) for i in idxs]
                    refs = [
                        ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                        for b in (j.get("ref_bytes") or [])
                    ]
                    kw = dict(
                        video=p_frames, mask=m_frames, prompt=j["prompt"], negative_prompt=neg_text,
                        height=h, width=w, num_frames=len(p_frames), num_inference_steps=n_steps,
                        guidance_scale=1.0, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    )
                    if refs:
                        kw["reference_images"] = refs
                    raw_clips[j["key"]] = (_to_u8(pipe(**kw).frames[0]), 16.0, j.get("out_frames"), False, upscaler)
                elif j["mode"] == "vace_3d_photo":
                    wp = tmp / f"{j['key']}_warped.mp4"
                    mp = tmp / f"{j['key']}_mask.mp4"
                    wp.write_bytes(j["warped_bytes"])
                    mp.write_bytes(j["mask_bytes"])
                    src_w = [Image.fromarray(f).convert("RGB") for f in iio.imiter(str(wp), plugin="FFMPEG")]
                    src_m = [Image.fromarray(f).convert("L") for f in iio.imiter(str(mp), plugin="FFMPEG")]
                    n_f = ((min(len(src_w), len(src_m), int(j["frames"])) - 1) // 4) * 4 + 1
                    idxs = [int(round(i * (len(src_w) - 1) / max(1, n_f - 1))) for i in range(n_f)]
                    w_frames = [src_w[i].resize((w, h), Image.Resampling.LANCZOS) for i in idxs]
                    m_frames = [src_m[i].resize((w, h), Image.Resampling.NEAREST) for i in idxs]
                    hero_ref = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    out = pipe(
                        video=w_frames, mask=m_frames, reference_images=[hero_ref],
                        prompt=j["prompt"], negative_prompt=neg_text,
                        height=h, width=w, num_frames=len(w_frames), num_inference_steps=n_steps,
                        guidance_scale=1.0, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    ).frames[0]
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False, upscaler)
                else:
                    dp = tmp / f"{j['key']}_depth.mp4"
                    dp.write_bytes(j["depth_bytes"])
                    src_f = [Image.fromarray(f).convert("RGB") for f in iio.imiter(str(dp), plugin="FFMPEG")]
                    n_f = ((min(len(src_f), int(j["frames"])) - 1) // 4) * 4 + 1
                    idxs = [int(round(i * (len(src_f) - 1) / max(1, n_f - 1))) for i in range(n_f)]
                    frames = [src_f[i].resize((w, h), Image.Resampling.LANCZOS) for i in idxs]

                    # Multi-keyframe pixel-lock (v4.0 fix): pin frame0/frame_last/keyframes with mask=0 black!
                    kf_raw: dict[int, bytes] = {}
                    for k_str, kb in (j.get("keyframe_bytes") or {}).items():
                        kf_raw[int(k_str)] = kb
                    if j.get("frame0_bytes") and 0 not in kf_raw:
                        kf_raw[0] = j["frame0_bytes"]
                    if j.get("frame_last_bytes") and -1 not in kf_raw and (n_f - 1) not in kf_raw:
                        kf_raw[-1] = j["frame_last_bytes"]

                    mask_frames: list[Image.Image] | None = None
                    refs: list[Image.Image] = []
                    if kf_raw:
                        bm, wm = Image.new("L", (w, h), 0), Image.new("L", (w, h), 255)
                        mask_frames = [wm] * n_f
                        for raw_idx, kb in kf_raw.items():
                            fi = resolve_keyframe_indices([raw_idx], n_f)[0]
                            k_img = ImageOps.fit(Image.open(io.BytesIO(kb)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                            frames[fi] = k_img
                            mask_frames[fi] = bm
                            refs.append(k_img)
                    refs.extend(
                        ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                        for b in (j.get("ref_bytes") or [])
                    )
                    kw = dict(
                        video=frames, mask=mask_frames, prompt=j["prompt"], negative_prompt=neg_text,
                        height=h, width=w, num_frames=len(frames), num_inference_steps=n_steps,
                        guidance_scale=1.0, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    )
                    if refs:
                        kw["reference_images"] = refs
                    raw_clips[j["key"]] = (_to_u8(pipe(**kw).frames[0]), 16.0, j.get("out_frames"), False, upscaler)
                dt = round(time.perf_counter() - tg, 1)
                timings[f"gen_{j['key']}_s"] = dt
                print(f"[vace] {j['key']} ({j['mode']} {w}x{h} {n_steps}st cs={c_scale} nag={j.get('nag_scale', 4.0)} up={upscaler}) generated in {dt}s")
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

            # 2B) Zero-Weight Wan2.2-I2V-A14B Low-Noise Expert (transformer_2 + MPS LoRA) 2-Step SDEdit Refiner
            refine_jobs = [j for j in vace_jobs if j.get("refine_wan22") and j["key"] in raw_clips]
            if refine_jobs:
                tr_load = time.perf_counter()
                try:
                    vae_r = AutoencoderKLWan.from_pretrained(WAN22_A14B_ID, subfolder="vae", torch_dtype=torch.float32)
                    pipe_r = WanImageToVideoPipeline.from_pretrained(
                        WAN22_A14B_ID, transformer=None, vae=vae_r, torch_dtype=torch.bfloat16,
                    )
                    # Alias transformer -> transformer_2 so diffusers LoRA loader & _install_nag operate on the single 14B low-noise expert without loading transformer_1
                    pipe_r.transformer = pipe_r.transformer_2
                    lo_p = hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
                    pipe_r.load_lora_weights(lo_p, adapter_name="low")
                    try:
                        rlo_p = hf_hub_download(repo_id=REWARD_LORA_REPO, filename=REWARD_LORA_LOW)
                        pipe_r.load_lora_weights(rlo_p, adapter_name="reward_lo")
                        pipe_r.set_adapters(["low", "reward_lo"], adapter_weights=[1.0, 0.35])
                        has_mps = True
                    except Exception as r_exc:
                        print(f"[wan22_refine] MPS reward LoRA skipped ({r_exc})")
                        pipe_r.set_adapters(["low"], adapter_weights=[1.0])
                        has_mps = False
                    if hasattr(pipe_r.vae, "enable_tiling"):
                        pipe_r.vae.enable_tiling()
                    pipe_r.to("cuda")
                    active_ref_neg: str | None = None
                    nag_r: list[_NAGCrossAttnProcessor] = []
                    timings["wan22_refine_load_s"] = round(time.perf_counter() - tr_load, 1)
                    print(f"[wan22_refine] loaded Low-Noise Expert transformer_2 (mps={has_mps}) in {timings['wan22_refine_load_s']}s")

                    lat_mean = torch.tensor(vae_r.config.latents_mean, device="cuda", dtype=torch.float32).view(1, vae_r.config.z_dim, 1, 1, 1)
                    lat_std = 1.0 / torch.tensor(vae_r.config.latents_std, device="cuda", dtype=torch.float32).view(1, vae_r.config.z_dim, 1, 1, 1)

                    with torch.no_grad():
                        for j in refine_jobs:
                            t_rf = time.perf_counter()
                            key = j["key"]
                            frs, sfps, custom_out_f, ease_s, upscaler = raw_clips[key]
                            h, w = frs[0].shape[0], frs[0].shape[1]
                            n_f = len(frs)
                            sigma_0 = max(0.12, min(0.50, float(j.get("refine_strength", 0.28))))
                            neg_text_r = str(j.get("negative_prompt") or DEFAULT_NEG)
                            if float(j.get("nag_scale", 4.0)) > 1.0 and neg_text_r != active_ref_neg:
                                pipe_r.transformer_2 = None
                                nag_r = _install_nag(pipe_r, neg_text_r)
                                pipe_r.transformer_2 = pipe_r.transformer
                                active_ref_neg = neg_text_r
                            for p in nag_r:
                                p.nag_scale = float(j.get("nag_scale", 4.0))

                            # Encode VACE video frames into shared 16-ch Wan VAE latent space
                            vid_t = (
                                torch.from_numpy(np.stack(frs, axis=0))
                                .permute(3, 0, 1, 2)
                                .unsqueeze(0)
                                .to(device="cuda", dtype=torch.float32)
                                / 127.5
                                - 1.0
                            )
                            z0 = (vae_r.encode(vid_t).latent_dist.mode().float() - lat_mean) * lat_std

                            # Anchor Frame-0 with Clay-to-Photoreal frame0_bytes / hero_bytes if supplied, else VACE frame 0
                            anchor_b = j.get("frame0_bytes") or j.get("hero_bytes")
                            anchor_img = (
                                ImageOps.fit(Image.open(io.BytesIO(anchor_b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                                if anchor_b
                                else Image.fromarray(frs[0]).convert("RGB")
                            )
                            img_t = pipe_r.video_processor.preprocess(anchor_img, height=h, width=w).to(device="cuda", dtype=torch.float32)
                            gen = torch.Generator(device="cuda").manual_seed(int(j["seed"]) + 1009)
                            _, cond_t = pipe_r.prepare_latents(
                                image=img_t, batch_size=1, num_channels_latents=vae_r.config.z_dim,
                                height=h, width=w, num_frames=n_f, dtype=torch.float32, device="cuda", generator=gen,
                            )
                            prompt_embeds = pipe_r.encode_prompt(
                                prompt=j["prompt"], do_classifier_free_guidance=False,
                                num_videos_per_prompt=1, max_sequence_length=512,
                                device="cuda", dtype=torch.bfloat16,
                            )[0]

                            # 2-step flow-matching SDEdit strictly inside transformer_2's low-noise regime
                            eps = torch.randn(z0.shape, generator=gen, device="cuda", dtype=torch.float32)
                            sigmas = [sigma_0, sigma_0 * 0.45, 0.0]
                            z = (1.0 - sigmas[0]) * z0 + sigmas[0] * eps
                            for s_cur, s_nxt in zip(sigmas[:-1], sigmas[1:]):
                                t_val = torch.tensor([s_cur * 1000.0], device="cuda", dtype=torch.float32)
                                model_in = torch.cat([z, cond_t], dim=1).to(dtype=torch.bfloat16)
                                v_pred = pipe_r.transformer_2(
                                    hidden_states=model_in,
                                    timestep=t_val,
                                    encoder_hidden_states=prompt_embeds,
                                    return_dict=False,
                                )[0].float()
                                z = z + (s_nxt - s_cur) * v_pred

                            z_dec = (z / lat_std) + lat_mean
                            vid_out = vae_r.decode(z_dec.to(dtype=vae_r.dtype), return_dict=False)[0]
                            vid_u8 = (
                                ((vid_out[0].float().clamp(-1.0, 1.0) + 1.0) * 127.5)
                                .round()
                                .byte()
                                .permute(1, 2, 3, 0)
                                .cpu()
                                .numpy()
                            )
                            refined_frs = [vid_u8[k] for k in range(vid_u8.shape[0])]
                            raw_clips[key] = (refined_frs, sfps, custom_out_f, ease_s, upscaler)
                            dt_rf = round(time.perf_counter() - t_rf, 1)
                            timings[f"refine_{key}_s"] = dt_rf
                            timings[f"refined_{key}"] = 1.0
                            print(f"[wan22_refine] {key} refined {len(refined_frs)}f (sigma={sigma_0:.2f}, 2-step transformer_2+MPS) in {dt_rf}s")
                            del vid_t, z0, cond_t, prompt_embeds, eps, z, z_dec, vid_out
                            torch.cuda.empty_cache()

                    del pipe_r, vae_r
                    gc.collect()
                    torch.cuda.empty_cache()
                except Exception as exc:
                    print(f"[wan22_refine] skipped gracefully ({exc})")
                    timings["wan22_refine_error"] = 1.0
                    gc.collect()
                    torch.cuda.empty_cache()

        # 3) Lightweight Wan2.2-TI2V-5B fallback (20 steps @ 704x1280 24fps)
        if i2v5b_jobs:
            vae = AutoencoderKLWan.from_pretrained(WAN22_5B_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanImageToVideoPipeline.from_pretrained(WAN22_5B_ID, vae=vae, torch_dtype=torch.bfloat16)
            pipe.to("cuda")
            for j in i2v5b_jobs:
                tg = time.perf_counter()
                w, h, n_f = 704, 1280, ((int(j["frames"]) - 1) // 4) * 4 + 1
                img = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                out = pipe(
                    image=img, prompt=j["prompt"], negative_prompt=str(j.get("negative_prompt") or DEFAULT_NEG),
                    height=h, width=w, num_frames=n_f, num_inference_steps=20, guidance_scale=5.0,
                    generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                ).frames[0]
                timings[f"gen_{j['key']}_s"] = round(time.perf_counter() - tg, 1)
                raw_clips[j["key"]] = (_to_u8(out), 24.0, j.get("out_frames"), False, str(j.get("upscaler") or "esrgan"))
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 4) In-container MIT RIFE v4.26 arbitrary-timestep 30fps + Apache-2.0 FlashVSR+ (or BSD RealESRGAN_x2plus) 1080x1920
        polish_dir = Path(CACHE_MOUNT) / "polish"
        polish_dir.mkdir(parents=True, exist_ok=True)
        rife_dir, esr_path = polish_dir / "RIFEv4.26_0921", polish_dir / "RealESRGAN_x2plus.pth"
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

        # Lazy-init FlashVSR+ Turbo RY-DMD (Apache-2.0) and/or RealESRGAN_x2plus (BSD-3-Clause)
        fvsr_pipe = None
        if any(v[4] == "flashvsr_plus" for v in raw_clips.values()):
            try:
                tfv = time.perf_counter()
                fvsr_root = Path("/opt/FlashVSR_Plus")
                fvsr_op = fvsr_root / "operators" / "flashvsr_attn"
                for p_add in (str(fvsr_op), str(fvsr_root)):
                    if p_add not in sys.path:
                        sys.path.insert(0, p_add)
                from inference import InferenceRequest, build_inference_pipeline
                from inference.loading import ModelPaths
                from inference.presets import stream_config_for_mode

                dit_p = hf_hub_download(repo_id=FLASHVSR_PLUS_REPO, filename="turbo/dit.safetensors")
                lq_p = hf_hub_download(repo_id=FLASHVSR_PLUS_REPO, filename="turbo/lq_proj_in.safetensors")
                tcd_p = hf_hub_download(repo_id=FLASHVSR_PLUS_REPO, filename="TCDecoder.ckpt")
                fvsr_cfg = stream_config_for_mode(
                    "turbo",
                    device="cuda:0",
                    temporal_compression=4,
                    color_correction=True,
                    attn_kernel="auto",
                )
                fvsr_paths = ModelPaths(
                    dit=dit_p,
                    lq_projection=lq_p,
                    context=str(fvsr_root / "prompt_tensor/posi_prompt.pth"),
                    tiny_decoder=tcd_p,
                )
                fvsr_pipe = build_inference_pipeline(fvsr_cfg, fvsr_paths)
                timings["flashvsr_load_s"] = round(time.perf_counter() - tfv, 1)
                print(f"[flashvsr+] loaded Apache-2.0 FlashVSR+ Turbo RY-DMD (attn={fvsr_cfg.attn_kernel}) in {timings['flashvsr_load_s']}s")
            except Exception as exc:
                print(f"[flashvsr+] init failed, falling back to RealESRGAN ({exc})")
                fvsr_pipe = None

        esr = None
        def _get_esr():
            nonlocal esr
            if esr is None:
                if not esr_path.is_file():
                    urllib.request.urlretrieve(ESRGAN_URL, str(esr_path))
                esr = spandrel.ModelLoader(device="cuda").load_from_file(str(esr_path)).model.cuda().half().eval()
            return esr

        clips_out: dict[str, bytes] = {}
        with torch.no_grad():
            for key, (frs, sfps, custom_out_f, ease_s, upscaler) in raw_clips.items():
                tp = time.perf_counter()
                n_src, h0, w0 = len(frs), frs[0].shape[0], frs[0].shape[1]
                n_out = int(custom_out_f) if custom_out_f else (int(round(((n_src - 1) / sfps) * 30.0)) + 1)
                ph, pw = ((h0 - 1) // 64 + 1) * 64, ((w0 - 1) // 64 + 1) * 64
                t_src = [F.pad(torch.from_numpy(f).cuda().permute(2, 0, 1).unsqueeze(0).float().div_(255.0), (0, pw - w0, 0, ph - h0), mode="replicate") for f in frs]

                # Step 4A: MIT RIFE v4.26 arbitrary-timestep interpolation -> smooth 30fps frames [n_out, 3, h0, w0]
                rife_frames: list[torch.Tensor] = []
                for k_i in range(n_out):
                    if ease_s:
                        u = k_i / max(1, n_out - 1)
                        pos = (u * u * (3.0 - 2.0 * u)) * (n_src - 1)
                    else:
                        pos = (k_i / 30.0) * sfps
                    i0, i1 = min(n_src - 1, int(pos)), min(n_src - 1, int(pos) + 1)
                    frac = pos - i0
                    tf = t_src[i0] if (i0 == i1 or frac < 1e-3) else (t_src[i1] if frac > 0.999 else flownet(torch.cat([t_src[i0], t_src[i1]], 1), frac, [16.0, 8.0, 4.0, 2.0, 1.0])[2][-1])
                    rife_frames.append(tf[0, :, :h0, :w0].clamp(0.0, 1.0).cpu())
                del t_src
                torch.cuda.empty_cache()

                out_mp4 = tmp / f"{key}.mp4"
                proc = subprocess.Popen(
                    ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
                     "-s", "1080x1920", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                     "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                     "-movflags", "+faststart", str(out_mp4)],
                    stdin=subprocess.PIPE,
                )
                assert proc.stdin is not None

                used_upscaler = False
                if upscaler == "bicubic":
                    for rf in rife_frames:
                        fr = rf.unsqueeze(0).cuda().float().clamp_(0.0, 1.0)
                        sc = max(1920 / fr.shape[2], 1080 / fr.shape[3])
                        nh, nw = int(round(fr.shape[2] * sc)), int(round(fr.shape[3] * sc))
                        rs = F.interpolate(fr, size=(nh, nw), mode="bicubic", align_corners=False, antialias=True)
                        y0, x0 = (nh - 1920) // 2, (nw - 1080) // 2
                        proc.stdin.write((rs[0, :, y0 : y0 + 1920, x0 : x0 + 1080].clamp_(0.0, 1.0).permute(1, 2, 0) * 255.0).round().byte().cpu().numpy().tobytes())
                    used_upscaler = True
                    timings[f"upscaler_{key}"] = 0.0  # bicubic (zero photo-VSR/ESRGAN hallucination)
                    print(f"[bicubic] {key} upscaled {len(rife_frames)}f cleanly ({w0}x{h0} -> 1080x1920)")
                elif upscaler == "flashvsr_plus" and fvsr_pipe is not None:
                    try:
                        # Exact 9:16 128-multiple canvas (1152x2048 -> bicubic supersample to 1080x1920, 0% aspect distortion)
                        lq = torch.stack(rife_frames, dim=1).unsqueeze(0).float() * 2.0 - 1.0  # [1, 3, F, H, W] in [-1, 1]
                        res_fv = fvsr_pipe.infer(InferenceRequest(lq_video=lq, height=2048, width=1152, fps=30.0))
                        vid = res_fv.video
                        assert vid is not None, "FlashVSR+ returned empty video tensor"
                        if vid.ndim == 5:
                            vid = vid[0]  # [3, F, H, W]
                        is_signed = float(vid.min().item()) < -0.05
                        n_fv = vid.shape[1]
                        for k_i in range(n_fv):
                            fr = vid[:, k_i].float().cuda().unsqueeze(0)
                            fr = (fr.clamp(-1.0, 1.0) * 0.5 + 0.5) if is_signed else fr.clamp(0.0, 1.0)
                            rs = F.interpolate(fr, size=(1920, 1080), mode="bicubic", align_corners=False, antialias=True)
                            proc.stdin.write((rs[0].clamp(0.0, 1.0).permute(1, 2, 0) * 255.0).round().byte().cpu().numpy().tobytes())
                        used_upscaler = True
                        timings[f"upscaler_{key}"] = 2.0  # flashvsr_plus
                        print(f"[flashvsr+] {key} upscaled {n_fv}f via 1-step RY-DMD (1152x2048 -> 1080x1920)")
                        del lq, res_fv, vid
                        torch.cuda.empty_cache()
                    except Exception as exc:
                        print(f"[flashvsr+] {key} runtime fallback to RealESRGAN ({exc})")

                if not used_upscaler:
                    esr_m = _get_esr()
                    for rf in rife_frames:
                        sr = esr_m(rf.unsqueeze(0).cuda().half()).float().clamp_(0.0, 1.0)
                        sc = max(1920 / sr.shape[2], 1080 / sr.shape[3])
                        nh, nw = int(round(sr.shape[2] * sc)), int(round(sr.shape[3] * sc))
                        rs = F.interpolate(sr, size=(nh, nw), mode="bicubic", align_corners=False, antialias=True)
                        y0, x0 = (nh - 1920) // 2, (nw - 1080) // 2
                        proc.stdin.write((rs[0, :, y0 : y0 + 1920, x0 : x0 + 1080].clamp_(0.0, 1.0).permute(1, 2, 0) * 255.0).round().byte().cpu().numpy().tobytes())
                    timings[f"upscaler_{key}"] = 1.0  # esrgan

                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError(f"FFmpeg encode failed for {key}")
                clips_out[key] = out_mp4.read_bytes()
                timings[f"polish_{key}_s"] = round(time.perf_counter() - tp, 1)

    after_count = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if after_count != before_count:
        model_cache.commit()
    return {"clips": clips_out, "timings": timings, "elapsed_s": round(time.perf_counter() - t0, 2)}


def finish_noir_painted_plate(
    raw_mp4: Path,
    out_mp4: Path,
    shot: dict[str, Any],
    *,
    rig_dir: Path | None = None,
    z_maps_npy: Path | None = None,
    work_dir: Path | None = None,
) -> Path:
    """Apply $0.00 local CPU `apply_painted_canvas_finish()` to any rendered `look='noir_painted'` MP4 plate."""
    import subprocess
    import numpy as np
    from PIL import Image

    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from scripts.blender_rigs import eval_rig_mist_bounds
    from scripts.cinema_optics import apply_painted_canvas_finish, load_rig_depth_meters, load_rig_normals
    from scripts.composite_helpers import probe_reel_mp4
    from scripts.scene_composer import eval_spec_mist_bounds

    info = probe_reel_mp4(raw_mp4)
    w, h = int(info["width"]), int(info["height"])
    raw_bytes = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(raw_mp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    frame_sz = w * h * 3
    n = len(raw_bytes) // frame_sz
    if n <= 0:
        raise RuntimeError(f"Decoded 0 frames from {raw_mp4}")
    frames = [
        np.frombuffer(raw_bytes[i * frame_sz : (i + 1) * frame_sz], dtype=np.uint8).reshape((h, w, 3)).copy()
        for i in range(n)
    ]

    z_maps: list[np.ndarray] | None = None
    n_maps: list[np.ndarray] | None = None

    if rig_dir is not None and any(rig_dir.glob("depth_*.png")):
        if shot.get("scene_spec") is not None:
            ms, md = eval_spec_mist_bounds(shot["scene_spec"])
        elif shot.get("rig"):
            ms, md = eval_rig_mist_bounds(str(shot["rig"]))
        else:
            ms, md = 0.14, 11.0
        z_maps = load_rig_depth_meters(rig_dir, ms, md, target_n=n, target_size=(w, h))
        if any(rig_dir.glob("normal_*.png")):
            n_maps = load_rig_normals(rig_dir, target_n=n, target_size=(w, h))
    elif z_maps_npy is not None and z_maps_npy.is_file():
        z_src = np.load(str(z_maps_npy))
        n_src = len(z_src)
        z_maps = []
        for k in range(n):
            pos = (k / max(1, n - 1)) * (n_src - 1)
            i0 = min(n_src - 1, int(pos))
            i1 = min(n_src - 1, i0 + 1)
            frac = pos - i0
            zb = z_src[i0].astype(np.float32) * (1.0 - frac) + z_src[i1].astype(np.float32) * frac
            z_maps.append(np.asarray(Image.fromarray(zb, mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32))
    else:
        # Universal $0.00 CPU Apache-2.0 Depth-Anything-V2-Small fallback (i2v_a14b / vace_matchcut / pre-baked depth)
        from scripts.video_depth import extract_video_depth_maps

        vd_dir = (work_dir or out_mp4.parent) / f"_vdepth_{shot['key']}"
        d_files = extract_video_depth_maps(raw_mp4, vd_dir)
        raw_near = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) / 255.0 for p in d_files]
        n_src = len(raw_near)
        z_near, z_far = 1.4, 8.5
        z_maps = []
        for k in range(n):
            pos = (k / max(1, n - 1)) * (n_src - 1)
            i0 = min(n_src - 1, int(pos))
            i1 = min(n_src - 1, i0 + 1)
            frac = pos - i0
            nm = raw_near[i0] * (1.0 - frac) + raw_near[i1] * frac
            inv_z = (1.0 / z_far) + nm * ((1.0 / z_near) - (1.0 / z_far))
            zm = (1.0 / np.maximum(inv_z, 1e-4)).astype(np.float32)
            z_maps.append(np.asarray(Image.fromarray(zm, mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32))

    lp = shot.get("light_pos_xy")
    light_xy = (float(lp[0]), float(lp[1])) if isinstance(lp, (list, tuple)) and len(lp) == 2 else (0.50, 0.56)
    finished = apply_painted_canvas_finish(
        frames,
        z_maps,
        normal_maps=n_maps,
        light_pos_xy=light_xy,
        breathe_strength=float(shot.get("breathe_strength", 0.12)),
        brush_strength=resolve_brush_strength(shot),
        impasto_strength=float(shot.get("impasto_strength", 0.16)),
        linen_strength=float(shot.get("linen_strength", 0.014)),
        mist_strength=float(shot.get("mist_strength", 0.12)),
        light_event=str(shot.get("light_event", "passing_lantern")),
        event_strength=float(shot.get("event_strength", 0.24)),
        facet_normals=bool(shot.get("facet_normals", True)),
        edge_breakup=float(shot.get("edge_breakup", 0.26)),
        step_cadence=int(shot.get("step_cadence", 2)),
        atmosphere=str(shot.get("atmosphere", "dust_motes")),
        seed=int(shot.get("seed", 42)),
    )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "30", "-i", "-",
            "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
            "-r", "30", "-vsync", "cfr",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert enc.stdin is not None
    for fr in finished:
        enc.stdin.write(fr.tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError(f"FFmpeg encode failed for painted finish: {out_mp4}")
    return out_mp4


def _dispatch_modal_batch(
    pending: list[dict[str, Any]],
    *,
    modes_needed: list[str],
    upscalers_needed: list[str],
    use_reward: bool,
    use_refine: bool,
) -> dict[str, Any]:
    """Use deployed memory-snapshotted CinemaH100Worker when available, falling back to ephemeral app.run()."""
    try:
        worker_cls = modal.Cls.from_name(APP_NAME, "CinemaH100Worker")
        warm_fn = modal.Function.from_name(APP_NAME, "warm_model_cache_cpu")
        warm_info = warm_fn.remote(
            modes_needed, upscalers=upscalers_needed, use_reward_lora=use_reward, use_wan22_refine=use_refine,
        )
        print(f"[cache] deployed cpu pre-warm: {warm_info}", flush=True)
        return worker_cls().render_batch.remote(pending)
    except Exception as exc:
        print(f"[modal] deployed CinemaH100Worker fallback ({exc}); running ephemeral app...", flush=True)
        with modal.enable_output(), app.run():
            warm_info = warm_model_cache_cpu.remote(
                modes_needed, upscalers=upscalers_needed, use_reward_lora=use_reward, use_wan22_refine=use_refine,
            )
            print(f"[cache] cpu pre-warm: {warm_info}", flush=True)
            return CinemaH100Worker().render_batch.remote(pending)


def generate_plates(manifest_path: Path, out_dir: Path) -> dict[str, Any]:
    """Generate, auto-finish (`noir_painted`), and SHA-256 cache all declared shots in one warm Modal H100 batch."""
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
    finish_meta: dict[str, tuple[dict[str, Any], Path | None, Path | None]] = {}

    for s in shots:
        key, mode = str(s["key"]), str(s.get("mode") or "i2v_a14b")
        look = resolve_look(s)
        paths = [
            p for p in [
                _resolve(s.get("hero_image")), _resolve(s.get("last_image")),
                _resolve(s.get("frame_start")), _resolve(s.get("frame_end")),
                _resolve(s.get("depth_mp4")), _resolve(s.get("frame0_image")), _resolve(s.get("frame_last_image")),
                _resolve(s.get("projected_rgb_mp4")), _resolve(s.get("disocclusion_mask_mp4")),
                _resolve(s.get("backdrop_image")),
            ]
            if p
        ]
        kf_paths = [p for p in (_resolve(v) for v in (s.get("keyframes") or {}).values()) if p]
        ref_paths = [p for p in (_resolve(r) for r in (s.get("ref_images") or [])) if p]
        asset_hashes = [hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in paths + kf_paths + ref_paths if p.is_file()]
        h = shot_sha256(s, asset_hashes)
        hashes[key] = h
        if cache.get(key) == h and (out_dir / f"{key}.mp4").is_file():
            cached.append(key)
            continue

        # Resume local painted finish if a previous run already saved matching raw Modal bytes ($0.00 GPU!)
        raw_resume = out_dir / f"_raw_{key}.mp4"
        if resolve_painted_finish(s) and cache.get(f"_raw:{key}") == h and raw_resume.is_file():
            r_dir = _resolve(s.get("rig_dir"))
            if r_dir is None:
                pr_cand = _resolve(s.get("projected_rgb_mp4"))
                for cand in (pr_cand.parent if pr_cand else None, out_dir / f"_proj_{key}", out_dir / f"_rig_{key}"):
                    if cand is not None and any(cand.glob("depth_*.png")):
                        r_dir = cand
                        break
            z_cand = out_dir / f"_photo3d_{key}" / f"{s.get('photo_rig') or 'dolly_push_3d'}_z_maps.npy"
            finish_noir_painted_plate(
                raw_resume, out_dir / f"{key}.mp4", s,
                rig_dir=r_dir, z_maps_npy=z_cand if z_cand.is_file() else None, work_dir=out_dir,
            )
            raw_resume.unlink(missing_ok=True)
            cache.pop(f"_raw:{key}", None)
            cache[key] = h
            mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            cached.append(key)
            continue

        shot_rig_dir: Path | None = _resolve(s.get("rig_dir"))
        shot_z_npy: Path | None = None

        job: dict[str, Any] = {
            "key": key,
            "mode": mode,
            "look": look,
            "role": str(s.get("role") or "framed_plate").strip(),
            "prompt": build_prompt(s["prompt"], resolve_style_suffix(s)),
            "negative_prompt": resolve_negative_prompt(s),
            "native_720p": resolve_native_720p(s),
            "steps": resolve_steps(s),
            "conditioning_scale": resolve_conditioning_scale(s),
            "nag_scale": resolve_nag_scale(s),
            "upscaler": resolve_upscaler(s),
            "motion_amplitude": resolve_motion_amplitude(s),
            "reward_lora_weight": resolve_reward_lora_weight(s),
            "refine_wan22": resolve_refine_wan22(s),
            "refine_strength": resolve_refine_strength(s),
            "frames": int(s.get("frames", default_frames_for_mode(mode))),
            "out_frames": s.get("out_frames"),
            "seed": int(s.get("seed", 42)),
        }
        if mode in ("i2v", "i2v_a14b"):
            hp = _resolve(s["hero_image"])
            assert hp is not None and hp.is_file(), f"Missing hero_image: {hp}"
            job["hero_bytes"] = hp.read_bytes()
            lp = _resolve(s.get("last_image"))
            if lp and lp.is_file():
                job["last_bytes"] = lp.read_bytes()
        elif mode == "vace_matchcut":
            fa, fb = _resolve(s["frame_start"]), _resolve(s["frame_end"])
            assert fa and fa.is_file() and fb and fb.is_file(), f"Missing matchcut frames: {fa}, {fb}"
            job["frame_start_bytes"] = fa.read_bytes()
            job["frame_end_bytes"] = fb.read_bytes()
            if ref_paths:
                job["ref_bytes"] = [p.read_bytes() for p in ref_paths if p.is_file()][:2]
        elif mode == "vace_3d_project":
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            pr_p = _resolve(s.get("projected_rgb_mp4"))
            pm_p = _resolve(s.get("disocclusion_mask_mp4"))
            if pr_p is None or pm_p is None:
                from scripts.blender_projector import render_projected_painting
                kf_map: dict[int, Path] = {}
                for kf_k, kf_v in (s.get("keyframes") or {}).items():
                    kp = _resolve(kf_v)
                    assert kp is not None and kp.is_file(), f"Missing keyframe image {kf_k}: {kp}"
                    idx0 = resolve_keyframe_indices([kf_k], job["frames"])[0]
                    kf_map[idx0 + 1] = kp  # Blender frames are 1-based
                ov_map: dict[int, float] = {}
                for ok, ov in (s.get("keyframe_overscans") or {}).items():
                    idx0 = resolve_keyframe_indices([ok], job["frames"])[0]
                    ov_map[idx0 + 1] = float(ov)
                bd_p = _resolve(s.get("backdrop_image"))
                proj_res = render_projected_painting(
                    s["scene_spec"],
                    kf_map,
                    out_dir / f"_proj_{key}",
                    num_frames=job["frames"],
                    width=720 if job["native_720p"] else 480,
                    height=1280 if job["native_720p"] else 832,
                    bleed_guard_px=int(s.get("bleed_guard_px", 5)),
                    feather_mask_px=float(s.get("feather_mask_px", 2.5)),
                    keyframe_overscans=ov_map or None,
                    apply_shadow_gobo=bool(s.get("apply_shadow_gobo", False)),
                    living_mask_boxes=s.get("living_mask_boxes"),
                    painterly_geometry=(look == "noir_painted"),
                    backdrop_image=bd_p,
                )
                pr_p = Path(proj_res["projected_rgb_mp4"])
                pm_p = Path(proj_res["disocclusion_mask_mp4"])
                shot_rig_dir = Path(proj_res["rig_dir"])
            elif shot_rig_dir is None and any(pr_p.parent.glob("depth_*.png")):
                shot_rig_dir = pr_p.parent
            assert pr_p.is_file() and pm_p.is_file(), f"Missing projected_rgb_mp4/disocclusion_mask_mp4: {pr_p}, {pm_p}"
            job["projected_bytes"] = pr_p.read_bytes()
            job["mask_bytes"] = pm_p.read_bytes()
            job["ref_bytes"] = [p.read_bytes() for p in (ref_paths + kf_paths) if p.is_file()][:3]
        elif mode == "vace_3d_photo":
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            hp = _resolve(s["hero_image"])
            assert hp is not None and hp.is_file(), f"Missing hero_image for vace_3d_photo: {hp}"
            from scripts.photo_3d_cam import render_photo_3d_trajectory
            p_res = render_photo_3d_trajectory(
                hp,
                out_dir / f"_photo3d_{key}",
                preset=str(s.get("photo_rig") or "dolly_push_3d"),
                num_frames=job["frames"],
                width=720 if job["native_720p"] else 480,
                height=1280 if job["native_720p"] else 832,
            )
            shot_z_npy = Path(p_res["z_maps_npy"])
            job["warped_bytes"] = Path(p_res["warped_mp4"]).read_bytes()
            job["mask_bytes"] = Path(p_res["mask_mp4"]).read_bytes()
            job["hero_bytes"] = hp.read_bytes()
        else:
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            dp = _resolve(s.get("depth_mp4"))
            if dp is None:
                rig_out = out_dir / f"_rig_{key}"
                if s.get("scene_spec") is not None:
                    from scripts.scene_composer import render_composed_scene
                    is_painted = look == "noir_painted"
                    c_res = render_composed_scene(
                        s["scene_spec"],
                        rig_out,
                        num_frames=job["frames"],
                        painterly_depth=is_painted,
                        painterly_clay=is_painted,
                        painterly_geometry=is_painted,
                    )
                    dp = Path(c_res["depth_mp4"])
                else:
                    from scripts.blender_rigs import render_blender_rig_depth
                    dp = render_blender_rig_depth(str(s["rig"]), rig_out, num_frames=job["frames"])
                shot_rig_dir = rig_out
            elif shot_rig_dir is None and any(dp.parent.glob("depth_*.png")):
                shot_rig_dir = dp.parent
            job["depth_bytes"] = dp.read_bytes()
            f0p = _resolve(s.get("frame0_image"))
            if f0p and f0p.is_file():
                job["frame0_bytes"] = f0p.read_bytes()
            flp = _resolve(s.get("frame_last_image"))
            if flp and flp.is_file():
                job["frame_last_bytes"] = flp.read_bytes()
            if isinstance(s.get("keyframes"), dict):
                kf_b: dict[str, bytes] = {}
                for kf_k, kf_v in s["keyframes"].items():
                    kp = _resolve(kf_v)
                    if kp and kp.is_file():
                        kf_b[str(int(kf_k))] = kp.read_bytes()
                if kf_b:
                    job["keyframe_bytes"] = kf_b
            ref_bytes: list[bytes] = []
            for idx, p in enumerate(p for p in ref_paths if p.is_file()):
                if idx == 0 and bool(s.get("isolate_ref_bg", False)):
                    from scripts.video_depth import isolate_subject_on_white
                    iso_p = isolate_subject_on_white(p, out_dir / f"_ref_iso_{key}.png")
                    ref_bytes.append(iso_p.read_bytes())
                else:
                    ref_bytes.append(p.read_bytes())
            job["ref_bytes"] = ref_bytes
        finish_meta[key] = (s, shot_rig_dir, shot_z_npy)
        pending.append(job)

    if not pending:
        return {"status": "CACHE_HIT", "generated": [], "cached": cached}

    modes_needed = sorted({str(j["mode"]) for j in pending})
    upscalers_needed = sorted({str(j["upscaler"]) for j in pending})
    use_reward = any(float(j.get("reward_lora_weight", 0.0)) > 0.0 for j in pending)
    use_refine = any(bool(j.get("refine_wan22", False)) for j in pending)
    res = _dispatch_modal_batch(
        pending,
        modes_needed=modes_needed,
        upscalers_needed=upscalers_needed,
        use_reward=use_reward,
        use_refine=use_refine,
    )

    # Persist ALL raw Modal renders to disk FIRST so zero GPU work is ever lost if local finishing is interrupted
    raw_paths: dict[str, Path] = {}
    for key, mp4_bytes in res["clips"].items():
        s_meta, _r_dir, _z_npy = finish_meta[key]
        if resolve_painted_finish(s_meta):
            raw_mp4 = out_dir / f"_raw_{key}.mp4"
            raw_mp4.write_bytes(mp4_bytes)
            cache[f"_raw:{key}"] = hashes[key]
            raw_paths[key] = raw_mp4
        else:
            (out_dir / f"{key}.mp4").write_bytes(mp4_bytes)
            cache[key] = hashes[key]
    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    finished_painted: list[str] = []
    for key, raw_mp4 in raw_paths.items():
        dst_mp4 = out_dir / f"{key}.mp4"
        s_meta, r_dir, z_npy = finish_meta[key]
        finish_noir_painted_plate(raw_mp4, dst_mp4, s_meta, rig_dir=r_dir, z_maps_npy=z_npy, work_dir=out_dir)
        raw_mp4.unlink(missing_ok=True)
        finished_painted.append(key)
        cache.pop(f"_raw:{key}", None)
        cache[key] = hashes[key]
        mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "status": "OK", "generated": sorted(res["clips"]), "cached": cached,
        "painted_finished": sorted(finished_painted),
        "elapsed_s": res["elapsed_s"], "timings": res.get("timings", {}),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate & polish 1080x1920 @ 30fps cinema plates via Modal H100.")
    ap.add_argument("manifest", type=Path, help="Path to shots.json")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs"), help="Directory for MP4 plates and cache manifest")
    args = ap.parse_args()
    print(json.dumps(generate_plates(args.manifest, args.out_dir), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
