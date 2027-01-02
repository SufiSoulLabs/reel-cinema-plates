"""Against a stand-in for Colab: nothing is rented, and the ways it went wrong in real sessions are played back."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import colab_film as K

FAKE = '''import sys, pathlib
a, room = sys.argv[1:], pathlib.Path(__file__).parent
open(room / "calls", "a").write(" ".join(a) + "\\n")
say = lambda n, d="": (room / n).read_text() if (room / n).exists() else d
if a[0] == "sessions": print(say("running", "No active sessions"))
elif a[0] == "new": print(say("new", "Session READY."))
elif a[0] == "upload": print(say("upload", "Uploaded"))
elif a[0] == "exec": print(say("log"))
elif a[0] == "download":
    if a[3].endswith(".png"): pathlib.Path(a[4]).write_text("picture")
'''


@pytest.fixture
def fake(tmp_path, monkeypatch):
    (tmp_path / "colab.py").write_text(FAKE)
    monkeypatch.setenv("COLAB", f"{sys.executable} {tmp_path / 'colab.py'}")
    (tmp_path / "sessions.json").write_text(json.dumps({"film": {"url": "https://8080-abc.colab.dev/"}}))
    monkeypatch.setattr(K, "STATE", tmp_path / "sessions.json")
    return tmp_path


def test_never_rents_a_second_machine(fake, capsys):
    (fake / "running").write_text("[?] gpu-t4-xyz")
    assert K.rent("T4", 1) == 1
    assert "new" not in (fake / "calls").read_text()


def test_a_refused_address_is_named_at_once(fake, capsys):
    (fake / "upload").write_text("Tunnel connection failed: 403 Forbidden")
    (fake / "k.png").write_text("x")
    assert K.send([fake / "k.png"]) == [str(fake / "k.png")]
    assert "8080-abc.colab.dev" in capsys.readouterr().out
    assert (fake / "calls").read_text().count("upload") == 1


def test_fetch_brings_what_is_done_and_says_what_failed(fake, capsys):
    (fake / "log").write_text("=== DONE a_s1 60\n=== FAILED a_s2\n")
    assert K.fetch(fake / "out", ["a_s1", "a_s2"], every=0) == 1
    assert (fake / "out/a_s1.png").read_text() == "picture" and "FAILED a_s2" in capsys.readouterr().out


def test_a_redone_job_is_not_taken_for_finished():
    assert K.states("=== DONE a 60\n=== START a") == {"a": "START"}


def test_a_jammed_console_is_restarted_once(monkeypatch):
    calls = []
    monkeypatch.setattr(K, "colab", lambda *a, wait=60: calls.append(a[0]) or ("timed out" if len(calls) == 1 else "fine"))
    assert K.run("1") == "fine" and calls == ["exec", "restart-kernel", "exec"]


def test_download_links_are_deleted_even_when_not_sent(fake):
    (fake / "upload").write_text("403")
    (fake / "links.json").write_text("{}")
    assert K.official(fake / "links.json") == 1 and not (fake / "links.json").exists()


def test_the_worker_builds_both_kinds_of_job(tmp_path):
    from PIL import Image
    from scripts.colab_jobs import build
    for n in ("k.png", "a.png", "b.png"):
        Image.new("RGB", (90, 160)).save(tmp_path / n)
    (tmp_path / "c.mp4").write_bytes(b"x")
    still = build(dict(name="p", prompt="A man runs.", refs=["k.png"], seed=3, size="720x1280", over={"num_inference_steps": 4}), tmp_path)
    film = build(dict(kind="video", name="v", prompt="A man runs.", clay="c.mp4", hero="a.png", end="b.png", frames=49, w=576, h=1024), tmp_path)
    assert still["num_inference_steps"] == 4 and str(tmp_path / "k.png") in json.dumps(still)
    assert str(tmp_path / "c.mp4") in json.dumps(film) and film["video_length"] == 49


def test_sounds_wait_for_every_film_job(tmp_path):
    from scripts import colab_sound as M
    (tmp_path / "1.json").write_text('[{"name": "a"}, {"name": "b"}]')
    assert M.waiting(tmp_path) == {"a", "b"}
    (tmp_path / "log.txt").write_text("=== DONE a 60\n=== START b\n")
    assert M.waiting(tmp_path) == {"b"}
    (tmp_path / "log.txt").write_text("=== DONE a 60\n=== FAILED b\n")
    assert not M.waiting(tmp_path)
    (tmp_path / "2.json").write_text('[{"name": "b"}]')                # queued again after it failed
    assert M.waiting(tmp_path) == {"b"}


def test_sound_names_only_what_is_made_new(fake, capsys):
    (fake / "log").write_text("SOUNDING")
    (fake / "s.json").write_text('{"sounds": {"hit": {"prompt": "x"}, "far": {"from": "hit", "speed": 0.5}}}')
    assert K.sound(fake / "s.json") == 0
    assert "snd_hit" in (o := capsys.readouterr().out) and "far" not in o


def test_a_job_whose_picture_is_not_there_is_not_queued(fake):
    (fake / "log").write_text("GONE ['/content/fj/end.png']")
    assert K.missing([{"clay": "c.mp4", "hero": "a.png", "end": "end.png"}]) == ["/content/fj/end.png"]
    (fake / "log").write_text("GONE []")
    assert K.missing([{"clay": "c.mp4", "hero": "a.png", "end": "end.png"}]) == []
