"""The kit that starts the next project must work on its own and hold nothing private."""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "carry-forward/skills/carry-forward"
if not KIT.is_dir():
    pytest.skip("the kit lives in its source repo only", allow_module_level=True)
spec = importlib.util.spec_from_file_location("start_project", KIT / "scripts/start_project.py")
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)


def test_plain_project_starts_with_lessons_and_passing_tests(tmp_path):
    sp.start(tmp_path, "Tea Shop", "Sell good tea.")
    assert "Sell good tea." in (tmp_path / "HANDBOOK.md").read_text()
    assert {"film.md", "engineering.md", "sources.md", "working-with-the-owner.md"} <= {p.name for p in (tmp_path / "docs/lessons").iterdir()}
    assert not (tmp_path / "scripts").exists()
    subprocess.run([sys.executable, "-m", "pytest", "-q", str(tmp_path)], check=True, cwd=tmp_path)


def test_film_project_gets_working_tools(tmp_path):
    sp.start(tmp_path, "Next Film", "Awe.", film=True, source=str(ROOT))
    subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_shot_kit.py", "tests/test_subjects.py", "tests/test_handbook.py"], check=True, cwd=tmp_path)


def test_existing_files_are_never_overwritten(tmp_path):
    (tmp_path / "HANDBOOK.md").write_text("mine")
    log = sp.start(tmp_path, "X", "Y")
    assert (tmp_path / "HANDBOOK.md").read_text() == "mine" and any("kept" in x for x in log)


def test_kit_is_complete_and_holds_nothing_private():
    assert json.loads((ROOT / "carry-forward/.claude-plugin/plugin.json").read_text())["name"] == "carry-forward"
    for f in KIT.rglob("*"):
        if f.suffix not in (".md", ".py"):
            continue
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"[\w.+-]+@[\w-]+\.\w+|hf_\w{20}|/tmp/|/home/", text), f.name
        for link in re.findall(r"\]\((?!http)([^)#]+)\)", text) if f.suffix == ".md" else []:
            assert (f.parent / link).exists(), (f.name, link)
