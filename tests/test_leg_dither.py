import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_a_leg_that_changes_its_mind_is_found() -> None:
    """The real knee of Iron Kick's first leap, and the one that replaced it."""
    from scripts.body_check import _turns
    first = [55, 60, 52, 30, 12, 27, 59, 78, 79, 73, 70, 128, 157, 132, 126]
    mended = [55, 60, 52, 30, 12, 21, 40, 62, 83, 102, 117, 127, 131, 132, 126]
    assert len(_turns("knee_l", first, 24, 8, .25)) == 1 and "three times" in _turns("knee_l", first, 24, 8, .25)[0]
    assert _turns("knee_l", mended, 24, 8, .25) == []
    assert _turns("knee_l", [50.0] * 9, 24, 8, .25) == []
