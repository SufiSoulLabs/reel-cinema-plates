#!/usr/bin/env python3
"""Standalone Cinema Soundstage (v3.5 — Commercial-Clean Default + Non-Commercial Foley Guard):
  1. Custom 48kHz Studio Film Score via `ACE-Music/ACE-Step-1.5` (MIT weights & code, commercial-clean) on L40S (~2s, <$0.01)
  2. OPTIONAL Non-Commercial Diegetic Foley via `hkchengrex/MMAudio` (`large_44k_v2`: MIT code, CC-BY-NC-4.0 weights!)
     on Modal L40S (~3s/clip, <$0.01) — blocked unless `allow_noncommercial_weights=True` / `--allow-noncommercial-weights`.
  3. Local $0.00 EBU R128 Cinema Mix (`-14.0 LUFS`, `-1.2 dBTP`) blending crossfaded Foley + film score cleanly.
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
AUDIO_CACHE_VOL = modal.Volume.from_name("reel-cinema-audio-cache", create_if_missing=True)
ACESTEP_CACHE_VOL = modal.Volume.from_name("ACE-Step-v15-model-cache", create_if_missing=True)

app = modal.App(APP_NAME)

# 1) Isolated clean container for MIT hkchengrex/MMAudio (watches silent video -> synchronized 44.1kHz Foley!)
mmaudio_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
    .env({
        "DEBIAN_FRONTEND": "noninteractive",
        "HF_HOME": "/cache/audio/hf",
        "TORCH_HOME": "/cache/audio/torch",
        "PYTHONPATH": "/opt/mmaudio",
        "PYTHONUNBUFFERED": "1",
    })
    .apt_install("git", "ffmpeg", "libsndfile1")
    .pip_install(
        "torch==2.6.0", "torchvision==0.21.0", "torchaudio==2.6.0",
        index_url="https://download.pytorch.org/whl/cu124",
    )
    .run_commands("git clone --depth 1 https://github.com/hkchengrex/MMAudio.git /opt/mmaudio")
    .pip_install(
        "av>=12.0.0", "soundfile>=0.12.1", "open_clip_torch>=2.26.1",
        "einops>=0.6", "hydra-core>=1.3.2", "torchdiffeq>=0.2.5", "librosa>=0.10.0",
        "nitrous-ema", "huggingface_hub>=0.26", "scipy>=1.11", "Pillow>=10.0",
        "opencv-python-headless>=4.8", "tqdm>=4.66", "requests", "timm>=1.0.0",
    )
    .run_commands("pip install --no-deps tensordict==0.7.2 && pip install colorlog hydra_colorlog python-dotenv cloudpickle")
)

# 2) Official Modal container recipe for MIT ACE-Music/ACE-Step-1.5 (48kHz original cinema score in <2s!)
acestep_image = (
    modal.Image.from_registry("nvidia/cuda:13.0.0-cudnn-devel-ubuntu22.04", add_python="3.12")
    .apt_install("git", "ffmpeg")
    .run_commands("git clone --branch v0.1.6 --depth 1 https://github.com/ace-step/ACE-Step-1.5.git /opt/ace-step")
    .uv_pip_install("/opt/ace-step", "hf_transfer==0.1.9", "torchcodec==0.10.0", "torch~=2.10.0")
    .env({"ACESTEP_PROJECT_ROOT": "/opt/ace-step", "HF_HUB_ENABLE_HF_TRANSFER": "1", "PYTHONUNBUFFERED": "1"})
    .entrypoint([])
)


@app.function(
    image=mmaudio_image,
    gpu="L40S",
    timeout=600,
    retries=0,
    scaledown_window=2,
    enable_memory_snapshot=True,
    volumes={"/cache/audio": AUDIO_CACHE_VOL},
)
def render_foley_batch(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Generate frame-locked 44.1kHz diegetic Foley WAVs for a batch of silent cinema clips using MIT MMAudio."""
    import os
    import soundfile as sf
    import torch

    AUDIO_CACHE_VOL.reload()
    before_n = sum(1 for _ in Path("/cache/audio").rglob("*") if _.is_file()) if Path("/cache/audio").exists() else 0
    weights_root = Path("/cache/audio/mmaudio_work")
    weights_root.mkdir(parents=True, exist_ok=True)
    os.chdir(str(weights_root))

    from mmaudio.eval_utils import all_model_cfg, generate, load_video
    from mmaudio.model.flow_matching import FlowMatching
    from mmaudio.model.networks import get_my_mmaudio
    from mmaudio.model.utils.features_utils import FeaturesUtils

    t0 = time.perf_counter()
    model = all_model_cfg["large_44k_v2"]
    model.download_if_needed()
    seq_cfg = model.seq_cfg

    device, dtype = "cuda", torch.bfloat16
    net = get_my_mmaudio(model.model_name).to(device, dtype).eval()
    net.load_weights(torch.load(model.model_path, map_location=device, weights_only=True))
    fm = FlowMatching(min_sigma=0, inference_mode="euler", num_steps=25)
    feature_utils = FeaturesUtils(
        tod_vae_ckpt=model.vae_path,
        synchformer_ckpt=model.synchformer_ckpt,
        enable_conditions=True,
        mode=model.mode,
        bigvgan_vocoder_ckpt=model.bigvgan_16k_path,
        need_vae_encoder=False,
    ).to(device, dtype).eval()

    wavs_out: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory() as td, torch.inference_mode():
        tmp = Path(td)
        for it in items:
            key = str(it["key"])
            vp = tmp / f"{key}.mp4"
            vp.write_bytes(it["mp4_bytes"])
            dur = float(it.get("duration", 5.0))
            vinfo = load_video(vp, dur)
            seq_cfg.duration = vinfo.duration_sec
            net.update_seq_lengths(seq_cfg.latent_seq_len, seq_cfg.clip_seq_len, seq_cfg.sync_seq_len)
            rng = torch.Generator(device=device).manual_seed(int(it.get("seed", 42)))
            audios = generate(
                vinfo.clip_frames.unsqueeze(0),
                vinfo.sync_frames.unsqueeze(0),
                [str(it.get("prompt", ""))],
                negative_text=[str(it.get("negative_prompt", "music, singing, speech, talking, loud distortion"))],
                feature_utils=feature_utils,
                net=net,
                fm=fm,
                rng=rng,
                cfg_strength=float(it.get("cfg_strength", 4.5)),
            )
            audio_np = audios.float().cpu()[0].numpy().T
            out_wav = tmp / f"{key}.wav"
            sf.write(str(out_wav), audio_np, int(seq_cfg.sampling_rate), subtype="PCM_16")
            wavs_out[key] = out_wav.read_bytes()
            print(f"[mmaudio] {key}: {vinfo.duration_sec:.2f}s synced Foley generated")

    os.chdir("/tmp")
    after_n = sum(1 for _ in Path("/cache/audio").rglob("*") if _.is_file())
    if after_n != before_n:
        AUDIO_CACHE_VOL.commit()
    return {"wavs": wavs_out, "elapsed_s": round(time.perf_counter() - t0, 2)}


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

            cmd.extend(["-i", str(wp)])
            fc.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"aloop=loop=-1:size=480000,atrim=0:{aud_dur:.3f},asetpts=PTS-STARTPTS,"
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

        p1 = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(pre), "-af", "loudnorm=I=-14.0:TP=-1.2:LRA=7.0:print_format=json", "-f", "null", "-"],
            capture_output=True, text=True, check=True,
        )
        st = json.loads(p1.stderr[p1.stderr.rfind("{") : p1.stderr.rfind("}") + 1])
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(pre),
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
            "out_wav": str(out_wav),
            "lufs": float(j2["input_i"]),
            "true_peak_db": float(j2["input_tp"]),
            "lra": float(j2["input_lra"]),
            "j_l_cuts": j_l_cuts,
        }


def run_soundstage(
    spec_path: Path,
    out_dir: Path,
    *,
    allow_noncommercial_weights: bool = False,
) -> dict[str, Any]:
    """Run ACE-Step-1.5 score (MIT, commercial-clean) + optional MMAudio Foley (CC-BY-NC-4.0 opt-in) on Modal L40S,
    then mix locally to -14.0 LUFS."""
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    base = spec_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    foley_specs = spec.get("foley_clips") or []
    allow_nc = bool(allow_noncommercial_weights or spec.get("allow_noncommercial_weights"))
    if foley_specs and not allow_nc:
        raise PermissionError(
            "hkchengrex/MMAudio pretrained weights (large_44k_v2) are licensed CC-BY-NC-4.0 (non-commercial). "
            "For commercial output, use host narration/music, MIT ACE-Step-1.5, or local CC0 SFX. "
            "To run MMAudio for non-commercial prototyping only, pass allow_noncommercial_weights=True "
            "(or CLI --allow-noncommercial-weights)."
        )

    foley_items: list[dict[str, Any]] = []
    foley_meta: list[dict[str, Any]] = []
    for cl in foley_specs:
        mp4 = Path(cl["mp4"])
        if not mp4.is_absolute():
            mp4 = base / mp4
        dur = float(cl["duration"])
        foley_meta.append({
            "key": str(cl["key"]),
            "dur": dur,
            "lead_s": float(cl.get("lead_s", spec.get("default_j_cut_s", 0.0))),
            "tail_s": float(cl.get("tail_s", spec.get("default_l_cut_s", 0.0))),
            "gain": float(cl.get("gain", 1.0)),
        })
        foley_items.append({
            "key": str(cl["key"]),
            "mp4_bytes": mp4.read_bytes(),
            "duration": dur,
            "prompt": str(cl.get("prompt", "")),
            "negative_prompt": str(cl.get("negative_prompt", "music, singing, speech, loud distortion")),
            "seed": int(cl.get("seed", 42)),
        })

    score_cfg = spec.get("score")
    foley_res: dict[str, Any] = {"wavs": {}, "elapsed_s": 0.0}
    score_res: dict[str, Any] | None = None

    with modal.enable_output(), app.run():
        f_call = render_foley_batch.spawn(foley_items) if foley_items else None
        s_call = (
            render_score.spawn(
                str(score_cfg["prompt"]),
                duration=float(score_cfg.get("duration", 24.0)),
                lyrics=str(score_cfg.get("lyrics", "[Instrumental]")),
                seed=int(score_cfg.get("seed", 42)),
            )
            if score_cfg else None
        )
        if f_call is not None:
            foley_res = f_call.get()
        if s_call is not None:
            score_res = s_call.get()

    segs: list[dict[str, Any]] = []
    for meta in foley_meta:
        wp = out_dir / f"foley_{meta['key']}.wav"
        wp.write_bytes(foley_res["wavs"][meta["key"]])
        segs.append({"wav": wp, "dur": meta["dur"], "lead_s": meta["lead_s"], "tail_s": meta["tail_s"], "gain": meta["gain"]})

    score_wav: Path | None = None
    if score_res is not None:
        score_wav = out_dir / "score_acestep15.wav"
        score_wav.write_bytes(score_res["wav_bytes"])

    total_dur = float(spec.get("total_duration_s", sum(m["dur"] for m in foley_meta)))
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
        "foley_elapsed_s": foley_res["elapsed_s"],
        "score_elapsed_s": score_res["elapsed_s"] if score_res else 0.0,
        "mix": mix_stats,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate MIT ACE-Step-1.5 score + optional CC-BY-NC MMAudio Foley + -14 LUFS mix.")
    ap.add_argument("spec", type=Path, help="Path to soundstage.json")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs/audio"))
    ap.add_argument(
        "--allow-noncommercial-weights",
        action="store_true",
        help="Explicit opt-in required to invoke CC-BY-NC-4.0 MMAudio weights for non-commercial prototyping only.",
    )
    args = ap.parse_args()
    print(json.dumps(run_soundstage(args.spec, args.out_dir, allow_noncommercial_weights=args.allow_noncommercial_weights), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
