#!/usr/bin/env python3
"""Standalone Modal H100 Living Brushstroke Cinema Studio v5.0 (1080x1920 @ 30fps CFR BT.709).

Supports 4 SPDX-clean (Apache-2.0 / MIT / BSD-3-Clause / CC0-1.0) painted cinema engines in ONE warm H100 boot:
  1. `vace_3d_project` (Hero Living Painting): Blender 3D painting projection + native-30fps Pixel-Space Blend-Back -> Wan2.1-VACE-14B + LightX2V 6-step + MIT NAG
  2. `vace_matchcut` (Portal Match-Cut): First+Last painted keyframe seamless portal bridge -> Wan2.1-VACE-14B + LightX2V 6-step + MIT NAG
  3. `vace_3d_photo` (Single-Painting 3D Move): Sky-aware Depth-Anything-3 Mono Large 3D camera warp + native-30fps blend-back -> Wan2.1-VACE-14B + MIT NAG
  4. `i2v_a14b` (Framed Painted B-Roll): Wan2.2-I2V-A14B + LightX2V 4-step + PainterI2V motion boost + MIT NAG

All shots finish inside the container via MIT RIFE v4.26 arbitrary-timestep 30fps + crisp antialias bicubic 1080x1920,
followed by $0.00 local CPU Pixel-Space Blend-Back + `apply_painted_canvas_finish()`. SHA-256 cached in `<out_dir>/cinema_manifest.json`.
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
WAN22_A14B_ID = "Wan-AI/Wan2.2-I2V-A14B-Diffusers"
LIGHTX2V_VACE_REPO = "Kijai/WanVideo_comfy"
LIGHTX2V_VACE_FILE = "Lightx2v/lightx2v_T2V_14B_cfg_step_distill_v2_lora_rank64_bf16.safetensors"
LIGHTX2V_A14B_REPO = "lightx2v/Wan2.2-Distill-Loras"
LIGHTX2V_A14B_HIGH = "wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors"
LIGHTX2V_A14B_LOW = "wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors"
RIFE_ZIP_URL = "https://huggingface.co/hzwer/RIFE/resolve/main/RIFEv4.26_0921.zip"

ALLOWED_MODES = frozenset({"vace_3d_project", "vace_matchcut", "vace_3d_photo", "vace_depth_style", "i2v_a14b"})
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
    if "i2v_a14b" in modes:
        snapshot_download(repo_id=WAN22_A14B_ID)
        hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_HIGH)
        hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
    if any(m in modes for m in ("vace_3d_project", "vace_matchcut", "vace_3d_photo", "vace_depth_style")):
        snapshot_download(repo_id=VACE_MODEL_ID)
        hf_hub_download(repo_id=LIGHTX2V_VACE_REPO, filename=LIGHTX2V_VACE_FILE)
    after = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if after != before:
        model_cache.commit()
    return {"cached_files_added": after - before, "elapsed_s": round(time.perf_counter() - t0, 1)}


def default_frames_for_mode(mode: str) -> int:
    if mode == "vace_matchcut":
        return 33
    if mode in ("vace_3d_project", "vace_depth_style"):
        return 49
    if mode == "vace_3d_photo":
        return 65
    return 65  # i2v_a14b: ~4.0s @ 16fps native (trimmed in Fine Cut to peak 1.5-2.5s beat)


def resolve_look(shot: dict[str, Any]) -> str:
    """Resolve visual look preset (`graphic_twilight` default, `optical_nocturne`, `noir_painted`, or open `custom`)."""
    return str(shot.get("look") or DEFAULT_LOOK).strip()


def resolve_exhibit_b_safe(shot: dict[str, Any]) -> bool:
    """Auto-enforce exhibit-b brand bans on `graphic_twilight` unless explicitly overridden."""
    if "exhibit_b_safe" in shot and shot["exhibit_b_safe"] is not None:
        return bool(shot["exhibit_b_safe"])
    return resolve_look(shot) == "graphic_twilight"


def resolve_style_suffix(shot: dict[str, Any]) -> str | None:
    """Resolve prompt style suffix respecting explicit override (including empty/None) and look preset."""
    if "style_suffix" in shot:
        return shot["style_suffix"]
    return LOOK_STYLE_SUFFIXES.get(resolve_look(shot), "")


def resolve_negative_prompt(shot: dict[str, Any]) -> str:
    """Resolve negative prompt fed into MIT NAG & diffusion pipeline."""
    if shot.get("negative_prompt"):
        return str(shot["negative_prompt"])
    return LOOK_NEG_PROMPTS.get(resolve_look(shot), LOOK_NEG_PROMPTS["custom"])


def resolve_native_720p(shot: dict[str, Any]) -> bool:
    """Cost/speed routing: vace_3d_project w/ blendback defaults to 480x832 (3.4x faster, identical locked pixels)."""
    if "native_720p" in shot and shot["native_720p"] is not None:
        return bool(shot["native_720p"])
    role = str(shot.get("role") or "framed_plate").strip()
    if role != "hero_full":
        return False
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if mode == "vace_3d_project" and bool(shot.get("blendback", True)):
        return False
    if mode == "vace_depth_style":
        return False
    return mode in ("vace_3d_project", "vace_3d_photo", "i2v_a14b")


def resolve_steps(shot: dict[str, Any]) -> int:
    """Resolve diffusion steps (4 steps for i2v_a14b, 6 steps for VACE modes)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("steps") is not None:
        return max(4, min(20, int(shot["steps"])))
    return 4 if mode == "i2v_a14b" else 6


def resolve_conditioning_scale(shot: dict[str, Any]) -> float:
    """Resolve VACE control conditioning scale."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("conditioning_scale") is not None:
        return float(shot["conditioning_scale"])
    if mode == "vace_3d_project":
        return 0.95
    if mode == "vace_3d_photo":
        return 0.92
    if mode == "vace_depth_style":
        return 0.88
    return 1.0


def resolve_nag_scale(shot: dict[str, Any]) -> float:
    """Resolve MIT Normalized Attention Guidance scale (3.5 suppresses drift without oversaturation)."""
    if shot.get("nag_scale") is not None:
        return float(shot["nag_scale"])
    return 3.5


def resolve_painted_finish(shot: dict[str, Any]) -> bool:
    """Auto-apply look finish (in-container H100 GPU finish or local CPU fallback for blend-back rigs)."""
    if "painted_finish" in shot and shot["painted_finish"] is not None:
        return bool(shot["painted_finish"])
    return True


def resolve_brush_strength(shot: dict[str, Any]) -> float:
    """Mode/look-aware Kuwahara brush strength: 0.0 on crisp looks & projected shots (zero blur smear!)."""
    if shot.get("brush_strength") is not None:
        return max(0.0, min(0.85, float(shot["brush_strength"])))
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    look = resolve_look(shot)
    if mode == "vace_3d_project" or look in ("graphic_twilight", "optical_nocturne", "custom"):
        return 0.0
    return 0.32


def resolve_motion_amplitude(shot: dict[str, Any]) -> float:
    """Resolve PainterI2V latent motion-amplitude boost (1.18 default on i2v_a14b fixes 4-step slow-motion damping)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("motion_amplitude") is not None:
        return float(shot["motion_amplitude"])
    return 1.18 if mode == "i2v_a14b" else 1.0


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


def apply_gpu_look_finish_torch(frame_bchw, *, look: str = DEFAULT_LOOK):
    """Fast vectorized PyTorch GPU/CPU non-destructive v6.0 look finish (<2ms/frame on H100)."""
    import torch
    import torch.nn.functional as F

    presets = {
        "graphic_twilight": (0.0, 1.02, 0.012, 0.968, 1.02, 0.04, 0.12),
        "optical_nocturne": (0.0, 1.04, 0.008, 0.980, 1.00, 0.07, 0.14),
        "noir_painted": (0.08, 0.95, 0.016, 0.935, 1.04, 0.03, 0.16),
        "custom": (0.0, 1.00, 0.000, 1.000, 1.00, 0.02, 0.08),
    }
    blue_r, sat_s, b_fl, w_sc, gam, hal, vig_s = presets.get(str(look or "custom").strip(), presets["custom"])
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
        yy = torch.linspace(0.0, 1.0, h, device=x.device).view(1, 1, h, 1)
        xx = torch.linspace(0.0, 1.0, w, device=x.device).view(1, 1, 1, w)
        rad2 = ((xx - 0.50) / 0.58) ** 2 + ((yy - 0.48) / 0.62) ** 2
        vig = 1.0 - vig_s * rad2.clamp_(0.0, 1.4) / 1.4
        x = (x * vig).clamp_(0.0, 1.0)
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
        look = s.get("look")
        if look is not None and str(look).strip() not in ALLOWED_LOOKS:
            errors.append(f"shots[{i}] ({key}): invalid look {look!r}; allowed={sorted(ALLOWED_LOOKS)}")
        role = s.get("role")
        if role is not None and str(role).strip() not in ALLOWED_ROLES:
            errors.append(f"shots[{i}] ({key}): invalid role {role!r}; allowed={sorted(ALLOWED_ROLES)}")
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
        if s.get("light_event") is not None or s.get("atmosphere") is not None:
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            from scripts.cinema_optics import (
                ALLOWED_PAINTED_ATMOSPHERES,
                ALLOWED_PAINTED_LIGHT_EVENTS,
                EXHIBIT_B_BANNED_LIGHT_EVENTS,
            )
            le = s.get("light_event")
            if le is not None and str(le).strip() not in ALLOWED_PAINTED_LIGHT_EVENTS:
                errors.append(f"shots[{i}] ({key}): invalid light_event {le!r}; allowed={sorted(ALLOWED_PAINTED_LIGHT_EVENTS)}")
            elif le is not None and resolve_exhibit_b_safe(s) and str(le).strip() in EXHIBIT_B_BANNED_LIGHT_EVENTS:
                errors.append(f"shots[{i}] ({key}): light_event {le!r} is banned when exhibit_b_safe=True (exhibit-b/docs/brand.md)")
            atm = s.get("atmosphere")
            if atm is not None and str(atm).strip() not in ALLOWED_PAINTED_ATMOSPHERES:
                errors.append(f"shots[{i}] ({key}): invalid atmosphere {atm!r}; allowed={sorted(ALLOWED_PAINTED_ATMOSPHERES)}")
        if not str(s.get("prompt") or "").strip():
            errors.append(f"shots[{i}] ({key}): non-empty prompt required")
        photo_rig = s.get("photo_rig")
        if photo_rig and photo_rig not in ALLOWED_PHOTO_RIGS:
            errors.append(f"shots[{i}] ({key}): unknown photo_rig {photo_rig!r}; allowed={sorted(ALLOWED_PHOTO_RIGS)}")
        if mode == "vace_depth_style" and not (s.get("control_video_mp4") and s.get("hero_image")):
            errors.append(f"shots[{i}] ({key}): mode='vace_depth_style' requires 'control_video_mp4' and 'hero_image'")
        if s.get("scene_spec") is not None:
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            from scripts.scene_composer import validate_scene_spec
            for se in validate_scene_spec(s["scene_spec"]):
                errors.append(f"shots[{i}] ({key}): scene_spec: {se}")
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
        if mode == "i2v_a14b" and not s.get("hero_image"):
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
        "motion_amplitude": resolve_motion_amplitude(shot),
        "frames": int(shot.get("frames", default_frames_for_mode(mode))),
        "out_frames": shot.get("out_frames"),
        "seed": int(shot.get("seed", 42)),
        "keyframe_overscans": shot.get("keyframe_overscans"),
        "bleed_guard_px": shot.get("bleed_guard_px", 5),
        "feather_mask_px": shot.get("feather_mask_px", 2.5),
        "light_pos_xy": list(shot["light_pos_xy"]) if isinstance(shot.get("light_pos_xy"), (list, tuple)) and len(shot["light_pos_xy"]) == 2 else [0.50, 0.56],
        "breathe_strength": float(shot.get("breathe_strength", 0.12)),
        "impasto_strength": float(shot.get("impasto_strength", 0.16)),
        "linen_strength": float(shot.get("linen_strength", 0.014)),
        "mist_strength": float(shot.get("mist_strength", 0.12)),
        "light_event": str(shot.get("light_event", "passing_lantern")),
        "event_strength": float(shot.get("event_strength", 0.24)),
        "facet_normals": bool(shot.get("facet_normals", True)),
        "edge_breakup": float(shot.get("edge_breakup", 0.26)),
        "step_cadence": int(shot.get("step_cadence", 2)),
        "atmosphere": str(shot.get("atmosphere", "dust_motes")),
        "blendback": bool(shot.get("blendback", True)),
        "surface_locked_linen": bool(shot.get("surface_locked_linen", True)),
        "palette_lock_strength": float(shot.get("palette_lock_strength", 0.55 if shot.get("palette_ref_image") else 0.0)),
        "asset_hashes": asset_hashes,
        "pipeline_ver": "rcp-v5.0-living-brushstroke-cinema",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def build_prompt(prompt: str, style_suffix: str | None = PAINTED_STYLE_SUFFIX) -> str:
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
        """Import CUDA-probing libraries (diffusers) only after restoring onto the live H100 GPU."""
        from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanVACEPipeline  # noqa: F401
        from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler  # noqa: F401

    @modal.method()
    def render_batch(self, jobs: list[dict[str, Any]]) -> dict[str, Any]:
        return _run_batch_h100_impl(jobs)


def _run_batch_h100_impl(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    """Run all VACE + Wan2.2-I2V-A14B (MIT NAG + direct-VRAM 480p fast path) + RIFE 30fps + bicubic 1080p in 1 GPU boot."""
    import gc, subprocess, tempfile, types, urllib.request, zipfile
    import imageio.v3 as iio
    import numpy as np
    import torch
    import torch.nn.functional as F
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanVACEPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from huggingface_hub import hf_hub_download
    from PIL import Image, ImageOps

    t0 = time.perf_counter()
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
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

    raw_clips: dict[str, tuple[list[np.ndarray], float, int | None, bool]] = {}
    timings: dict[str, float] = {}
    vace_jobs = [j for j in jobs if j["mode"] in ("vace_3d_project", "vace_matchcut", "vace_3d_photo", "vace_depth_style")]
    a14b_jobs = [j for j in jobs if j["mode"] == "i2v_a14b"]

    def _to_u8(frames_seq) -> list[np.ndarray]:
        return [
            f if isinstance(f, np.ndarray) and f.dtype == np.uint8
            else np.clip(np.asarray(f) * 255.0, 0, 255).astype(np.uint8)
            for f in frames_seq
        ]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        # 1) Wan2.2-I2V-A14B (27B MoE, 14B active) + LightX2V 4-step + PainterI2V motion boost + MIT NAG
        if a14b_jobs:
            tl = time.perf_counter()
            vae = AutoencoderKLWan.from_pretrained(WAN22_A14B_ID, subfolder="vae", torch_dtype=torch.float32)
            pipe = WanImageToVideoPipeline.from_pretrained(WAN22_A14B_ID, vae=vae, torch_dtype=torch.bfloat16)
            pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=5.0)
            hi_p = hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_HIGH)
            lo_p = hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
            pipe.load_lora_weights(hi_p, adapter_name="high")
            pipe.load_lora_weights(lo_p, adapter_name="low", load_into_transformer_2=True)
            pipe.set_adapters(["high", "low"], adapter_weights=[1.0, 1.0])
            if hasattr(pipe.vae, "enable_tiling"):
                pipe.vae.enable_tiling()

            # Direct-VRAM H100 fast path for 480x832 framed_plate batches (eliminates PCIe CPU<->GPU shuffling)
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
                pipe.set_adapters(["high", "low"], adapter_weights=[hi_w, 1.0])
                active_motion_amp[0] = float(j.get("motion_amplitude", 1.15))
                neg_text = str(j.get("negative_prompt") or PAINTED_NEG)
                if float(j.get("nag_scale", 3.5)) > 1.0 and neg_text != active_a14b_neg:
                    nag_procs = _install_nag(pipe, neg_text)
                    active_a14b_neg = neg_text
                for p in nag_procs:
                    p.nag_scale = float(j.get("nag_scale", 3.5))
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
                    f"[a14b] {j['key']} ({w}x{h} {n_f}f {n_steps}st hi={hi_w} ma={active_motion_amp[0]} "
                    f"nag={j.get('nag_scale', 3.5)}) generated in {dt}s"
                )
                raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False)
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 2) Wan2.1-VACE-14B + LightX2V 6-step LoRA (3D Painting Projection, Portal Match-Cuts, Single-Painting 3D Moves)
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
                c_scale = float(j.get("conditioning_scale", 0.95 if j["mode"] == "vace_3d_project" else (0.92 if j["mode"] == "vace_3d_photo" else 1.0)))
                n_steps = int(j.get("steps") or 6)
                neg_text = str(j.get("negative_prompt") or PAINTED_NEG)
                if float(j.get("nag_scale", 3.5)) > 1.0 and neg_text != active_neg:
                    nag_procs = _install_nag(pipe, neg_text)
                    active_neg = neg_text
                for p in nag_procs:
                    p.nag_scale = float(j.get("nag_scale", 3.5))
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
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, int(j.get("out_frames") or 41), True)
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
                    raw_clips[j["key"]] = (_to_u8(pipe(**kw).frames[0]), 16.0, j.get("out_frames"), False)
                elif j["mode"] == "vace_depth_style":
                    cp = tmp / f"{j['key']}_ctrl.mp4"
                    cp.write_bytes(j["control_bytes"])
                    src_c = [Image.fromarray(f).convert("RGB") for f in iio.imiter(str(cp), plugin="FFMPEG")]
                    n_f = ((min(len(src_c), int(j["frames"])) - 1) // 4) * 4 + 1
                    idxs = [int(round(i * (len(src_c) - 1) / max(1, n_f - 1))) for i in range(n_f)]
                    c_frames = [src_c[i].resize((w, h), Image.Resampling.LANCZOS) for i in idxs]
                    wm = Image.new("L", (w, h), 255)
                    hero_ref = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    extra_refs = [
                        ImageOps.fit(Image.open(io.BytesIO(b)).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                        for b in (j.get("ref_bytes") or [])
                    ]
                    out = pipe(
                        video=c_frames, mask=[wm] * len(c_frames), reference_images=([hero_ref] + extra_refs)[:3],
                        prompt=j["prompt"], negative_prompt=neg_text,
                        height=h, width=w, num_frames=len(c_frames), num_inference_steps=n_steps,
                        guidance_scale=1.0, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    ).frames[0]
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False)
                else:  # vace_3d_photo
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
                    raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False)
                dt = round(time.perf_counter() - tg, 1)
                timings[f"gen_{j['key']}_s"] = dt
                print(f"[vace] {j['key']} ({j['mode']} {w}x{h} {n_steps}st cs={c_scale} nag={j.get('nag_scale', 3.5)}) generated in {dt}s")
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 3) In-container MIT RIFE v4.26 arbitrary-timestep 30fps + crisp antialias bicubic 1080x1920 + optional PyTorch GPU finish
        job_by_key = {str(j["key"]): j for j in jobs}
        polish_dir = Path(CACHE_MOUNT) / "polish"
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
                do_gpu_fin = bool(j_meta.get("gpu_finish", False))
                look_name = str(j_meta.get("look") or DEFAULT_LOOK)
                n_src, h0, w0 = len(frs), frs[0].shape[0], frs[0].shape[1]
                n_out = int(custom_out_f) if custom_out_f else (int(round(((n_src - 1) / sfps) * 30.0)) + 1)
                ph, pw = ((h0 - 1) // 64 + 1) * 64, ((w0 - 1) // 64 + 1) * 64
                t_src = [F.pad(torch.from_numpy(f).cuda().permute(2, 0, 1).unsqueeze(0).float().div_(255.0), (0, pw - w0, 0, ph - h0), mode="replicate") for f in frs]

                # Step 3A: MIT RIFE v4.26 arbitrary-timestep interpolation -> smooth 30fps frames [n_out, 3, h0, w0]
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

                for rf in rife_frames:
                    fr = rf.unsqueeze(0).cuda().float().clamp_(0.0, 1.0)
                    sc = max(1920 / fr.shape[2], 1080 / fr.shape[3])
                    nh, nw = int(round(fr.shape[2] * sc)), int(round(fr.shape[3] * sc))
                    rs = F.interpolate(fr, size=(nh, nw), mode="bicubic", align_corners=False, antialias=True)
                    y0, x0 = (nh - 1920) // 2, (nw - 1080) // 2
                    crop = rs[:, :, y0 : y0 + 1920, x0 : x0 + 1080].clamp_(0.0, 1.0)
                    if do_gpu_fin:
                        crop = apply_gpu_look_finish_torch(crop, look=look_name)
                    proc.stdin.write((crop[0].clamp_(0.0, 1.0).permute(1, 2, 0) * 255.0).round().byte().cpu().numpy().tobytes())
                if do_gpu_fin:
                    gpu_finished_keys.append(key)
                print(f"[polish] {key} {len(rife_frames)}f ({w0}x{h0} -> 1080x1920, gpu_finish={do_gpu_fin}, look={look_name})")

                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError(f"FFmpeg encode failed for {key}")
                clips_out[key] = out_mp4.read_bytes()
                timings[f"polish_{key}_s"] = round(time.perf_counter() - tp, 1)

    after_count = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if after_count != before_count:
        model_cache.commit()
    return {
        "clips": clips_out,
        "gpu_finished_keys": gpu_finished_keys,
        "timings": timings,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def finish_noir_painted_plate(
    raw_mp4: Path,
    out_mp4: Path,
    shot: dict[str, Any],
    *,
    rig_dir: Path | None = None,
    z_maps_npy: Path | None = None,
    work_dir: Path | None = None,
    base_dir: Path | None = None,
) -> Path:
    """Apply $0.00 local CPU Pixel-Space Blend-Back + `apply_painted_canvas_finish()` to any rendered `noir_painted` plate."""
    import subprocess
    import numpy as np
    from PIL import Image

    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from scripts.blender_projector import blend_vace_over_projection, load_blendback_layers
    from scripts.cinema_optics import (
        apply_painted_canvas_finish,
        load_rig_depth_meters,
        load_rig_normals,
        load_rig_shafts,
    )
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

    # v5.0 Pixel-Space Blend-Back: keep 90-95% locked brushwork 100% razor-sharp (zero VAE blur / RIFE shimmer!)
    if bool(shot.get("blendback", True)):
        if rig_dir is not None:
            bb = load_blendback_layers(
                rig_dir,
                target_n=n,
                target_size=(w, h),
                living_mask_boxes=shot.get("living_mask_boxes"),
            )
            if bb is not None:
                frames = blend_vace_over_projection(frames, bb[0], bb[1])
        elif z_maps_npy is not None and z_maps_npy.is_file():
            stem = z_maps_npy.name.replace("_z_maps.npy", "")
            bb_w = z_maps_npy.parent / f"{stem}_bb_warped.mp4"
            bb_m = z_maps_npy.parent / f"{stem}_bb_mask.mp4"
            w_mp4 = bb_w if (bb_w.is_file() and bb_m.is_file()) else (z_maps_npy.parent / f"{stem}_warped.mp4")
            m_mp4 = bb_m if (bb_w.is_file() and bb_m.is_file()) else (z_maps_npy.parent / f"{stem}_mask.mp4")
            if w_mp4.is_file() and m_mp4.is_file():
                wb = subprocess.check_output(
                    ["ffmpeg", "-v", "error", "-i", str(w_mp4), "-vf", f"scale={w}:{h}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
                )
                mb = subprocess.check_output(
                    ["ffmpeg", "-v", "error", "-i", str(m_mp4), "-vf", f"scale={w}:{h}:flags=bilinear", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
                )
                wn = len(wb) // (w * h * 3)
                mn = len(mb) // (w * h)
                # Only blend-back on exact 1:1 timestamp match (never linearly double-expose 16fps onto 30fps!)
                if wn == n and mn == n:
                    p_proj = [np.frombuffer(wb[i * w * h * 3 : (i + 1) * w * h * 3], dtype=np.uint8).reshape((h, w, 3)) for i in range(n)]
                    p_mask = [np.frombuffer(mb[i * w * h : (i + 1) * w * h], dtype=np.uint8).reshape((h, w)).astype(np.float32) / 255.0 for i in range(n)]
                    frames = blend_vace_over_projection(frames, p_proj, p_mask)

    z_maps: list[np.ndarray] | None = None
    n_maps: list[np.ndarray] | None = None
    s_maps: list[np.ndarray] | None = None

    if rig_dir is not None and any(rig_dir.glob("depth_*.png")):
        if shot.get("scene_spec") is not None:
            ms, md = eval_spec_mist_bounds(shot["scene_spec"])
        else:
            ms, md = 0.14, 11.0
        z_maps = load_rig_depth_meters(rig_dir, ms, md, target_n=n, target_size=(w, h))
        if any(rig_dir.glob("normal_*.png")):
            n_maps = load_rig_normals(rig_dir, target_n=n, target_size=(w, h))
        s_maps = load_rig_shafts(rig_dir, target_n=n, target_size=(w, h))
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
        # Universal $0.00 CPU Apache-2.0 Depth-Anything fallback (i2v_a14b / vace_matchcut / pre-baked depth)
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

    pal_ref_rgb: np.ndarray | None = None
    pal_ref_raw = shot.get("palette_ref_image")
    if pal_ref_raw:
        prp = Path(pal_ref_raw)
        if not prp.is_absolute() and base_dir is not None:
            prp = base_dir / prp
        if prp.is_file():
            pal_ref_rgb = np.asarray(Image.open(prp).convert("RGB"), dtype=np.uint8)
    pal_strength = float(shot.get("palette_lock_strength", 0.55 if pal_ref_rgb is not None else 0.0))

    lp = shot.get("light_pos_xy")
    light_xy = (float(lp[0]), float(lp[1])) if isinstance(lp, (list, tuple)) and len(lp) == 2 else (0.50, 0.56)
    finished = apply_painted_canvas_finish(
        frames,
        z_maps,
        look=resolve_look(shot),
        normal_maps=n_maps,
        shaft_maps=s_maps,
        light_pos_xy=light_xy,
        breathe_strength=float(shot.get("breathe_strength", 0.12)),
        brush_strength=resolve_brush_strength(shot),
        impasto_strength=float(shot.get("impasto_strength", 0.16)),
        linen_strength=float(shot.get("linen_strength", 0.014)),
        surface_locked_linen=bool(shot.get("surface_locked_linen", True)),
        mist_strength=float(shot.get("mist_strength", 0.12)),
        light_event=str(shot.get("light_event", "passing_lantern")),
        event_strength=float(shot.get("event_strength", 0.24)),
        facet_normals=bool(shot.get("facet_normals", True)),
        edge_breakup=float(shot.get("edge_breakup", 0.26)),
        step_cadence=int(shot.get("step_cadence", 2)),
        atmosphere=str(shot.get("atmosphere", "dust_motes")),
        palette_ref_rgb=pal_ref_rgb,
        palette_lock_strength=pal_strength,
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
    warm_cache: bool = False,
) -> dict[str, Any]:
    """Use deployed memory-snapshotted CinemaH100Worker when available, falling back to ephemeral app.run()."""
    try:
        worker_cls = modal.Cls.from_name(APP_NAME, "CinemaH100Worker")
        if warm_cache:
            warm_fn = modal.Function.from_name(APP_NAME, "warm_model_cache_cpu")
            warm_info = warm_fn.remote(modes_needed)
            print(f"[cache] deployed cpu pre-warm: {warm_info}", flush=True)
        return worker_cls().render_batch.remote(pending)
    except Exception as exc:
        print(f"[modal] deployed CinemaH100Worker fallback ({exc}); running ephemeral app...", flush=True)
        with modal.enable_output(), app.run():
            if warm_cache:
                warm_info = warm_model_cache_cpu.remote(modes_needed)
                print(f"[cache] cpu pre-warm: {warm_info}", flush=True)
            return CinemaH100Worker().render_batch.remote(pending)


def generate_plates(manifest_path: Path, out_dir: Path, *, warm_cache: bool = False) -> dict[str, Any]:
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
        named_paths = [
            (field, _resolve(s.get(field)))
            for field in (
                "hero_image", "last_image", "frame_start", "frame_end", "control_video_mp4",
                "projected_rgb_mp4", "disocclusion_mask_mp4", "backdrop_image", "palette_ref_image",
            )
            if s.get(field)
        ]
        kf_named = [(f"keyframes[{k}]", _resolve(v)) for k, v in sorted((s.get("keyframes") or {}).items())]
        ref_named = [(f"ref_images[{i}]", _resolve(r)) for i, r in enumerate(s.get("ref_images") or [])]
        for field, p in named_paths + kf_named + ref_named:
            if p is None or not p.is_file():
                raise FileNotFoundError(f"Shot {key!r}: missing {field} file: {p}")
        paths = [p for _, p in named_paths if p is not None]
        kf_paths = [p for _, p in kf_named if p is not None]
        ref_paths = [p for _, p in ref_named if p is not None]
        asset_hashes = [hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in paths + kf_paths + ref_paths]
        h = shot_sha256(s, asset_hashes)
        hashes[key] = h
        if cache.get(key) == h and (out_dir / f"{key}.mp4").is_file():
            cached.append(key)
            continue

        # Resume local painted finish if a previous run already saved matching raw Modal bytes ($0.00 GPU)
        raw_resume = out_dir / f"_raw_{key}.mp4"
        if resolve_painted_finish(s) and cache.get(f"_raw:{key}") == h and raw_resume.is_file():
            r_dir = _resolve(s.get("rig_dir"))
            if r_dir is None:
                pr_cand = _resolve(s.get("projected_rgb_mp4"))
                for cand in (pr_cand.parent if pr_cand else None, out_dir / f"_proj_{key}"):
                    if cand is not None and any(cand.glob("depth_*.png")):
                        r_dir = cand
                        break
            z_cand = out_dir / f"_photo3d_{key}" / f"{s.get('photo_rig') or 'dolly_push_3d'}_z_maps.npy"
            finish_noir_painted_plate(
                raw_resume, out_dir / f"{key}.mp4", s,
                rig_dir=r_dir, z_maps_npy=z_cand if z_cand.is_file() else None, work_dir=out_dir, base_dir=base_dir,
            )
            raw_resume.unlink(missing_ok=True)
            cache.pop(f"_raw:{key}", None)
            cache[key] = h
            mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            cached.append(key)
            continue

        shot_rig_dir: Path | None = _resolve(s.get("rig_dir"))
        shot_z_npy: Path | None = None

        wants_gpu_finish = bool(
            s.get("gpu_finish", mode in ("i2v_a14b", "vace_matchcut", "vace_depth_style") and shot_rig_dir is None)
        ) and resolve_painted_finish(s)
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
            "motion_amplitude": resolve_motion_amplitude(s),
            "frames": int(s.get("frames", default_frames_for_mode(mode))),
            "out_frames": s.get("out_frames"),
            "seed": int(s.get("seed", 42)),
            "gpu_finish": wants_gpu_finish,
        }
        if mode == "i2v_a14b":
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
        elif mode == "vace_depth_style":
            cp = _resolve(s["control_video_mp4"])
            hp = _resolve(s["hero_image"])
            assert cp and cp.is_file() and hp and hp.is_file(), f"Missing vace_depth_style inputs: {cp}, {hp}"
            job["control_bytes"] = cp.read_bytes()
            job["hero_bytes"] = hp.read_bytes()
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
                    living_mask_boxes=s.get("living_mask_boxes"),
                    painterly_geometry=True,
                    backdrop_image=bd_p,
                    native_30fps_blendback=bool(s.get("blendback", True)),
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
        else:  # vace_3d_photo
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
                native_30fps_blendback=bool(s.get("blendback", True)),
            )
            shot_z_npy = Path(p_res["z_maps_npy"])
            job["warped_bytes"] = Path(p_res["warped_mp4"]).read_bytes()
            job["mask_bytes"] = Path(p_res["mask_mp4"]).read_bytes()
            job["hero_bytes"] = hp.read_bytes()
        finish_meta[key] = (s, shot_rig_dir, shot_z_npy)
        pending.append(job)

    if not pending:
        return {"status": "CACHE_HIT", "generated": [], "cached": cached}

    modes_needed = sorted({str(j["mode"]) for j in pending})
    res = _dispatch_modal_batch(pending, modes_needed=modes_needed, warm_cache=warm_cache)
    gpu_finished_set = set(res.get("gpu_finished_keys") or [])

    # Persist ALL raw Modal renders to disk FIRST so zero GPU work is ever lost if local finishing is interrupted
    raw_paths: dict[str, Path] = {}
    finished_painted: list[str] = []
    for key, mp4_bytes in res["clips"].items():
        s_meta, _r_dir, _z_npy = finish_meta[key]
        if key in gpu_finished_set:
            (out_dir / f"{key}.mp4").write_bytes(mp4_bytes)
            cache[key] = hashes[key]
            finished_painted.append(key)
        elif resolve_painted_finish(s_meta):
            raw_mp4 = out_dir / f"_raw_{key}.mp4"
            raw_mp4.write_bytes(mp4_bytes)
            cache[f"_raw:{key}"] = hashes[key]
            raw_paths[key] = raw_mp4
        else:
            (out_dir / f"{key}.mp4").write_bytes(mp4_bytes)
            cache[key] = hashes[key]
    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for key, raw_mp4 in raw_paths.items():
        dst_mp4 = out_dir / f"{key}.mp4"
        s_meta, r_dir, z_npy = finish_meta[key]
        finish_noir_painted_plate(raw_mp4, dst_mp4, s_meta, rig_dir=r_dir, z_maps_npy=z_npy, work_dir=out_dir, base_dir=base_dir)
        raw_mp4.unlink(missing_ok=True)
        finished_painted.append(key)
        cache.pop(f"_raw:{key}", None)
        cache[key] = hashes[key]
        mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "status": "OK", "generated": sorted(res["clips"]), "cached": cached,
        "painted_finished": sorted(finished_painted),
        "gpu_finished": sorted(gpu_finished_set),
        "elapsed_s": res["elapsed_s"], "timings": res.get("timings", {}),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate & polish 1080x1920 @ 30fps cinema plates via Modal H100.")
    ap.add_argument("manifest", type=Path, help="Path to shots.json")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs"), help="Directory for MP4 plates and cache manifest")
    ap.add_argument("--warm-cache", action="store_true", help="Pre-warm HF weights on CPU before H100 (only needed on empty volume)")
    args = ap.parse_args()
    print(json.dumps(generate_plates(args.manifest, args.out_dir, warm_cache=args.warm_cache), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
