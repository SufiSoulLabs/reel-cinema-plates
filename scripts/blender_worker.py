#!/usr/bin/env python3
"""Modal L4 Blender 4.5 GPU Render Farm (v6.0 — Cycles OptiX/CUDA + Persistent Data + GPU OIDN + AgX).

Follows Modal's official `bpy==4.5.0` container recipe upgraded with Blender Studio production settings:
  - `scene.render.use_persistent_data = True` (keeps BVH + textures in GPU VRAM across chunked frames)
  - `use_adaptive_sampling = True` (`adaptive_threshold = 0.015`, `0.04` for fast 35% draft playblasts)
  - GPU `OPENIMAGEDENOISE` with `RGB_ALBEDO_NORMAL` passes (crisp detail at 32-64 spp, zero waxy blur)
  - `sample_clamp_indirect = 10.0` + OpenColorIO `AgX` (`AgX - Medium High Contrast`)
  - Frame-range chunking via `.starmap()` (15-30 frames/L4 container, PNG sequence output, never direct MP4)
  - In-L4 Blender 4.5 GPU Compositor subtle highlight bloom/vignette (zero slow local 2-vCPU finishing!)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import modal

APP_NAME = "reel-cinema-blender"

app = modal.App(APP_NAME)
blender_gpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install(
        "xorg", "libxkbcommon0", "libgl1", "libxi6", "libxxf86vm1",
        "libxfixes3", "libxrender1", "libsm6", "libxext6", "ffmpeg",
    )
    .uv_pip_install("bpy==4.5.0", "Pillow>=10.4.0")
)


def build_cycles_gpu_config(
    *,
    width: int = 1080,
    height: int = 1920,
    samples: int = 48,
    draft: bool = False,
    look: str = "graphic_twilight",
    mode: str = "beauty",
    enable_motion_blur: bool = True,
) -> dict[str, Any]:
    """Return deterministic Blender 4.5 Cycles GPU production settings (unit-testable offline)."""
    res_pct = 35 if draft else 100
    spp = max(12, int(samples // 3)) if draft else max(1, int(samples))
    adaptive_thr = 0.04 if draft else 0.015
    use_compositor = mode == "beauty" and not draft
    glare_mix = -0.86 if look == "graphic_twilight" else (-0.72 if look == "optical_nocturne" else -0.90)
    return {
        "engine": "CYCLES",
        "device_preference": ["OPTIX", "CUDA", "CPU"],
        "resolution_x": int(width),
        "resolution_y": int(height),
        "resolution_percentage": res_pct,
        "samples": spp,
        "use_persistent_data": True,
        "use_adaptive_sampling": True,
        "adaptive_threshold": adaptive_thr,
        "use_denoising": True,
        "denoiser": "OPENIMAGEDENOISE",
        "denoising_input_passes": "RGB_ALBEDO_NORMAL",
        "denoising_use_gpu": True,
        "sample_clamp_indirect": 10.0,
        "max_bounces": 8,
        "diffuse_bounces": 4,
        "glossy_bounces": 4,
        "transmission_bounces": 8,
        "use_motion_blur": bool(enable_motion_blur and mode == "beauty"),
        "motion_blur_shutter": 0.45,
        "view_transform": "AgX" if mode == "beauty" else "Raw",
        "agx_look": "AgX - Medium High Contrast" if mode == "beauty" else "None",
        "use_compositor": use_compositor,
        "glare_mix": glare_mix,
        "mode": mode,
        "look": look,
    }


def _apply_cycles_config_in_bpy(bpy_mod: Any, cfg: dict[str, Any]) -> str:
    """Apply production Cycles GPU settings inside a live bpy runtime; returns active device backend."""
    scene = bpy_mod.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = int(cfg["resolution_x"])
    scene.render.resolution_y = int(cfg["resolution_y"])
    scene.render.resolution_percentage = int(cfg["resolution_percentage"])
    scene.render.use_persistent_data = bool(cfg["use_persistent_data"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"

    scene.cycles.samples = int(cfg["samples"])
    scene.cycles.use_adaptive_sampling = bool(cfg["use_adaptive_sampling"])
    scene.cycles.adaptive_threshold = float(cfg["adaptive_threshold"])
    scene.cycles.use_denoising = bool(cfg["use_denoising"])
    scene.cycles.sample_clamp_indirect = float(cfg["sample_clamp_indirect"])
    scene.cycles.max_bounces = int(cfg["max_bounces"])
    scene.cycles.diffuse_bounces = int(cfg["diffuse_bounces"])
    scene.cycles.glossy_bounces = int(cfg["glossy_bounces"])
    scene.cycles.transmission_bounces = int(cfg["transmission_bounces"])
    if cfg["use_denoising"]:
        try:
            scene.cycles.denoiser = str(cfg["denoiser"])
            scene.cycles.denoising_input_passes = str(cfg["denoising_input_passes"])
        except Exception:
            pass
        try:
            scene.cycles.denoising_use_gpu = bool(cfg["denoising_use_gpu"])
        except Exception:
            pass

    scene.render.use_motion_blur = bool(cfg["use_motion_blur"])
    if cfg["use_motion_blur"]:
        scene.render.motion_blur_shutter = float(cfg["motion_blur_shutter"])

    try:
        scene.view_settings.view_transform = str(cfg["view_transform"])
        scene.view_settings.look = str(cfg["agx_look"])
    except Exception:
        pass

    # Select fastest available GPU backend (OPTIX -> CUDA -> CPU)
    prefs = bpy_mod.context.preferences.addons["cycles"].preferences
    active_backend = "CPU"
    for backend in cfg["device_preference"]:
        if backend == "CPU":
            scene.cycles.device = "CPU"
            active_backend = "CPU"
            break
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devs = [d for d in prefs.devices if d.type == backend]
            if gpu_devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                active_backend = backend
                break
        except Exception:
            continue

    # Optional in-L4 Blender 4.5 GPU Compositor (subtle optical glow — zero local CPU finish!)
    if cfg.get("use_compositor") and not scene.use_nodes:
        scene.use_nodes = True
        try:
            scene.render.compositor_device = "GPU"
        except Exception:
            pass
        nt = scene.node_tree
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        gl = nt.nodes.new("CompositorNodeGlare")
        gl.glare_type = "FOG_GLOW"
        gl.quality = "MEDIUM"
        gl.threshold = 1.05
        gl.size = 7
        gl.mix = float(cfg.get("glare_mix", -0.84))
        comp = nt.nodes.new("CompositorNodeComposite")
        nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
        nt.links.new(gl.outputs["Image"], comp.inputs["Image"])

    return active_backend


@app.function(
    image=blender_gpu_image,
    gpu="L4",
    timeout=900,
    retries=0,
    scaledown_window=2,
    max_containers=10,
)
def render_blender_chunk(
    script_src: str,
    frames: list[int],
    assets: dict[str, bytes] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a procedural Blender 4.5 scene once on L4 GPU and render a chunk of frames with Persistent Data."""
    import os
    import bpy

    t0 = time.perf_counter()
    cfg = config or build_cycles_gpu_config()
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        assets_dir = work / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)
        for rel_name, blob in (assets or {}).items():
            dst = assets_dir / rel_name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(blob)

        # Fresh factory scene + execute user's scene builder script
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ns: dict[str, Any] = {
            "__name__": "__main__",
            "ASSETS_DIR": str(assets_dir),
            "WORK_DIR": str(work),
            "RENDER_CONFIG": cfg,
        }
        exec(compile(script_src, "<blender_scene_script>", "exec"), ns, ns)

        backend = _apply_cycles_config_in_bpy(bpy, cfg)
        scene = bpy.context.scene
        mode = str(cfg.get("mode", "beauty"))

        # Optional 3D Mist depth pass for `vace_depth_style` (Blender 3D geometry -> Wan2.1-VACE control)
        depth_out_node = None
        if mode == "depth_canny":
            vl = scene.view_layers[0]
            vl.use_pass_mist = True
            scene.use_nodes = True
            nt = scene.node_tree
            nt.nodes.clear()
            rl = nt.nodes.new("CompositorNodeRLayers")
            inv = nt.nodes.new("CompositorNodeInvert")
            comp = nt.nodes.new("CompositorNodeComposite")
            nt.links.new(rl.outputs["Mist"], inv.inputs["Color"])
            nt.links.new(inv.outputs["Color"], comp.inputs["Image"])
            depth_out_node = comp

        out_frames: dict[int, bytes] = {}
        for f_idx in frames:
            scene.frame_set(int(f_idx))
            out_png = work / f"frame_{int(f_idx):04d}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            out_frames[int(f_idx)] = out_png.read_bytes()

        elapsed = round(time.perf_counter() - t0, 2)
        print(
            f"[blender-L4] rendered {len(frames)}f ({frames[0]}..{frames[-1]}) via {backend} "
            f"spp={cfg['samples']} res={cfg['resolution_x']}x{cfg['resolution_y']}@{cfg['resolution_percentage']}% in {elapsed}s",
            flush=True,
        )
        return {
            "frames": out_frames,
            "backend": backend,
            "elapsed_s": elapsed,
            "mode": mode,
            "depth_enabled": depth_out_node is not None,
        }


def _dispatch_chunks(
    script_src: str,
    frame_chunks: list[list[int]],
    assets: dict[str, bytes],
    cfg: dict[str, Any],
) -> list[dict[str, Any]]:
    """Use deployed `reel-cinema-blender` Modal app when available, falling back to ephemeral app.run()."""
    args = [(script_src, ch, assets, cfg) for ch in frame_chunks]
    try:
        fn = modal.Function.from_name(APP_NAME, "render_blender_chunk")
        return list(fn.starmap(args))
    except Exception as exc:
        print(f"[blender-modal] deployed fallback ({exc}); running ephemeral app...", flush=True)
        with modal.enable_output(), app.run():
            return list(render_blender_chunk.starmap(args))


def _blender_beat_sha256(
    script_src: str,
    all_frames: list[int],
    assets: dict[str, bytes],
    cfg: dict[str, Any],
    fps: int,
) -> str:
    import hashlib

    payload = {
        "script_sha": hashlib.sha256(script_src.encode("utf-8")).hexdigest(),
        "frames": all_frames,
        "fps": int(fps),
        "cfg": cfg,
        "assets": {k: hashlib.sha256(v).hexdigest()[:16] for k, v in sorted(assets.items())},
        "worker_ver": "v6.1",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def render_blender_beat(
    script_path: Path,
    out_dir: Path,
    *,
    num_frames: int = 75,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    samples: int = 48,
    chunk_size: int = 24,
    look: str = "graphic_twilight",
    mode: str = "beauty",
    draft: bool = False,
    frame_list: list[int] | None = None,
    assets_paths: dict[str, Path] | None = None,
    out_mp4: Path | None = None,
) -> dict[str, Any]:
    """Render an animated Blender 4.5 beat across parallel Modal L4 GPUs into PNGs + optional CFR BT.709 MP4 (SHA-256 cached)."""
    t0 = time.perf_counter()
    script_src = Path(script_path).read_text(encoding="utf-8")
    assets = {k: Path(v).read_bytes() for k, v in (assets_paths or {}).items() if Path(v).is_file()}
    cfg = build_cycles_gpu_config(
        width=width, height=height, samples=samples, draft=draft, look=look, mode=mode
    )

    all_frames = list(frame_list) if frame_list else list(range(1, int(num_frames) + 1))
    out_dir = Path(out_dir)
    frames_dir = out_dir / ("draft_frames" if draft else "frames")
    frames_dir.mkdir(parents=True, exist_ok=True)

    beat_hash = _blender_beat_sha256(script_src, all_frames, assets, cfg, fps)
    mf_path = out_dir / "blender_manifest.json"
    cache = json.loads(mf_path.read_text(encoding="utf-8")) if mf_path.is_file() else {}
    cache_key = "draft" if draft else "beauty"
    expected_pngs = [frames_dir / f"frame_{int(f_idx):04d}.png" for f_idx in all_frames]
    mp4_ready = (out_mp4 is None) or bool(frame_list) or Path(out_mp4).is_file()
    if cache.get(cache_key) == beat_hash and all(p.is_file() for p in expected_pngs) and mp4_ready:
        return {
            "status": "CACHE_HIT",
            "frames_dir": str(frames_dir),
            "num_frames": len(expected_pngs),
            "chunks": 0,
            "backends": ["CACHE"],
            "draft": bool(draft),
            "out_mp4": str(out_mp4) if (out_mp4 is not None and not frame_list) else None,
            "elapsed_s": round(time.perf_counter() - t0, 2),
        }

    cs = max(1, int(chunk_size))
    chunks = [all_frames[i : i + cs] for i in range(0, len(all_frames), cs)]

    results = _dispatch_chunks(script_src, chunks, assets, cfg)

    saved: list[Path] = []
    backends: set[str] = set()
    for res in results:
        backends.add(str(res.get("backend", "unknown")))
        for f_idx, png_bytes in sorted(res["frames"].items()):
            p = frames_dir / f"frame_{int(f_idx):04d}.png"
            p.write_bytes(png_bytes)
            saved.append(p)
    saved.sort()

    mp4_str: str | None = None
    if out_mp4 is not None and not frame_list:
        out_mp4 = Path(out_mp4)
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-framerate", str(int(fps)),
                "-i", str(frames_dir / "frame_%04d.png"),
                "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                "-pix_fmt", "yuv420p", "-r", str(int(fps)), "-vsync", "cfr",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", str(out_mp4),
            ],
            check=True,
        )
        mp4_str = str(out_mp4)

    cache[cache_key] = beat_hash
    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return {
        "status": "OK",
        "frames_dir": str(frames_dir),
        "num_frames": len(saved),
        "chunks": len(chunks),
        "backends": sorted(backends),
        "draft": bool(draft),
        "out_mp4": mp4_str,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Render a Blender 4.5 beat on Modal L4 GPU farm.")
    ap.add_argument("script", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--out-mp4", type=Path, default=None)
    ap.add_argument("--frames", type=int, default=75)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--chunk-size", type=int, default=24)
    ap.add_argument("--look", type=str, default="graphic_twilight")
    ap.add_argument("--mode", choices=["beauty", "depth_canny"], default="beauty")
    ap.add_argument("--draft", action="store_true")
    args = ap.parse_args()
    res = render_blender_beat(
        args.script,
        args.out_dir,
        num_frames=args.frames,
        samples=args.samples,
        chunk_size=args.chunk_size,
        look=args.look,
        mode=args.mode,
        draft=args.draft,
        out_mp4=args.out_mp4,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
