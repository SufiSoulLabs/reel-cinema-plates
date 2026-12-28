"""Lay the sounds of sound.json under the film:  python examples/monsoon/mix.py film.mp4 folder_of_wavs out.mp4"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.soundstage import mix_cinema_soundtrack

film, wavs, out = map(Path, sys.argv[1:4])
length = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", str(film)], text=True))
plan = json.loads((Path(__file__).parent / "sound.json").read_text())
with tempfile.TemporaryDirectory() as d:
    made = {k: wavs / f"{k}.wav" for k in plan["sounds"]}
    for k, v in plan["sounds"].items():
        if "from" in v:
            made[k] = Path(d) / f"{k}.wav"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wavs / f"{v['from']}.wav"), "-af", f"asetrate=48000*{v['speed']},aresample=48000", str(made[k])], check=True)
    cues = [{**c, "wav": made[c["sound"]]} for c in plan["mix"]]
    print(mix_cinema_soundtrack([], None, Path(d) / "mix.wav", total_duration_s=length, sfx_cues=cues))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(film), "-i", str(Path(d) / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
