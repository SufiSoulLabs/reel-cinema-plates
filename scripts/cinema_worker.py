#!/usr/bin/env python3
"""Standalone Modal H100 Broadcast Cinema Plate Studio v2.0 (1080x1920 @ 30fps CFR BT.709).

Supports 4 SPDX-clean (Apache-2.0 / MIT / BSD-3-Clause) shot engines in ONE warm H100 boot:
  1. `i2v_a14b` (Flagship I2V): Wan2.2-I2V-A14B (27B MoE) + LightX2V 4-step high/low LoRAs (~$0.05/shot batched)
  2. `vace_depth`: Headless Blender 3D camera rig + Dual Hero Refs -> Wan2.1-VACE-14B + LightX2V 6-step (~$0.05/shot)
  3. `vace_matchcut`: First+Last frame locked seamless match-cut swoop -> Wan2.1-VACE-14B + LightX2V 6-step (~$0.07/shot)
  4. `i2v` (Lightweight I2V): Wan2.2-TI2V-5B 20-step native 704x1280 @ 24fps (~$0.07/shot)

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
RIFE_ZIP_URL = "https://huggingface.co/hzwer/RIFE/resolve/main/RIFEv4.26_0921.zip"
ESRGAN_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth"

ALLOWED_MODES = frozenset({"i2v_a14b", "i2v", "vace_depth", "vace_matchcut"})
ALLOWED_ROLES = frozenset({"framed_plate", "hero_full"})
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
    .apt_install("ffmpeg", "git")
    .pip_install("torch==2.6.0", "torchvision==0.21.0", index_url="https://download.pytorch.org/whl/cu124")
    .pip_install(
        "diffusers>=0.35.0", "transformers>=4.49.0", "accelerate>=1.3.0",
        "sentencepiece>=0.2.0", "ftfy>=6.2.0", "imageio>=2.36.0", "imageio-ffmpeg>=0.5.1",
        "Pillow>=10.4.0", "numpy>=2.0.0,<3", "hf-xet>=1.1.0",
    )
    .pip_install("peft>=0.14.0")
    .pip_install("spandrel>=0.4.0")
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
    """Download/cache missing HF weights on cheap CPU (~$0.0001/s) using HF Xet before booting H100!"""
    from huggingface_hub import hf_hub_download, snapshot_download

    t0 = time.perf_counter()
    model_cache.reload()
    before = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if "i2v_a14b" in modes:
        snapshot_download(repo_id=WAN22_A14B_ID)
        hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_HIGH)
        hf_hub_download(repo_id=LIGHTX2V_A14B_REPO, filename=LIGHTX2V_A14B_LOW)
    if any(m in modes for m in ("vace_depth", "vace_matchcut")):
        snapshot_download(repo_id=VACE_MODEL_ID)
        hf_hub_download(repo_id=LIGHTX2V_VACE_REPO, filename=LIGHTX2V_VACE_FILE)
    if "i2v" in modes:
        snapshot_download(repo_id=WAN22_5B_ID)
    after = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if after != before:
        model_cache.commit()
    return {"cached_files_added": after - before, "elapsed_s": round(time.perf_counter() - t0, 1)}


def default_frames_for_mode(mode: str) -> int:
    if mode == "vace_matchcut":
        return 33
    if mode == "vace_depth":
        return 65
    if mode == "i2v_a14b":
        return 81  # 5.0s @ 16fps native
    return 97      # 4.0s @ 24fps native (i2v 5B)


def resolve_native_720p(shot: dict[str, Any]) -> bool:
    """Smart Modal H100 cost routing (editorial-first default): framed plates render at 480x832 (~$0.03/shot).

    Only renders native 720x1280 (~$0.10/shot) when explicitly marked role='hero_full' (with mode='i2v_a14b')
    or native_720p=True, preventing accidental 720p GPU spend on framed editorial inset plates.
    """
    if "native_720p" in shot and shot["native_720p"] is not None:
        return bool(shot["native_720p"])
    role = str(shot.get("role") or "framed_plate").strip()
    if role != "hero_full":
        return False
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    return mode == "i2v_a14b"


def resolve_steps(shot: dict[str, Any]) -> int:
    """Resolve diffusion steps (CVPR 2026 IdentityFlow: 4 steps fast default, optional 6 steps for fine close-up detail)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("steps") is not None:
        return max(4, min(20, int(shot["steps"])))
    if mode == "i2v_a14b":
        return 4
    if mode in ("vace_depth", "vace_matchcut"):
        return 6
    return 20


def resolve_conditioning_scale(shot: dict[str, Any]) -> float:
    """Resolve VACE depth/control conditioning scale (0.85 default on vace_depth kills 3D blockout stiffness)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("conditioning_scale") is not None:
        return float(shot["conditioning_scale"])
    return 0.85 if mode == "vace_depth" else 1.0


def resolve_nag_scale(shot: dict[str, Any]) -> float:
    """Resolve MIT Normalized Attention Guidance scale for 4-6 step CFG-free LightX2V runs (0/1 disables)."""
    mode = str(shot.get("mode") or "i2v_a14b").strip()
    if shot.get("nag_scale") is not None:
        return float(shot["nag_scale"])
    return 4.0 if mode in ("vace_depth", "vace_matchcut", "i2v_a14b") else 0.0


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
        if not str(s.get("prompt") or "").strip():
            errors.append(f"shots[{i}] ({key}): non-empty prompt required")
        rig = s.get("rig")
        if rig and rig not in ALLOWED_RIGS:
            errors.append(f"shots[{i}] ({key}): unknown rig {rig!r}; allowed={sorted(ALLOWED_RIGS)}")
        if mode == "vace_depth" and not (rig or s.get("depth_mp4")):
            errors.append(f"shots[{i}] ({key}): mode='vace_depth' requires 'rig' or 'depth_mp4'")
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
        "role": str(shot.get("role") or "framed_plate").strip(),
        "prompt": str(shot["prompt"]).strip(),
        "style_suffix": shot.get("style_suffix", DEFAULT_STYLE_SUFFIX),
        "rig": shot.get("rig"),
        "native_720p": resolve_native_720p(shot),
        "steps": resolve_steps(shot),
        "conditioning_scale": resolve_conditioning_scale(shot),
        "nag_scale": resolve_nag_scale(shot),
        "isolate_ref_bg": bool(shot.get("isolate_ref_bg", False)),
        "frames": int(shot.get("frames", default_frames_for_mode(mode))),
        "out_frames": shot.get("out_frames"),
        "seed": int(shot.get("seed", 42)),
        "asset_hashes": asset_hashes,
        "pipeline_ver": "rcp-v3.2-nag-reshot-a14b-rife426-esrgan2x",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def build_prompt(prompt: str, style_suffix: str | None = DEFAULT_STYLE_SUFFIX) -> str:
    clean = str(prompt).strip().rstrip(".")
    return f"{clean}.{style_suffix}" if style_suffix else f"{clean}."


@app.function(
    image=cinema_gpu_image,
    gpu="H100",
    timeout=1200,
    retries=0,
    scaledown_window=2,
    enable_memory_snapshot=True,
    volumes={CACHE_MOUNT: model_cache},
)
def render_batch_h100(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    """Run all VACE + Wan2.2-I2V-A14B (MIT NAG + direct-VRAM 480p fast path) + RIFE 30fps + RealESRGAN 1080p in 1 GPU boot."""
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

    raw_clips: dict[str, tuple[list[np.ndarray], float, int | None, bool]] = {}
    timings: dict[str, float] = {}
    vace_jobs = [j for j in jobs if j["mode"] in ("vace_depth", "vace_matchcut")]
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

        # 1) Wan2.2-I2V-A14B (27B MoE, 14B active) + LightX2V 4/6-step high/low LoRAs (Apache-2.0!)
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
            nag_procs = _install_nag(pipe, DEFAULT_NEG) if any(float(j.get("nag_scale", 0.0)) > 1.0 for j in a14b_jobs) else []
            timings["a14b_load_s"] = round(time.perf_counter() - tl, 1)
            print(f"[a14b] loaded Wan2.2-I2V-A14B ({'direct_cuda' if direct_vram else 'cpu_offload'}) in {timings['a14b_load_s']}s")

            for j in a14b_jobs:
                tg = time.perf_counter()
                w, h = (720, 1280) if j.get("native_720p", False) else (480, 832)
                n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                n_steps = int(j.get("steps") or 4)
                for p in nag_procs:
                    p.nag_scale = float(j.get("nag_scale", 4.0))
                img = ImageOps.fit(Image.open(io.BytesIO(j["hero_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                kw: dict[str, Any] = dict(
                    image=img, prompt=j["prompt"], negative_prompt=DEFAULT_NEG,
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
                print(f"[a14b] {j['key']} ({w}x{h} {n_f}f {n_steps}st nag={j.get('nag_scale', 4.0)}) generated in {dt}s")
                raw_clips[j["key"]] = (_to_u8(out), 16.0, j.get("out_frames"), False)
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
            nag_procs = _install_nag(pipe, DEFAULT_NEG) if any(float(j.get("nag_scale", 0.0)) > 1.0 for j in vace_jobs) else []
            timings["vace_load_s"] = round(time.perf_counter() - tl, 1)

            for j in vace_jobs:
                tg = time.perf_counter()
                w, h = (720, 1280) if j.get("native_720p") else (480, 832)
                c_scale = float(j.get("conditioning_scale", 0.85 if j["mode"] == "vace_depth" else 1.0))
                n_steps = int(j.get("steps") or 6)
                for p in nag_procs:
                    p.nag_scale = float(j.get("nag_scale", 4.0))
                if j["mode"] == "vace_matchcut":
                    n_f = ((int(j["frames"]) - 1) // 4) * 4 + 1
                    img_a = ImageOps.fit(Image.open(io.BytesIO(j["frame_start_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    img_b = ImageOps.fit(Image.open(io.BytesIO(j["frame_end_bytes"])).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
                    gray = Image.new("RGB", (w, h), (128, 128, 128))
                    bm, wm = Image.new("L", (w, h), 0), Image.new("L", (w, h), 255)
                    out = pipe(
                        video=[img_a] + [gray] * (n_f - 2) + [img_b],
                        mask=[bm] + [wm] * (n_f - 2) + [bm],
                        prompt=j["prompt"], negative_prompt=DEFAULT_NEG,
                        height=h, width=w, num_frames=n_f, num_inference_steps=n_steps,
                        guidance_scale=1.0, conditioning_scale=c_scale,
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
                    kw = dict(
                        video=frames, mask=None, prompt=j["prompt"], negative_prompt=DEFAULT_NEG,
                        height=h, width=w, num_frames=len(frames), num_inference_steps=n_steps,
                        guidance_scale=1.0, conditioning_scale=c_scale,
                        generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                    )
                    if refs:
                        kw["reference_images"] = refs
                    raw_clips[j["key"]] = (_to_u8(pipe(**kw).frames[0]), 16.0, j.get("out_frames"), False)
                dt = round(time.perf_counter() - tg, 1)
                timings[f"gen_{j['key']}_s"] = dt
                print(f"[vace] {j['key']} ({w}x{h} {n_steps}st cs={c_scale} nag={j.get('nag_scale', 4.0)}) generated in {dt}s")
            del pipe, vae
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
                    image=img, prompt=j["prompt"], negative_prompt=DEFAULT_NEG,
                    height=h, width=w, num_frames=n_f, num_inference_steps=20, guidance_scale=5.0,
                    generator=torch.Generator(device="cuda").manual_seed(int(j["seed"])),
                ).frames[0]
                timings[f"gen_{j['key']}_s"] = round(time.perf_counter() - tg, 1)
                raw_clips[j["key"]] = (_to_u8(out), 24.0, j.get("out_frames"), False)
            del pipe, vae
            gc.collect()
            torch.cuda.empty_cache()

        # 4) In-container MIT RIFE v4.26 arbitrary-timestep 30fps + BSD RealESRGAN_x2plus 1080x1920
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
                tp = time.perf_counter()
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
                timings[f"polish_{key}_s"] = round(time.perf_counter() - tp, 1)

    after_count = sum(1 for _ in Path(CACHE_MOUNT).rglob("*") if _.is_file()) if Path(CACHE_MOUNT).exists() else 0
    if after_count != before_count:
        model_cache.commit()
    return {"clips": clips_out, "timings": timings, "elapsed_s": round(time.perf_counter() - t0, 2)}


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
        key, mode = str(s["key"]), str(s.get("mode") or "i2v_a14b")
        paths = [
            p for p in [
                _resolve(s.get("hero_image")), _resolve(s.get("last_image")),
                _resolve(s.get("frame_start")), _resolve(s.get("frame_end")), _resolve(s.get("depth_mp4")),
            ]
            if p
        ]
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
            "native_720p": resolve_native_720p(s),
            "steps": resolve_steps(s),
            "conditioning_scale": resolve_conditioning_scale(s),
            "nag_scale": resolve_nag_scale(s),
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
        else:
            root = Path(__file__).resolve().parent.parent
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            dp = _resolve(s.get("depth_mp4"))
            if dp is None:
                from scripts.blender_rigs import render_blender_rig_depth
                dp = render_blender_rig_depth(str(s["rig"]), out_dir / f"_rig_{key}", num_frames=job["frames"])
            job["depth_bytes"] = dp.read_bytes()
            ref_bytes: list[bytes] = []
            for idx, p in enumerate(p for p in ref_paths if p.is_file()):
                if idx == 0 and bool(s.get("isolate_ref_bg", False)):
                    from scripts.video_depth import isolate_subject_on_white
                    iso_p = isolate_subject_on_white(p, out_dir / f"_ref_iso_{key}.png")
                    ref_bytes.append(iso_p.read_bytes())
                else:
                    ref_bytes.append(p.read_bytes())
            job["ref_bytes"] = ref_bytes
        pending.append(job)

    if not pending:
        return {"status": "CACHE_HIT", "generated": [], "cached": cached}

    modes_needed = sorted({str(j["mode"]) for j in pending})
    with modal.enable_output(), app.run():
        warm_info = warm_model_cache_cpu.remote(modes_needed)
        print(f"[cache] cpu pre-warm: {warm_info}", flush=True)
        res = render_batch_h100.remote(pending)

    for key, mp4_bytes in res["clips"].items():
        (out_dir / f"{key}.mp4").write_bytes(mp4_bytes)
        cache[key] = hashes[key]
    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "status": "OK", "generated": sorted(res["clips"]), "cached": cached,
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
