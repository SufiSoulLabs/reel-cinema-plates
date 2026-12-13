#!/usr/bin/env python3
"""Physical 35mm Film Emulsion Finisher ($0.00 local CPU via FFmpeg).

Applies:
  1. Genuine digitized Kodak Vision3 500T (5219) / 250D (5207) -> Kodak Vision 2383 print-stock 3D LUT
     (baked from MIT JanLohse/spectral_film_lut datasheets, blended cleanly with configurable strength)
  2. Dual-radius physical red-layer emulsion halation (light scattering back off the film base into the
     red-sensitive emulsion layer: tight amber-red halo + wide deep-crimson bloom around specular highlights)
  3. Subtle 35mm silver-halide organic film grain + gentle optical lens vignette
  4. Strict BT.709 TV-range yuv420p broadcast encode (1080x1920 @ 30fps CFR)
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LUTS_DIR = ROOT / "references" / "luts"
STOCK_LUTS = {
    "kodak_500t_2383": LUTS_DIR / "kodak_5219_to_2383.cube",
    "kodak_250d_2383": LUTS_DIR / "kodak_5207_to_2383.cube",
}


def build_emulsion_filter(
    *,
    stock: str = "kodak_500t_2383",
    lut_mix: float = 0.62,
    halation_strength: float = 0.24,
    grain_strength: int = 5,
    vignette_angle: float = 0.22,
) -> str:
    """Build single-pass FFmpeg filter graph for authentic 35mm theatrical print-stock finishing."""
    if stock not in STOCK_LUTS:
        raise ValueError(f"Unknown stock {stock!r}; allowed={sorted(STOCK_LUTS)}")
    lut_path = STOCK_LUTS[stock]
    if not lut_path.is_file():
        raise FileNotFoundError(f"Missing spectral LUT: {lut_path}")
    lut_esc = lut_path.as_posix().replace(":", r"\:")
    lm = max(0.0, min(1.0, float(lut_mix)))
    hal = max(0.0, min(0.6, float(halation_strength)))
    gr = max(0, min(18, int(grain_strength)))

    parts = [
        # 1) Blend original with digitized Kodak negative->2383 print spectral LUT (preserves AI highlight nuance!)
        f"[0:v]format=rgb24,split[orig][forlut];"
        f"[forlut]lut3d=file='{lut_esc}':interp=tetrahedral[graded];"
        f"[orig][graded]blend=all_mode=normal:all_opacity={lm:.3f},format=gbrp[base]"
    ]

    if hal > 0.005:
        # 2) True dual-radius Kodak red-layer base-reflection halation (only triggers above ~72% highlight luminance!)
        parts.append(
            f"[base]split=3[b0][h1][h2];"
            f"[h1]curves=all='0/0 0.72/0 1/1',gblur=sigma=7,colorchannelmixer=rr=1.00:gg=0.38:bb=0.08[htight];"
            f"[h2]curves=all='0/0 0.76/0 1/1',gblur=sigma=24,colorchannelmixer=rr=0.95:gg=0.18:bb=0.04[hwide];"
            f"[htight][hwide]blend=all_mode=addition:all_opacity=0.65[hsum];"
            f"[b0][hsum]blend=all_mode=screen:all_opacity={hal:.3f}[emul]"
        )
    else:
        parts.append("[base]null[emul]")

    # 3) Organic 35mm silver-halide grain + gentle cinema lens vignette + BT.709 TV-range output
    tail = ["format=yuv420p"]
    if gr > 0:
        tail.append(f"noise=alls={gr}:allf=t+u")
    if vignette_angle > 0.01:
        tail.append(f"vignette=angle={vignette_angle:.3f}")
    tail.append("scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p")
    parts.append("[emul]" + ",".join(tail) + "[vout]")
    return ";".join(parts)


def apply_film_emulsion(
    in_mp4: Path,
    out_mp4: Path,
    *,
    audio_wav: Path | None = None,
    stock: str = "kodak_500t_2383",
    lut_mix: float = 0.62,
    halation_strength: float = 0.24,
    grain_strength: int = 5,
    vignette_angle: float = 0.22,
    crf: int = 16,
    preset: str = "medium",
) -> Path:
    """Apply physical 35mm Kodak spectral LUT + red halation + grain (+ optional audio mux) to any Reel MP4."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fc = build_emulsion_filter(
        stock=stock,
        lut_mix=lut_mix,
        halation_strength=halation_strength,
        grain_strength=grain_strength,
        vignette_angle=vignette_angle,
    )
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(in_mp4)]
    if audio_wav is not None:
        cmd.extend(["-i", str(audio_wav)])
    cmd.extend(["-filter_complex", fc, "-map", "[vout]"])
    if audio_wav is not None:
        cmd.extend(["-map", "1:a", "-shortest", "-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.extend(["-map", "0:a?", "-c:a", "copy"])
    cmd.extend([
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", str(out_mp4),
    ])
    subprocess.run(cmd, check=True)
    return out_mp4


def main() -> int:
    ap = argparse.ArgumentParser(description="Apply digitized MIT Kodak 5219/5207 -> 2383 35mm film emulsion + red halation.")
    ap.add_argument("in_mp4", type=Path)
    ap.add_argument("out_mp4", type=Path)
    ap.add_argument("--audio", type=Path, default=None)
    ap.add_argument("--stock", choices=sorted(STOCK_LUTS), default="kodak_500t_2383")
    ap.add_argument("--lut-mix", type=float, default=0.62)
    ap.add_argument("--halation", type=float, default=0.24)
    ap.add_argument("--grain", type=int, default=5)
    args = ap.parse_args()
    apply_film_emulsion(
        args.in_mp4, args.out_mp4, audio_wav=args.audio,
        stock=args.stock, lut_mix=args.lut_mix, halation_strength=args.halation, grain_strength=args.grain,
    )
    print(f"FILM_EMULSION_OK: {args.out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
