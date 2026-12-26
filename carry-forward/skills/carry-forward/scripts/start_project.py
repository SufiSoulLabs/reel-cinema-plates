"""Set up a new repository from what earlier projects already settled. Standard library only. Never overwrites a file.

    python start_project.py TARGET --name "My Project" --purpose "One sentence" [--film [--source PATH_OR_URL]]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FILM_REPO = "https://github.com/SufiSoulLabs/reel-cinema-plates"
FILM_PARTS = ("scripts", "tests", "references", "examples", "requirements.txt", "SKILL.md", ".github/workflows/tests.yml")

HANDBOOK = """# {name} handbook

> **New here? Read sections 1 to 3, then the last one.** Everything needed to carry on is in this repo. If you learned it in a chat, write it here.
> General lessons from earlier projects are in [`docs/lessons`](docs/lessons). They are settled: do not research or argue them again.

## 1. What this is for

{purpose}

- **Test of success:** (what makes the owner say yes?)

## 2. What the owner has said lands, and what does not

- **Lands:**
- **Does not:**

## 3. Rules

State each once, with its reason. Enforce it in a test where possible.

## 4. Tried and dropped

| What | Why it failed |
| :--- | :--- |

## 5. Where the work stands

Update at the end of every session: done, next, blocked, budget.
"""

WORKFLOW = """name: tests
on: [push, pull_request]
permissions:
  contents: read
jobs:
  tests:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install pytest
      - run: if [ -f requirements.txt ]; then pip install -r requirements.txt; fi
      - run: python -m pytest -q
"""

FIRST_TEST = '''"""The handbook is the project's memory, so it must exist and stay readable."""
from pathlib import Path


def test_handbook_says_what_this_is_for():
    text = (Path(__file__).resolve().parent.parent / "HANDBOOK.md").read_text(encoding="utf-8")
    assert "What this is for" in text and "Where the work stands" in text
'''


def _add(path: Path, text: str, log: list[str]) -> None:
    if path.exists():
        log.append(f"kept   {path.name} (already there)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    log.append(f"added  {path.name}")


def _copy(src: Path, dst: Path, log: list[str]) -> None:
    for f in sorted(p for p in ([src] if src.is_file() else src.rglob("*")) if p.is_file() and "__pycache__" not in p.parts):
        to = dst if src.is_file() else dst / f.relative_to(src)
        if to.exists():
            log.append(f"kept   {to.name} (already there)")
            continue
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, to)


def start(target: Path, name: str, purpose: str, *, film: bool = False, source: str = FILM_REPO) -> list[str]:
    """Write the starting files and return a line for each decision."""
    log: list[str] = []
    target.mkdir(parents=True, exist_ok=True)
    _add(target / "HANDBOOK.md", HANDBOOK.format(name=name, purpose=purpose), log)
    _add(target / "tests/test_handbook.py", FIRST_TEST, log)
    _copy(HERE / "references", target / "docs/lessons", log)
    _copy(HERE / "SKILL.md", target / "docs/lessons/working-with-the-owner.md", log)
    if film:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(source)
            if not root.is_dir():
                root = Path(tmp) / "src"
                subprocess.run(["git", "clone", "-q", "--depth", "1", source, str(root)], check=True)
            for part in FILM_PARTS:
                if (root / part).exists():
                    _copy(root / part, target / part, log)
            _copy(root / "HANDBOOK.md", target / "docs/lessons/film-handbook.md", log)
            log.append("added  the film tools, their tests and the full film handbook (docs/lessons/film-handbook.md)")
    _add(target / ".github/workflows/tests.yml", WORKFLOW, log)
    return log


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("target", type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--purpose", required=True)
    ap.add_argument("--film", action="store_true", help="also bring the working film tools")
    ap.add_argument("--source", default=FILM_REPO, help="folder or address of the film repo")
    a = ap.parse_args()
    print("\n".join(start(a.target, a.name, a.purpose, film=a.film, source=a.source)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
