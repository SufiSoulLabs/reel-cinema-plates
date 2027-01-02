"""Runs ON the rented GPU: makes the sound effects of one film with MOSS-SoundEffect (Apache 2.0), once every film job is finished. `colab_film.py sound` puts it there.

Input: /content/snd/sound.json, as in examples/monsoon/sound.json. Each sound lands in /content/fj/out/snd_<name>.wav and is announced in the worker's log,
so `colab_film.py fetch OUT snd_hit snd_hush` brings it home. It installs itself while the films are still running. Queue no film until the sounds are done: both need the whole card.
"""
import json
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

DROP, HERE, ENV = Path("/content/fj"), Path("/content/snd"), Path("/content/mossenv")
MOSS, COMMIT, MODEL = Path("/content/moss-tts"), "6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0", "OpenMOSS-Team/MOSS-SoundEffect-v2.0"
PACKAGES = ("numpy==1.26.4 einops==0.8.2 pillow==12.2.0 tqdm==4.67.3 safetensors==0.7.0 transformers==4.57.1 diffusers==0.37.1 ftfy==6.3.1 regex>=2024.11.6 "
            "soundfile==0.13.1 descript-audiotools==0.7.2 hf_transfer==0.1.9 huggingface_hub>=0.28.0").split()


def install() -> None:
    py = str(ENV / "bin/python")
    go = lambda *c, **e: subprocess.run(c, check=True, env={**os.environ, "HF_HOME": "/content/moss_hf", "HF_HUB_ENABLE_HF_TRANSFER": "1", **e})
    if not MOSS.is_dir():
        go("git", "clone", "-q", "https://github.com/OpenMOSS/MOSS-TTS.git", str(MOSS))
        go("git", "-C", str(MOSS), "checkout", "-q", COMMIT)
    go(sys.executable, "-m", "pip", "install", "-q", "uv")
    if not Path(py).exists():
        go("uv", "venv", "-q", "--python", "3.12", str(ENV))
    pip = ("uv", "pip", "install", "--python", py, "-q")
    go(*pip, "torch==2.9.0", "torchaudio==2.9.0", "--extra-index-url", "https://download.pytorch.org/whl/cu128")
    go(*pip, *PACKAGES)
    go(*pip, "protobuf>=4.25.0,<6.0")                        # in its own step, or an older package pulls it back
    go(py, "-c", f"from huggingface_hub import snapshot_download as s; s('{MODEL}')")


def waiting(drop: Path) -> set[str]:
    """Film jobs that were asked for and are not finished. Counted, because a job that failed is often queued again under the same name."""
    asked, over = Counter(), Counter()
    for f in drop.glob("*.json"):
        try:
            asked.update(t["name"] for t in json.loads(f.read_text()))
        except (ValueError, TypeError, KeyError):
            continue
    log = drop / "log.txt"
    for line in (log.read_text(errors="replace") if log.exists() else "").splitlines():
        w = line.split()
        if len(w) > 2 and w[0] == "===" and w[1] in ("DONE", "FAILED"):
            over[w[2]] += 1
    return {n for n in asked if over[n] < asked[n]}


def make() -> None:
    sys.path[:0] = ["/content/repo", str(MOSS)]
    import io

    import soundfile as sf

    import scripts.soundstage as S
    cues = [{"key": k, **v} for k, v in json.loads((HERE / "sound.json").read_text())["sounds"].items() if "prompt" in v and not (DROP / "out" / f"snd_{k}.wav").exists()]      # started again, it goes on where it stopped; delete a sound to remake it
    say = lambda *a: print("===", *a, file=open(DROP / "log.txt", "a"), flush=True)
    write, todo = sf.write, iter(cues)

    def save(buf, *a, **b):                                  # each sound is kept as soon as it exists
        write(buf, *a, **b)
        if isinstance(buf, io.BytesIO):
            name = "snd_" + next(todo)["key"]
            (DROP / "out" / f"{name}.wav").write_bytes(buf.getvalue())
            say("DONE", name)

    sf.write = save
    try:
        S._render_sfx_batch_impl(cues, hf_home="/content/moss_hf", moss_repo_dir=str(MOSS))
    finally:
        for c in todo:
            say("FAILED", "snd_" + c["key"])


if __name__ == "__main__":
    if "make" in sys.argv:
        make()
    else:
        install()
        while left := waiting(DROP):
            print("waiting for", *sorted(left), flush=True)
            time.sleep(20)
        subprocess.run([str(ENV / "bin/python"), "-u", __file__, "make"], check=True)
