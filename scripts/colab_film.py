"""Rent one Colab GPU, paint and film on it, bring everything home, stop it. Runs on your side; needs the signed-in `colab` command line tool.

    python scripts/colab_film.py rent --hours 5           # one T4 with more memory; prints the address the owner may have to allow; stops itself after 5 hours
    python scripts/colab_film.py boot                     # sends the scripts and starts the worker (scripts/colab_jobs.py)
    python scripts/colab_film.py official links.json      # official LTX-2.5 files, before the first film; links.json comes from official_ltx.py and is deleted here
    python scripts/colab_film.py send k1.png clay.mp4     # pictures and layouts, several at once
    python scripts/colab_film.py queue 10_leap.json       # a job list (format: scripts/colab_jobs.py); send its files first
    python scripts/colab_film.py fetch OUTDIR leap_s7 leap_s42   # waits for each result and downloads it at once
    python scripts/colab_film.py sound sound.json         # the film's sound effects, made after the last film job; then fetch snd_<name> (about 2.5 minutes each)
    python scripts/colab_film.py status | stop

Set COLAB to the command to use if it is not `colab`. Everything on the machine is lost when it stops: fetch first.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = os.environ.get("COLAB_NAME", "film")
STATE = Path(os.environ.get("COLAB_STATE", Path.home() / ".config/colab-cli/sessions.json"))
STATUS = "import subprocess;print(subprocess.run(\"grep -a '=== ' /content/fj/log.txt | tail -60\",shell=True,capture_output=True,text=True).stdout)"


def colab(*args: str, wait: float = 60) -> str:
    try:
        r = subprocess.run([*shlex.split(os.environ.get("COLAB", "colab")), *args], capture_output=True, text=True, timeout=wait,
                           env={**os.environ, "COLAB_CLI_REQUEST_TIMEOUT": "400"})
    except subprocess.TimeoutExpired:
        return "timed out"
    return r.stdout + r.stderr


def run(code: str, wait: float = 60) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".py") as f:
        f.write(code)
        f.flush()
        out = colab("exec", "-s", NAME, "-f", f.name, wait=wait)
        if out == "timed out":                              # a command cut off half way jams the console for every later one. The worker is separate and keeps working
            colab("restart-kernel", "-s", NAME)
            out = colab("exec", "-s", NAME, "-f", f.name, wait=wait)
        return out


def address() -> str:
    try:
        return json.loads(STATE.read_text())[NAME]["url"].split("//")[-1].strip("/")
    except (OSError, ValueError, KeyError):
        return ""


def rent(gpu: str, hours: float) -> int:
    now = colab("sessions")
    if "gpu-" in now or "tpu-" in now:
        print("A machine is already running; use it or stop it:\n" + now)
        return 1
    out = colab("new", "-s", NAME, "--gpu", gpu, *(["--high-mem"] if gpu == "T4" else []), wait=420)        # cut off earlier, the machine still starts, and bills without a name
    if "READY" not in out:
        print(out[-600:] + "\nNot ready. Now running:\n" + colab("sessions"))
        return 1
    subprocess.Popen(["sh", "-c", f"sleep {int(hours * 3600)}; exec {os.environ.get('COLAB', 'colab')} stop -s {shlex.quote(NAME)}"],
                     start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"READY. Stops by itself after {hours:g} hours. If the network is limited, allow: {address()}")
    return 0


def send(files: list[Path], folder: str = "/content/fj/") -> list[str]:
    """Returns the files that did not arrive."""
    def one(f: Path) -> bool:
        for _ in range(4):
            out = colab("upload", "-s", NAME, str(f), folder + f.name, wait=120)
            if "Uploaded" in out:
                return True
            if "403" in out:
                print(f"The network refuses this machine. Allow: {address()}")
                return False
            time.sleep(3)
        return False
    with ThreadPoolExecutor(6) as pool:
        return [str(f) for f, ok in zip(files, pool.map(one, files)) if not ok]


def boot() -> int:
    run("import os; os.makedirs('/content/fj/out', exist_ok=True)")
    with tempfile.TemporaryDirectory() as room:
        pack = Path(room) / "repo.tgz"
        with tarfile.open(pack, "w:gz") as t:
            for part in ("scripts", "references/license_manifest.json"):
                if (ROOT / part).exists():
                    t.add(ROOT / part, part, filter=lambda i: None if "__pycache__" in i.name else i)
        if lost := send([pack], "/content/"):
            print("not sent:", lost)
            return 1
    out = run("import os, subprocess\nos.makedirs('/content/repo', exist_ok=True)\nsubprocess.run('tar xzf /content/repo.tgz -C /content/repo', shell=True, check=True)\n"
              "subprocess.Popen('nohup python3 -u /content/repo/scripts/colab_jobs.py > /content/fj/log.txt 2>&1 &', shell=True, start_new_session=True)\nprint('BOOTED')")
    print("BOOTED" if "BOOTED" in out else out[-600:])
    return 0 if "BOOTED" in out else 1


def official(links: Path) -> int:
    lost = send([links], "/content/")
    links.unlink()                                          # temporary download links: never keep, commit or share them
    if lost:
        print("not sent")
        return 1
    print(run("import subprocess\nsubprocess.Popen('cd /content && python3 -u repo/scripts/official_ltx.py build " + links.name + " /content/cache/wangp > off.log 2>&1; rm -f " + links.name
              + "', shell=True, start_new_session=True)\nprint('building, about 10 minutes: /content/off.log')").strip())
    return 0


def missing(jobs: list[dict]) -> list[str]:
    """Files the jobs name that are not on the machine."""
    want = set()
    for j in jobs:
        for x in [j.get("clay"), j.get("hero"), j.get("end"), *j.get("refs", []), *(j.get("over") or {}).get("image_refs", [])]:
            if x:
                want.add(x if str(x).startswith("/") else f"/content/fj/{x}")
    out = run(f"import os\nprint('GONE', [x for x in {sorted(want)!r} if not os.path.exists(x)])")
    return [x for x in sorted(want) if "GONE" in out and f"'{x}'" in out.split("GONE")[-1]]


def sound(plan: Path) -> int:
    names = ["snd_" + k for k, v in json.loads(plan.read_text())["sounds"].items() if "prompt" in v]
    run("import os; os.makedirs('/content/snd', exist_ok=True)")
    with tempfile.TemporaryDirectory() as room:
        (Path(room) / "sound.json").write_text(plan.read_text())
        if lost := send([Path(room) / "sound.json", ROOT / "scripts/colab_sound.py"], "/content/snd/"):
            print("not sent:", lost)
            return 1
    out = run("import subprocess\nsubprocess.Popen('nohup nice python3 -u /content/snd/colab_sound.py > /content/snd/log.txt 2>&1 &', shell=True, start_new_session=True)\nprint('SOUNDING')")
    print("started; fetch:", *names) if "SOUNDING" in out else print(out[-600:])
    return 0 if "SOUNDING" in out else 1


def states(log: str) -> dict[str, str]:
    out = {}
    for line in log.splitlines():
        w = line.split()
        if len(w) > 2 and w[0] == "===" and w[1] in ("START", "DONE", "FAILED"):
            out[w[2]] = w[1]
    return out


def fetch(folder: Path, names: list[str], every: float = 15, hours: float = 4) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    left, bad, end = list(names), 0, time.time() + hours * 3600
    while left and time.time() < end:
        log = run(STATUS)
        if "not found" in log:
            print("The machine is gone. Not fetched:", *left)
            return 1
        for n in list(left):
            state = states(log).get(n)
            if state == "FAILED":
                print("FAILED", n, flush=True)
                left.remove(n)
                bad = 1
            elif state == "DONE":
                for end_ in (".mp4", ".png", ".jpg", ".jpeg", ".webp", ".wav"):
                    to = folder / (n + end_)
                    colab("download", "-s", NAME, f"/content/fj/out/{n}{end_}", str(to), wait=200)
                    if to.is_file() and to.stat().st_size:
                        print("GOT", to, flush=True)
                        left.remove(n)
                        break
                    to.unlink(missing_ok=True)
        if left:
            time.sleep(every)
    return 1 if left else bad


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    q = sub.add_parser("rent")
    q.add_argument("--gpu", default="T4")
    q.add_argument("--hours", type=float, default=5)
    for name in ("boot", "status", "stop"):
        sub.add_parser(name)
    sub.add_parser("official").add_argument("links", type=Path)
    sub.add_parser("sound").add_argument("plan", type=Path)
    for name in ("send", "queue"):
        sub.add_parser(name).add_argument("files", type=Path, nargs="+")
    q = sub.add_parser("fetch")
    q.add_argument("folder", type=Path)
    q.add_argument("names", nargs="+")
    o = p.parse_args()
    if o.do == "rent":
        return rent(o.gpu, o.hours)
    if o.do == "boot":
        return boot()
    if o.do == "official":
        return official(o.links)
    if o.do == "sound":
        return sound(o.plan)
    if o.do in ("send", "queue"):
        if o.do == "queue":
            jobs = [j for f in o.files for j in json.loads(f.read_text())]
            if gone := missing(jobs):
                print("not queued; send these first:", *gone)
                return 1
        lost = send(o.files)
        print("not sent: " + ", ".join(lost) if lost else f"sent {len(o.files)}")
        return 1 if lost else 0
    if o.do == "fetch":
        return fetch(o.folder, o.names)
    if o.do == "stop":
        colab("stop", "-s", NAME)
    else:
        print(run(STATUS).strip())
    print(colab("usage").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
