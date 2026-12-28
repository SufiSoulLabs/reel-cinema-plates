"""A hit must start at full force, and the hush before it must stay a hush."""
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.soundstage import mix_cinema_soundtrack

R = 48000


def _write(p, x):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(R)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def _read(p):
    with wave.open(str(p)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels())[:, 0] / 32768


def _db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def test_the_hush_stays_quiet_and_the_hit_lands_at_once(tmp_path):
    rng = np.random.default_rng(1)
    level = np.repeat([.3, .003, .3], 4 * R)                      # rain, four seconds of hush, rain: 40 dB apart
    _write(tmp_path / "bed.wav", rng.normal(0, 1, 12 * R) * level)
    t = np.arange(R // 2) / R
    _write(tmp_path / "hit.wav", .9 * np.cos(2 * np.pi * 400 * t) * np.exp(-t * 30))
    got = mix_cinema_soundtrack([(tmp_path / "bed.wav", 12.0)], None, tmp_path / "out.wav", total_duration_s=12.0,
                                sfx_cues=[{"wav": tmp_path / "hit.wav", "start_s": 6.0, "dur": .5}])
    x = _read(tmp_path / "out.wav")
    assert _db(x[1 * R:3 * R]) - _db(x[int(4.5 * R):int(5.8 * R)]) > 34
    hit = np.abs(x[6 * R - 480:6 * R + 9600])
    assert hit[:480 + 480].max() > .7 * hit.max()                 # full force within 10 ms
    assert got["true_peak_db"] <= -1.0 and abs(got["lufs"] + 14) < 1.5
