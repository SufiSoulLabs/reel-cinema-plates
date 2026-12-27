"""WanGP must install into its own Python 3.11, and an interrupted install must be finished on the next run."""
import subprocess
from pathlib import Path

import pytest

import scripts.cinema_worker as C


@pytest.fixture
def calls(monkeypatch):
    seen: list[list[str]] = []
    state = {"fail_on": None}

    def fake_run(cmd, **_):
        cmd = [str(c) for c in cmd]
        if state["fail_on"] and any(state["fail_on"] in c for c in cmd):
            raise subprocess.CalledProcessError(1, cmd)
        seen.append(cmd)
        if cmd[:2] == ["git", "clone"]:
            (Path(cmd[-1]) / ".git").mkdir(parents=True)
        if cmd[:2] == ["git", "-C"] and "checkout" in cmd:
            (Path(cmd[2]) / "wgp.py").write_text("")
        if cmd[1:2] == ["venv"]:
            (Path(cmd[-1]) / "bin").mkdir(parents=True, exist_ok=True)
            (Path(cmd[-1]) / "bin" / "python").write_text("")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(C.shutil, "which", lambda _name: "/usr/bin/uv")
    return seen, state


def test_installs_into_own_python_311_and_is_reused(tmp_path, calls):
    seen, _ = calls
    py = C.ensure_wangp_env(tmp_path / "wangp")
    assert py == str(tmp_path / "wangp-py311" / "bin" / "python")
    assert any(c[1:2] == ["venv"] and "3.11" in c for c in seen)
    assert all(py in c for c in seen if c[1:3] == ["pip", "install"])
    n = len(seen)
    assert C.ensure_wangp_env(tmp_path / "wangp") == py
    assert len(seen) == n


def test_interrupted_install_is_finished_next_time(tmp_path, calls):
    seen, state = calls
    state["fail_on"] = "requirements.txt"
    with pytest.raises(subprocess.CalledProcessError):
        C.ensure_wangp_env(tmp_path / "wangp")
    state["fail_on"] = None
    seen.clear()
    C.ensure_wangp_env(tmp_path / "wangp")
    assert any("requirements.txt" in a for c in seen for a in c)
    assert not any(c[0] == "git" for c in seen)


def test_own_environment_is_left_alone(tmp_path, calls):
    seen, _ = calls
    assert C.ensure_wangp_env(tmp_path / "wangp", python_exe="/opt/py") == "/opt/py"
    assert all(c[0] == "git" for c in seen)


def test_wangp_is_pinned_and_a_broken_download_is_finished(tmp_path, calls):
    seen, state = calls
    state["fail_on"] = "fetch"
    with pytest.raises(subprocess.CalledProcessError):
        C.ensure_wangp_env(tmp_path / "wangp")
    state["fail_on"] = None
    seen.clear()
    C.ensure_wangp_env(tmp_path / "wangp")
    git = [c for c in seen if c[0] == "git"]
    assert [c[3] for c in git] == ["fetch", "checkout"] and all(C.WANGP_COMMIT in c for c in git)
