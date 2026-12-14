#!/usr/bin/env python3
"""Standalone Cinema Soundstage (v4.0 — 100% Commercial-Clean MIT + Local $0.00 EBU R128 Mixer):
  1. Custom 48kHz Studio Film Score via `ACE-Music/ACE-Step-1.5` (MIT weights & code) on Modal L40S (~2s, <$0.01)
  2. Local $0.00 EBU R128 Cinema Mix (`-14.0 LUFS`, `-1.2 dBTP`) blending optional local CC0 SFX + film score cleanly.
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

APP_NAME = "reel-cinema-soundstage"
ACESTEP_CACHE_VOL = modal.Volume.from_name("ACE-Step-v15-model-cache", create_if_missing=True)

app = modal.App(APP_NAME)

# Official Modal container recipe for MIT ACE-Music/ACE-Step-1.5 (48kHz original cinema score in <2s!)
acestep_image = (
    modal.Image.from_registry("nvidia/cuda:13.0.0-cudnn-devel-ubuntu22.04", add_python="3.12")
    .apt_install("git", "ffmpeg")
    .run_commands("git clone --branch v0.1.6 --depth 1 https://github.com/ace-step/ACE-Step-1.5.git /opt/ace-step")
    .uv_pip_install("/opt/ace-step", "hf_transfer==0.1.9", "torchcodec==0.10.0", "torch~=2.10.0")
    .env({"ACESTEP_PROJECT_ROOT": "/opt/ace-step", "HF_HUB_ENABLE_HF_TRANSFER": "1", "PYTHONUNBUFFERED": "1"})
    .entrypoint([])
)


@app.function(
    image=acestep_image,
    gpu="L40S",
    timeout=600,
    retries=0,
    scaledown_window=2,
    volumes={"/opt/ace-step/checkpoints": ACESTEP_CACHE_VOL},
)
def render_score(
    prompt: str,
    *,
    duration: float = 24.0,
    lyrics: str = "[Instrumental]",
    seed: int = 42,
) -> dict[str, Any]:
    """Generate a custom 48kHz stereo cinema film score WAV via MIT ACE-Step 1.5."""
    t0 = time.perf_counter()
    ACESTEP_CACHE_VOL.reload()
    ckpts = "/opt/ace-step/checkpoints"
    before_n = sum(1 for _ in Path(ckpts).rglob("*") if _.is_file()) if Path(ckpts).exists() else 0

    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler
    from acestep.model_downloader import ensure_lm_model, ensure_main_model

    lm_name = "acestep-5Hz-lm-1.7B"
    ensure_main_model(checkpoints_dir=ckpts)
    ensure_lm_model(model_name=lm_name, checkpoints_dir=ckpts)

    dit = AceStepHandler()
    st, ok = dit.initialize_service(project_root="/opt/ace-step", config_path="acestep-v15-turbo", device="cuda")
    if not ok:
        raise RuntimeError(f"ACE-Step DiT init failed: {st}")

    llm = LLMHandler()
    lst, lok = llm.initialize(checkpoint_dir=ckpts, lm_model_path=lm_name, backend="vllm", device="cuda")
    if not lok:
        raise RuntimeError(f"ACE-Step LM init failed: {lst}")

    params = GenerationParams(caption=prompt, lyrics=lyrics, duration=float(duration), thinking=True)
    cfg = GenerationConfig(audio_format="wav", batch_size=1, seeds=[int(seed)], use_random_seed=False)
    res = generate_music(dit, llm, params, cfg, save_dir="/dev/shm")
    if not res.success:
        raise RuntimeError(f"ACE-Step generation failed: {res.error}")
    wav_bytes = Path(res.audios[0]["path"]).read_bytes()

    after_n = sum(1 for _ in Path(ckpts).rglob("*") if _.is_file()) if Path(ckpts).exists() else 0
    if after_n != before_n:
        ACESTEP_CACHE_VOL.commit()
    return {"wav_bytes": wav_bytes, "elapsed_s": round(time.perf_counter() - t0, 2)}


def loudnorm_two_pass(pre_wav: Path, out_wav: Path) -> dict[str, float | None]:
    """Two-pass EBU R128 loudnorm (-14.0 LUFS / -1.2 dBTP); skips pass 2 cleanly on pure silence."""
    import math
    import shutil

    p1 = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(pre_wav), "-af", "loudnorm=I=-14.0:TP=-1.2:LRA=7.0:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    st = json.loads(p1.stderr[p1.stderr.rfind("{") : p1.stderr.rfind("}") + 1])
    in_i = float(st["input_i"])
    if not math.isfinite(in_i) or in_i <= -90.0:
        shutil.copyfile(pre_wav, out_wav)
        return {"lufs": None, "true_peak_db": None, "lra": 0.0}

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(pre_wav),
            "-af", (
                f"loudnorm=I=-14.0:TP=-1.2:LRA=7.0:linear=true:"
                f"measured_I={st['input_i']}:measured_LRA={st['input_lra']}:"
                f"measured_TP={st['input_tp']}:measured_thresh={st['input_thresh']}:"
                f"offset={st['target_offset']}"
            ),
            "-ar", "48000", "-ac", "2", str(out_wav),
        ],
        check=True,
    )
    p2 = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(out_wav), "-af", "loudnorm=I=-14:TP=-1.2:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    j2 = json.loads(p2.stderr[p2.stderr.rfind("{") : p2.stderr.rfind("}") + 1])
    return {
        "lufs": float(j2["input_i"]),
        "true_peak_db": float(j2["input_tp"]),
        "lra": float(j2["input_lra"]),
    }


def mix_cinema_soundtrack(
    foley_segments: list[tuple[Path, float] | dict[str, Any]],
    score_wav: Path | None,
    out_wav: Path,
    *,
    total_duration_s: float,
    foley_gain: float = 0.88,
    score_gain: float = 0.42,
    crossfade_s: float = 0.16,
    default_j_cut_s: float = 0.0,
    default_l_cut_s: float = 0.0,
) -> dict[str, Any]:
    """Assemble shot-aligned diegetic Foley with optional J-cut / L-cut cinema overlaps + original film score,
    then two-pass loudnorm to -14.0 LUFS / -1.2 dBTP ($0.00 local CPU).

    Each item in `foley_segments` can be either `(wav_path, dur_s)` or a dict:
      {"wav": Path, "dur": float, "lead_s": 0.50, "tail_s": 0.35, "gain": 1.0}
    where `lead_s` starts the incoming shot's sound early (J-cut) and `tail_s` lets outgoing sound trail (L-cut).
    """
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pre = tmp / "pre_mix.wav"
        cmd = ["ffmpeg", "-y", "-v", "error"]
        fc: list[str] = []
        foley_labels: list[str] = []

        cursor_s = 0.0
        j_l_cuts = 0
        for idx, item in enumerate(foley_segments):
            if isinstance(item, dict):
                wp = Path(item["wav"])
                dur = float(item["dur"])
                lead_s = max(0.0, float(item.get("lead_s", default_j_cut_s)))
                tail_s = max(0.0, float(item.get("tail_s", default_l_cut_s)))
                seg_gain = float(item.get("gain", 1.0))
            else:
                wp, dur = Path(item[0]), float(item[1])
                lead_s = max(0.0, float(default_j_cut_s)) if idx > 0 else 0.0
                tail_s = max(0.0, float(default_l_cut_s)) if idx < len(foley_segments) - 1 else 0.0
                seg_gain = 1.0
            if lead_s > 0.0 or tail_s > 0.0:
                j_l_cuts += 1

            vis_start = cursor_s
            cursor_s += dur
            aud_start = max(0.0, vis_start - lead_s)
            aud_end = min(total_duration_s, vis_start + dur + tail_s)
            aud_dur = max(0.08, aud_end - aud_start)
            fade_in = min(aud_dur * 0.35, max(crossfade_s, lead_s))
            fade_out = min(aud_dur * 0.35, max(crossfade_s, tail_s))
            delay_ms = int(round(aud_start * 1000.0))

            cmd.extend(["-stream_loop", "-1", "-i", str(wp)])
            fc.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{aud_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={fade_in:.3f},"
                f"afade=t=out:st={max(0.0, aud_dur - fade_out):.3f}:d={fade_out:.3f},"
                f"volume={seg_gain:.3f},adelay={delay_ms}|{delay_ms},apad=whole_dur={total_duration_s:.3f},"
                f"atrim=0:{total_duration_s:.3f}[f{idx}]"
            )
            foley_labels.append(f"[f{idx}]")

        if foley_labels:
            if len(foley_labels) == 1:
                fc.append(f"{foley_labels[0]}highpass=f=45,equalizer=f=90:t=q:w=1.0:g=1.2,volume={foley_gain:.3f}[foley]")
            else:
                fc.append(
                    f"{''.join(foley_labels)}amix=inputs={len(foley_labels)}:duration=first:normalize=0,"
                    f"highpass=f=45,equalizer=f=90:t=q:w=1.0:g=1.2,volume={foley_gain:.3f}[foley]"
                )
        else:
            fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{total_duration_s:.3f}[foley]")

        if score_wav and score_wav.is_file():
            sc_idx = len(foley_segments)
            cmd.extend(["-i", str(score_wav)])
            sc_fade = max(0.0, total_duration_s - 1.4)
            fc.append(
                f"[{sc_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_duration_s:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.60,afade=t=out:st={sc_fade:.3f}:d=1.40,"
                f"volume={score_gain:.3f}[score]"
            )
            fc.append("[foley][score]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.92[mix]")
        else:
            fc.append("[foley]alimiter=limit=0.92[mix]")

        cmd.extend(["-filter_complex", ";".join(fc), "-map", "[mix]", "-ar", "48000", "-ac", "2", str(pre)])
        subprocess.run(cmd, check=True)

        stats = loudnorm_two_pass(pre, out_wav)
        return {
            "out_wav": str(out_wav),
            "lufs": stats["lufs"],
            "true_peak_db": stats["true_peak_db"],
            "lra": stats["lra"],
            "j_l_cuts": j_l_cuts,
        }


def _dispatch_score_modal(prompt: str, *, duration: float, lyrics: str, seed: int) -> dict[str, Any]:
    """Use deployed `reel-cinema-soundstage` Modal function when available, falling back to ephemeral app.run()."""
    try:
        fn = modal.Function.from_name(APP_NAME, "render_score")
        return fn.remote(prompt, duration=duration, lyrics=lyrics, seed=seed)
    except Exception:
        with modal.enable_output(), app.run():
            return render_score.remote(prompt, duration=duration, lyrics=lyrics, seed=seed)


def run_soundstage(spec_path: Path, out_dir: Path) -> dict[str, Any]:
    """Generate MIT ACE-Step-1.5 stereo film score on Modal L40S (SHA-256 cached) and mix with optional CC0 SFX."""
    import hashlib

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    base = spec_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    if spec.get("foley_clips"):
        raise ValueError(
            "MMAudio (CC-BY-NC-4.0 non-commercial weights) was removed in v4.0 to keep this repo 100% commercial-clean. "
            "Supply local CC0 WAVs via 'sfx_segments' and/or generate an MIT score via 'score'."
        )

    segs: list[dict[str, Any]] = []
    for cl in spec.get("sfx_segments") or []:
        wp = Path(cl["wav"])
        if not wp.is_absolute():
            wp = base / wp
        segs.append({
            "wav": wp,
            "dur": float(cl["dur"]),
            "lead_s": float(cl.get("lead_s", spec.get("default_j_cut_s", 0.0))),
            "tail_s": float(cl.get("tail_s", spec.get("default_l_cut_s", 0.0))),
            "gain": float(cl.get("gain", 1.0)),
        })

    score_cfg = spec.get("score")
    score_wav: Path | None = None
    score_elapsed_s = 0.0
    score_cached = False
    if score_cfg:
        sc_payload = {
            "prompt": str(score_cfg["prompt"]),
            "duration": float(score_cfg.get("duration", 24.0)),
            "lyrics": str(score_cfg.get("lyrics", "[Instrumental]")),
            "seed": int(score_cfg.get("seed", 42)),
        }
        sc_hash = hashlib.sha256(json.dumps(sc_payload, sort_keys=True).encode("utf-8")).hexdigest()
        mf_p = out_dir / "soundstage_manifest.json"
        cache = json.loads(mf_p.read_text(encoding="utf-8")) if mf_p.is_file() else {}
        score_wav = out_dir / "score_acestep15.wav"
        if cache.get("score") == sc_hash and score_wav.is_file():
            score_cached = True
        else:
            score_res = _dispatch_score_modal(
                sc_payload["prompt"],
                duration=sc_payload["duration"],
                lyrics=sc_payload["lyrics"],
                seed=sc_payload["seed"],
            )
            score_wav.write_bytes(score_res["wav_bytes"])
            score_elapsed_s = float(score_res.get("elapsed_s", 0.0))
            cache["score"] = sc_hash
            mf_p.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    total_dur = float(spec.get("total_duration_s", sum(m["dur"] for m in segs) or float((score_cfg or {}).get("duration", 10.0))))
    mix_stats = mix_cinema_soundtrack(
        segs,
        score_wav,
        out_dir / "master_cinema_audio.wav",
        total_duration_s=total_dur,
        foley_gain=float(spec.get("foley_gain", 0.88)),
        score_gain=float(spec.get("score_gain", 0.42)),
        default_j_cut_s=float(spec.get("default_j_cut_s", 0.0)),
        default_l_cut_s=float(spec.get("default_l_cut_s", 0.0)),
    )
    return {
        "status": "OK",
        "score_cached": score_cached,
        "score_elapsed_s": score_elapsed_s,
        "mix": mix_stats,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate commercial-clean MIT ACE-Step-1.5 score + -14 LUFS cinema mix.")
    ap.add_argument("spec", type=Path, help="Path to soundstage.json")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs/audio"))
    args = ap.parse_args()
    print(json.dumps(run_soundstage(args.spec, args.out_dir), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
