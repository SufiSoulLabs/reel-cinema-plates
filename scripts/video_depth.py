#!/usr/bin/env python3
"""Universal $0.00 Local CPU Video Depth Extractor (Apache-2.0 Depth-Anything-V2-Small ONNX).

Generates temporally stabilized, normalized [0, 1] depth maps (1=near foreground, 0=far background)
for ANY 1080x1920 video clip on local CPU via onnxruntime — enabling 3D depth-occluded typography
behind walking actors, umbrellas, pouring kettles, hands, or window frames without Blender or GPU cost.
"""
from __future__ import annotations

import argparse
import subprocess
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

MODEL_URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model_int8.onnx"
DEFAULT_CACHE = Path.home() / ".cache" / "reel_cinema_plates" / "depth_anything_v2_small_int8.onnx"
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 3, 1, 1)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 3, 1, 1)


def ensure_depth_onnx(cache_path: Path = DEFAULT_CACHE) -> Path:
    """Download Apache-2.0 Depth-Anything-V2-Small INT8 ONNX (~25 MB) once to local cache."""
    if not cache_path.is_file() or cache_path.stat().st_size < 1_000_000:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_suffix(".tmp")
        urllib.request.urlretrieve(MODEL_URL, str(tmp))
        tmp.replace(cache_path)
    return cache_path


def load_depth_session(onnx_path: Path = DEFAULT_CACHE):
    """Load cached Apache-2.0 Depth-Anything-V2-Small INT8 ONNX session on local CPU."""
    import onnxruntime as ort

    model_file = ensure_depth_onnx(onnx_path)
    return ort.InferenceSession(str(model_file), providers=["CPUExecutionProvider"])


def predict_depth_frame(sess, rgb_u8: np.ndarray, *, infer_size: int = 392) -> np.ndarray:
    """Predict raw relative inverse depth (higher = nearer) for a single HxWx3 uint8 RGB frame."""
    h, w = rgb_u8.shape[:2]
    sz = max(140, (int(infer_size) // 14) * 14)
    in_name = sess.get_inputs()[0].name
    im = Image.fromarray(np.asarray(rgb_u8, dtype=np.uint8)).resize((sz, sz), Image.Resampling.BILINEAR)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    inp = (arr.transpose(2, 0, 1)[None, ...] - IMAGENET_MEAN) / IMAGENET_STD
    pred = sess.run(None, {in_name: inp})[0]
    d = np.squeeze(pred).astype(np.float32)
    return np.asarray(Image.fromarray(d, mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)


# Backward-compatible private aliases used by photo_3d_cam.py
_load_depth_session = load_depth_session
_predict_depth_frame = predict_depth_frame


def temporal_smooth_depths(depths: list[np.ndarray], *, alpha: float = 0.38) -> list[np.ndarray]:
    """Apply zero-phase forward+backward exponential moving average to eliminate inter-frame matte flicker."""
    if len(depths) <= 1:
        return depths
    fwd = [depths[0].astype(np.float32)]
    for d in depths[1:]:
        fwd.append(alpha * d.astype(np.float32) + (1.0 - alpha) * fwd[-1])
    bwd = [fwd[-1]]
    for d in reversed(fwd[:-1]):
        bwd.append(alpha * d + (1.0 - alpha) * bwd[-1])
    bwd.reverse()
    return [np.clip(0.5 * (f + b), 0.0, 1.0) for f, b in zip(fwd, bwd)]


def extract_video_depth_maps(
    mp4_path: Path,
    out_dir: Path,
    *,
    infer_size: int = 392,
    sample_stride: int = 2,
    smooth_alpha: float = 0.38,
    onnx_path: Path = DEFAULT_CACHE,
) -> list[Path]:
    """Run local CPU Depth-Anything-V2-Small ONNX on any video and write temporally smooth 0..255 depth PNGs.

    Returns the sorted list of saved depth PNG paths (matching every source frame via linear interpolation
    across sample_stride for blazingly fast CPU execution: ~120 frames in ~8-12s at $0.00!).
    """
    sess = load_depth_session(onnx_path)

    # Decode source frames cleanly at modest working resolution (360x640) for fast CPU preprocessing
    dw, dh = 360, 640
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(mp4_path),
            "-vf", f"scale={dw}:{dh}:flags=bilinear",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
        ]
    )
    fb = dw * dh * 3
    n_frames = len(raw) // fb
    if n_frames == 0:
        raise RuntimeError(f"No video frames decoded from {mp4_path}")
    frames = [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape(dh, dw, 3) for i in range(n_frames)]

    stride = max(1, int(sample_stride))
    key_idxs = sorted(set(list(range(0, n_frames, stride)) + [n_frames - 1]))
    raw_key_depths: dict[int, np.ndarray] = {}

    for idx in key_idxs:
        raw_key_depths[idx] = predict_depth_frame(sess, frames[idx], infer_size=infer_size)

    # Global robust percentile normalization across the whole shot so depth cutoff stays locked!
    all_vals = np.concatenate([d.ravel()[::8] for d in raw_key_depths.values()])
    lo, hi = float(np.percentile(all_vals, 2.0)), float(np.percentile(all_vals, 98.5))
    span = max(1e-5, hi - lo)
    norm_keys = {k: np.clip((v - lo) / span, 0.0, 1.0) for k, v in raw_key_depths.items()}

    # Interpolate densely to every video frame and apply zero-phase temporal smoothing
    dense: list[np.ndarray] = []
    for fi in range(n_frames):
        if fi in norm_keys:
            dense.append(norm_keys[fi])
        else:
            # Find bracketing key indices
            left = max(k for k in key_idxs if k < fi)
            right = min(k for k in key_idxs if k > fi)
            w = (fi - left) / float(right - left)
            dense.append(norm_keys[left] * (1.0 - w) + norm_keys[right] * w)

    smooth = temporal_smooth_depths(dense, alpha=smooth_alpha)
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for fi, d in enumerate(smooth, 1):
        p = out_dir / f"vdepth_{fi:04d}.png"
        Image.fromarray(np.clip(d * 255.0, 0, 255).astype(np.uint8), mode="L").save(p)
        saved.append(p)
    return saved


BIREFNET_URL = "https://huggingface.co/shozebDev/birefnet-lite-512-onnx/resolve/main/onnx/model.onnx"
BIREFNET_CACHE = Path.home() / ".cache" / "reel_cinema_plates" / "birefnet_lite_512.onnx"


def ensure_birefnet_onnx(cache_path: Path = BIREFNET_CACHE) -> Path:
    """Download MIT BiRefNet-lite-512 fixed-shape ONNX once to local cache ($0.00 CPU matting)."""
    if not cache_path.is_file() or cache_path.stat().st_size < 10_000_000:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_suffix(".tmp")
        urllib.request.urlretrieve(BIREFNET_URL, str(tmp))
        tmp.replace(cache_path)
    return cache_path


def extract_birefnet_mattes(
    mp4_path: Path,
    out_dir: Path,
    *,
    sample_stride: int = 6,
    smooth_alpha: float = 0.42,
    onnx_path: Path = BIREFNET_CACHE,
) -> list[Path]:
    """Run MIT BiRefNet-lite-512 ONNX on local CPU for razor-sharp foreground breakout silhouettes."""
    import onnxruntime as ort

    model_file = ensure_birefnet_onnx(onnx_path)
    sess = ort.InferenceSession(str(model_file), providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name

    dw, dh = 360, 640
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(mp4_path),
            "-vf", f"scale={dw}:{dh}:flags=bilinear",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
        ]
    )
    fb = dw * dh * 3
    n_frames = len(raw) // fb
    if n_frames == 0:
        raise RuntimeError(f"No video frames decoded from {mp4_path}")
    frames = [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape(dh, dw, 3) for i in range(n_frames)]

    stride = max(1, int(sample_stride))
    key_idxs = sorted(set(list(range(0, n_frames, stride)) + [n_frames - 1]))
    key_mattes: dict[int, np.ndarray] = {}

    for idx in key_idxs:
        im = Image.fromarray(frames[idx]).resize((512, 512), Image.Resampling.BILINEAR)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        inp = (arr.transpose(2, 0, 1)[None, ...] - IMAGENET_MEAN) / IMAGENET_STD
        logits = np.squeeze(sess.run(None, {in_name: inp})[-1]).astype(np.float32)
        prob = 1.0 / (1.0 + np.exp(-np.clip(logits, -20.0, 20.0)))
        key_mattes[idx] = np.asarray(Image.fromarray(prob).resize((dw, dh), Image.Resampling.BILINEAR), dtype=np.float32)

    dense: list[np.ndarray] = []
    for fi in range(n_frames):
        if fi in key_mattes:
            dense.append(key_mattes[fi])
        else:
            left = max(k for k in key_idxs if k < fi)
            right = min(k for k in key_idxs if k > fi)
            w = (fi - left) / float(right - left)
            dense.append(key_mattes[left] * (1.0 - w) + key_mattes[right] * w)

    smooth = temporal_smooth_depths(dense, alpha=smooth_alpha)
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for fi, m in enumerate(smooth, 1):
        p = out_dir / f"matte_{fi:04d}.png"
        Image.fromarray(np.clip(m * 255.0, 0, 255).astype(np.uint8), mode="L").save(p)
        saved.append(p)
    return saved


def isolate_subject_on_white(
    image_path: Path,
    out_path: Path,
    *,
    onnx_path: Path = BIREFNET_CACHE,
    bg_rgb: tuple[int, int, int] = (255, 255, 255),
) -> Path:
    """Isolate foreground hero object onto pure #FFFFFF white on local CPU ($0.00) for clean VACE reference_images."""
    import onnxruntime as ort

    model_file = ensure_birefnet_onnx(onnx_path)
    sess = ort.InferenceSession(str(model_file), providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name

    src = Image.open(image_path).convert("RGB")
    w, h = src.size
    im512 = src.resize((512, 512), Image.Resampling.BILINEAR)
    arr = np.asarray(im512, dtype=np.float32) / 255.0
    inp = (arr.transpose(2, 0, 1)[None, ...] - IMAGENET_MEAN) / IMAGENET_STD
    logits = np.squeeze(sess.run(None, {in_name: inp})[-1]).astype(np.float32)
    prob = 1.0 / (1.0 + np.exp(-np.clip(logits, -20.0, 20.0)))
    alpha = np.asarray(Image.fromarray(prob).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    # Soft matte contrast stretch for clean non-haloed white edges
    alpha = np.clip((alpha - 0.12) / 0.78, 0.0, 1.0)[:, :, None]
    src_f = np.asarray(src, dtype=np.float32)
    bg_f = np.array(bg_rgb, dtype=np.float32)[None, None, :]
    comp = np.clip(src_f * alpha + bg_f * (1.0 - alpha), 0, 255).astype(np.uint8)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(comp, mode="RGB").save(out_path)
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract $0.00 local CPU depth maps or BiRefNet mattes for any video.")
    ap.add_argument("mp4", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--mode", choices=("depth", "birefnet"), default="depth")
    ap.add_argument("--infer-size", type=int, default=392)
    ap.add_argument("--stride", type=int, default=2)
    args = ap.parse_args()
    if args.mode == "birefnet":
        paths = extract_birefnet_mattes(args.mp4, args.out_dir, sample_stride=args.stride)
        print(f"BIREFNET_MATTE_OK: {len(paths)} frames -> {args.out_dir}")
    else:
        paths = extract_video_depth_maps(args.mp4, args.out_dir, infer_size=args.infer_size, sample_stride=args.stride)
        print(f"VIDEO_DEPTH_OK: {len(paths)} frames -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
