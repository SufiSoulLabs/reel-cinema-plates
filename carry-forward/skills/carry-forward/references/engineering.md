# Colab, GitHub, FFmpeg and tests: settled lessons

As of December 2026.

## Rented GPUs and Colab
- **Pin every outside tool to a version you have seen work.** Taking the newest each time let an overnight update break a working setup.
- Agree a budget. Set an automatic stop timer when a GPU starts. Stop it afterwards and **confirm** zero use (`Usage rate: 0.00/hr`, `Active assignments: 0`).
- Do everything possible on the CPU first. Queue GPU jobs so it never sits idle.
- Load big models once and feed them jobs from a watched folder. First load takes minutes and shows 0% GPU use while weights move into memory; that is not a hang.
- The Colab command line needs a one-time Google sign-in by the owner. In a network-restricted cloud session each new machine address needs allowing (the first upload fails with 403), so do all the GPU work on one machine; A100 and L4 are often refused and a T4 is the realistic plan.
- Never cut a Colab command off half way: a rental still starts and bills without a name, and a status call jams the console until `restart-kernel`. `scripts/colab_film.py` in reel-cinema-plates handles renting, retries, a stop timer and bringing results home; copy it to any GPU project.
- Tools written during a job belong in the repo with a test before the job ends. Session machines are wiped.
- Upload straight into `/content/`. Confirm every upload and download, and fetch results as soon as they finish.
- Keep a tool with difficult dependencies in its own Python environment. WanGP and Blender 4.5 (`bpy`) both use Python 3.11.

## GitHub and cloud sessions
- Push early: a cloud session's disk disappears.
- Run tests on every push from day one. The first run caught a real fault that passed on the author's machine.
- Test against the newest version of outside tools as well as the installed one.
- A session may reach only its own repository. Attach others for reading before trying to download them.
- Gated Hugging Face models need the owner to accept terms. Never go round that with an unofficial copy. Check what a program downloads by itself too: read the addresses in its settings files, and look at the official page again before each film, because open models get gated later.

## FFmpeg
- Newest versions removed `-vsync`; use the `fps` filter and leave the option out.
- State the colour conversion in the filter. Different versions guess differently.
- Never strip sound with `-an` from clips whose sound you need.

## Tests and checks
- Try each general tool on several unlike cases, including one that must be refused.
- A check that flags good work is broken. Run it on known good and known bad examples before trusting it.
- Judge the property that matters (sealed, same size, same colour), not a stricter one that happens to be handy.
- Cache by content, so one retake does not redo everything.
