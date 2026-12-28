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
cues = [{**c, "wav": wavs / f"{c['sound']}.wav"} for c in json.loads((Path(__file__).parent / "sound.json").read_text())["mix"]]
with tempfile.TemporaryDirectory() as d:
    print(mix_cinema_soundtrack([], None, Path(d) / "mix.wav", total_duration_s=length, sfx_cues=cues))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(film), "-i", str(Path(d) / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
