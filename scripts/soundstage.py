#!/usr/bin/env python3
"""Host-Agnostic Cinema Soundstage (v7.0 — 100% Commercial-Clean MIT + Apache-2.0 on Colab T4/L4/A100 OR Modal L40S + Local $0.00 EBU R128 Mixer):
  1. Custom 48kHz Studio Film Score via `ACE-Music/ACE-Step-1.5` (MIT weights & code, <4 GB VRAM — runs on Colab T4 or Modal L40S!)
  2. Custom 48kHz Diegetic Foley & Ambience via `OpenMOSS-Team/MOSS-SoundEffect-v2.0` (Apache-2.0 1.3B DiT, ~7 GB VRAM — runs on Colab T4 or Modal L40S!)
  3. Local $0.00 EBU R128 Cinema Mix (`-14.0 LUFS`, `-1.2 dBTP`) blending sequential J/L-cut beds,
     timestamped stereo-panned `sfx_cues`, and film score cleanly.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

try:
    import modal  # type: ignore
except ImportError:
    modal = None  # Allows running soundstage.py directly on Google Colab T4/L4/A100 or local GPU without Modal installed

APP_NAME = "reel-cinema-soundstage"

if modal is not None:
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

    # Isolated Modal container for Apache-2.0 OpenMOSS-Team/MOSS-SoundEffect-v2.0 (48kHz broadcast Foley & ambience)
    moss_sfx_image = (
        modal.Image.debian_slim(python_version="3.12")
        .apt_install("git", "ffmpeg", "libsndfile1")
        .run_commands(
            "git clone https://github.com/OpenMOSS/MOSS-TTS.git /opt/moss-tts "
            "&& git -C /opt/moss-tts checkout 6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0"
        )
        .pip_install(
            "torch==2.9.0",
            "torchaudio==2.9.0",
            extra_index_url="https://download.pytorch.org/whl/cu128",
        )
        .pip_install(
            "numpy==1.26.4",
            "einops==0.8.2",
            "pillow==12.2.0",
            "tqdm==4.67.3",
            "safetensors==0.7.0",
            "transformers==4.57.1",
            "diffusers==0.37.1",
            "ftfy==6.3.1",
            "regex>=2024.11.6",
            "soundfile==0.13.1",
            "descript-audiotools==0.7.2",
            "hf_transfer==0.1.9",
            "huggingface_hub>=0.28.0",
        )
        .pip_install("protobuf>=4.25.0,<6.0")
        .env(
            {
                "PYTHONPATH": "/opt/moss-tts",
                "HF_HOME": "/opt/audio-cache/moss_sfx_v2_hf",
                "HF_HUB_ENABLE_HF_TRANSFER": "1",
                "TORCHDYNAMO_DISABLE": "1",
                "PYTHONUNBUFFERED": "1",
            }
        )
    )
else:
    ACESTEP_CACHE_VOL = None
    app = None
    acestep_image = None
    moss_sfx_image = None


def _render_score_impl(
    prompt: str,
    *,
    duration: float = 24.0,
    lyrics: str = "[Instrumental]",
    seed: int = 42,
    project_root: str | None = None,
    checkpoints_dir: str | None = None,
    lm_backend: str = "pt",
    use_modal_volume: bool = False,
) -> dict[str, Any]:
    """Host-agnostic MIT ACE-Step 1.5 48kHz stereo cinema film score generator (<4 GB VRAM, fits Colab T4)."""
    os.environ["MPLBACKEND"] = "Agg"
    import torch

    t0 = time.perf_counter()
    if use_modal_volume and ACESTEP_CACHE_VOL is not None:
        ACESTEP_CACHE_VOL.reload()

    proj = project_root or os.environ.get("ACESTEP_PROJECT_ROOT") or "/opt/ace-step"
    ckpts = checkpoints_dir or str(Path(proj) / "checkpoints")
    Path(ckpts).mkdir(parents=True, exist_ok=True)
    before_n = sum(1 for _ in Path(ckpts).rglob("*") if _.is_file()) if Path(ckpts).exists() else 0

    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler
    from acestep.model_downloader import ensure_lm_model, ensure_main_model

    ensure_main_model(checkpoints_dir=ckpts)
    dit = AceStepHandler()
    st, ok = dit.initialize_service(project_root=proj, config_path="acestep-v15-turbo", device="cuda")
    if not ok:
        raise RuntimeError(f"ACE-Step DiT init failed: {st}")

    llm = LLMHandler()
    use_thinking = True
    try:
        lm_name = "acestep-5Hz-lm-1.7B"
        ensure_lm_model(model_name=lm_name, checkpoints_dir=ckpts)
        lst, lok = llm.initialize(checkpoint_dir=ckpts, lm_model_path=lm_name, backend=lm_backend, device="cuda")
        if not lok:
            print(f"[acestep] LM backend={lm_backend} unavailable ({lst}); running lean DiT mode", flush=True)
            use_thinking = False
    except Exception as exc:
        print(f"[acestep] LM init skipped ({exc}); running lean DiT mode", flush=True)
        use_thinking = False
    if not use_thinking:
        # Release any partially-moved LM tensors before lean DiT preflight checks free VRAM on 16 GB T4s.
        if hasattr(llm, "llm"):
            llm.llm = None
        del llm
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        llm = LLMHandler()

    save_root = "/dev/shm" if Path("/dev/shm").is_dir() else tempfile.gettempdir()
    params = GenerationParams(caption=prompt, lyrics=lyrics, duration=float(duration), thinking=use_thinking)
    cfg = GenerationConfig(audio_format="wav", batch_size=1, seeds=[int(seed)], use_random_seed=False)
    with tempfile.TemporaryDirectory(dir=save_root) as ace_tmp:
        res = generate_music(dit, llm, params, cfg, save_dir=ace_tmp)
        if not res.success:
            raise RuntimeError(f"ACE-Step generation failed: {res.error}")
        wav_bytes = Path(res.audios[0]["path"]).read_bytes()

    del dit, llm
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    if use_modal_volume and ACESTEP_CACHE_VOL is not None:
        after_n = sum(1 for _ in Path(ckpts).rglob("*") if _.is_file()) if Path(ckpts).exists() else 0
        if after_n != before_n:
            ACESTEP_CACHE_VOL.commit()
    return {"wav_bytes": wav_bytes, "elapsed_s": round(time.perf_counter() - t0, 2)}


def _render_sfx_batch_impl(
    cues: list[dict[str, Any]],
    *,
    hf_home: str | None = None,
    moss_repo_dir: str | None = None,
    use_modal_volume: bool = False,
) -> dict[str, Any]:
    """Host-agnostic Apache-2.0 MOSS-SoundEffect-v2.0 48kHz Foley generator (~7-14 GB VRAM, fits Colab T4/L4/A100)."""
    os.environ["MPLBACKEND"] = "Agg"
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    import io

    import soundfile as sf
    import torch

    t0 = time.perf_counter()
    if use_modal_volume and ACESTEP_CACHE_VOL is not None:
        ACESTEP_CACHE_VOL.reload()
    hf_root = Path(hf_home or os.environ.get("HF_HOME") or (Path.home() / ".cache" / "moss_sfx_v2_hf"))
    hf_root.mkdir(parents=True, exist_ok=True)
    os.environ["HF_HOME"] = str(hf_root)
    os.environ["TORCHDYNAMO_DISABLE"] = "1"
    repo_dir = moss_repo_dir or os.environ.get("MOSS_TTS_ROOT") or "/opt/moss-tts"
    if Path(repo_dir).is_dir() and repo_dir not in sys.path:
        sys.path.insert(0, repo_dir)

    before_n = sum(1 for _ in hf_root.rglob("*") if _.is_file()) if hf_root.exists() else 0

    from moss_soundeffect_v2 import MossSoundEffectPipeline

    # T4 (SM 7.5) lacks native bf16 tensor cores -> automatically use fp16 on T4, bf16 on L4/A100/L40S
    vram_gb = (
        torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        if torch.cuda.is_available() else 0.0
    )
    dtype = torch.bfloat16 if (torch.cuda.is_available() and torch.cuda.is_bf16_supported()) else torch.float16
    pipe = MossSoundEffectPipeline.from_pretrained(
        "OpenMOSS-Team/MOSS-SoundEffect-v2.0",
        torch_dtype=dtype,
        device="cuda",
    )

    # Permanent 16 GB GPU (Colab T4) OOM guard: MOSS-SFX holds text_encoder + DiT + DAC VAE (~13.4 GB)
    # simultaneously, leaving <200 MiB for DAC VAE conv1d decode. Temporarily offload heavy siblings to CPU
    # right before vae.decode() and restore them right after so 16 GB T4 always decodes cleanly.
    eng = getattr(pipe, "engine", None)
    vae = getattr(eng, "vae", None)
    if vram_gb > 0.0 and vram_gb < 20.0 and eng is not None and vae is not None and hasattr(vae, "decode"):
        _orig_decode = vae.decode

        def _low_vram_decode(*args, **kwargs):
            offloaded: list[Any] = []
            for attr in ("dit", "transformer", "text_encoder"):     # one at a time, only until decoding fits: parking all of it
                if torch.cuda.mem_get_info()[0] > 4 * 1024 ** 3:    # overfilled Colab's 12 GB of ordinary memory at the second sound
                    break
                mod = getattr(eng, attr, None)
                if mod is not None and hasattr(mod, "to"):
                    mod.to("cpu")
                    offloaded.append(mod)
                    gc.collect()
                    torch.cuda.empty_cache()
            try:
                return _orig_decode(*args, **kwargs)
            finally:
                torch.cuda.empty_cache()
                for mod in offloaded:
                    mod.to("cuda")

        vae.decode = _low_vram_decode
        print(f"[moss-sfx] Low-VRAM guard active ({vram_gb:.1f} GB GPU): offloading what does not fit during DAC VAE decode", flush=True)

    wavs_out: dict[str, bytes] = {}
    for cue in cues:
        key = str(cue["key"])
        prompt = str(cue["prompt"]).strip()
        seconds = float(max(0.5, min(30.0, float(cue.get("duration", 8.0)))))
        steps = int(cue.get("steps", 32 if (0.0 < vram_gb < 20.0) else 60))
        cfg_scale = float(cue.get("cfg_scale", 4.0))
        sigma_shift = float(cue.get("sigma_shift", 5.0))
        seed = int(cue.get("seed", 42))

        audio = pipe(
            prompt=prompt,
            seconds=seconds,
            num_inference_steps=steps,
            cfg_scale=cfg_scale,
            sigma_shift=sigma_shift,
            seed=seed,
        )
        wav_t = audio[0].detach().float().cpu().numpy()
        if wav_t.ndim == 2:
            # (C, T) -> (T, C) for soundfile
            wav_t = wav_t.T
        buf = io.BytesIO()
        sf.write(buf, wav_t, int(getattr(pipe, "sample_rate", 48000)), format="WAV", subtype="PCM_16")
        wavs_out[key] = buf.getvalue()
        del audio
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    del pipe
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    if use_modal_volume and ACESTEP_CACHE_VOL is not None:
        after_n = sum(1 for _ in hf_root.rglob("*") if _.is_file()) if hf_root.exists() else 0
        if after_n != before_n:
            ACESTEP_CACHE_VOL.commit()
    return {"wavs": wavs_out, "elapsed_s": round(time.perf_counter() - t0, 2)}


if app is not None:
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
        return _render_score_impl(
            prompt, duration=duration, lyrics=lyrics, seed=seed,
            project_root="/opt/ace-step", checkpoints_dir="/opt/ace-step/checkpoints",
            lm_backend="vllm", use_modal_volume=True,
        )

    @app.function(
        image=moss_sfx_image,
        gpu="L40S",
        timeout=600,
        retries=0,
        scaledown_window=2,
        volumes={"/opt/audio-cache": ACESTEP_CACHE_VOL},
    )
    def render_sfx_batch(cues: list[dict[str, Any]]) -> dict[str, Any]:
        """Generate 1..N custom 48kHz diegetic Foley/ambience WAVs in ONE Modal L40S load via Apache-2.0 MOSS-SoundEffect-v2.0."""
        return _render_sfx_batch_impl(
            cues, hf_home="/opt/audio-cache/moss_sfx_v2_hf", moss_repo_dir="/opt/moss-tts", use_modal_volume=True
        )
else:
    render_score = _render_score_impl
    render_sfx_batch = _render_sfx_batch_impl


def loudnorm_two_pass(pre_wav: Path, out_wav: Path) -> dict[str, float | None]:
    """Bring the mix to -14 LUFS with one fixed gain and a peak limiter; pure silence is copied as it is.

    ffmpeg's loudnorm rides the level whenever the quiet and loud parts lie far apart, which fills the hush before an impact. One gain keeps it."""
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
            "-af", f"volume={-14.0 - in_i:.2f}dB,aresample=192000,alimiter=limit={10 ** (-1.4 / 20):.4f}:attack=2:release=60:level=false,aresample=48000",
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
    sfx_cues: list[dict[str, Any]] | None = None,
    foley_gain: float = 0.88,
    score_gain: float = 0.42,
    crossfade_s: float = 0.16,
    default_j_cut_s: float = 0.0,
    default_l_cut_s: float = 0.0,
) -> dict[str, Any]:
    """Assemble shot-aligned diegetic Foley (J/L-cut overlaps) + timestamped `sfx_cues` + film score,
    then one fixed gain and a peak limiter to -14.0 LUFS / -1.2 dBTP ($0.00 local CPU).

    - `foley_segments`: sequential bed segments `(wav_path, dur_s)` or `{"wav", "dur", "lead_s", "tail_s", "gain"}`.
    - `sfx_cues`: timestamped cues `{"wav": Path, "start_s": float, "dur": float, "gain": float, "pan": -1..1, "lowpass_hz": float|None}`.
    """
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pre = tmp / "pre_mix.wav"
        cmd = ["ffmpeg", "-y", "-v", "error"]
        fc: list[str] = []
        foley_labels: list[str] = []
        in_idx = 0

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
                f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{aud_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={fade_in:.3f},"
                f"afade=t=out:st={max(0.0, aud_dur - fade_out):.3f}:d={fade_out:.3f},"
                f"volume={seg_gain:.3f},adelay={delay_ms}|{delay_ms},apad=whole_dur={total_duration_s:.3f},"
                f"atrim=0:{total_duration_s:.3f}[f{in_idx}]"
            )
            foley_labels.append(f"[f{in_idx}]")
            in_idx += 1

        cues_mixed = 0
        for cue in (sfx_cues or []):
            wp = Path(cue["wav"])
            if not wp.is_file():
                raise FileNotFoundError(f"Missing sfx_cues WAV: {wp}")
            start_s = max(0.0, float(cue.get("start_s", 0.0)))
            if start_s >= total_duration_s:
                continue
            rem_s = max(0.08, total_duration_s - start_s)
            cue_dur = min(rem_s, float(cue.get("dur", cue.get("duration", rem_s))))
            cue_gain = float(cue.get("gain", 0.90))
            pan = max(-1.0, min(1.0, float(cue.get("pan", 0.0))))
            if abs(pan) >= 1e-3:
                l_g = round(min(1.0, 1.0 - pan), 3)
                r_g = round(min(1.0, 1.0 + pan), 3)
                pan_chain = f",pan=stereo|c0={l_g}*c0|c1={r_g}*c1"
            else:
                pan_chain = ""
            fade_in = min(cue_dur * 0.35, max(0.002, float(cue.get("fade_in_s", 0.002))))
            fade_out = min(cue_dur * 0.35, max(0.02, float(cue.get("fade_out_s", 0.14))))
            delay_ms = int(round(start_s * 1000.0))
            lp_hz = cue.get("lowpass_hz")
            lp_chain = f",lowpass=f={float(lp_hz):.1f}" if lp_hz is not None and float(lp_hz) > 40.0 else ""

            cmd.extend(["-i", str(wp)])
            fc.append(
                f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{cue_dur:.3f},asetpts=PTS-STARTPTS"
                f"{lp_chain}{pan_chain},"
                f"afade=t=in:st=0:d={fade_in:.3f},"
                f"afade=t=out:st={max(0.0, cue_dur - fade_out):.3f}:d={fade_out:.3f},"
                f"volume={cue_gain:.3f},adelay={delay_ms}|{delay_ms},apad=whole_dur={total_duration_s:.3f},"
                f"atrim=0:{total_duration_s:.3f}[f{in_idx}]"
            )
            foley_labels.append(f"[f{in_idx}]")
            in_idx += 1
            cues_mixed += 1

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
            sc_idx = in_idx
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
        # Duration guard: ensure output WAV is never shorter than total_duration_s (prevents FFmpeg -shortest video clipping)
        dur_out = float(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_wav)],
                text=True,
            ).strip()
            or 0.0
        )
        if dur_out + 0.02 < float(total_duration_s):
            padded = tmp / "padded_master.wav"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error", "-i", str(out_wav),
                    "-af", f"apad=whole_dur={float(total_duration_s):.3f},atrim=0:{float(total_duration_s):.3f}",
                    "-ar", "48000", "-ac", "2", str(padded),
                ],
                check=True,
            )
            out_wav.write_bytes(padded.read_bytes())
            dur_out = float(total_duration_s)
        return {
            "out_wav": str(out_wav),
            "duration_s": round(dur_out, 3),
            "lufs": stats["lufs"],
            "true_peak_db": stats["true_peak_db"],
            "lra": stats["lra"],
            "j_l_cuts": j_l_cuts,
            "sfx_cues": cues_mixed,
        }


EXHIBIT_B_BANNED_AUDIO_KEYWORDS = (
    "room tone",
    "room-tone",
    "hiss bed",
    "whoosh",
    "laser",
)


def check_exhibit_b_audio_safety(spec: dict[str, Any]) -> list[str]:
    """Check soundstage spec prompts against SufiSoulLabs/exhibit-b/docs/brand.md audio bans."""
    warnings: list[str] = []
    for i, cue in enumerate(spec.get("sfx_cues") or []):
        p = str(cue.get("prompt") or "").lower()
        for kw in EXHIBIT_B_BANNED_AUDIO_KEYWORDS:
            if kw in p:
                warnings.append(f"sfx_cues[{i}] contains exhibit-b banned audio cue {kw!r}: {cue.get('prompt')!r}")
    sc = spec.get("score") or {}
    sp = str(sc.get("prompt") or "").lower()
    for kw in EXHIBIT_B_BANNED_AUDIO_KEYWORDS:
        if kw in sp:
            warnings.append(f"score.prompt contains exhibit-b banned audio term {kw!r}")
    return warnings


def mux_video_audio(video_mp4: Path, audio_wav: Path, out_mp4: Path, *, audio_bitrate: str = "192k") -> dict[str, Any]:
    """Mux video + stereo WAV while padding audio to >= video duration so FFmpeg never clips video frames."""
    v_dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", str(video_mp4)],
            text=True,
        ).strip()
        or subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video_mp4)],
            text=True,
        ).strip()
    )
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    target_a = v_dur + 0.05
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(video_mp4),
            "-i", str(audio_wav),
            "-filter_complex", f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={target_a:.3f},atrim=0:{v_dur:.3f}[aout]",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", audio_bitrate, "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    return {"out_mp4": str(out_mp4), "video_duration_s": round(v_dur, 3)}


def _dispatch_score_modal(prompt: str, *, duration: float, lyrics: str, seed: int) -> dict[str, Any]:
    """Use deployed `reel-cinema-soundstage` Modal function when available, falling back to ephemeral app.run()."""
    if modal is None or app is None:
        return _render_score_impl(prompt, duration=duration, lyrics=lyrics, seed=seed)
    try:
        fn = modal.Function.from_name(APP_NAME, "render_score")
        fn.hydrate()
    except Exception:
        with modal.enable_output(), app.run():
            return render_score.remote(prompt, duration=duration, lyrics=lyrics, seed=seed)
    return fn.remote(prompt, duration=duration, lyrics=lyrics, seed=seed)  # Outside the try: never pay twice for a failure


def _dispatch_sfx_modal(cues: list[dict[str, Any]]) -> dict[str, Any]:
    """Use deployed `reel-cinema-soundstage::render_sfx_batch` when available, falling back to ephemeral app.run()."""
    if modal is None or app is None:
        return _render_sfx_batch_impl(cues)
    try:
        fn = modal.Function.from_name(APP_NAME, "render_sfx_batch")
        fn.hydrate()
    except Exception:
        with modal.enable_output(), app.run():
            return render_sfx_batch.remote(cues)
    return fn.remote(cues)


def run_soundstage(spec_path: Path, out_dir: Path, *, backend: str = "modal", stage: str = "all") -> dict[str, Any]:
    """Generate MIT ACE-Step-1.5 film score + Apache-2.0 MOSS-SoundEffect-v2.0 Foley (SHA-256 cached) and mix to -14 LUFS.

    `stage`: `'all'` (default), `'score'` (ACE-Step only), `'sfx'` (MOSS-SFX only), or `'mix'` (FFmpeg mix only).
    Running `'score'` and `'sfx'` in separate venvs lets Colab/local GPU mirror Modal's two isolated images cleanly.
    """
    import hashlib

    stage_norm = str(stage or "all").strip().lower()
    if stage_norm not in ("all", "score", "sfx", "mix"):
        raise ValueError(f"Unsupported soundstage stage {stage!r}; expected one of: all, score, sfx, mix")

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    base = spec_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    mf_p = out_dir / "soundstage_manifest.json"
    cache = json.loads(mf_p.read_text(encoding="utf-8")) if mf_p.is_file() else {}

    if spec.get("foley_clips"):
        raise ValueError(
            "MMAudio (CC-BY-NC-4.0 non-commercial weights) was removed in v4.0 to keep this repo 100% commercial-clean. "
            "Use 'sfx_cues' (Apache-2.0 MOSS-SoundEffect-v2.0 prompts or local CC0 WAVs) and/or 'sfx_segments' + 'score'."
        )

    segs: list[dict[str, Any]] = []
    for cl in spec.get("sfx_segments") or []:
        wp = Path(cl["wav"])
        if not wp.is_absolute():
            wp = base / wp
        if not wp.is_file():
            raise FileNotFoundError(f"Missing sfx_segments WAV: {wp}")
        segs.append({
            "wav": wp,
            "dur": float(cl["dur"]),
            "lead_s": float(cl.get("lead_s", spec.get("default_j_cut_s", 0.0))),
            "tail_s": float(cl.get("tail_s", spec.get("default_l_cut_s", 0.0))),
            "gain": float(cl.get("gain", 1.0)),
        })

    # Resolve timestamped sfx_cues (either local CC0 WAV or Apache-2.0 MOSS-SoundEffect-v2.0 prompt, SHA-256 cached!)
    resolved_cues: list[dict[str, Any]] = []
    pending_moss: list[dict[str, Any]] = []
    moss_hashes: dict[str, str] = {}
    sfx_cached_n = 0
    sfx_elapsed_s = 0.0

    for ci, cue in enumerate(spec.get("sfx_cues") or []):
        ckey = str(cue.get("key") or f"cue_{ci + 1:02d}")
        cue_entry = dict(cue)
        if cue.get("wav"):
            wp = Path(cue["wav"])
            if not wp.is_absolute():
                wp = base / wp
            if not wp.is_file():
                raise FileNotFoundError(f"Missing sfx_cues WAV: {wp}")
            cue_entry["wav"] = wp
            resolved_cues.append(cue_entry)
        elif cue.get("prompt"):
            payload = {
                "prompt": str(cue["prompt"]).strip(),
                "duration": float(cue.get("duration", cue.get("dur", 8.0))),
                "steps": int(cue.get("steps", 60)),
                "cfg_scale": float(cue.get("cfg_scale", 4.0)),
                "sigma_shift": float(cue.get("sigma_shift", 5.0)),
                "seed": int(cue.get("seed", 42 + ci)),
                "model": "OpenMOSS-Team/MOSS-SoundEffect-v2.0",
            }
            chash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
            wav_p = out_dir / f"sfx_{ckey}.wav"
            cue_entry["wav"] = wav_p
            resolved_cues.append(cue_entry)
            if cache.get(f"sfx:{ckey}") == chash and wav_p.is_file():
                sfx_cached_n += 1
            else:
                pending_moss.append({"key": ckey, **payload})
                moss_hashes[ckey] = chash
        else:
            raise ValueError(f"sfx_cues[{ci}] requires either 'wav' (local CC0) or 'prompt' (MOSS-SoundEffect-v2.0)")

    score_cfg = spec.get("score")
    score_wav: Path | None = None
    score_elapsed_s = 0.0
    score_cached = False
    sc_payload: dict[str, Any] | None = None
    sc_hash = ""
    need_score = False
    if score_cfg:
        sc_payload = {
            "prompt": str(score_cfg["prompt"]),
            "duration": float(score_cfg.get("duration", 24.0)),
            "lyrics": str(score_cfg.get("lyrics", "[Instrumental]")),
            "seed": int(score_cfg.get("seed", 42)),
        }
        sc_hash = hashlib.sha256(json.dumps(sc_payload, sort_keys=True).encode("utf-8")).hexdigest()
        score_wav = out_dir / "score_acestep15.wav"
        if cache.get("score") == sc_hash and score_wav.is_file():
            score_cached = True
        else:
            need_score = True

    if stage_norm == "score":
        pending_moss = []
    elif stage_norm == "sfx":
        need_score = False
    elif stage_norm == "mix":
        pending_moss = []
        need_score = False

    use_local = (str(backend).strip().lower() == "local") or (modal is None)
    sfx_res: dict[str, Any] | None = None
    score_res: dict[str, Any] | None = None
    if use_local:
        # Run sequentially on single local/Colab GPU so ACE-Step-1.5 (<4 GB) and MOSS-SFX (~7 GB) never collide in VRAM
        if need_score:
            assert sc_payload is not None
            score_res = _render_score_impl(
                sc_payload["prompt"],
                duration=sc_payload["duration"],
                lyrics=sc_payload["lyrics"],
                seed=sc_payload["seed"],
            )
        if pending_moss:
            sfx_res = _render_sfx_batch_impl(pending_moss)
    elif pending_moss and need_score:
        from concurrent.futures import ThreadPoolExecutor

        assert sc_payload is not None
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_sfx = pool.submit(_dispatch_sfx_modal, pending_moss)
            f_score = pool.submit(
                _dispatch_score_modal,
                sc_payload["prompt"],
                duration=sc_payload["duration"],
                lyrics=sc_payload["lyrics"],
                seed=sc_payload["seed"],
            )
            sfx_res = f_sfx.result()
            score_res = f_score.result()
    elif pending_moss:
        sfx_res = _dispatch_sfx_modal(pending_moss)
    elif need_score:
        assert sc_payload is not None
        score_res = _dispatch_score_modal(
            sc_payload["prompt"],
            duration=sc_payload["duration"],
            lyrics=sc_payload["lyrics"],
            seed=sc_payload["seed"],
        )

    cache_dirty = False
    if sfx_res is not None:
        sfx_elapsed_s = float(sfx_res.get("elapsed_s", 0.0))
        for ckey, wav_bytes in (sfx_res.get("wavs") or {}).items():
            (out_dir / f"sfx_{ckey}.wav").write_bytes(wav_bytes)
            cache[f"sfx:{ckey}"] = moss_hashes[ckey]
        cache_dirty = True
    if score_res is not None:
        assert score_wav is not None
        score_wav.write_bytes(score_res["wav_bytes"])
        score_elapsed_s = float(score_res.get("elapsed_s", 0.0))
        cache["score"] = sc_hash
        cache_dirty = True
    if cache_dirty:
        mf_p.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if stage_norm in ("score", "sfx"):
        return {
            "status": "OK",
            "stage": stage_norm,
            "backend": "local" if use_local else "modal",
            "score_cached": score_cached,
            "score_elapsed_s": score_elapsed_s,
            "sfx_generated": len(pending_moss),
            "sfx_cached": sfx_cached_n,
            "sfx_elapsed_s": sfx_elapsed_s,
            "mix": None,
        }

    cue_max_end = max((float(c.get("start_s", 0.0)) + float(c.get("dur", c.get("duration", 4.0))) for c in resolved_cues), default=0.0)
    total_dur = float(
        spec.get(
            "total_duration_s",
            sum(m["dur"] for m in segs) or cue_max_end or float((score_cfg or {}).get("duration", 10.0)),
        )
    )
    mix_stats = mix_cinema_soundtrack(
        segs,
        score_wav,
        out_dir / "master_cinema_audio.wav",
        total_duration_s=total_dur,
        sfx_cues=resolved_cues,
        foley_gain=float(spec.get("foley_gain", 0.88)),
        score_gain=float(spec.get("score_gain", 0.42)),
        default_j_cut_s=float(spec.get("default_j_cut_s", 0.0)),
        default_l_cut_s=float(spec.get("default_l_cut_s", 0.0)),
    )
    return {
        "status": "OK",
        "stage": stage_norm,
        "backend": "local" if use_local else "modal",
        "score_cached": score_cached,
        "score_elapsed_s": score_elapsed_s,
        "sfx_generated": len(pending_moss),
        "sfx_cached": sfx_cached_n,
        "sfx_elapsed_s": sfx_elapsed_s,
        "mix": mix_stats,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate commercial-clean MIT ACE-Step-1.5 score + Apache-2.0 MOSS-SoundEffect-v2.0 Foley + -14 LUFS cinema mix (v7.0).")
    ap.add_argument("spec", type=Path, help="Path to soundstage.json")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs/audio"))
    ap.add_argument("--local", action="store_true", help="Run ACE-Step-1.5 & MOSS-SoundEffect-v2.0 directly on local/Colab GPU without Modal")
    ap.add_argument("--stage", choices=("all", "score", "sfx", "mix"), default="all", help="Run full pipeline or an isolated stage (score/sfx/mix)")
    args = ap.parse_args()
    print(json.dumps(run_soundstage(args.spec, args.out_dir, backend="local" if args.local else "modal", stage=args.stage), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
