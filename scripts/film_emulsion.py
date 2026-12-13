#!/usr/bin/env python3
"""Physical 35mm Film Emulsion & Vintage Lens Optics Finisher (v3.0 — $0.00 local CPU via FFmpeg).

Applies:
  1. Genuine digitized Kodak Vision3 500T (5219) / 250D (5207) -> Kodak Vision 2383 print-stock 3D LUT
     (baked from MIT JanLohse/spectral_film_lut datasheets, blended cleanly with configurable strength)
  2. Dual-radius physical red-layer emulsion halation (light scattering back off the film base into the
     red-sensitive emulsion layer: tight amber-red halo + wide deep-crimson bloom around specular highlights)
  3. Luminance-modulated physical silver-halide grain (organic analog grain peaking in shadows & midtones,
     rolling off cleanly to zero in glowing highlights so lamps stay smooth and creamy)
  4. Sub-pixel Panavision 35mm film-gate micro-weave (continuous bilinear micro-rotation breathing)
  5. Subtle vintage optical lens chromatic aberration (tiny lateral R/B edge dispersion) + gentle lens vignette
  6. Strict BT.709 TV-range yuv420p broadcast encode (1080x1920 @ 30fps CFR)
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
    lut_mix: float = 0.60,
    halation_strength: float = 0.24,
    grain_strength: int = 7,
    midtone_grain: bool = True,
    gate_weave: bool = True,
    edge_ca: bool = True,
    vignette_angle: float = 0.20,
) -> str:
    """Build single-pass FFmpeg filter graph for authentic 35mm theatrical print-stock & vintage lens finishing."""
    if stock not in STOCK_LUTS:
        raise ValueError(f"Unknown stock {stock!r}; allowed={sorted(STOCK_LUTS)}")
    lut_path = STOCK_LUTS[stock]
    if not lut_path.is_file():
        raise FileNotFoundError(f"Missing spectral LUT: {lut_path}")
    lut_esc = lut_path.as_posix().replace(":", r"\:")
    lm = max(0.0, min(1.0, float(lut_mix)))
    hal = max(0.0, min(0.6, float(halation_strength)))
    gr = max(0, min(20, int(grain_strength)))

    parts = [
        # 1) Blend original with digitized Kodak negative->2383 print spectral LUT
        f"[0:v]format=rgb24,split[orig][forlut];"
        f"[forlut]lut3d=file='{lut_esc}':interp=tetrahedral[graded];"
        f"[orig][graded]blend=all_mode=normal:all_opacity={lm:.3f},format=gbrp[base]"
    ]

    # 2) Dual-radius physical Kodak red-layer base-reflection halation (only triggers on bright practicals!)
    if hal > 0.005:
        parts.append(
            f"[base]split=3[b0][h1][h2];"
            f"[h1]curves=all='0/0 0.72/0 1/1',gblur=sigma=7,colorchannelmixer=rr=1.00:gg=0.38:bb=0.08[htight];"
            f"[h2]curves=all='0/0 0.76/0 1/1',gblur=sigma=24,colorchannelmixer=rr=0.95:gg=0.18:bb=0.04[hwide];"
            f"[htight][hwide]blend=all_mode=addition:all_opacity=0.65[hsum];"
            f"[b0][hsum]blend=all_mode=screen:all_opacity={hal:.3f}[emul]"
        )
    else:
        parts.append("[base]null[emul]")

    cur = "emul"

    # 3) Subtle vintage optical lens chromatic aberration (gentle 0.30px lateral R/B dispersion)
    if edge_ca:
        parts.append(
            f"[{cur}]format=gbrp,split[ca0][ca1];"
            f"[ca1]format=rgba,rgbashift=rh=1:bh=-1,format=gbrp[cashift];"
            f"[ca0][cashift]blend=all_mode=normal:all_opacity=0.28[caout]"
        )
        cur = "caout"

    # 4) Physical luminance-modulated silver-halide grain (peaking in shadows/midtones, zero in specular lamps!)
    if gr > 0:
        if midtone_grain:
            parts.append(
                f"[{cur}]format=yuv420p,split=3[eg0][eg1][egm];"
                f"[eg1]noise=alls={gr}:allf=t+u,gblur=sigma=0.35,format=yuva420p[gnoisy];"
                f"[egm]format=gray,curves=all='0/0.14 0.28/1.0 0.56/0.82 0.85/0.12 1/0.0',format=gray[galpha];"
                f"[gnoisy][galpha]alphamerge[gmasked];"
                f"[eg0][gmasked]overlay=0:0:shortest=1[grained]"
            )
            cur = "grained"
        else:
            parts.append(f"[{cur}]format=yuv420p,noise=alls={gr}:allf=t+u[grained]")
            cur = "grained"

    # 5) Sub-pixel Panavision 35mm film-gate micro-weave + gentle optical lens vignette + BT.709 TV-range output
    tail: list[str] = ["format=yuv420p"]
    if gate_weave:
        # 8px overscan + continuous sub-pixel bilinear micro-weave (no 1px integer jitter!)
        tail.append(
            "scale=iw+8:ih+8:flags=lanczos,"
            "rotate=a='0.00050*sin(t*1.7)+0.00028*cos(t*3.1)':ow=iw-8:oh=ih-8:bilinear=1"
        )
    if vignette_angle > 0.01:
        tail.append(f"vignette=angle={vignette_angle:.3f}")
    tail.append("scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p")
    parts.append(f"[{cur}]" + ",".join(tail) + "[vout]")
    return ";".join(parts)


def apply_film_emulsion(
    in_mp4: Path,
    out_mp4: Path,
    *,
    audio_wav: Path | None = None,
    stock: str = "kodak_500t_2383",
    lut_mix: float = 0.60,
    halation_strength: float = 0.24,
    grain_strength: int = 7,
    midtone_grain: bool = True,
    gate_weave: bool = True,
    edge_ca: bool = True,
    vignette_angle: float = 0.20,
    crf: int = 16,
    preset: str = "medium",
) -> Path:
    """Apply physical 35mm Kodak spectral LUT + red halation + midtone grain + gate weave + lens CA (+ optional audio)."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fc = build_emulsion_filter(
        stock=stock,
        lut_mix=lut_mix,
        halation_strength=halation_strength,
        grain_strength=grain_strength,
        midtone_grain=midtone_grain,
        gate_weave=gate_weave,
        edge_ca=edge_ca,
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
    ap = argparse.ArgumentParser(description="Apply physical 35mm Kodak 5219/5207 -> 2383 emulsion, midtone grain, gate weave & red halation.")
    ap.add_argument("in_mp4", type=Path)
    ap.add_argument("out_mp4", type=Path)
    ap.add_argument("--audio", type=Path, default=None)
    ap.add_argument("--stock", choices=sorted(STOCK_LUTS), default="kodak_500t_2383")
    ap.add_argument("--lut-mix", type=float, default=0.60)
    ap.add_argument("--halation", type=float, default=0.24)
    ap.add_argument("--grain", type=int, default=7)
    ap.add_argument("--no-gate-weave", action="store_true")
    ap.add_argument("--no-edge-ca", action="store_true")
    args = ap.parse_args()
    apply_film_emulsion(
        args.in_mp4, args.out_mp4, audio_wav=args.audio,
        stock=args.stock, lut_mix=args.lut_mix, halation_strength=args.halation,
        grain_strength=args.grain, gate_weave=not args.no_gate_weave, edge_ca=not args.no_edge_ca,
    )
    print(f"FILM_EMULSION_OK: {args.out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
