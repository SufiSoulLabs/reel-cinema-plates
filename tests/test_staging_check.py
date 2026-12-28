import pytest

from scripts.staging_check import cause_first, face_reads, orbit_reads


def test_a_still_hero_lets_the_orbit_read():
    assert orbit_reads([i * 1.5 for i in range(100)], [0.0] * 100) == []


def test_a_hero_spinning_with_the_camera_is_named():
    told = orbit_reads([i * 1.0 for i in range(100)], [0.0] * 50 + [i * 3.0 for i in range(50)])
    assert len(told) == 1 and "hero spins" in told[0]


def test_a_hero_may_turn_while_the_camera_waits():
    assert orbit_reads([0.0] * 50, [i * 5.0 for i in range(50)]) == []


def test_angles_must_match():
    with pytest.raises(ValueError):
        orbit_reads([0, 1], [0])


def test_the_threat_must_come_first():
    assert cause_first([0] * 60 + [40] * 40, 14, height=1000)
    assert cause_first([0] * 10 + [40] * 90, 26, height=1000) == []
    assert cause_first([5] * 100, 26, height=1000)      # there, but only specks


def test_a_dodge_must_begin_before_it_arrives():
    seen = [40] * 100
    assert "starts to answer at frame 26" in cause_first(seen, 26, height=1000, arrives=14)[0]
    assert cause_first(seen, 26, height=1000, arrives=34) == []


def test_a_tiny_face_is_named():
    assert "bring the camera closer" in face_reads([45] * 80 + [200] * 20)[0]
    assert face_reads([45] * 40 + [120] * 60) == []
    assert face_reads([45] * 80 + [120] * 20, [False] * 80 + [True] * 20) == []     # small only while turned away
    assert face_reads([10] * 5, [False] * 5) == ["the face is never seen"]
