"""Subject locks: anything that recurs keeps one fixed description, whatever it is."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.hero_director import CINEMATIC_FINISH, apply_subject_locks, check_subject_locks, find_set_words, lint_antislop_prompts, look_frame_brief
from scripts.look_frames import build_look_job

THINGS = {
    "dancer": "an adult dancer with a small topknot, a short saffron cape and wide teal trousers",
    "whale": "a paper-white whale with one torn fluke and a band of copper barnacles along its jaw",
    "clock": "a cracked green enamel clock with three bent brass hands and no numerals at all",
    "valley": "a terraced salt valley with pink pools, black stone walls and one leaning iron tower",
}


def _spec(sid, prompts, **extra):
    return {"subjects": {sid: {"description": THINGS[sid], **extra}}, "beats": [{"key": f"b{i}", "prompt": p, "subjects": [sid]} for i, p in enumerate(prompts)]}


@pytest.mark.parametrize("sid", THINGS)
def test_same_words_in_every_beat_exactly_once(sid):
    spec = _spec(sid, ["Rain falls on {%s}. Then {%s} turns." % (sid, sid), "Wind over water."])
    assert check_subject_locks(spec) == []
    out = apply_subject_locks(spec)
    for b in out["beats"]:
        assert b["prompt"].lower().count(THINGS[sid]) == 1 and "{" not in b["prompt"]
    assert "{" in spec["beats"][0]["prompt"]                       # the original is not changed
    assert apply_subject_locks(out)["beats"][0]["prompt"] == out["beats"][0]["prompt"]


def test_films_without_recurring_subjects_are_untouched():
    spec = {"beats": [{"key": "sea", "prompt": "Dawn over {literal} waves."}]}
    assert apply_subject_locks(spec) is spec and check_subject_locks(spec) == []


@pytest.mark.parametrize("subjects,beat,word", [
    ({"whale": {"description": "a whale"}}, {}, "8 words"),
    ({"bad id": {"description": THINGS["whale"]}}, {}, "letters"),
    ({"whale": {"description": THINGS["whale"]}}, {"subjects": ["wale"]}, "unknown"),
    ({"whale": {"description": THINGS["whale"]}}, {"prompt": "See {wale}."}, "unknown"),
    (["whale"], {}, "must map"),
    ({"whale": "a string"}, {}, "8 words"),
])
def test_mistakes_are_reported(subjects, beat, word):
    errs = check_subject_locks({"subjects": subjects, "beats": [{"key": "a", **beat}]})
    assert len(errs) == 1 and word in errs[0]


def test_look_frame_brief_orders_layout_then_sheets():
    spec = _spec("clock", ["{clock} floats."], sheet="clock.png")
    b = look_frame_brief(spec, "b0", "clay.png")
    assert b["refs"] == ["clay.png", "clock.png"] and "Image 2 shows the clock" in b["prompt"] and THINGS["clock"] in b["prompt"]
    assert look_frame_brief(_spec("clock", ["{clock} floats."]), "b0", "clay.png")["refs"] == ["clay.png"]
    with pytest.raises(ValueError):
        look_frame_brief(spec, "nope", "clay.png")


@pytest.mark.parametrize("text", ["Black flags edge the steel.", "A softbox glows.", "The watch hangs weightless.", "Large window light from the left."])
def test_crew_words_are_warned_about(text):
    assert find_set_words(text)
    assert any("crew term" in w for w in lint_antislop_prompts({"beats": [{"key": "a", "prompt": text}]}))


@pytest.mark.parametrize("text", ["Red flags snap in the wind.", "Light falls through a window.", "Lanterns hang over the street.", "It floats, lit softly from the left."])
def test_ordinary_scenes_are_not(text):
    assert find_set_words(text) == []


def test_cinematic_finish_is_the_default_and_can_be_replaced():
    spec = _spec("valley", ["{valley} at dawn."])
    assert look_frame_brief(spec, "b0", "c.png")["prompt"].endswith(CINEMATIC_FINISH)
    assert look_frame_brief({**spec, "finish": "Flat ink print."}, "b0", "c.png")["prompt"].endswith("Flat ink print.")
    spec["beats"][0]["finish"] = ""
    assert "big-screen" not in look_frame_brief(spec, "b0", "c.png")["prompt"]
    assert find_set_words(CINEMATIC_FINISH) == []


def test_look_job_keeps_the_layout_first_and_refuses_missing_images(tmp_path):
    for n in ("clay.png", "clock.png"):
        (tmp_path / n).write_bytes(b"x")
    brief = look_frame_brief(_spec("clock", ["{clock} floats."], sheet="clock.png"), "b0", "clay.png")
    job = build_look_job(brief, tmp_path)
    assert [Path(r).name for r in job["image_refs"]] == ["clay.png", "clock.png"] and job["prompt"] == brief["prompt"]
    with pytest.raises(FileNotFoundError):
        build_look_job({**brief, "refs": ["gone.png"]}, tmp_path)
    cast = build_look_job({k: v for k, v in brief.items() if k != "refs"}, tmp_path)       # a new face, from words alone
    assert "image_refs" not in cast and cast["prompt"] == brief["prompt"]
    with pytest.raises(ValueError, match="stops reading"):
        build_look_job({**brief, "prompt": "word " * 500}, tmp_path)
    assert "qwen" in build_look_job({**brief, "prompt": "word " * 500, "painter": "qwen"}, tmp_path)["model_type"]


@pytest.mark.parametrize("text", ["A rope of water circles her.", "Bullets thinner than a pencil."])
def test_comparisons_are_flagged_because_they_get_painted(text):
    assert find_set_words(text)


def test_plain_size_and_material_words_are_not_flagged():
    assert find_set_words("Clear water flows round her. Small copper bullets, a larger crowd than before, a stone wall.") == []


def test_prompts_say_what_is_there_not_what_is_unwanted():
    """'Without stains' painted stains and 'no casing' painted casings, so every stored brief is written in positive words."""
    import json

    from scripts.hero_director import find_negations, lint_antislop_prompts

    assert find_negations("A cape without stains, no casing.") == ["without stains", "no casing"]
    assert find_negations("One even colour. Another northern note.") == []
    assert find_negations("Take her face from image 2 and nothing else.") == [] and find_negations("There is nothing red.")
    warn = lint_antislop_prompts({"beats": [{"key": "a", "engine": "ltx25_layout", "prompt": "Rain on water without wind. The sound is rain."}]})
    assert any("unwanted" in w for w in warn)
    root = Path(__file__).resolve().parent.parent
    for f in sorted((root / "examples").glob("*/*briefs.json")):
        for b in json.loads(f.read_text(encoding="utf-8")):
            assert not find_negations(b["prompt"]), (f.parent.name, b["name"], find_negations(b["prompt"]))
